"""Download the register on this computer, store the result on GitHub and update the page.

Needs the GitHub CLI, signed in with write access: `gh auth login`.
If a step fails, the steps after it don't run, and the page keeps its last good data.
"""

from __future__ import annotations

import gzip
import json
import subprocess
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

from plot_scout.publish import publish
from plot_scout.scout import Scout
from plot_scout.store import Store

REPOSITORY = "Makasz/plot-scout"
RELEASE = "data"
NOTES = (
    "Land sales around Poznań, cleaned from Rejestr Cen Nieruchomości (geoportal.gov.pl). "
    "One file per download. sales.json is the newest."
)


def gh(*arguments: str) -> str:
    command = ["gh", *arguments, "--repo", REPOSITORY]
    return subprocess.run(command, check=True, stdout=subprocess.PIPE, encoding="utf-8").stdout


def release(scout: Scout, folder: Path) -> int:
    data = folder / "data"
    data.mkdir(exist_ok=True)
    releases = json.loads(gh("release", "list", "--limit", "100", "--json", "tagName"))
    first = not any(r["tagName"] == RELEASE for r in releases)
    if not first:
        # `publish` compares the new sales with these.
        gh("release", "download", RELEASE, "--pattern", "sales.json", "--dir", str(data))
    scout.refresh(scout.today() - timedelta(days=4 * 365))
    count = publish(scout, folder)
    sales = data / "sales.json"
    snapshot = data / f"sales-{scout.today()}.json.gz"
    snapshot.write_bytes(gzip.compress(sales.read_bytes()))
    if first:
        gh(
            "release",
            "create",
            RELEASE,
            "--latest=false",
            "--title",
            "Register data",
            "--notes",
            NOTES,
        )
    files = [str(path) for path in (snapshot, sales, data / "status.json")]
    gh("release", "upload", RELEASE, *files, "--clobber")
    gh("workflow", "run", "publish.yml")
    return count


def main() -> int:
    with tempfile.TemporaryDirectory() as folder:
        # A store of its own: the buyer's listings and budget are never opened.
        count = release(Scout(Store()), Path(folder))
    print(f"{date.today()}: {count:,} sales stored. The page updates in a minute or two.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
