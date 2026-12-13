"""Sesiuni demonstrative izolate; masurarea exclude pregatirea si HTML-ul."""

from contextlib import contextmanager, closing
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
import shutil
import sqlite3
import tempfile
from threading import RLock
from time import monotonic, perf_counter
import weakref

from catalog.contract import Book, CatalogError
from catalog.data import create_database
from catalog.variants import VariantRegistry


OPERATIONS = {
    "list_books": "Listare",
    "search_books": "Căutare după titlu",
    "search_by_author": "Căutare după autor",
    "get_book": "Detalii carte",
    "get_book_repeated": "100 citiri ale aceleiași cărți",
    "borrow_book": "Împrumut",
    "return_book": "Returnare",
}
SIZES = (0, 100, 1000, 10000, 50000)


@dataclass
class Measurement:
    variant: str
    label: str
    operation: str
    elapsed_ms: float | None = None
    sql_queries: int | None = None
    cache_hits: int | None = None
    cache_misses: int | None = None
    cache_entries: int | None = None
    count: int = 0
    sample: list[Book] = field(default_factory=list)
    success: bool = False
    message: str = ""
    error_type: str = ""
    equivalent: bool | None = None


def measure(session, operation: str, *, query="", book_id=1):
    if operation not in OPERATIONS:
        raise ValueError("Operație necunoscută")
    before = session.metrics()
    result = None
    error = None
    started = perf_counter()
    try:
        catalog = session.catalog
        if operation in {"search_books", "search_by_author"}:
            result = getattr(catalog, operation)(query)
        elif operation == "get_book_repeated":
            result = [catalog.get_book(book_id) for _ in range(100)]
        elif operation == "list_books":
            result = catalog.list_books()
        else:
            result = getattr(catalog, operation)(book_id)
    except (CatalogError, sqlite3.Error, TimeoutError, NotImplementedError) as caught:
        error = caught
    elapsed = (perf_counter() - started) * 1000
    after = session.metrics()
    books = ([result] if isinstance(result, Book) else
             [book for book in result if isinstance(book, Book)] if isinstance(result, list) else [])
    report = Measurement(
        session.info.id, session.info.label, operation, elapsed,
        after["sql_queries"] - before["sql_queries"],
        None if after["cache_hits"] is None else after["cache_hits"] - before["cache_hits"],
        None if after["cache_misses"] is None else after["cache_misses"] - before["cache_misses"],
        after["cache_entries"], len(books), books[:12], error is None,
    )
    if error is not None:
        report.error_type = type(error).__name__
        report.message = str(error)
    elif operation in {"borrow_book", "return_book"}:
        report.message = f"{'Împrumut' if operation == 'borrow_book' else 'Returnare'} efectuat(ă) pentru cartea {book_id}."
    elif operation in {"get_book", "get_book_repeated"} and not books:
        report.message = "Cartea nu există."
    else:
        report.message = f"{len(books)} rezultate; afișăm cel mult primele 12."
    return report, result


