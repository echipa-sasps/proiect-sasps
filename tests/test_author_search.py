"""Acceptanta reutilizabila a extensiei, pe baseline si monolitele M2."""

from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest

from baseline.catalog import BaselineCatalog
from antipattern.catalog import AntiPatternCatalog, AntiPatternJoinCatalog
from catalog.data import create_database


class AuthorSearchContract:
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.database = Path(directory.name) / "author.db"
        create_database(self.database, 100)
        self.catalog = self.factory(self.database)
        close = getattr(self.catalog, "close", None)
        if callable(close):
            self.addCleanup(close)

    def test_author_search_case_order_and_no_match(self):
        result = self.catalog.search_by_author("aUtOr 0001")
        self.assertEqual([book.id for book in result], list(range(1, 101, 10)))
        self.assertTrue(all(book.author == "Autor 0001" for book in result))
        self.assertEqual(self.catalog.search_by_author("inexistent"), [])
        self.assertEqual(self.catalog.search_by_author(""), self.catalog.list_books())

    def test_author_search_treats_wildcards_and_sql_literally(self):
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.execute("UPDATE authors SET name = ? WHERE id = 1", ("Autor %_ special",))
        self.assertEqual([book.id for book in self.catalog.search_by_author("%_")],
                         list(range(1, 101, 10)))
        self.assertEqual(self.catalog.search_by_author("' OR 1=1 --"), [])
        self.assertEqual(len(self.catalog.list_books()), 100)

    def test_author_search_observes_writes(self):
        self.catalog.borrow_book(1)
        self.assertFalse(self.catalog.search_by_author("Autor 0001")[0].available)
        self.catalog.return_book(1)
        self.assertTrue(self.catalog.search_by_author("Autor 0001")[0].available)


class TestBaselineAuthorSearch(AuthorSearchContract, unittest.TestCase):
    factory = BaselineCatalog

    def test_search_is_one_sql_query(self):
        self.catalog.reset_metrics()
        self.catalog.search_by_author("Autor")
        self.assertEqual(self.catalog.query_count, 1)


class TestMonolithAuthorSearch(AuthorSearchContract, unittest.TestCase):
    factory = AntiPatternCatalog

    def test_search_is_one_query_and_listing_keeps_n_plus_one(self):
        self.catalog.search_by_author("Autor")
        self.assertEqual(self.catalog.query_count, 1)
        self.catalog.reset_metrics()
        self.catalog.list_books()
        self.assertEqual(self.catalog.query_count, 101)


class TestJoinMonolithAuthorSearch(AuthorSearchContract, unittest.TestCase):
    factory = AntiPatternJoinCatalog

    def test_search_and_listing_use_one_query_each(self):
        self.catalog.search_by_author("Autor")
        self.assertEqual(self.catalog.query_count, 1)
        self.catalog.reset_metrics()
        self.catalog.list_books()
        self.assertEqual(self.catalog.query_count, 1)
