"""Pattern-ul Facade (LibraryService) peste nivelul Repository.

Rolul Facade in aceasta arhitectura:
- Ofera clientilor (UI, teste, benchmark) interfata unica Catalog, ascunzand
  implementarea accesului la date (BookRepository sau un Proxy cu cache).
- Coordoneaza operatiile de domeniu (imprumut si returnare) si transforma
  rezultatul actualizarilor conditionate din repository in exceptii de domeniu
  (CatalogError), fara a contine instructiuni SQL.
- Permite injectarea unui Repository alternativ (ex. Proxy-ul cu cache al
  Persoanei 4) fara modificarea codului client.

Observatie metodologica (etapa 1):
In absenta cache-ului sau a mai multor surse de date, serviciul deleaga citirile
direct catre un singur repository; costul acestei separari (indirestie suplimentara
si numar de clase) este masurat explicit fata de BaselineCatalog si AntiPatternJoinCatalog.
"""

from contextlib import contextmanager
from pathlib import Path
from threading import Condition, RLock

from catalog.contract import Book, CatalogError
from pattern.connections import ConnectionProvider, PoolConnectionProvider, SingletonConnectionProvider
from pattern.repository import BookRepository, Repository


class _ProviderOwner:
    """Coordoneaza serviciile care detin aceeasi instanta Singleton."""

    _lock = RLock()
    _owners: dict[ConnectionProvider, int] = {}

    def __init__(self, provider: ConnectionProvider):
        self.provider = provider
        self._closed = False
        with self._lock:
            self._owners[provider] = self._owners.get(provider, 0) + 1

    def close(self) -> None:
        with self._lock:
            if self._closed:
                return
            count = self._owners[self.provider]
            if count == 1:
                self.provider.close()
                del self._owners[self.provider]
            else:
                self._owners[self.provider] = count - 1
            self._closed = True


class LibraryService:
    """Facade care coordoneaza operatiile catalogului fara a contine SQL."""

    def __init__(self, database: Path, *, repository: Repository | None = None,
                 provider: ConnectionProvider | None = None):
        if repository is not None and provider is not None:
            raise ValueError("Injecteaza un repository sau un provider, nu ambele")
        self.database = Path(database)
        self.repository: Repository = (
            repository if repository is not None else BookRepository(self.database, provider=provider)
        )
        # Repository-urile care imprumuta provider-ul nu il inchid independent.
        self._resource = (_ProviderOwner(provider) if provider is not None
                          else self.repository if repository is None else None)
        self._condition = Condition()
        self._active = 0
        self._closing = False
        self._closed = False

    def _check_open(self) -> None:
        if self._closed or self._closing:
            raise RuntimeError("Serviciul bibliotecii este inchis")

    @contextmanager
    def _operation(self):
        # Lock-ul protejeaza ciclul de viata; SQL-ul ramane concurent in pool.
        with self._condition:
            self._check_open()
            self._active += 1
        try:
            yield
        finally:
            with self._condition:
                self._active -= 1
                self._condition.notify_all()

    def close(self) -> None:
        with self._condition:
            self._condition.wait_for(lambda: not self._closing)
            if self._closed:
                return
            self._closing = True
            try:
                self._condition.wait_for(lambda: self._active == 0)
                if self._resource is not None:
                    self._resource.close()
                self._closed = True
            finally:
                self._closing = False
                self._condition.notify_all()

    @property
    def query_count(self) -> int:
        with self._condition:
            self._check_open()
            return self.repository.query_count

    def reset_metrics(self) -> None:
        with self._condition:
            self._check_open()
            if self._active:
                raise RuntimeError("Contoarele se reseteaza numai intre operatii/loturi")
            self.repository.reset_metrics()

    def list_books(self) -> list[Book]:
        with self._operation():
            return self.repository.list_books()

    def search_books(self, title: str) -> list[Book]:
        with self._operation():
            return self.repository.search_books(title)

    def search_by_author(self, name: str) -> list[Book]:
        with self._operation():
            method = getattr(self.repository, "search_by_author", None)
            if not callable(method):
                raise NotImplementedError("Cautarea dupa autor nu este implementata de repository")
            return method(name)

    def get_book(self, book_id: int) -> Book | None:
        with self._operation():
            return self.repository.get_book(book_id)

    def borrow_book(self, book_id: int) -> None:
        with self._operation():
            if not self.repository.set_available(book_id, False):
                raise CatalogError("Carte inexistenta sau deja imprumutata")

    def return_book(self, book_id: int) -> None:
        with self._operation():
            if not self.repository.set_available(book_id, True):
                raise CatalogError("Carte inexistenta sau deja disponibila")


def create_singleton_service(database: Path) -> LibraryService:
    # Constructia si retinerea sunt atomice fata de ultimul close().
    with _ProviderOwner._lock:
        provider = SingletonConnectionProvider(database)
        try:
            return LibraryService(database, provider=provider)
        except BaseException:
            if provider not in _ProviderOwner._owners:
                provider.close()
            raise


def create_pool_service(database: Path, *, pool_size: int = 4) -> LibraryService:
    provider = PoolConnectionProvider(database, pool_size=pool_size)
    try:
        return LibraryService(database, provider=provider)
    except BaseException:
        provider.close()
        raise
