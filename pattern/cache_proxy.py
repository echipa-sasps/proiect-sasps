"""Proxy cu cache peste Repository.

Pastreaza in memorie doar detaliile dupa ID. Listarea si cautarea sunt delegate.
Cache-ul este local instantei: modificarile facute prin alte instante sau direct
in baza nu sunt vazute (limitare asumata in etapa 1).
"""

from pathlib import Path
from threading import RLock

from catalog.contract import Book
from pattern.repository import BookRepository, Repository
from pattern.service import LibraryService


class CachingBookRepository:
    """Aceeasi interfata ca BookRepository, cu cache pentru get_book."""

    def __init__(self, repository: Repository, *, owns_repository: bool = False):
        self._repository = repository
        self._owns_repository = owns_repository
        self._lock = RLock()
        self._closed = False
        self._cache: dict[int, Book] = {}
        self.hits = 0
        self.misses = 0

    @property
    def query_count(self) -> int:
        with self._lock:
            self._check_open()
            return self._repository.query_count

    def _check_open(self) -> None:
        if self._closed:
            raise RuntimeError("Proxy-ul cu cache este inchis")

    def cache_metrics(self) -> dict:
        with self._lock:
            self._check_open()
            return dict(hits=self.hits, misses=self.misses, entries=len(self._cache))

    def reset_metrics(self) -> None:
        # Reseteaza doar contoarele, nu si cache-ul.
        with self._lock:
            self._check_open()
            self._repository.reset_metrics()
            self.hits = 0
            self.misses = 0

    def list_books(self) -> list[Book]:
        with self._lock:
            self._check_open()
            return self._repository.list_books()

    def search_books(self, title: str) -> list[Book]:
        with self._lock:
            self._check_open()
            return self._repository.search_books(title)

    def search_by_author(self, name: str) -> list[Book]:
        with self._lock:
            self._check_open()
            return self._repository.search_by_author(name)

    def get_book(self, book_id: int) -> Book | None:
        with self._lock:
            self._check_open()
            book = self._cache.get(book_id)
            if book is not None:
                self.hits += 1
                return book
            self.misses += 1
            book = self._repository.get_book(book_id)
            # Rezultatele inexistente nu se pastreaza.
            if book is not None:
                self._cache[book_id] = book
            return book

    def set_available(self, book_id: int, available: bool) -> bool:
        with self._lock:
            self._check_open()
            # Elimina intrarea si dupa o eroare tehnica cu rezultat incert.
            try:
                return self._repository.set_available(book_id, available)
            finally:
                self._cache.pop(book_id, None)

    def clear(self) -> None:
        with self._lock:
            self._check_open()
            self._cache.clear()

    def __len__(self) -> int:
        with self._lock:
            self._check_open()
            return len(self._cache)

    def close(self) -> None:
        with self._lock:
            if self._closed:
                return
            if self._owns_repository:
                self._repository.close()
            self._cache.clear()
            self._closed = True


class CachedLibraryService(LibraryService):
    """Fabrica pentru benchmark: LibraryService cu Proxy-ul de cache injectat."""

    def __init__(self, database: Path, *, repository: Repository | None = None):
        inner = repository if repository is not None else BookRepository(Path(database))
        proxy = CachingBookRepository(inner, owns_repository=repository is None)
        super().__init__(database, repository=proxy)
        self._resource = proxy

    def cache_metrics(self) -> dict:
        with self._condition:
            self._check_open()
            return self.repository.cache_metrics()

    def clear_cache(self) -> None:
        with self._condition:
            self._check_open()
            if self._active:
                raise RuntimeError("Cache-ul se goleste numai intre operatii/loturi")
            self.repository.clear()
