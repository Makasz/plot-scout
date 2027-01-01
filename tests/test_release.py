"""The order of work when data is stored on GitHub, with the GitHub CLI replaced."""

import importlib.util
import json
from pathlib import Path

import pytest
from helpers import TODAY, fake_services, row

from plot_scout.publish import PublishRefused
from plot_scout.scout import Scout
from plot_scout.store import Store

SCRIPT = Path(__file__).parent.parent / "scripts" / "release.py"


def run(monkeypatch, tmp_path, stored=None):  # type: ignore[no-untyped-def]
    """Returns the GitHub commands used. `stored` is how many sales the release holds."""
    spec = importlib.util.spec_from_file_location("release", SCRIPT)
    script = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(script)  # type: ignore[union-attr]
    calls = []

    def gh(*arguments):  # type: ignore[no-untyped-def]
        calls.append(" ".join(arguments[:2]))
        if calls[-1] == "release list":
            return json.dumps([{"tagName": "data"}] if stored else [])
        if calls[-1] == "release download":
            (tmp_path / "data" / "sales.json").write_text(json.dumps({"rows": [0] * stored}))
        if calls[-1] == "release upload":
            assert all(Path(f).stat().st_size for f in arguments[3:-1])
        return ""

    monkeypatch.setattr(script, "gh", gh)
    # The fake register serves the same rows for both counties, so one of each is enough.
    rows = [
        row(gid=1, transaction_id="T1"),
        row(gid=2, transaction_id="T2", parcel_id="306401_1.0001.1"),
    ]
    scout = Scout(Store(), fetch=fake_services(rows), today=lambda: TODAY)
    return calls, lambda: script.release(scout, tmp_path)


def test_first_run_creates_the_store_and_updates_the_page(monkeypatch, tmp_path):
    calls, release = run(monkeypatch, tmp_path)
    release()
    assert calls == ["release list", "release create", "release upload", "workflow run"]


def test_suspicious_data_is_not_uploaded(monkeypatch, tmp_path):
    calls, release = run(monkeypatch, tmp_path, stored=1_000)
    with pytest.raises(PublishRefused):
        release()
    assert calls == ["release list", "release download"]
