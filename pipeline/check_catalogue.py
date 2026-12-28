#!/usr/bin/env python3
"""Checks that the committed catalogue is the one its snapshot set builds,
and that the next release would take it.

    python3.14 pipeline/check_catalogue.py --out DIR
        [--previous BASE/site_catalogue.json]
        [--released LAST_RELEASE/site_catalogue.json] [--summary PATH]

A release publishes only what its snapshot set reproduces, byte for byte
(release.py). This runs the same comparison on a pull request, so a
catalogue that was edited by hand, or not rebuilt after a source changed,
is found before it merges and not when the next release stops.

Restore the set catalogue/SNAPSHOTS names first (snapshot_sets.py). The
committed files are never changed: when they differ, the rebuilt ones are
written to --out, ready to copy over them. `--previous` is the catalogue
the pull request would replace: a researched or curated site that leaves it
without a withdrawal stops the merge.

The rebuilt catalogue then goes through the release's own build
(release.build_release), which also writes the open-only catalogue.
`--released` is the last release's catalogue, which that build compares
with: it can still ship a site the base branch has already dropped.

Exit codes: 0 the catalogue matches, 1 it differs, 2 the merge stopped or a
release would.
"""

import argparse
import contextlib
import io
import os
import shutil
import sys
import tempfile
from pathlib import Path

_HERE = os.path.dirname(os.path.abspath(__file__))
for _path in (_HERE, *(os.path.join(os.path.dirname(_HERE), _d) for _d in ("pipeline", "research", "curated"))):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import merge  # noqa: E402
import release  # noqa: E402
from snapshots import CACHE_DIR  # noqa: E402


def main(argv=None, **inputs) -> int:
    """[inputs] (places, curated, research) stand in for the merge's own in
    tests."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", type=Path, required=True,
                        help="where the rebuilt files go when they differ")
    parser.add_argument("--committed", type=Path, default=merge.DEFAULT_OUT)
    parser.add_argument("--cache", type=Path, default=CACHE_DIR)
    parser.add_argument("--previous", type=Path, default=None,
                        help="the catalogue file the committed one replaces")
    parser.add_argument("--released", type=Path, default=None,
                        help="the last release's catalogue file")
    parser.add_argument("--summary", type=Path, default=None,
                        help="a file to append the verdict to, in Markdown")
    arguments = parser.parse_args(argv)

    def verdict(text: str) -> None:
        print(f"\n{text}")
        if arguments.summary:
            with arguments.summary.open("a", encoding="utf-8") as summary:
                summary.write(f"{text}\n")

    with tempfile.TemporaryDirectory() as folder:
        rebuilt = Path(folder) / "rebuilt"
        previous = arguments.previous or arguments.committed / merge.CATALOGUE_FILE
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = merge.main(
                ["--cache", str(arguments.cache), "--out", str(rebuilt),
                 "--previous", str(previous)],
                **inputs,
            )
        print(output.getvalue().rstrip())
        if code != 0:
            verdict(
                "The merge stopped, so the catalogue could not be checked:\n\n"
                f"```\n{output.getvalue().strip()}\n```"
            )
            return 2
        # Asked of the rebuilt files, not the committed ones: files that a
        # release would refuse are not worth offering.
        try:
            release.build_release(
                arguments.cache, Path(folder) / "release", rebuilt,
                previous=arguments.released, **inputs,
            )
        except RuntimeError as error:
            verdict(f"The next release would stop on this catalogue:\n\n```\n{str(error).strip()}\n```")
            return 2
        differing = release.differing_files(arguments.committed, rebuilt)
        if not differing:
            verdict("The committed catalogue matches a rebuild from its snapshot set.")
            return 0
        arguments.out.mkdir(parents=True, exist_ok=True)
        for name in release.BUILT_FILES:
            if (rebuilt / name).exists():
                shutil.copyfile(rebuilt / name, arguments.out / name)
        verdict(
            "The committed catalogue is not what its snapshot set builds. "
            f"Different: {', '.join(f'`{name}`' for name in differing)}.\n\n"
            "Commit the rebuilt files unedited."
        )
        return 1


if __name__ == "__main__":
    sys.exit(main())
