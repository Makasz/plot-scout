"""Download the register on this computer, store the result on GitHub and update the page.

Needs the GitHub CLI, signed in with write access: `gh auth login`.
If a step fails, the steps after it don't run, and the page keeps its last good data.
"""

from __future__ import annotations

import json
import shutil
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
ROOT = Path(__file__).parent.parent
SNAPSHOTS = ROOT / "snapshots"  # every download, on this computer only
EXCLUDED = ROOT / "excluded-parcels.txt"  # one parcel number per line; never committed
NOTES = (
    "Land sales around Poznań, cleaned from Rejestr Cen Nieruchomości (geoportal.gov.pl). "
    "Only the newest download is kept here."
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
    excluded = EXCLUDED.read_text(encoding="utf-8").split() if EXCLUDED.exists() else []
    count = publish(scout, folder, excluded)
    sales = data / "sales.json"
    SNAPSHOTS.mkdir(exist_ok=True)
    shutil.copy(sales, SNAPSHOTS / f"sales-{scout.today()}.json")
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
    files = [str(path) for path in (sales, data / "status.json")]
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
