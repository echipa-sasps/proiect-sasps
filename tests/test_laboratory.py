from dataclasses import replace
from html.parser import HTMLParser
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

from baseline.catalog import BaselineCatalog
from catalog.variants import VariantDefinition, VariantRegistry
from web.app import create_app
from web.demo import create_demo


class LabFormState(HTMLParser):
    """Citeste valorile pe care le-ar trimite formularul afisat in browser."""

    def __init__(self, html):
        super().__init__()
        self.values = {}
        self.options = []
        self.select_id = None
        self.feed(html)

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag == "select":
            self.select_id = attrs.get("id")
            self.options = []
        elif tag == "option" and self.select_id and "disabled" not in attrs:
            self.options.append((attrs["value"], "selected" in attrs))
        elif tag == "input" and attrs.get("id"):
            self.values[attrs["id"]] = attrs.get("value", "")
        elif tag == "input" and attrs.get("name") == "warm":
            self.values["warm"] = "checked" in attrs

    def handle_endtag(self, tag):
        if tag == "select" and self.select_id:
            self.values[self.select_id] = next(
                (value for value, selected in self.options if selected), self.options[0][0])
            self.select_id = None


class TestLaboratory(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.database = Path(directory.name) / "demo.db"
        create_demo(self.database)
        self.app = self.new_app()
        self.client = self.app.test_client()

    def new_app(self, **kwargs):
        app = create_app(self.database, **kwargs)
        app.testing = True
        self.addCleanup(app.extensions["laboratory"].close)
        return app

    def post(self, client=None, **data):
        client = client or self.client
        html = client.get("/laborator").get_data(as_text=True)
        token = re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)
        return client.post("/laborator", data={"csrf_token": token, **data}, follow_redirects=True)

    def workspace(self, client=None, app=None):
        client = client or self.client
        with client.session_transaction() as browser:
            identity = browser["lab_id"]
        with (app or self.app).extensions["laboratory"].access(identity) as workspace:
            return workspace

    def test_selector_executes_the_actual_implementation(self):
        self.assertEqual(self.post(command="run", operation="list_books").status_code, 200)
        self.assertEqual(self.workspace().last.sql_queries, 1)
        self.post(command="select", variant="antipattern")
        self.post(command="run", operation="list_books")
        self.assertEqual(self.workspace().last.sql_queries, 25)
        self.assertEqual(self.workspace().last.count, 24)

    def test_unavailable_selection_is_visible_but_never_executed(self):
        with patch("pattern.service.create_singleton_service", None):
            html = self.client.get("/laborator").get_data(as_text=True)
            self.assertRegex(html, r'value="pattern_singleton"[^>]*disabled')
            self.assertEqual(self.post(command="select", variant="pattern_singleton").status_code, 400)
            self.assertEqual(self.workspace().selected, "baseline")
        self.assertEqual(self.post(command="select", variant="missing").status_code, 400)

    def test_browsers_variants_and_source_have_independent_state(self):
        other = self.app.test_client()
        other.get("/laborator")
        self.post(command="select", variant="pattern_cache")
        self.post(command="run", operation="borrow_book", book_id=1)
        self.post(command="run", operation="get_book", book_id=1)
        self.assertFalse(self.workspace().last.sample[0].available)
        self.post(other, command="run", operation="get_book", book_id=1)
        self.assertTrue(self.workspace(other).last.sample[0].available)
        self.assertEqual(self.workspace(other).selected, "baseline")
        self.post(command="select", variant="baseline")
        self.post(command="run", operation="get_book", book_id=1)
        self.assertTrue(self.workspace().last.sample[0].available)
        self.post(command="select", variant="pattern_cache")
        self.post(command="run", operation="get_book", book_id=1)
        self.assertFalse(self.workspace().last.sample[0].available)
        self.assertTrue(BaselineCatalog(self.database).get_book(1).available)

    def test_cache_metrics_are_per_operation_and_get_does_not_add_sql(self):
        self.post(command="select", variant="pattern_cache")
        self.post(command="run", operation="get_book_repeated", book_id=1)
        report = self.workspace().last
        self.assertEqual((report.sql_queries, report.cache_hits, report.cache_misses), (1, 99, 1))
        self.client.get("/laborator")
        self.assertEqual(self.workspace().current().metrics()["sql_queries"], 1)
        self.post(command="reset_metrics")
        self.assertEqual(self.workspace().current().metrics()["cache_entries"], 1)
        self.post(command="run", operation="get_book", book_id=1)
        self.assertEqual((self.workspace().last.sql_queries, self.workspace().last.cache_hits), (0, 1))
        self.post(command="clear_cache")
        self.assertEqual(self.workspace().current().metrics()["cache_hits"], 1)
        self.post(command="run", operation="get_book", book_id=1)
        self.assertEqual((self.workspace().last.sql_queries, self.workspace().last.cache_misses), (1, 1))

    def test_repeated_click_uses_the_rendered_operation_and_parameters(self):
        self.post(command="select", variant="pattern_cache")
        response = self.post(command="run", operation="get_book", book_id=7, query="text păstrat")
        values = LabFormState(response.get_data(as_text=True)).values
        self.assertEqual((values["operation"], values["book-id"], values["query"]),
                         ("get_book", "7", "text păstrat"))
        self.assertEqual((self.workspace().last.sql_queries, self.workspace().last.cache_misses), (1, 1))
        response = self.post(command="reset_metrics")
        values = LabFormState(response.get_data(as_text=True)).values
        self.post(command="run", operation=values["operation"], book_id=values["book-id"],
                  query=values["query"])
        self.assertEqual(self.workspace().last.operation, "get_book")
        self.assertEqual(self.workspace().last.sample[0].id, 7)
        self.assertEqual((self.workspace().last.sql_queries, self.workspace().last.cache_hits), (0, 1))
        response = self.post(command="clear_cache")
        values = LabFormState(response.get_data(as_text=True)).values
        self.post(command="run", operation=values["operation"], book_id=values["book-id"],
                  query=values["query"])
        self.assertEqual((self.workspace().last.sql_queries, self.workspace().last.cache_misses), (1, 1))

    def test_repeated_comparison_retains_book_and_warmup_controls(self):
        response = self.post(command="compare", scenario="get_book_repeated", book_id=7, warm="yes")
        values = LabFormState(response.get_data(as_text=True)).values
        self.assertEqual(values["compare-book"], "7")
        self.assertTrue(values["warm"])
        self.post(command="compare", scenario="get_book_repeated", book_id=values["compare-book"],
                  warm="yes" if values["warm"] else "")
        cached = next(report for report in self.workspace().comparison if report.variant == "pattern_cache")
        self.assertEqual((cached.sql_queries, cached.cache_hits, cached.cache_misses), (0, 100, 0))

    def test_cold_and_warm_comparisons_are_equivalent_and_isolated(self):
        self.post(command="compare", scenario="get_book_repeated", book_id=1)
        reports = {report.variant: report for report in self.workspace().comparison}
        self.assertEqual(len(reports), 7)
        self.assertTrue(all(report.equivalent for report in reports.values()))
        self.assertEqual(reports["baseline"].sql_queries, 100)
        self.assertEqual(reports["pattern_cache"].sql_queries, 1)
        self.assertEqual(self.workspace().current().metrics()["sql_queries"], 0)
        self.post(command="compare", scenario="get_book_repeated", book_id=1, warm="yes")
        cached = next(report for report in self.workspace().comparison if report.variant == "pattern_cache")
        self.assertEqual((cached.sql_queries, cached.cache_hits, cached.cache_misses), (0, 100, 0))

    def test_comparison_refuses_false_equivalence_and_closes_resources(self):
        closed = []

        class WrongCatalog(BaselineCatalog):
            def list_books(self):
                return [replace(book, title="Alt rezultat") for book in super().list_books()]

            def close(self):
                closed.append(self.database.exists())

        registry = VariantRegistry([
            VariantDefinition("baseline", "Reference", factory=BaselineCatalog),
            VariantDefinition("wrong", "Test only", factory=WrongCatalog),
        ])
        app = self.new_app(registry=registry)
        client = app.test_client()
        self.post(client, command="compare", scenario="list_books")
        reports = self.workspace(client, app).comparison
        self.assertTrue(reports[0].equivalent)
        self.assertFalse(reports[1].equivalent)
        self.assertEqual(closed, [True])

    def test_future_service_supports_the_whole_ui_without_page_changes(self):
        registry = VariantRegistry([VariantDefinition("baseline", "Future test", factory=BaselineCatalog)])
        app = self.new_app(registry=registry)
        client = app.test_client()
        response = self.post(client, command="run", operation="search_by_author", query="AUSTEN")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.workspace(client, app).last.sample[0].title, "Mândrie și prejudecată")

    def test_monoliths_expose_real_author_search_without_page_changes(self):
        for variant in ("antipattern", "antipattern_join", "pattern_cache"):
            with self.subTest(variant=variant):
                self.post(command="select", variant=variant)
                response = self.post(command="run", operation="search_by_author", query="AUSTEN")
                report = self.workspace().last
                self.assertEqual(response.status_code, 200)
                self.assertTrue(report.success)
                self.assertEqual(report.sql_queries, 1)
                self.assertEqual(report.sample[0].title, "Mândrie și prejudecată")

    def test_connection_services_support_author_search_and_reset_with_real_resources(self):
        for variant in ("pattern", "pattern_singleton", "pattern_pool"):
            with self.subTest(variant=variant):
                self.post(command="select", variant=variant)
                self.post(command="reset", size=0)
                self.post(command="run", operation="search_by_author", query="AUSTEN")
                report = self.workspace().last
                self.assertTrue(report.success)
                self.assertEqual(report.sql_queries, 1)
                self.assertEqual(report.sample[0].title, "Mândrie și prejudecată")
                previous = self.workspace().current()
                self.post(command="run", operation="borrow_book", book_id=1)
                self.post(command="reset", size=100)
                with self.assertRaises(RuntimeError):
                    previous.catalog.get_book(1)
                self.post(command="run", operation="get_book", book_id=1)
                self.assertTrue(self.workspace().last.sample[0].available)
                self.assertEqual(self.workspace().last.sql_queries, 1)

    def test_reset_restores_data_and_recreates_cache_for_the_chosen_volume(self):
        self.post(command="select", variant="pattern_cache")
        self.post(command="run", operation="borrow_book", book_id=1)
        self.post(command="reset", size=100)
        self.assertEqual(self.workspace().current().metrics()["cache_entries"], 0)
        self.post(command="run", operation="list_books")
        self.assertEqual(self.workspace().last.count, 100)
        self.assertTrue(self.workspace().last.sample[0].available)
        self.post(command="select", variant="antipattern")
        self.post(command="run", operation="list_books")
        self.assertEqual(self.workspace().last.sql_queries, 101)
        self.post(command="reset", size=0)
        self.post(command="run", operation="list_books")
        self.assertEqual(self.workspace().last.count, 24)
        self.assertEqual(len(BaselineCatalog(self.database).list_books()), 24)

    def test_domain_errors_and_unsupported_author_are_not_successes(self):
        self.post(command="run", operation="return_book", book_id=1)
        self.assertFalse(self.workspace().last.success)
        self.assertEqual(self.workspace().last.error_type, "CatalogError")
        self.assertEqual(self.workspace().last.sql_queries, 1)
        self.post(command="select", variant="pattern_cache")
        with patch("pattern.cache_proxy.CachingBookRepository.search_by_author", None):
            self.post(command="run", operation="search_by_author", query="Austen")
            self.assertEqual(self.workspace().last.error_type, "NotImplementedError")
            self.assertEqual(self.workspace().last.sql_queries, 0)

    def test_csrf_validation_and_post_redirect_get(self):
        self.assertEqual(self.client.post("/laborator", data={"command": "reset"}).status_code, 400)
        self.assertEqual(self.post(command="run", operation="invalid").status_code, 400)
        self.assertEqual(self.post(command="run", operation="get_book", book_id="abc").status_code, 400)
        self.assertEqual(self.post(command="reset", size=7).status_code, 400)
        self.post(command="run", operation="borrow_book", book_id=1)
        self.client.get("/laborator")
        self.assertTrue(self.workspace().last.success)
        self.assertEqual(self.workspace().current().metrics()["sql_queries"], 1)

    def test_root_author_search_preserves_filter_and_pagination(self):
        html = self.client.get("/?field=author&q=verne").get_data(as_text=True)
        self.assertIn("O călătorie spre centrul Pământului", html)
        self.assertIn("Călătorie în jurul lumii", html)
        self.assertNotIn("Enigma Otiliei", html)
        self.assertIn("field=author", html)
        self.assertEqual(self.client.get("/?field=invalid").status_code, 400)

    def test_shutdown_closes_sessions_before_deleting_workspaces(self):
        self.post(command="run", operation="list_books")
        workspace = self.workspace()
        catalog = workspace.current().catalog
        path = workspace.path
        self.app.extensions["laboratory"].close()
        self.assertFalse(path.exists())
        with self.assertRaises(RuntimeError):
            catalog.list_books()
