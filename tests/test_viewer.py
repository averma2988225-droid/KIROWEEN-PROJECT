import shutil
import subprocess
from pathlib import Path

import pytest


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is required for viewer syntax validation")
def test_viewer_javascript_parses():
    viewer = Path(__file__).resolve().parents[1] / "viewer" / "main.js"
    result = subprocess.run(["node", "--check", str(viewer)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
