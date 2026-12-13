"""Contractul provider-elor, tranzactii reale si concurenta fara sleep-uri."""

from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
from threading import Barrier, Event
import unittest
from unittest.mock import patch

from catalog.data import create_database
from pattern.connections import (
    PerOperationProvider, PoolConnectionProvider, SingletonConnectionProvider,
)


class ProviderContract:
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.database = Path(directory.name) / "catalog.db"
        create_database(self.database, 100)
        self.provider = self.factory(self.database)
        self.addCleanup(self.provider.close)

    def test_commit_rollback_and_reuse_after_python_and_sql_errors(self):
        with self.provider.connection() as connection:
            connection.execute("UPDATE books SET available = 0 WHERE id = 1")
        with closing(sqlite3.connect(self.database)) as observer:
            self.assertEqual(observer.execute("SELECT available FROM books WHERE id = 1").fetchone(), (0,))
        for error in (ValueError, KeyboardInterrupt):
            with self.subTest(error=error), self.assertRaises(error):
                with self.provider.connection() as connection:
                    connection.execute("UPDATE books SET available = 1 WHERE id = 1")
                    raise error("rollback")
        with self.assertRaises(sqlite3.IntegrityError):
            with self.provider.connection() as connection:
                connection.execute("UPDATE books SET available = 1 WHERE id = 1")
                connection.execute("UPDATE books SET author_id = 99999 WHERE id = 1")
        with self.provider.connection() as connection:
            self.assertEqual(connection.execute("SELECT available FROM books WHERE id = 1").fetchone(), (0,))
            self.assertFalse(connection.in_transaction)

    def test_failed_commit_rolls_back_before_reuse(self):
        with self.assertRaises(sqlite3.IntegrityError):
            with self.provider.connection() as connection:
                connection.execute("PRAGMA defer_foreign_keys = ON")
                connection.execute("UPDATE books SET author_id = 99999 WHERE id = 1")
        with self.provider.connection() as connection:
            self.assertEqual(connection.execute("SELECT author_id FROM books WHERE id = 1").fetchone(), (1,))
            self.assertFalse(connection.in_transaction)

    def test_metrics_exclude_configuration_and_transactions_and_reset_keeps_data(self):
        self.assertEqual(self.provider.query_count, 0)
        with self.provider.connection() as connection:
            connection.execute("-- transaction\nBEGIN IMMEDIATE")
            connection.execute("SAVEPOINT work")
            connection.execute("UPDATE books SET available = 0 WHERE id = 1")
            connection.execute("RELEASE work")
            connection.execute("SELECT id FROM books").fetchall()
        self.assertEqual(self.provider.query_count, 2)
        self.provider.reset_metrics()
        self.assertEqual(self.provider.query_count, 0)
        with self.provider.connection() as connection:
            self.assertEqual(connection.execute("SELECT available FROM books WHERE id = 1").fetchone(), (0,))
        self.assertEqual(self.provider.query_count, 1)

    def test_active_reset_nested_acquisition_and_close_are_rejected(self):
        with self.provider.connection() as connection:
            for operation in (self.provider.reset_metrics, self.provider.close):
                with self.assertRaises(RuntimeError):
                    operation()
            with self.assertRaises(RuntimeError):
                with self.provider.connection():
                    self.fail("Nested acquisition must be rejected")
            connection.execute("SELECT 1").fetchone()
        self.provider.reset_metrics()
        self.assertEqual(self.provider.query_count, 0)

    def test_close_is_idempotent_and_operations_do_not_reopen_provider(self):
        self.provider.close()
        self.provider.close()
        with self.assertRaises(RuntimeError):
            with self.provider.connection():
                self.fail("Closed provider must stay closed")
        with self.assertRaises(RuntimeError):
            self.provider.reset_metrics()

    def test_sqlite_lock_error_does_not_leak_connection_or_transaction(self):
        provider = self.factory(self.database, sqlite_timeout=0.01)
        self.addCleanup(provider.close)
        with closing(sqlite3.connect(self.database)) as locker:
            locker.execute("BEGIN IMMEDIATE")
            try:
                with self.assertRaises(sqlite3.OperationalError):
                    with provider.connection() as connection:
                        connection.execute("UPDATE books SET available = 0 WHERE id = 1")
            finally:
                locker.rollback()
        with provider.connection() as connection:
            self.assertEqual(connection.execute(
                "UPDATE books SET available = 0 WHERE id = 1 AND available = 1",
            ).rowcount, 1)

    def test_parallel_reads_writes_and_exact_aggregate_metrics(self):
        for workers in (1, 4, 8):
            with self.subTest(workers=workers):
                self.provider.reset_metrics()
                start = Barrier(workers, timeout=5)

                def work(worker):
                    start.wait()
                    book_id = worker + 1
                    for _ in range(5):
                        with self.provider.connection() as connection:
                            # Scrierea initiala evita upgrade-ul read-to-write in SQLite.
                            self.assertEqual(connection.execute(
                                "UPDATE books SET available = 0 WHERE id = ? AND available = 1",
                                (book_id,),
                            ).rowcount, 1)
                            self.assertEqual(connection.execute(
                                "SELECT available FROM books WHERE id = ?", (book_id,),
                            ).fetchone(), (0,))
                            self.assertEqual(connection.execute(
                                "UPDATE books SET available = 1 WHERE id = ? AND available = 0",
                                (book_id,),
                            ).rowcount, 1)

                with ThreadPoolExecutor(max_workers=workers) as executor:
                    futures = [executor.submit(work, worker) for worker in range(workers)]
                    for future in futures:
                        future.result(timeout=15)
                self.assertEqual(self.provider.query_count, workers * 5 * 3)

    def test_only_one_concurrent_borrow_can_succeed(self):
        start = Barrier(8, timeout=5)

        def borrow():
            start.wait()
            with self.provider.connection() as connection:
                return connection.execute(
                    "UPDATE books SET available = 0 WHERE id = 1 AND available = 1",
                ).rowcount

        with ThreadPoolExecutor(max_workers=8) as executor:
            futures = [executor.submit(borrow) for _ in range(8)]
            outcomes = [future.result(timeout=15) for future in futures]
        self.assertEqual(sorted(outcomes), [0] * 7 + [1])
        self.assertEqual(self.provider.query_count, 8)

    def test_close_waits_for_active_transaction(self):
        entered, release, closing_started = Event(), Event(), Event()

        def operation():
            with self.provider.connection() as connection:
                connection.execute("UPDATE books SET available = 0 WHERE id = 1")
                entered.set()
                if not release.wait(5):
                    raise RuntimeError("Test worker timed out")

        def close():
            closing_started.set()
            self.provider.close()

        with ThreadPoolExecutor(max_workers=2) as executor:
            worker = executor.submit(operation)
            try:
                self.assertTrue(entered.wait(5))
                closer = executor.submit(close)
                self.assertTrue(closing_started.wait(5))
                with self.assertRaises(FutureTimeout):
                    closer.result(timeout=0.03)
            finally:
                release.set()
            worker.result(timeout=5)
            closer.result(timeout=5)
        with closing(sqlite3.connect(self.database)) as observer:
            self.assertEqual(observer.execute("SELECT available FROM books WHERE id = 1").fetchone(), (0,))


