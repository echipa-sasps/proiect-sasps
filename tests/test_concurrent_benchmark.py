import csv
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from benchmark.concurrent import ERRORS, run, run_batch, summarize
from catalog.contract import Book, CatalogError
from catalog.data import create_database
from catalog.variants import open_variant
from web.results import load_summaries


class TestConcurrentWorkloads(unittest.TestCase):
    def test_real_services_match_workload_sql_and_state_at_1_4_8_workers(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "concurrent.db"
            create_database(database, 100)
            for variant in ("pattern", "pattern_singleton", "pattern_pool"):
                session = open_variant(variant, database)
                try:
                    for workers in (1, 4, 8):
                        for scenario in ("read", "read_write"):
                            with self.subTest(variant=variant, workers=workers, scenario=scenario):
                                session.reset_metrics()
                                result = run_batch(session.catalog, books=100, workers=workers,
                                                   iterations=16, scenario=scenario)
                                expected = 16 if scenario == "read" else 80
                                self.assertEqual(result["successful_operations"], expected)
                                self.assertEqual(result["attempted_operations"], expected)
                                self.assertEqual(result["completed_iterations"], 16)
                                self.assertEqual(sum(result[key] for key in ERRORS), 0)
                                self.assertEqual(session.metrics()["sql_queries"], expected)
                                self.assertTrue(all(book.available for book in session.catalog.list_books()))
                finally:
                    session.close()

    def test_errors_and_incorrect_results_are_recorded_instead_of_counted_as_successes(self):
        for error, category in ((CatalogError("domain"), "domain_errors"),
                                (sqlite3.OperationalError("locked"), "sqlite_errors"),
                                (TimeoutError("exhausted"), "acquire_timeouts"),
                                (RuntimeError("failure"), "unexpected_errors"),
                                (None, "validation_errors")):
            class FailingCatalog:
                def get_book(self, book_id):
                    if error is not None:
                        raise error
                    return Book(book_id, "title", "author", False)

            with self.subTest(category=category):
                result = run_batch(FailingCatalog(), books=100, workers=1, iterations=3, scenario="read")
                self.assertEqual(result[category], 3)
                self.assertEqual(result["successful_operations"], 0)
                self.assertEqual(result["completed_iterations"], 0)
                self.assertTrue(result["first_error"])

    def test_archived_samples_have_real_memory_separate_conditions_and_compatible_summary(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "concurrent.csv"
            rows = run(output, sizes=(20,), iterations=8, repeats=2)
            self.assertEqual(len(rows), 36)
            for row in rows:
                self.assertTrue(row["correct"] and row["memory_correct"])
                self.assertEqual(row["memory_errors"], 0)
                self.assertEqual(row["memory_sql_queries"], row["sql_queries"])
                self.assertGreater(row["peak_python_kib"], 0)
            summary_path = output.with_name("concurrent-summary.csv")
            with summary_path.open(newline="") as stream:
                summary = list(csv.DictReader(stream))
            self.assertEqual(len(summary), 18)
            self.assertTrue(all(row["samples"] == "2" and row["correct_samples"] == "2" for row in summary))
            source = load_summaries([summary_path])[0]
            self.assertEqual(source["error"], "")
            self.assertEqual(len(source["rows"]), 18)
            metadata = json.loads(output.with_suffix(".json").read_text())
            self.assertIn("pattern/service.py", metadata["source_sha256"])
            self.assertEqual(metadata["pool_size"], 4)
            self.assertEqual(len(summarize([rows[0], {**rows[0], "run_id": "another-run"}])), 2)
            original = output.read_bytes()
            with self.assertRaises(FileExistsError):
                run(output, sizes=(20,), iterations=8, repeats=1)
            self.assertEqual(output.read_bytes(), original)
