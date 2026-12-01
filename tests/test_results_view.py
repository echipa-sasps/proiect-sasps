import csv
from pathlib import Path
import tempfile
import unittest

from web.app import create_app
from web.demo import create_demo
from web.results import load_summaries


class TestResultsView(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name)
        self.database = self.path / "demo.db"
        create_demo(self.database)

    def row(self, **kwargs):
        return dict(variant="baseline", books="100", scenario="list_books", samples="10",
                    median_ms="1.2", mean_ms="1.3", stdev_ms="0.2", min_ms="1.0", max_ms="1.6",
                    median_peak_python_kib="24.0", sql_queries="1", **kwargs)

    def write(self, rows):
        path = self.path / "sumar.csv"
        with path.open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=rows[0])
            writer.writeheader()
            writer.writerows(rows)
        return path

    def test_historical_metadata_is_not_invented(self):
        source = load_summaries([self.write([self.row()])])[0]
        self.assertEqual(source["error"], "")
        self.assertEqual(source["rows"][0]["workers"], "neprecizat")
        self.assertEqual(source["rows"][0]["commit"], "neprecizat")

    def test_future_configurations_remain_separate_and_visible(self):
        rows = [self.row(workers="1", run_id="run-a", commit="abc", connection_policy="per_operation",
                         pool_size="", cache_state="none"),
                self.row(workers="8", run_id="run-b", commit="def", connection_policy="pool",
                         pool_size="4", cache_state="none")]
        path = self.write(rows)
        source = load_summaries([path])[0]
        self.assertEqual(len(source["rows"]), 2)
        self.assertEqual([row["workers"] for row in source["rows"]], ["1", "8"])
        app = create_app(self.database, summary_paths=[path])
        self.addCleanup(app.extensions["laboratory"].close)
        html = app.test_client().get("/rezultate").get_data(as_text=True)
        self.assertIn("run-a", html)
        self.assertIn("run-b", html)
        self.assertIn("pool", html)

    def test_bad_files_are_reported_without_partial_results(self):
        row = self.row()
        row["median_ms"] = "nan"
        source = load_summaries([self.write([self.row(), row])])[0]
        self.assertTrue(source["error"])
        self.assertEqual(source["rows"], [])
        (self.path / "sumar.csv").write_text("variant,books\nbaseline,100\n")
        self.assertTrue(load_summaries([self.path / "sumar.csv"])[0]["error"])

    def test_missing_results_do_not_create_sample_measurements(self):
        app = create_app(self.database, summary_paths=[self.path / "missing.csv"])
        self.addCleanup(app.extensions["laboratory"].close)
        html = app.test_client().get("/rezultate").get_data(as_text=True)
        self.assertIn("Nicio sumarizare disponibilă", html)
        self.assertNotIn("baseline", html)
