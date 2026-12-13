import ast
import csv
from importlib.util import find_spec
import math
from pathlib import Path
import tempfile
import unittest

from benchmark.maintainability import effective_class, run


class TestMaintainability(unittest.TestCase):
    def test_effective_class_keeps_inheritance_decorators_comments_and_final_override(self):
        source = '''class Base:
    @property
    def count(self):
        # Existing comment must remain part of the MI input.
        return 1

    def listing(self):
        return "N+1"

class Joined(Base):
    def listing(self):
        return "JOIN"
'''
        result = effective_class(source, "Joined")
        tree = ast.parse(result)
        self.assertEqual([node.name for node in tree.body[0].body], ["count", "listing"])
        self.assertIn("@property", result)
        self.assertIn("# Existing comment", result)
        self.assertIn('"JOIN"', result)
        self.assertNotIn('"N+1"', result)

    @unittest.skipUnless(find_spec("radon"), "Instaleaza requirements-dev.txt pentru raportul Radon")
    def test_report_includes_effective_inheritance_and_connection_costs(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "radon.csv"
            report = run(output)
            scopes = report["scopes"]
            effective = scopes["monolith_join_effective"]
            self.assertIn("def search_by_author", effective["source"])
            self.assertNotIn("for book_id, title, author_id", effective["source"])
            self.assertIn("pattern/connections.py", scopes)
            total = scopes["layered_with_connection_infrastructure"]
            self.assertGreater(total["raw"]["sloc"], scopes["repository_facade_core"]["raw"]["sloc"])
            for scope in scopes.values():
                self.assertTrue(math.isfinite(scope["maintainability_index"]))
                self.assertEqual(scope["functions"], len(scope["functions_detail"]))
            with output.open(newline="") as stream:
                self.assertEqual(len(list(csv.DictReader(stream))), len(scopes))
            with self.assertRaises(FileExistsError):
                run(output)
