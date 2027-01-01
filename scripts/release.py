"""Download the register on this computer, store the result on GitHub and update the page.

Needs the GitHub CLI, signed in with write access: `gh auth login`.
If a step fails, the steps after it don't run, and the page keeps its last good data.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

from plot_scout.publish import PublishRefused, publish
from plot_scout.scout import Scout
from plot_scout.store import Store

REPOSITORY = "Makasz/plot-scout"
RELEASE = "data"
ROOT = Path(__file__).parent.parent
EXCLUDED = ROOT / "excluded-parcels.txt"  # one parcel number per line; never committed
PLACEHOLDER = "CONTACT_EMAIL"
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
    for parcel in set(excluded).difference(*(s.parcel_ids for s in scout.sales)):
        # A typing mistake would otherwise leave someone's sale online without a sign.
        print(f"Warning: no sale matches excluded parcel {parcel}", file=sys.stderr)
    count = publish(scout, folder, excluded)
    for notice in folder.glob("privacy*.html"):
        if PLACEHOLDER in notice.read_text(encoding="utf-8"):
            raise PublishRefused(f"{notice.name} doesn't say whom to write to")
    sales = data / "sales.json"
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