class TestPerOperationProvider(ProviderContract, unittest.TestCase):
    factory = PerOperationProvider

    def test_each_context_gets_new_connection_closed_even_after_error(self):
        with self.provider.connection() as first:
            first.execute("SELECT 1")
        with self.assertRaises(sqlite3.ProgrammingError):
            first.execute("SELECT 1")
        with self.assertRaises(ValueError):
            with self.provider.connection() as second:
                self.assertIsNot(first, second)
                raise ValueError("rollback")
        with self.assertRaises(sqlite3.ProgrammingError):
            second.execute("SELECT 1")

    def test_failed_connect_does_not_leave_an_active_lease(self):
        with patch("pattern.connections.sqlite3.connect", side_effect=sqlite3.OperationalError("unavailable")):
            with self.assertRaises(sqlite3.OperationalError):
                with self.provider.connection():
                    self.fail("Connect must fail")
        self.provider.reset_metrics()
        with self.provider.connection() as connection:
            self.assertEqual(connection.execute("SELECT 1").fetchone(), (1,))


class PersistentProviderContract:
    def test_close_wakes_queued_acquisitions_and_concurrent_closes_are_safe(self):
        capacity = getattr(self.provider, "pool_size", 1)
        ready = Barrier(capacity + 1, timeout=5)
        release, queued = Event(), Event()

        def hold():
            with self.provider.connection():
                ready.wait()
                if not release.wait(5):
                    raise RuntimeError("Test holder timed out")

        def wait_for_connection():
            queued.set()
            with self.provider.connection():
                self.fail("Closing provider must reject queued acquisitions")

        with ThreadPoolExecutor(max_workers=capacity + 4) as executor:
            held = [executor.submit(hold) for _ in range(capacity)]
            try:
                ready.wait()
                waiter = executor.submit(wait_for_connection)
                self.assertTrue(queued.wait(5))
                closers = [executor.submit(self.provider.close) for _ in range(3)]
                with self.assertRaises(RuntimeError):
                    waiter.result(timeout=3)
            finally:
                release.set()
            for future in held + closers:
                future.result(timeout=5)

    def test_exhaustion_times_out_then_waiter_gets_released_connection(self):
        capacity = getattr(self.provider, "pool_size", 1)
        started = Event()

        def acquire(timeout):
            started.set()
            with self.provider.connection(timeout=timeout) as connection:
                return connection.execute("SELECT 1").fetchone()

        with ThreadPoolExecutor(max_workers=1) as executor:
            held = []
            release = Event()
            with ThreadPoolExecutor(max_workers=capacity) as holders:
                ready = Barrier(capacity + 1, timeout=5)

                def holding():
                    with self.provider.connection() as connection:
                        held.append(connection)
                        ready.wait()
                        if not release.wait(5):
                            raise RuntimeError("Test holder timed out")

                leases = [holders.submit(holding) for _ in range(capacity)]
                try:
                    ready.wait()
                    with self.assertRaises(TimeoutError):
                        acquire(0)
                    with self.assertRaises(TimeoutError):
                        acquire(0.02)
                    started.clear()
                    waiter = executor.submit(acquire, 3)
                    self.assertTrue(started.wait(5))
                    with self.assertRaises(FutureTimeout):
                        waiter.result(timeout=0.03)
                finally:
                    release.set()
                for lease in leases:
                    lease.result(timeout=5)
            self.assertEqual(waiter.result(timeout=5), (1,))
        self.assertEqual(len({id(connection) for connection in held}), capacity)

    def test_reuses_fixed_set_and_closes_all_connections(self):
        capacity = getattr(self.provider, "pool_size", 1)
        seen = []
        for _ in range(capacity * 3):
            with self.provider.connection() as connection:
                seen.append(connection)
        self.assertEqual(len({id(connection) for connection in seen}), capacity)
        self.provider.reset_metrics()
        with self.provider.connection() as connection:
            self.assertIn(connection, seen)
        self.provider.close()
        for connection in seen:
            with self.assertRaises(sqlite3.ProgrammingError):
                connection.execute("SELECT 1")


