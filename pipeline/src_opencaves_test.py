#!/usr/bin/env python3
"""Tests for the committed OpenCaves source and its merge records."""

import os
import sys
import unittest

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)

import src_opencaves  # noqa: E402


class OpenCavesTest(unittest.TestCase):
    def test_committed_rows_keep_source_names_and_provenance(self):
        rows = src_opencaves.load()
        self.assertEqual(len(rows), 33)
        self.assertEqual(
            next(row for row in rows if row["id"] == "opencaves_mexico_calavera")["name"],
            "Esqueleto",
        )
        self.assertTrue(rows[0]["source_ref"].startswith("https://opencaves.org/"))
        self.assertEqual({row["id"][:10] for row in rows}, {"opencaves_"})

    def test_records_keep_open_cave_details_and_source(self):
        formed, dropped = src_opencaves.records()
        self.assertFalse(dropped)
        record = next(
            item for item in formed
            if item["id"] == "opencaves_mexico_chan_aktun_ha"
        )
        self.assertEqual(record["source"], "opencaves")
        self.assertEqual(
            record["source_ref"],
            "https://opencaves.org/caves/-KPZkVG2jMULZ3flAnne",
        )
        self.assertEqual(record["types"], ["cenote", "cave"])
        self.assertEqual(record["entry_type"], "shore")
        self.assertEqual(record["country_hint"], "MX")
        self.assertEqual(record["difficulty"], "technical")

    def test_every_cave_record_has_an_overhead_hazard(self):
        rows = src_opencaves.load()
        self.assertTrue(
            all(
                "overhead environment" in row["hazards"].casefold()
                for row in rows
                if set(row["types"]) & {"cave", "cavern"}
            )
        )

    def test_a_cave_without_a_hazard_line_is_rejected(self):
        rows = src_opencaves.load()
        rows[0] = dict(rows[0], hazards="")
        with self.assertRaisesRegex(ValueError, "needs a hazard line"):
            src_opencaves.load(_write_rows(rows))

    def test_a_cave_hazard_without_overhead_is_rejected(self):
        rows = src_opencaves.load()
        rows[0] = dict(rows[0], hazards="Deep water")
        with self.assertRaisesRegex(ValueError, "overhead environment"):
            src_opencaves.load(_write_rows(rows))

    def test_familiar_aliases_are_preserved_in_source_descriptions(self):
        rows = {row["id"]: row for row in src_opencaves.load()}
        self.assertIn("Calavera", rows["opencaves_mexico_calavera"]["description"])
        self.assertIn("Temple of Doom", rows["opencaves_mexico_calavera"]["description"])
        self.assertIn("Casa Cenote", rows["opencaves_mexico_casa_cenote"]["description"])
        self.assertIn("Naharon", rows["opencaves_mexico_cristal_naharon"]["description"])
        self.assertIn("Aktun Ha", rows["opencaves_mexico_carwash"]["description"])
        self.assertIn("Escondido", rows["opencaves_mexico_mayan_blue"]["description"])

    def test_moved_rows_use_direct_open_caves_provenance(self):
        rows = {row["id"]: row for row in src_opencaves.load()}
        moved_ids = {
            "opencaves_mexico_angelita",
            "opencaves_mexico_calavera",
            "opencaves_mexico_carwash",
            "opencaves_mexico_casa_cenote",
            "opencaves_mexico_chac_mool",
            "opencaves_mexico_chikin_ha",
            "opencaves_mexico_cristal_naharon",
            "opencaves_mexico_dos_ojos_east",
            "opencaves_mexico_dos_ojos_west",
            "opencaves_mexico_dreamgate",
            "opencaves_mexico_eden_ponderosa",
            "opencaves_mexico_el_pit",
            "opencaves_mexico_kalimba",
            "opencaves_mexico_kukulkan",
            "opencaves_mexico_mayan_blue",
            "opencaves_mexico_nicte_ha",
            "opencaves_mexico_nohoch_nah_chich",
            "opencaves_mexico_taak_bi_ha",
            "opencaves_mexico_tajma_ha",
            "opencaves_mexico_tak_be_lum",
            "opencaves_mexico_vaca_ha",
            "opencaves_mexico_zacil_ha",
        }
        self.assertTrue(moved_ids <= rows.keys())
        self.assertTrue(
            all(rows[site_id]["source_ref"].startswith("https://opencaves.org/caves/")
                for site_id in moved_ids)
        )
        self.assertEqual(rows["opencaves_mexico_angelita"]["name"], "Angelita")
        self.assertEqual(rows["opencaves_mexico_angelita"]["latitude"], 20.13751)
        self.assertEqual(rows["opencaves_mexico_calavera"]["name"], "Esqueleto")
        self.assertEqual(rows["opencaves_mexico_eden_ponderosa"]["name"], "Ponderosa")
        self.assertEqual(rows["opencaves_mexico_dos_ojos_east"]["name"], "Dos Ojos East")
        self.assertEqual(rows["opencaves_mexico_tajma_ha"]["name"], "Taj Mahal")
        self.assertEqual(rows["opencaves_mexico_tak_be_lum"]["name"], "Tak Be Luum")
        self.assertEqual(rows["opencaves_mexico_tak_be_lum"]["latitude"], 20.31438)
        self.assertEqual(rows["opencaves_mexico_tak_be_lum"]["longitude"], -87.40024)
        self.assertEqual(
            rows["opencaves_mexico_tak_be_lum"]["description"],
            "Also known as Tak Be Lum and Taak Be Lu'um.",
        )
        self.assertNotIn("coordinate_source", rows["opencaves_mexico_tak_be_lum"])
        self.assertNotIn("coordinates_approximate", rows["opencaves_mexico_tak_be_lum"])
        self.assertNotIn("coordinates_note", rows["opencaves_mexico_tak_be_lum"])
        self.assertTrue(rows["opencaves_mexico_tajma_ha"]["source_ref"].startswith("https://opencaves.org/caves/"))

    def test_invalid_prefix_is_rejected(self):
        rows = src_opencaves.load()
        rows[0] = dict(rows[0], id="curated_mexico_caracol")
        with self.assertRaisesRegex(ValueError, "opencaves_"):
            src_opencaves.load(_write_rows(rows))


def _write_rows(rows):
    import json
    import tempfile
    from pathlib import Path

    file = tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False)
    json.dump(rows, file)
    file.close()
    return Path(file.name)


if __name__ == "__main__":
    unittest.main()
