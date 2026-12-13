from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import tempfile
import unittest
from unittest.mock import patch

from baseline.catalog import BaselineCatalog
from catalog.data import create_database
from catalog.variants import VariantDefinition, VariantRegistry, list_variants, open_variant
from pattern.cache_proxy import CachedLibraryService
import pattern.service


class TestVariants(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.database = Path(directory.name) / "catalog.db"
        create_database(self.database, 100)

    def opened(self, variant):
        session = open_variant(variant, self.database)
        self.addCleanup(session.close)
        return session

    def test_real_variants_remain_equivalent_with_distinct_sql(self):
        expected = BaselineCatalog(self.database).list_books()
        for info in list_variants():
            if not info.available:
                continue
            with self.subTest(variant=info.id):
                session = self.opened(info.id)
                self.assertEqual(session.catalog.list_books(), expected)
                self.assertEqual(session.metrics()["sql_queries"], 101 if info.id == "antipattern" else 1)
                self.assertTrue(info.supports_author_search)

    def test_unavailable_and_unknown_variants_do_not_fall_back(self):
        with patch.object(pattern.service, "create_singleton_service", None), \
                patch.object(pattern.service, "create_pool_service", None):
            info = {variant.id: variant for variant in list_variants()}
            for variant in ("pattern_singleton", "pattern_pool"):
                self.assertFalse(info[variant].available)
                with self.assertRaises(NotImplementedError):
                    open_variant(variant, self.database)
        with self.assertRaises(ValueError):
            open_variant("unknown", self.database)

    def test_public_future_factories_activate_without_changing_registry(self):
        calls = []

        class FutureService(BaselineCatalog):
            def close(self):
                calls.append("closed")

        def pool(database, *, pool_size):
            calls.append(pool_size)
            return FutureService(database)

        with patch.object(pattern.service, "create_pool_service", pool, create=True):
            self.assertTrue(next(info for info in list_variants() if info.id == "pattern_pool").available)
            session = open_variant("pattern_pool", self.database, pool_size=4)
            self.assertEqual(len(session.catalog.list_books()), 100)
            session.close()
            session.close()
        self.assertEqual(calls, [4, "closed"])

    def test_import_errors_in_present_implementations_are_not_hidden(self):
        definition = VariantDefinition("bad", "Bad", "present.module", "Factory")
        with patch("catalog.variants.import_module", side_effect=ModuleNotFoundError(name="dependency")):
            with self.assertRaises(ModuleNotFoundError):
                definition.resolve()

    def test_cache_control_actions_have_different_effects(self):
        session = self.opened("pattern_cache")
        session.catalog.get_book(1)
        session.catalog.get_book(1)
        self.assertEqual(session.metrics(), dict(sql_queries=1, cache_hits=1, cache_misses=1, cache_entries=1))
        session.reset_metrics()
        self.assertEqual(session.metrics(), dict(sql_queries=0, cache_hits=0, cache_misses=0, cache_entries=1))
        session.catalog.get_book(1)
        session.clear_cache()
        self.assertEqual(session.metrics(), dict(sql_queries=0, cache_hits=1, cache_misses=0, cache_entries=0))
        session.catalog.get_book(1)
        self.assertEqual(session.metrics()["sql_queries"], 1)

    def test_future_public_cache_api_is_used(self):
        calls = []

        class PublicCache(CachedLibraryService):
            def cache_metrics(self):
                calls.append("metrics")
                return dict(hits=self.repository.hits, misses=self.repository.misses, entries=len(self.repository))

            def clear_cache(self):
                calls.append("clear")
                self.repository.clear()

        registry = VariantRegistry([VariantDefinition("cache", "Cache", supports_cache=True, factory=PublicCache)])
        session = registry.open_variant("cache", self.database)
        self.addCleanup(session.close)
        session.catalog.get_book(1)
        self.assertEqual(session.metrics()["cache_entries"], 1)
        session.clear_cache()
        self.assertEqual(calls, ["metrics", "clear"])

    def test_closed_session_cannot_be_used_through_a_retained_catalog(self):
        session = self.opened("baseline")
        catalog = session.catalog
        session.close()
        for operation in (catalog.list_books, session.metrics, session.clear_cache, session.reset_metrics):
            with self.assertRaises(RuntimeError):
                operation()

    def test_missing_author_method_is_not_emulated_with_listing(self):
        with patch("pattern.cache_proxy.CachingBookRepository.search_by_author", None):
            session = self.opened("pattern_cache")
            with self.assertRaises(NotImplementedError):
                session.catalog.search_by_author("Autor")
            self.assertEqual(session.metrics()["sql_queries"], 0)

    def test_custom_registry_supports_building_ui_before_future_code(self):
        created = []

        class FutureCatalog(BaselineCatalog):
            def __init__(self, path):
                created.append(path)
                super().__init__(path)

        registry = VariantRegistry([VariantDefinition("future", "Test only", factory=FutureCatalog)])
        self.assertEqual(created, [])
        self.assertTrue(registry.list_variants()[0].supports_author_search)
        self.assertEqual(created, [])
        variant = registry.open_variant("future", self.database)
        self.addCleanup(variant.close)
        self.assertEqual(len(variant.catalog.search_by_author("Autor 0001")), 10)
        self.assertEqual(created, [self.database])

    def test_adapter_does_not_serialize_future_concurrent_implementations(self):
        barrier = Barrier(2, timeout=3)

        class ConcurrentCatalog(BaselineCatalog):
            def list_books(self):
                barrier.wait()
                return super().list_books()

        registry = VariantRegistry([VariantDefinition("future", "Test only", factory=ConcurrentCatalog)])
        session = registry.open_variant("future", self.database)
        self.addCleanup(session.close)
        with ThreadPoolExecutor(max_workers=2) as workers:
            futures = [workers.submit(session.catalog.list_books) for _ in range(2)]
            results = [future.result(timeout=5) for future in futures]
        self.assertEqual(results[0], results[1])
        self.assertEqual(session.metrics()["sql_queries"], 2)
