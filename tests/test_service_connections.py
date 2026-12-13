from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from pathlib import Path
import tempfile
from threading import Barrier, Event
import unittest
from unittest.mock import patch

from catalog.contract import CatalogError
from catalog.data import create_database
from pattern.connections import PoolConnectionProvider
import pattern.connections
from pattern.repository import BookRepository
from pattern.service import LibraryService, create_pool_service, create_singleton_service
from tests.test_author_search import AuthorSearchContract
from tests.test_contract import CatalogContract


FACTORIES = (LibraryService, create_singleton_service, create_pool_service)


class ServiceContract(CatalogContract, AuthorSearchContract):
    def setUp(self):
        super().setUp()
        self.addCleanup(self.catalog.close)

    def test_author_search_is_one_query_and_close_is_final(self):
        self.catalog.search_by_author("Autor")
        self.assertEqual(self.catalog.query_count, 1)
        self.catalog.close()
        self.catalog.close()
        operations = (self.catalog.list_books, self.catalog.reset_metrics,
                      lambda: self.catalog.get_book(1),
                      lambda: self.catalog.search_by_author("Autor"))
        for operation in operations:
            with self.assertRaises(RuntimeError):
                operation()

    def test_simultaneous_borrow_has_exactly_one_success(self):
        for workers in (1, 4, 8):
            with self.subTest(workers=workers):
                self.catalog.reset_metrics()
                ready = Barrier(workers, timeout=5)

                def borrow():
                    ready.wait()
                    try:
                        self.catalog.borrow_book(1)
                        return True
                    except CatalogError:
                        return False

                with ThreadPoolExecutor(max_workers=workers) as executor:
                    futures = [executor.submit(borrow) for _ in range(workers)]
                    outcomes = [future.result(timeout=15) for future in futures]
                self.assertEqual(sum(outcomes), 1)
                self.assertEqual(self.catalog.query_count, workers)
                self.assertFalse(self.catalog.get_book(1).available)
                self.catalog.return_book(1)


class TestPerOperationService(ServiceContract, unittest.TestCase):
    factory = LibraryService


class TestSingletonService(ServiceContract, unittest.TestCase):
    factory = staticmethod(create_singleton_service)


class TestPoolService(ServiceContract, unittest.TestCase):
    factory = staticmethod(create_pool_service)


