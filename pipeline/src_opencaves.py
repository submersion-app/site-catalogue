#!/usr/bin/env python3
"""OpenCaves records committed as an own-terms catalogue source.

The source data is kept in ``sources/opencaves.json`` so an intake release
can be rebuilt without a network request. Its records remain separate from
the ODbL database, as required by the source terms.
"""

import json
import collections
from pathlib import Path

import records as rec

SOURCE = "opencaves"
SOURCE_FILE = Path(__file__).parent.parent / "sources" / "opencaves.json"


def load(path: Path = SOURCE_FILE) -> list[dict]:
    """Load and validate the committed OpenCaves rows."""
    with path.open(encoding="utf-8") as file:
        rows = json.load(file)
    if not isinstance(rows, list) or not rows:
        raise ValueError("OpenCaves source must be a non-empty list")
    ids = set()
    for row in rows:
        site_id = row.get("id")
        if not isinstance(site_id, str) or not site_id.startswith("opencaves_"):
            raise ValueError(f"OpenCaves id must start with opencaves_: {site_id!r}")
        if site_id in ids:
            raise ValueError(f"OpenCaves duplicate id: {site_id}")
        ids.add(site_id)
        for field in ("name", "source_ref", "latitude", "longitude", "types"):
            if not row.get(field):
                raise ValueError(f"{site_id}: missing {field}")
        if not row["source_ref"].startswith("https://opencaves.org/"):
            raise ValueError(f"{site_id}: source_ref is not an OpenCaves URL")
        if set(row["types"]) & {"cave", "cavern"}:
            hazards = row.get("hazards")
            if not isinstance(hazards, str) or not hazards.strip():
                raise ValueError(f"{site_id}: cave/cavern needs a hazard line")
            if "overhead environment" not in hazards.casefold():
                raise ValueError(
                    f"{site_id}: cave/cavern hazard line must mention overhead environment"
                )
    return rows


def records(rows: list[dict] | None = None) -> tuple[list[dict], collections.Counter]:
    """Turn OpenCaves rows into the merge's working records."""
    formed = []
    for row in rows if rows is not None else load():
        record = rec.working(
            id=row["id"],
            name=row["name"],
            lat=row["latitude"],
            lon=row["longitude"],
            source=SOURCE,
            kind="site",
            source_ref=row["source_ref"],
            types=row["types"],
            max_depth=row.get("max_depth_m"),
            description=row.get("description"),
            hazards=row.get("hazards"),
            region=row.get("region"),
            website=row.get("website"),
            entry_type=", ".join(row.get("entry", [])) or None,
            water_type=row.get("water_type"),
        )
        record["country_hint"] = row.get("country_code")
        record["difficulty"] = row.get("difficulty")
        formed.append(record)
    return formed, collections.Counter()
