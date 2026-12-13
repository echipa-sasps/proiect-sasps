from importlib.util import find_spec
import json
from pathlib import Path
import tempfile
import unittest

from benchmark import effort, sequential, suite
from benchmark.summarize import M1_FIELDS, summarize
from web.results import load_summaries


class TestM2Benchmark(unittest.TestCase):
    def test_distinct_workload_rejects_repeated_ids_before_creating_output(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "invalid.csv"
            with self.assertRaises(ValueError):
                sequential.run(output, (20,), 1, sequential.DEFAULT_VARIANTS, operations=21)
            self.assertFalse(output.exists())
            with self.assertRaises(ValueError):
                suite.run(Path(directory) / "invalid-series", sizes=(20,), operations=21, iterations=8)
            self.assertFalse((Path(directory) / "invalid-series").exists())

    def test_cache_conditions_have_expected_sql_hits_and_identical_results(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "sequential.csv"
            rows = sequential.run(output, (20,), 1, sequential.DEFAULT_VARIANTS, operations=8)
            self.assertEqual(len(rows), 27)
            self.assertTrue(all(row["correct"] and row["memory_correct"] for row in rows))
            for row in rows:
                self.assertEqual(row["sql_queries"], row["memory_sql_queries"])
                self.assertEqual(row["cache_hits"], row["memory_cache_hits"])
                self.assertGreaterEqual(row["peak_python_kib"], row["retained_python_kib"])
            cache = {(row["scenario"], row["cache_state"]): row for row in rows if row["variant"] == "pattern_cache"}
            repeated = cache["get_book_repeated", "cold"]
            self.assertEqual((repeated["sql_queries"], repeated["cache_hits"], repeated["cache_misses"]), (1, 7, 1))
            self.assertEqual(cache["get_book_repeated", "warm"]["sql_queries"], 0)
            self.assertEqual(cache["get_book_distinct", "cold"]["cache_misses"], 8)
            self.assertEqual(cache["get_book_blended", "cold"]["cache_misses"], 5)
            self.assertEqual(cache["read_write", "cold"]["sql_queries"], 33)
            self.assertEqual(cache["read_write", "warm"]["sql_queries"], 32)
            source = load_summaries([output.with_name("sequential-summary.csv")])[0]
            self.assertEqual(source["error"], "")
            self.assertEqual(len(source["rows"]), 27)
            with self.assertRaises(FileExistsError):
                sequential.run(output, (20,), 1, sequential.DEFAULT_VARIANTS, operations=8)

    def test_summary_keeps_m1_columns_and_separates_m2_conditions(self):
        base = dict(variant="pattern_cache", books=100, scenario="get_book_repeated", elapsed_ms=1,
                    peak_python_kib=2, sql_queries=1)
        historical = summarize([base, {**base, "elapsed_ms": 3}])[0]
        self.assertTrue(set(M1_FIELDS).issubset(historical))
        self.assertEqual(historical["median_ms"], "2.0000")
        self.assertEqual(historical["workers"], "")
        self.assertEqual(historical["median_cache_hits"], "")
        configurations = [dict(run_id="a", workers=1, pool_size=4, cache_state="cold", operations=8),
                          dict(run_id="b", workers=1, pool_size=4, cache_state="cold", operations=8),
                          dict(run_id="a", workers=8, pool_size=4, cache_state="cold", operations=8),
                          dict(run_id="a", workers=1, pool_size=8, cache_state="cold", operations=8),
                          dict(run_id="a", workers=1, pool_size=4, cache_state="warm", operations=8),
                          dict(run_id="a", workers=1, pool_size=4, cache_state="cold", operations=16)]
        self.assertEqual(len(summarize([{**base, **config} for config in configurations])), 6)
        self.assertEqual(len(summarize([{**base, "python": "3.10", "platform": "Linux"},
                                        {**base, "python": "3.13", "platform": "Windows"}])), 2)
        invalid = summarize([{**base, "correct": False}])[0]
        self.assertEqual(invalid["invalid_samples"], 1)
        with self.assertRaises(ValueError):
            summarize([{**base, "elapsed_ms": "nan"}])

    def test_effort_centralization_keeps_missing_times_and_both_orders(self):
        with tempfile.TemporaryDirectory() as directory:
            rows = effort.run(Path(directory) / "effort.csv")
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(row["active_minutes"] == "" for row in rows))
        first = {row["person"]: row["variant"] for row in rows if row["order"] == 1}
        self.assertEqual(first, dict(persoana2="monolit", persoana3="repository-facade"))
        self.assertTrue(all(row["acceptance_tests"] == 4 for row in rows))

    @unittest.skipUnless(find_spec("radon") and find_spec("matplotlib"), "Instaleaza requirements-dev.txt")
    def test_whole_suite_exports_checked_data_graphs_analysis_and_protects_existing_series(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "series"
            manifest = suite.run(output, sizes=(20,), repeats=1, operations=8, iterations=8)
            self.assertEqual(manifest["status"], "completed")
            self.assertEqual((manifest["sequential_samples"], manifest["concurrent_samples"]), (27, 18))
            self.assertTrue((output / "analiza.md").is_file())
            self.assertTrue(all((output / path).stat().st_size > 100 for path in manifest["graphs"]))
            self.assertTrue(any(path.endswith(".png") for path in manifest["graphs"]))
            proof = json.loads((output / "verificare-cache.json").read_text())
            self.assertTrue(proof["external_write_stale_read_demonstrated"])
            with self.assertRaises(FileExistsError):
                suite.run(output, sizes=(20,), repeats=1, operations=8, iterations=8)
