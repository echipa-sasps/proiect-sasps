"""Registru comun M2. Variantele viitoare sunt incarcate doar daca exista."""

from dataclasses import dataclass
from importlib import import_module
from pathlib import Path
from threading import Condition, RLock
from typing import Callable

from catalog.contract import Book


@dataclass(frozen=True)
class VariantInfo:
    id: str
    label: str
    available: bool
    supports_author_search: bool
    supports_cache: bool


@dataclass(frozen=True)
class VariantDefinition:
    id: str
    label: str
    module: str = ""
    attribute: str = ""
    supports_cache: bool = False
    author_type: str = ""
    factory: Callable | None = None

    def resolve(self):
        if self.factory is not None:
            return self.factory
        try:
            module = import_module(self.module)
        except ModuleNotFoundError as error:
            if error.name == self.module or self.module.startswith(f"{error.name}."):
                return None
            raise
        return getattr(module, self.attribute, None)

    def info(self) -> VariantInfo:
        factory = self.resolve()
        author_type = factory
        if factory is not None and self.author_type:
            author_type = getattr(import_module(self.module), self.author_type)
        supports_author = factory is not None and callable(getattr(author_type, "search_by_author", None))
        if self.supports_cache:
            supports_author = supports_author and callable(getattr(factory, "search_by_author", None))
        return VariantInfo(
            self.id, self.label, factory is not None,
            supports_author,
            self.supports_cache,
        )


DEFINITIONS = (
    VariantDefinition("baseline", "Baseline · JOIN", "baseline.catalog", "BaselineCatalog"),
    VariantDefinition("antipattern", "Monolit · N+1", "antipattern.catalog", "AntiPatternCatalog"),
    VariantDefinition("antipattern_join", "Monolit · JOIN", "antipattern.catalog", "AntiPatternJoinCatalog"),
    VariantDefinition("pattern", "Repository + Facade", "pattern.service", "LibraryService"),
    VariantDefinition("pattern_cache", "Repository + Proxy cache", "pattern.cache_proxy",
                      "CachedLibraryService", True, "CachingBookRepository"),
    VariantDefinition("pattern_singleton", "Repository + Singleton", "pattern.service",
                      "create_singleton_service", author_type="LibraryService"),
    VariantDefinition("pattern_pool", "Repository + Object Pool", "pattern.service",
                      "create_pool_service", author_type="LibraryService"),
)


class CatalogAdapter:
    """Protejeaza inclusiv referintele la catalog pastrate dupa close()."""

    def __init__(self, owner):
        self._owner = owner

    @property
    def query_count(self) -> int:
        return self._owner.metrics()["sql_queries"]

    def reset_metrics(self) -> None:
        self._owner.reset_metrics()

    def list_books(self) -> list[Book]:
        return self._owner.call("list_books")

    def search_books(self, title: str) -> list[Book]:
        return self._owner.call("search_books", title)

    def search_by_author(self, name: str) -> list[Book]:
        return self._owner.call("search_by_author", name)

    def get_book(self, book_id: int) -> Book | None:
        return self._owner.call("get_book", book_id)

    def borrow_book(self, book_id: int) -> None:
        self._owner.call("borrow_book", book_id)

    def return_book(self, book_id: int) -> None:
        self._owner.call("return_book", book_id)


class VariantSession:
    def __init__(self, info: VariantInfo, catalog):
        self.info = info
        self._implementation = catalog
        self._closed = False
        self._closing = False
        self._active_calls = 0
        self._lock = RLock()
        self._condition = Condition(self._lock)
        self.catalog = CatalogAdapter(self)

    def _check_open(self):
        if self._closed or self._closing:
            raise RuntimeError("Sesiunea variantei este închisă")

    def call(self, operation, *args):
        with self._condition:
            self._check_open()
            method = getattr(self._implementation, operation, None)
            if operation == "search_by_author" and not self.info.supports_author_search:
                raise NotImplementedError("Căutarea după autor nu este implementată pentru această variantă")
            if not callable(method):
                raise NotImplementedError(f"Operație indisponibilă: {operation}")
            self._active_calls += 1
        # Sincronizarea operatiilor apartine implementarii (Singleton/Pool).
        # Adaptorul nu serializeaza artificial benchmark-ul concurent.
        try:
            return method(*args)
        finally:
            with self._condition:
                self._active_calls -= 1
                self._condition.notify_all()

    def metrics(self) -> dict:
        with self._lock:
            self._check_open()
            implementation = self._implementation
            values = dict(sql_queries=implementation.query_count, cache_hits=None,
                          cache_misses=None, cache_entries=None)
            if self.info.supports_cache:
                cache_metrics = getattr(implementation, "cache_metrics", None)
                if callable(cache_metrics):
                    cache = cache_metrics()
                else:
                    # Adaptor explicit pentru Proxy-ul M1; UI-ul nu cunoaste repository-ul.
                    repository = implementation.repository
                    cache = dict(hits=repository.hits, misses=repository.misses,
                                 entries=len(repository))
                values.update(cache_hits=cache["hits"], cache_misses=cache["misses"],
                              cache_entries=cache["entries"])
            return values

    def reset_metrics(self) -> None:
        with self._lock:
            self._check_open()
            if self._active_calls:
                raise RuntimeError("Contoarele se resetează numai între operații/loturi")
            self._implementation.reset_metrics()

    def clear_cache(self) -> None:
        with self._lock:
            self._check_open()
            if self._active_calls:
                raise RuntimeError("Cache-ul se golește numai între operații/loturi")
            if self.info.supports_cache:
                clear = getattr(self._implementation, "clear_cache", None)
                if callable(clear):
                    clear()
                else:
                    self._implementation.repository.clear()

    def close(self) -> None:
        with self._condition:
            self._condition.wait_for(lambda: not self._closing)
            if self._closed:
                return
            self._closing = True
            try:
                self._condition.wait_for(lambda: self._active_calls == 0)
                close = getattr(self._implementation, "close", None)
                if callable(close):
                    close()
                self._closed = True
            finally:
                self._closing = False
                self._condition.notify_all()


class VariantRegistry:
    def __init__(self, definitions=None):
        definitions = tuple(DEFINITIONS if definitions is None else definitions)
        self._definitions = {definition.id: definition for definition in definitions}
        if len(definitions) != len(self._definitions):
            raise ValueError("ID-uri de variante duplicate")

    def list_variants(self) -> list[VariantInfo]:
        return [definition.info() for definition in self._definitions.values()]

    def open_variant(self, variant_id: str, database: Path, *, pool_size: int = 4) -> VariantSession:
        if pool_size < 1:
            raise ValueError("Capacitatea pool-ului trebuie să fie pozitivă")
        try:
            definition = self._definitions[variant_id]
        except KeyError:
            raise ValueError(f"Variantă necunoscută: {variant_id}") from None
        factory = definition.resolve()
        if factory is None:
            raise NotImplementedError(f"Varianta {variant_id} nu este implementată încă")
        info = definition.info()
        catalog = (factory(Path(database), pool_size=pool_size) if variant_id == "pattern_pool"
                   else factory(Path(database)))
        return VariantSession(info, catalog)


_registry = VariantRegistry()


def list_variants() -> list[VariantInfo]:
    return _registry.list_variants()


def open_variant(variant_id: str, database: Path, *, pool_size: int = 4) -> VariantSession:
    return _registry.open_variant(variant_id, database, pool_size=pool_size)