class TestSingletonProvider(PersistentProviderContract, ProviderContract, unittest.TestCase):
    factory = SingletonConnectionProvider

    def test_registry_uses_canonical_path_and_configuration_and_can_be_recreated(self):
        alias = self.database.parent / "alias.db"
        alias.symlink_to(self.database)
        self.assertIs(self.provider, SingletonConnectionProvider(alias))
        other_database = self.database.parent / "other.db"
        create_database(other_database, 10)
        other = SingletonConnectionProvider(other_database)
        configured = SingletonConnectionProvider(self.database, sqlite_timeout=0.5)
        self.addCleanup(other.close)
        self.addCleanup(configured.close)
        self.assertIsNot(self.provider, other)
        self.assertIsNot(self.provider, configured)
        self.provider.close()
        replacement = SingletonConnectionProvider(self.database)
        self.addCleanup(replacement.close)
        self.assertIsNot(self.provider, replacement)
        self.provider.close()
        self.assertIs(replacement, SingletonConnectionProvider(self.database))
        with replacement.connection() as connection:
            self.assertEqual(connection.execute("SELECT 1").fetchone(), (1,))

    def test_concurrent_constructors_return_one_instance(self):
        self.provider.close()
        start = Barrier(8, timeout=5)

        def create():
            start.wait()
            return SingletonConnectionProvider(self.database)

        with ThreadPoolExecutor(max_workers=8) as executor:
            futures = [executor.submit(create) for _ in range(8)]
            instances = [future.result(timeout=5) for future in futures]
        self.addCleanup(instances[0].close)
        self.assertTrue(all(instance is instances[0] for instance in instances))


class TestPoolProvider(PersistentProviderContract, ProviderContract, unittest.TestCase):
    factory = PoolConnectionProvider

    def test_partial_initialization_closes_connections_already_created(self):
        first = sqlite3.connect(self.database)
        with patch("pattern.connections.sqlite3.connect", side_effect=[first, sqlite3.OperationalError("failed")]):
            with self.assertRaises(sqlite3.OperationalError):
                PoolConnectionProvider(self.database, pool_size=4)
        with self.assertRaises(sqlite3.ProgrammingError):
            first.execute("SELECT 1")

    def test_invalid_capacity_is_rejected(self):
        for capacity in (0, -1, 1.5, True, "4"):
            with self.subTest(capacity=capacity), self.assertRaises(ValueError):
                PoolConnectionProvider(self.database, pool_size=capacity)


class TestProviderConfiguration(unittest.TestCase):
    def test_invalid_timeouts_are_rejected(self):
        for factory in (PerOperationProvider, SingletonConnectionProvider, PoolConnectionProvider):
            for timeout in (-1, float("nan"), float("inf"), True, "1"):
                with self.subTest(factory=factory, timeout=timeout), self.assertRaises(ValueError):
                    factory(Path("unused.db"), timeout=timeout)

    def test_missing_database_is_not_created_and_singleton_can_retry(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "missing.db"
            for factory in (PerOperationProvider, SingletonConnectionProvider, PoolConnectionProvider):
                with self.subTest(factory=factory), self.assertRaises(sqlite3.OperationalError):
                    provider = factory(database)
                    try:
                        with provider.connection():
                            self.fail("Missing database must not be created")
                    finally:
                        provider.close()
                self.assertFalse(database.exists())
            create_database(database, 10)
            provider = SingletonConnectionProvider(database)
            try:
                with provider.connection() as connection:
                    self.assertEqual(connection.execute("SELECT count(*) FROM books").fetchone(), (10,))
            finally:
                provider.close()
