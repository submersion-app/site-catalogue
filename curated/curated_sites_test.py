#!/usr/bin/env python3
"""Unit tests for curated_sites.py.

Run: python3.14 pipeline/curated_sites_test.py

The site catalogue is harvested from OpenStreetMap, which has gaps (no New
Jersey ocean sites at all). Curated sites fill them, and they must survive
every harvest without duplicating a site OpenStreetMap later gains.
"""

import ast
import importlib.util
import os
import unittest

_HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    "curated_sites",
    os.path.join(_HERE, "curated_sites.py"),
)
curated_sites = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(curated_sites)



def _curated(**overrides):
    entry = {
        "id": "curated_nj_example_wreck",
        "name": "Example Wreck",
        "description": "A freighter lying in about 30 m; a boat dive.",
        "latitude": 40.05,
        "longitude": -73.95,
        "country": "United States",
        "region": "New Jersey",
        "website": None,
        "depthM": 30,
        "kind": "wreck",
        "source": "https://example.gov/wrecks",
    }
    entry.update(overrides)
    return entry


class ValidateTest(unittest.TestCase):
    def test_a_good_entry_passes(self):
        self.assertEqual(curated_sites.validate([_curated()]), [])

    def test_a_cave_needs_an_overhead_hazard(self):
        problems = curated_sites.validate(
            [_curated(types=["cenote", "cave"], hazards="Deep water")]
        )
        self.assertIn("overhead environment", "\n".join(problems))

    def test_a_cave_needs_a_hazard_line(self):
        problems = curated_sites.validate(
            [_curated(types=["cenote", "cave"], hazards="")]
        )
        self.assertIn("needs a hazard line", "\n".join(problems))

    def test_a_country_without_a_known_code_is_a_problem(self):
        problems = curated_sites.validate([_curated(country="Atlantis")])

        self.assertIn("no code for country 'Atlantis'", "\n".join(problems))

    def test_each_problem_is_named(self):
        problems = curated_sites.validate(
            [
                _curated(id="osm_node_9"),
                _curated(id="curated_nj_a", latitude=95.0),
                _curated(id="curated_nj_b", source=""),
                _curated(id="curated_nj_c", name=""),
                _curated(id="curated_nj_c"),
            ]
        )

        joined = "\n".join(problems)
        self.assertIn("osm_node_9", joined)
        self.assertIn("curated_nj_a", joined)
        self.assertIn("curated_nj_b", joined)
        self.assertIn("duplicate", joined)
        self.assertGreaterEqual(len(problems), 5)


class ShippedDataTest(unittest.TestCase):
    def test_the_curated_file_is_valid(self):
        curated = curated_sites.load_curated()

        self.assertGreaterEqual(len(curated), 1)
        self.assertEqual(
            sum(entry["id"].startswith("curated_mexico_") for entry in curated),
            1,
        )
        self.assertEqual(curated_sites.validate(curated), [])
        self.assertEqual(
            {entry["id"] for entry in curated if entry["id"].startswith("curated_mexico_")},
            {"curated_mexico_maravilla"},
        )
        maravilla = next(entry for entry in curated if entry["id"] == "curated_mexico_maravilla")
        self.assertIn("overhead environment", maravilla["hazards"].casefold())

    def test_the_merge_reads_the_curated_file(self):
        # Curated sites survive every harvest because the merge loads this
        # file on every run (pipeline/merge.py).
        path = os.path.join(os.path.dirname(_HERE), "pipeline", "merge.py")
        with open(path, encoding="utf-8") as f:
            tree = ast.parse(f.read())
        calls = [
            node.func.id
            for node in ast.walk(tree)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
        ]

        self.assertIn("load_curated", calls)


if __name__ == "__main__":
    unittest.main()