class Workspace:
    def __init__(self, path: Path, source: Path, registry: VariantRegistry):
        self.path = path
        self.path.mkdir()
        self.source = source
        self.registry = registry
        self.size = 0
        self.seed = path / "initial.db"
        shutil.copyfile(source, self.seed)
        self.sessions = {}
        self.selected = next(info.id for info in registry.list_variants() if info.available)
        self.last = None
        self.comparison = []
        self.reference = None
        self.comparison_warm = False
        self.form = dict(operation="list_books", book_id=1, query="")
        self.comparison_form = dict(book_id=1, warm=False)
        self.last_used = monotonic()

    def select(self, variant):
        info = next((info for info in self.registry.list_variants() if info.id == variant), None)
        if info is None:
            raise ValueError("Variantă necunoscută")
        if not info.available:
            raise NotImplementedError("Această variantă nu este implementată încă")
        self.selected = variant
        if self.form["operation"] == "search_by_author" and not info.supports_author_search:
            self.form["operation"] = "list_books"
        self.last = None

    def current(self):
        if self.selected not in self.sessions:
            database = self.path / f"{sha256(self.selected.encode()).hexdigest()}.db"
            shutil.copyfile(self.seed, database)
            self.sessions[self.selected] = self.registry.open_variant(self.selected, database)
        return self.sessions[self.selected]

    def run(self, operation, **kwargs):
        if operation not in OPERATIONS:
            raise ValueError("Operație necunoscută")
        self.form.update(operation=operation, book_id=kwargs.get("book_id", 1),
                         query=kwargs.get("query", ""))
        self.last, _ = measure(self.current(), operation, **kwargs)
        return self.last

    def compare(self, operation, *, book_id=1, warm=False):
        if operation not in {"list_books", "get_book_repeated"}:
            raise ValueError("Comparația acceptă listarea sau citirile repetate")
        if warm and operation != "get_book_repeated":
            raise ValueError("Preîncălzirea se aplică numai citirilor repetate")
        if operation == "get_book_repeated":
            self.comparison_form.update(book_id=book_id, warm=warm)
        reports = []
        reference_value = None
        reference_label = None
        with tempfile.TemporaryDirectory(dir=self.path, prefix="comparatie-") as directory:
            for index, info in enumerate(self.registry.list_variants()):
                if not info.available:
                    continue
                database = Path(directory) / f"{index}.db"
                shutil.copyfile(self.seed, database)
                variant = None
                try:
                    variant = self.registry.open_variant(info.id, database)
                    if warm:
                        variant.catalog.get_book(book_id)
                    report, result = measure(variant, operation, book_id=book_id)
                    if report.success:
                        if reference_label is None:
                            reference_label = info.label
                            reference_value = result
                        report.equivalent = result == reference_value
                except (sqlite3.Error, TimeoutError, NotImplementedError, ValueError) as error:
                    report = Measurement(info.id, info.label, operation,
                                         message=str(error), error_type=type(error).__name__)
                finally:
                    if variant is not None:
                        variant.close()
                reports.append(report)
        self.comparison = reports
        self.reference = reference_label
        self.comparison_warm = warm
        return reports

    def reset(self, size=0):
        if size not in SIZES:
            raise ValueError("Volum invalid")
        # Inchidem resursele inainte de a modifica bazele, inclusiv pentru viitorul pool.
        self.close()
        if size == 0:
            shutil.copyfile(self.source, self.seed)
        else:
            create_database(self.seed, size, overwrite=True)
        for database in self.path.glob("*.db"):
            if database != self.seed:
                database.unlink()
        self.size = size
        self.last = None
        self.comparison = []
        self.reference = None
        self.comparison_warm = False

    def close(self):
        for variant in self.sessions.values():
            variant.close()
        self.sessions.clear()


def _cleanup(workspaces, directory):
    try:
        for workspace in workspaces.values():
            workspace.close()
    finally:
        directory.cleanup()


class Laboratory:
    def __init__(self, database: Path, registry=None, *, max_clients=16, idle_seconds=1800):
        self.registry = registry if registry is not None else VariantRegistry()
        self._directory = tempfile.TemporaryDirectory(prefix="sasps-lab-")
        self.path = Path(self._directory.name)
        self.source = self.path / "source.db"
        with closing(sqlite3.connect(f"{Path(database).resolve().as_uri()}?mode=ro", uri=True)) as source:
            with closing(sqlite3.connect(self.source)) as destination:
                source.backup(destination)
        self.workspaces = {}
        self._lock = RLock()
        self.max_clients = max_clients
        self.idle_seconds = idle_seconds
        self._finalizer = weakref.finalize(self, _cleanup, self.workspaces, self._directory)

    @contextmanager
    def access(self, identity):
        # Operatiile live sunt secventiale. Benchmark-ul concurent este separat.
        with self._lock:
            if not self._finalizer.alive:
                raise RuntimeError("Laboratorul este închis")
            now = monotonic()
            expired = [key for key, value in self.workspaces.items()
                       if now - value.last_used > self.idle_seconds]
            for key in expired:
                workspace = self.workspaces[key]
                workspace.close()
                shutil.rmtree(workspace.path)
                del self.workspaces[key]
            if identity not in self.workspaces:
                if len(self.workspaces) >= self.max_clients:
                    oldest = min(self.workspaces, key=lambda key: self.workspaces[key].last_used)
                    workspace = self.workspaces[oldest]
                    workspace.close()
                    shutil.rmtree(workspace.path)
                    del self.workspaces[oldest]
                # Identity este generata pe server; hash-ul tine caile independente de cookie.
                path = self.path / sha256(identity.encode()).hexdigest()
                self.workspaces[identity] = Workspace(path, self.source, self.registry)
            workspace = self.workspaces[identity]
            workspace.last_used = now
            try:
                yield workspace
            finally:
                workspace.last_used = monotonic()

    def close(self):
        with self._lock:
            self._finalizer()
