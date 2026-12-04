import shutil
import subprocess
from pathlib import Path

import pytest


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is required for viewer syntax validation")
def test_viewer_javascript_parses():
    viewer = Path(__file__).resolve().parents[1] / "viewer" / "main.js"
    result = subprocess.run(["node", "--check", str(viewer)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_viewer_marks_demo_heldout_data_unavailable_and_escapes_html():
    source = (Path(__file__).resolve().parents[1] / "viewer" / "main.js").read_text(encoding="utf-8")
    assert 'heldout_match: "unavailable"' in source
    assert "function escapeHtml" in source
    assert "json.heldout || json.after" in source
    assert "probeScope: 'mismatches'" in source
    assert "recorded mismatches" in source
