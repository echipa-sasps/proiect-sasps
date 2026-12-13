import csv
import json
from pathlib import Path
import tempfile
import unittest

from benchmark.connections import run


class TestConnectionBenchmark(unittest.TestCase):
    def test_same_valid_workload_and_sql_across_policies_without_overwriting_results(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "probe.csv"
            rows = run(output, books=20, operations=8, repeats=1)
            self.assertEqual(len(rows), 18)
            self.assertEqual({row["workers"] for row in rows}, {1, 4, 8})
            for row in rows:
                with self.subTest(policy=row["connection_policy"], workers=row["workers"], scenario=row["scenario"]):
                    self.assertEqual(row["successes"], 8)
                    self.assertEqual(row["acquire_timeouts"] + row["sqlite_errors"] + row["unexpected_errors"], 0)
                    self.assertEqual(row["sql_queries"], 8 if row["scenario"] == "read" else 16)
            with output.with_name("probe-summary.csv").open(newline="") as stream:
                self.assertEqual(len(list(csv.DictReader(stream))), 18)
            metadata = json.loads(output.with_suffix(".json").read_text())
            self.assertEqual(metadata["pool_size"], 4)
            self.assertIn("pattern/connections.py", metadata["source_sha256"])
            original = output.read_bytes()
            with self.assertRaises(FileExistsError):
                run(output, books=20, operations=8, repeats=1)
            self.assertEqual(output.read_bytes(), original)
