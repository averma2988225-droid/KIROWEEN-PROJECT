from pathlib import Path

import pytest

from lazarus import envs
from lazarus.pipeline import unpin


def test_requirements_preserve_extras_markers_and_options(tmp_path):
    source = tmp_path / "requirements.txt"
    output = tmp_path / "modern.txt"
    source.write_text("pkg[extra]>=1; python_version < '3.12'\n--index-url https://example.invalid/simple\n")
    unpin(source, output)
    assert output.read_text().splitlines() == [
        "pkg[extra]>=1; python_version < '3.12'",
        "--index-url https://example.invalid/simple",
    ]


def test_python_install_failure_is_not_ignored(monkeypatch, tmp_path):
    monkeypatch.setattr(envs, "run", lambda *args, **kwargs: (1, "", "python unavailable"))
    with pytest.raises(envs.EnvError, match="could not install Python"):
        envs.make_env(tmp_path / "env", "3.8")
