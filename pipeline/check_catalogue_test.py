#!/usr/bin/env python3
"""Tests for the pull request check that the committed catalogue is the one
its snapshot set builds.

Run: python3.14 pipeline/check_catalogue_test.py
"""

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [_HERE, *(os.path.join(os.path.dirname(_HERE), _d) for _d in ("pipeline", "research", "curated"))]

import check_catalogue  # noqa: E402
import merge  # noqa: E402
import site_catalogue_format as fmt  # noqa: E402
import snapshots  # noqa: E402
import src_research  # noqa: E402
from merge_test import _CURATED, _NO_RESEARCH, _Places, _snapshots  # noqa: E402


class CheckCatalogueTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.cache = self.root / "cache"
        for key, rows in _snapshots().items():
            snapshots.write_snapshot(key, "https://example.org", rows, self.cache)
        (self.cache / merge.NJDEP_METADATA_FILE).write_text("<metadata>NJ</metadata>", encoding="utf-8")
        (self.cache / merge.MD_DNR_METADATA_FILE).write_text("<metadata>MD</metadata>", encoding="utf-8")
        self.inputs = dict(places=_Places(), curated=_CURATED, research=_NO_RESEARCH)
        self.committed = self.root / "committed"
        with redirect_stdout(io.StringIO()):
            code = merge.main(["--cache", str(self.cache), "--out", str(self.committed)], **self.inputs)
        self.assertEqual(code, 0)
        self.catalogue = self.committed / "site_catalogue.json"
        self.built = self.catalogue.read_bytes()
        self.out = self.root / "out"
        self.summary = self.root / "summary.md"

    def _commit(self, *extra, **inputs):
        """Rebuilds the committed catalogue from changed [inputs], as a
        pull request that changes a source does."""
        self.inputs.update(inputs)
        with redirect_stdout(io.StringIO()):
            code = merge.main(
                ["--cache", str(self.cache), "--out", str(self.committed), *extra], **self.inputs
            )
        self.assertEqual(code, 0)

    def _withdrawn(self, **more):
        return src_research.ResearchBatch(withdrawn={
            "curated_shore": {"reason": fmt.WITHDRAWAL_REASONS[0], "date": "2026-12-01", **more},
        })

    def _check(self, *extra):
        """Runs the check; returns its exit code and what it printed."""
        output = io.StringIO()
        with redirect_stdout(output):
            code = check_catalogue.main(
                ["--cache", str(self.cache), "--committed", str(self.committed),
                 "--out", str(self.out), "--summary", str(self.summary), *extra],
                **self.inputs,
            )
        return code, output.getvalue()

    def test_a_catalogue_the_set_builds_passes_and_offers_nothing(self):
        code, printed = self._check()
        self.assertEqual(code, 0, printed)
        self.assertFalse(self.out.exists())
        self.assertIn("matches", self.summary.read_text("utf-8"))

    def test_a_stale_catalogue_fails_and_offers_the_rebuilt_files(self):
        self.catalogue.write_bytes(self.built.replace(b"Pocopson", b"Pocopsom"))
        stale = self.catalogue.read_bytes()
        code, _ = self._check()
        self.assertEqual(code, 1)
        self.assertEqual((self.out / "site_catalogue.json").read_bytes(), self.built)
        # Every built file is offered, so they can be copied over as a set.
        self.assertEqual(
            {p.name for p in self.out.iterdir()}, {p.name for p in self.committed.iterdir()}
        )
        self.assertIn("site_catalogue.json", self.summary.read_text("utf-8"))
        self.assertNotIn("site_catalogue.version", self.summary.read_text("utf-8"))
        # The committed files are never touched.
        self.assertEqual(self.catalogue.read_bytes(), stale)

    def test_a_version_file_ending_in_a_newline_fails(self):
        path = self.committed / "site_catalogue.version"
        path.write_bytes(path.read_bytes() + b"\n")
        code, _ = self._check()
        self.assertEqual(code, 1)
        self.assertIn("site_catalogue.version", self.summary.read_text("utf-8"))

    def test_a_missing_file_fails(self):
        (self.committed / merge.NJDEP_METADATA_SHIPPED).unlink()
        code, _ = self._check()
        self.assertEqual(code, 1)
        self.assertTrue((self.out / merge.NJDEP_METADATA_SHIPPED).exists())

    def test_a_curated_site_gone_since_the_base_stops_it(self):
        doc = json.loads(self.built)
        base = self.root / "base.json"
        base.write_text(
            json.dumps({**doc, "sites": doc["sites"] + [{"id": "curated_gone"}]}), encoding="utf-8"
        )
        code, _ = self._check("--previous", str(base))
        self.assertEqual(code, 2)
        self.assertIn("curated_gone", self.summary.read_text("utf-8"))
        self.assertFalse(self.out.exists())

    def test_the_report_compares_with_the_base(self):
        doc = json.loads(self.built)
        base = self.root / "base.json"
        base.write_text(json.dumps({**doc, "sites": doc["sites"][1:]}), encoding="utf-8")
        code, printed = self._check("--previous", str(base))
        self.assertEqual(code, 0)
        self.assertIn("Ids new: 1", printed)

    def test_a_catalogue_whose_open_only_build_stops_fails(self):
        # The full catalogue holds the replacement; the ODbL one leaves the
        # own-terms sources out, so its withdrawal points at nothing.
        replacement = next(
            site["id"] for site in json.loads(self.built)["sites"]
            if site["source"] in fmt.OWN_TERMS_SOURCES
        )
        self._commit(research=self._withdrawn(replaced_by=replacement))
        code, _ = self._check()
        self.assertEqual(code, 2)
        self.assertIn(replacement, self.summary.read_text("utf-8"))
        self.assertFalse(self.out.exists())

    def test_a_site_gone_since_the_last_release_stops_it(self):
        # Withdrawn by one change, then taken out with its withdrawal by the
        # next: the base no longer ships it, the last release still does.
        released = self.root / "released.json"
        released.write_bytes(self.built)
        self._commit(research=self._withdrawn())
        base = self.root / "base.json"
        base.write_bytes(self.catalogue.read_bytes())
        self._commit(
            curated=[entry for entry in _CURATED if entry["id"] != "curated_shore"],
            research=_NO_RESEARCH,
        )
        code, printed = self._check("--previous", str(base))
        self.assertEqual(code, 0, printed)
        code, _ = self._check("--previous", str(base), "--released", str(released))
        self.assertEqual(code, 2)
        self.assertIn("curated_shore", self.summary.read_text("utf-8"))

    def test_a_catalogue_the_next_release_would_publish_passes(self):
        released = self.root / "released.json"
        released.write_bytes(self.built)
        code, printed = self._check("--released", str(released))
        self.assertEqual(code, 0, printed)
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
