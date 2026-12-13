"""Mecanisme SQLite M2: aceleasi tranzactii, politici diferite de reutilizare.

Conexiunea este imprumutata exclusiv pana la iesirea din context (inclusiv
commit/rollback). Clientul nu o inchide si nu o pastreaza in afara contextului.
Provider-ul este detinut si inchis de serviciu, dupa terminarea workerilor.
"""

from collections import deque
from contextlib import contextmanager
import math
from pathlib import Path
import re
import sqlite3
from threading import Condition, Lock, local
from time import monotonic
from typing import ContextManager, Iterator, Protocol


class ConnectionProvider(Protocol):
    database: Path

    @property
    def query_count(self) -> int: ...
    def connection(self, *, timeout: float | None = None) -> ContextManager[sqlite3.Connection]: ...
    def reset_metrics(self) -> None: ...
    def close(self) -> None: ...


def _timeout(value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("Timeout-ul trebuie sa fie un numar finit nenegativ")
    if not math.isfinite(value) or value < 0:
        raise ValueError("Timeout-ul trebuie sa fie un numar finit nenegativ")
    return float(value)


class _ConnectionProvider:
    def __init__(self, database: Path, *, timeout: float = 5.0,
                 sqlite_timeout: float = 5.0):
        self.database = Path(database).resolve()
        self.timeout = _timeout(timeout)
        self.sqlite_timeout = _timeout(sqlite_timeout)
        self._condition = Condition()
        self._metrics_lock = Lock()
        self._local = local()
        self._query_count = 0
        self._active = 0
        self._closing = False
        self._closed = False
        self._persistent = False
        self._available: deque[sqlite3.Connection] = deque()

    @property
    def query_count(self) -> int:
        with self._metrics_lock:
            return self._query_count

    def reset_metrics(self) -> None:
        # Resetarea este permisa numai intre operatii/loturi, fara a schimba datele.
        with self._condition:
            self._check_open()
            if self._active:
                raise RuntimeError("Contoarele se reseteaza numai intre operatii/loturi")
            with self._metrics_lock:
                self._query_count = 0

    def _trace(self, statement: str) -> None:
        # Comentariile SQL pot preceda inclusiv instructiunile de tranzactie.
        statement = re.sub(r"\A(?:\s+|--[^\n]*(?:\n|$)|/\*.*?\*/)*", "",
                           statement, flags=re.DOTALL)
        tokens = statement.split(None, 1)
        if tokens and tokens[0].upper() not in {
            "BEGIN", "COMMIT", "END", "ROLLBACK", "SAVEPOINT", "RELEASE",
        }:
            with self._metrics_lock:
                self._query_count += 1

    def _connect(self) -> sqlite3.Connection:
        # mode=rw evita crearea accidentala a unei baze goale la o cale gresita.
        connection = sqlite3.connect(
            f"{self.database.as_uri()}?mode=rw", uri=True,
            timeout=self.sqlite_timeout, check_same_thread=False,
        )
        try:
            connection.execute("PRAGMA foreign_keys = ON")
            connection.set_trace_callback(self._trace)
        except BaseException:
            connection.close()
            raise
        return connection

    def _prepare(self, capacity: int) -> None:
        self._persistent = True
        try:
            for _ in range(capacity):
                self._available.append(self._connect())
        except BaseException:
            for connection in self._available:
                connection.close()
            self._available.clear()
            self._closed = True
            raise

    def _check_open(self) -> None:
        if self._closed or self._closing:
            raise RuntimeError("Provider-ul de conexiuni este inchis")

    @contextmanager
    def connection(self, *, timeout: float | None = None) -> Iterator[sqlite3.Connection]:
        """Achizitie limitata de timeout; separat de asteptarea lock-ului SQLite.

        TimeoutError indica lipsa unei conexiuni libere; sqlite3.OperationalError
        poate indica blocarea bazei. Contexturile imbricate in acelasi fir sunt
        respinse pentru a evita deadlock-ul unei tranzactii cu ea insasi.
        """
        if getattr(self._local, "active", False):
            raise RuntimeError("Contexturile de conexiune nu pot fi imbricate in acelasi fir")
        wait_timeout = self.timeout if timeout is None else _timeout(timeout)
        deadline = monotonic() + wait_timeout
        with self._condition:
            self._check_open()
            while self._persistent and not self._available:
                remaining = deadline - monotonic()
                if remaining <= 0:
                    raise TimeoutError("Nu exista o conexiune disponibila in timpul alocat")
                self._condition.wait(remaining)
                self._check_open()
            connection = self._available.popleft() if self._persistent else None
            self._active += 1
        self._local.active = True
        try:
            if connection is None:
                connection = self._connect()
            # sqlite3 face rollback si daca esueaza commit-ul (ex. FK amanata).
            with connection:
                yield connection
        finally:
            try:
                if connection is not None and not self._persistent:
                    connection.close()
            finally:
                with self._condition:
                    if connection is not None and self._persistent:
                        self._available.append(connection)
                    self._active -= 1
                    self._local.active = False
                    self._condition.notify_all()

    def close(self) -> None:
        """Opreste achizitiile, asteapta tranzactiile active si inchide resursele."""
        if getattr(self._local, "active", False):
            raise RuntimeError("close() se apeleaza dupa iesirea din contextul conexiunii")
        with self._condition:
            self._condition.wait_for(lambda: not self._closing)
            if self._closed:
                return
            self._closing = True
            self._condition.notify_all()
            try:
                self._condition.wait_for(lambda: self._active == 0)
                while self._available:
                    self._available.popleft().close()
                self._closed = True
            finally:
                self._closing = False
                self._condition.notify_all()


class PerOperationProvider(_ConnectionProvider):
    """O conexiune noua per context; inchisa dupa commit/rollback."""


class SingletonConnectionProvider(_ConnectionProvider):
    """O instanta si o conexiune per cale canonica si configuratie.

    Apelurile constructorului cu aceeasi cheie impart resursa si contoarele;
    un singur proprietar coordoneaza close(). Nu este un singleton global
    pentru baze diferite si nici intre procese.
    """

    _instances: dict[tuple, "SingletonConnectionProvider"] = {}
    _registry_lock = Lock()

    def __new__(cls, database: Path, *, timeout: float = 5.0,
                sqlite_timeout: float = 5.0):
        key = (cls, Path(database).resolve(), _timeout(timeout), _timeout(sqlite_timeout))
        with cls._registry_lock:
            instance = cls._instances.get(key)
            if instance is not None and not instance._closed:
                if instance._closing:
                    raise RuntimeError("Singleton-ul este in curs de inchidere")
                return instance
            instance = super().__new__(cls)
            _ConnectionProvider.__init__(instance, key[1], timeout=key[2], sqlite_timeout=key[3])
            instance._prepare(1)
            instance._registry_key = key
            cls._instances[key] = instance
            return instance

    def __init__(self, database: Path, *, timeout: float = 5.0,
                 sqlite_timeout: float = 5.0):
        # Initializarea are loc o singura data, sub lock-ul registrului.
        pass

    def close(self) -> None:
        try:
            super().close()
        finally:
            with self._registry_lock:
                if self._closed and self._instances.get(self._registry_key) is self:
                    del self._instances[self._registry_key]


class PoolConnectionProvider(_ConnectionProvider):
    """Pool fix; fiecare conexiune este folosita exclusiv de un worker."""

    def __init__(self, database: Path, *, pool_size: int = 4, timeout: float = 5.0,
                 sqlite_timeout: float = 5.0):
        if isinstance(pool_size, bool) or not isinstance(pool_size, int) or pool_size < 1:
            raise ValueError("Capacitatea pool-ului trebuie sa fie un intreg pozitiv")
        super().__init__(database, timeout=timeout, sqlite_timeout=sqlite_timeout)
        self.pool_size = pool_size
        self._prepare(pool_size)
