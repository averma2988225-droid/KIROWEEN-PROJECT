"""End-to-end on the demo dead library. Needs `uv` and network. Run with LAZARUS_E2E=1 pytest -q"""
import os
from pathlib import Path
import pytest
from lazarus.pipeline import revive

pytestmark = pytest.mark.skipif(os.environ.get("LAZARUS_E2E") != "1", reason="set LAZARUS_E2E=1 to run")


def test_demo_revives_with_verified_behavior(tmp_path):
    demo = Path(__file__).resolve().parent.parent / "demo" / "deadlib"
    r = revive(str(demo), as_of="2020-01-01", workdir=str(tmp_path), log=lambda *_: None)
    assert r.before["score"] < 50          # red: broken on modern Python
    assert r.after["score"] == 100.0       # green: behavior identical to the old world
    assert r.verdict == "VERIFIED"
    assert (tmp_path / "new" / ".kiro" / "specs" / "behavior-lock" / "requirements.md").exists()
