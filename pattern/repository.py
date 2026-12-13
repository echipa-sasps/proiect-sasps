"""Pattern-ul Repository pentru accesul la datele cartilor din SQLite.

Izoleaza SQL-ul si maparea la Book. Provider-ul injectabil gestioneaza
conexiunile si instrumentarea, fara schimbarea interogarilor intre politici.
"""

from contextlib import contextmanager
from pathlib import Path
from threading import Lock
from typing import Protocol

from catalog.contract import Book
from pattern.connections import ConnectionProvider, PerOperationProvider


class Repository(Protocol):
    """Contractul comun pentru BookRepository si Proxy-ul cu cache (Persoana 4)."""

    query_count: int

    def reset_metrics(self) -> None: ...
    def list_books(self) -> list[Book]: ...
    def search_books(self, title: str) -> list[Book]: ...
    def search_by_author(self, name: str) -> list[Book]: ...
    def get_book(self, book_id: int) -> Book | None: ...
    def set_available(self, book_id: int, available: bool) -> bool: ...


class BookRepository:
    """Repository SQLite: contine tot SQL-ul si maparea la Book, folosind JOIN."""

    def __init__(self, database: Path, *, provider: ConnectionProvider | None = None):
        self.database = Path(database)
        if provider is not None and provider.database.resolve() != self.database.resolve():
            raise ValueError("Repository-ul si provider-ul trebuie sa foloseasca aceeasi baza")
        self.provider = provider if provider is not None else PerOperationProvider(self.database)
        self._owns_provider = provider is None
        self._closed = False
        self._lock = Lock()

    def _check_open(self) -> None:
        if self._closed:
            raise RuntimeError("Repository-ul este inchis")

    @property
    def query_count(self) -> int:
        with self._lock:
            self._check_open()
            return self.provider.query_count

    def reset_metrics(self) -> None:
        with self._lock:
            self._check_open()
            self.provider.reset_metrics()

    def close(self) -> None:
        with self._lock:
            if self._closed:
                return
            if self._owns_provider:
                self.provider.close()
            self._closed = True

    @contextmanager
    def _connection(self):
        with self._lock:
            self._check_open()
        with self.provider.connection() as connection:
            yield connection

    def _read(self, condition: str = "", parameters: tuple = ()) -> list[Book]:
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT b.id, b.title, a.name, b.available "
                "FROM books b JOIN authors a ON a.id = b.author_id "
                + condition + " ORDER BY b.id",
                parameters,
            ).fetchall()
        return [Book(row[0], row[1], row[2], bool(row[3])) for row in rows]

    def list_books(self) -> list[Book]:
        return self._read()

    def search_books(self, title: str) -> list[Book]:
        # Subsir literal; % si _ nu sunt wildcard-uri. Ignora cazul doar pentru ASCII.
        return self._read("WHERE instr(lower(b.title), lower(?)) > 0", (title,))

    def search_by_author(self, name: str) -> list[Book]:
        return self._read("WHERE instr(lower(a.name), lower(?)) > 0", (name,))

    def get_book(self, book_id: int) -> Book | None:
        books = self._read("WHERE b.id = ?", (book_id,))
        return books[0] if books else None

    def set_available(self, book_id: int, available: bool) -> bool:
        """Actualizare conditionata atomica; returneaza True daca exact un rand a fost modificat."""
        with self._connection() as connection:
            cursor = connection.execute(
                "UPDATE books SET available = ? WHERE id = ? AND available = ?",
                (int(available), book_id, int(not available)),
            )
            return cursor.rowcount == 1