class TestServiceOwnership(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.database = Path(directory.name) / "catalog.db"
        create_database(self.database, 100)

    def test_worker_repositories_do_not_close_shared_provider(self):
        provider = PoolConnectionProvider(self.database)
        self.addCleanup(provider.close)
        first = BookRepository(self.database, provider=provider)
        second = BookRepository(self.database, provider=provider)
        first.close()
        self.assertIsNotNone(second.get_book(1))
        self.assertEqual(second.query_count, 1)
        with self.assertRaises(RuntimeError):
            first.get_book(1)

    def test_service_does_not_close_injected_repository(self):
        repository = BookRepository(self.database)
        self.addCleanup(repository.close)
        service = LibraryService(self.database, repository=repository)
        service.close()
        self.assertIsNotNone(repository.get_book(1))

    def test_singleton_services_share_provider_until_last_owner_closes(self):
        first = create_singleton_service(self.database)
        second = create_singleton_service(self.database)
        self.addCleanup(first.close)
        self.addCleanup(second.close)
        provider = first.repository.provider
        self.assertIs(provider, second.repository.provider)
        first.close()
        self.assertIsNotNone(second.get_book(1))
        second.close()
        with self.assertRaises(RuntimeError):
            with provider.connection():
                self.fail("The last owner must close the shared provider")

    def test_concurrent_singleton_service_creation_and_close_keep_other_owners_valid(self):
        ready = Barrier(8, timeout=5)

        def use_services():
            ready.wait()
            for _ in range(10):
                service = create_singleton_service(self.database)
                try:
                    self.assertIsNotNone(service.get_book(1))
                finally:
                    service.close()

        with ThreadPoolExecutor(max_workers=8) as executor:
            futures = [executor.submit(use_services) for _ in range(8)]
            for future in futures:
                future.result(timeout=15)

    def test_failed_singleton_factory_does_not_close_existing_service(self):
        service = create_singleton_service(self.database)
        self.addCleanup(service.close)
        with patch("pattern.service.LibraryService", side_effect=ValueError("construction failed")):
            with self.assertRaises(ValueError):
                create_singleton_service(self.database)
        self.assertIsNotNone(service.get_book(1))

    def test_factory_owns_and_closes_provider_and_new_session_can_be_created(self):
        for factory in FACTORIES:
            with self.subTest(factory=factory):
                service = factory(self.database)
                provider = service.repository.provider
                service.close()
                with self.assertRaises(RuntimeError):
                    with provider.connection():
                        self.fail("Factory must close its provider")
                replacement = factory(self.database)
                try:
                    self.assertIsNot(provider, replacement.repository.provider)
                    self.assertIsNotNone(replacement.get_book(1))
                finally:
                    replacement.close()

    def test_close_waits_for_service_calls_and_reset_rejects_active_calls(self):
        entered, release, closing = Event(), Event(), Event()

        class SlowRepository(BookRepository):
            def list_books(self):
                entered.set()
                if not release.wait(5):
                    raise RuntimeError("Test worker timed out")
                return super().list_books()

        repository = SlowRepository(self.database)
        self.addCleanup(repository.close)
        service = LibraryService(self.database, repository=repository)
        self.addCleanup(service.close)

        def close():
            closing.set()
            service.close()

        with ThreadPoolExecutor(max_workers=2) as executor:
            operation = executor.submit(service.list_books)
            try:
                self.assertTrue(entered.wait(5))
                with self.assertRaises(RuntimeError):
                    service.reset_metrics()
                closer = executor.submit(close)
                self.assertTrue(closing.wait(5))
                with self.assertRaises(FutureTimeout):
                    closer.result(timeout=0.03)
            finally:
                release.set()
            self.assertEqual(len(operation.result(timeout=5)), 100)
            closer.result(timeout=5)

    def test_pool_service_allows_four_simultaneous_database_leases(self):
        provider = PoolConnectionProvider(self.database)
        self.addCleanup(provider.close)
        ready = Barrier(4, timeout=5)

        class ConcurrentRepository(BookRepository):
            def get_book(self, book_id):
                with self._connection() as connection:
                    ready.wait()
                    row = connection.execute("SELECT id FROM books WHERE id = ?", (book_id,)).fetchone()
                    return row[0]

        service = LibraryService(self.database, repository=ConcurrentRepository(self.database, provider=provider))
        self.addCleanup(service.close)
        with ThreadPoolExecutor(max_workers=4) as executor:
            futures = [executor.submit(service.get_book, book_id) for book_id in range(1, 5)]
            self.assertEqual([future.result(timeout=10) for future in futures], [1, 2, 3, 4])
        self.assertEqual(service.query_count, 4)

    def test_identical_sql_and_results_across_connection_policies(self):
        original_trace = pattern.connections._ConnectionProvider._trace
        statements = []

        def record(provider, statement):
            original_trace(provider, statement)
            if statement.split()[0].upper() in {"SELECT", "UPDATE"}:
                statements.append(statement)

        runs = []
        with patch("pattern.connections._ConnectionProvider._trace", record):
            for factory in FACTORIES:
                statements.clear()
                service = factory(self.database)
                try:
                    observed = [service.list_books(), service.search_books("00001"),
                                service.search_by_author("Autor 0001"), service.get_book(1)]
                    service.borrow_book(1)
                    observed.append(service.get_book(1))
                    service.return_book(1)
                    runs.append((observed, list(statements), service.query_count))
                finally:
                    service.close()
        self.assertEqual(runs[0], runs[1])
        self.assertEqual(runs[0], runs[2])
        self.assertEqual(runs[0][2], 7)

    def test_incompatible_database_provider_is_rejected(self):
        provider = PoolConnectionProvider(self.database)
        self.addCleanup(provider.close)
        with self.assertRaises(ValueError):
            BookRepository(self.database.parent / "different.db", provider=provider)
