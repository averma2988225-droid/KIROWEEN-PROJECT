import io
import json
import zipfile

import pytest

from lazarus import fetch
from lazarus.fetch import FetchError


class Response(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


def archive_bytes(info_name="repo-main/safe.txt", content=b"ok"):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        archive.writestr(info_name, content)
    return stream.getvalue()


def patch_github(monkeypatch, payload, archive):
    responses = [Response(json.dumps(payload).encode()), Response(archive)]
    monkeypatch.setattr(fetch.urllib.request, "urlopen", lambda *args, **kwargs: responses.pop(0))


def test_fetch_limits_are_defined():
    assert fetch.MAX_FILES > 0
    assert fetch.MAX_EXPANDED > fetch.MAX_ZIP


def test_fetch_error_is_public():
    with pytest.raises(FetchError):
        raise FetchError("unsafe archive")


def test_fetch_pins_commit_and_records_archive_provenance(monkeypatch, tmp_path):
    patch_github(monkeypatch, {"sha": "abc123", "commit": {"committer": {"date": "2020-01-02T00:00:00Z"}}}, archive_bytes())
    source, as_of = fetch.fetch_repo("https://github.com/acme/project", tmp_path / "source")
    metadata = json.loads((tmp_path / "source" / ".lazarus_meta.json").read_text())
    assert as_of == "2020-01-02"
    assert metadata["commit_sha"] == "abc123"
    assert metadata["archive_sha256"]
    assert (tmp_path / "source" / "safe.txt").read_bytes() == b"ok"


def test_fetch_rejects_traversal_archive(monkeypatch, tmp_path):
    patch_github(monkeypatch, {"sha": "abc123", "commit": {"committer": {"date": "2020-01-02T00:00:00Z"}}}, archive_bytes("repo-main/../escape.txt"))
    with pytest.raises(FetchError, match="unsafe path"):
        fetch.fetch_repo("https://github.com/acme/project", tmp_path / "source")


def test_fetch_rejects_symlink_archive(monkeypatch, tmp_path):
    stream = io.BytesIO()
    info = zipfile.ZipInfo("repo-main/link")
    info.external_attr = 0o120777 << 16
    with zipfile.ZipFile(stream, "w") as archive:
        archive.writestr(info, "outside.txt")
    patch_github(monkeypatch, {"sha": "abc123", "commit": {"committer": {"date": "2020-01-02T00:00:00Z"}}}, stream.getvalue())
    with pytest.raises(FetchError, match="symlink"):
        fetch.fetch_repo("https://github.com/acme/project", tmp_path / "source")


def test_fetch_rejects_expansion_limit(monkeypatch, tmp_path):
    monkeypatch.setattr(fetch, "MAX_EXPANDED", 1)
    patch_github(monkeypatch, {"sha": "abc123", "commit": {"committer": {"date": "2020-01-02T00:00:00Z"}}}, archive_bytes(content=b"too large"))
    with pytest.raises(FetchError, match="expands"):
        fetch.fetch_repo("https://github.com/acme/project", tmp_path / "source")


def test_fetch_rejects_duplicate_entries(monkeypatch, tmp_path):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        archive.writestr("repo-main/same.txt", "one")
        archive.writestr("repo-main/same.txt", "two")
    patch_github(monkeypatch, {"sha": "abc123", "commit": {"committer": {"date": "2020-01-02T00:00:00Z"}}}, stream.getvalue())
    with pytest.raises(FetchError, match="duplicate"):
        fetch.fetch_repo("https://github.com/acme/project", tmp_path / "source")


@pytest.mark.parametrize("name", ["repo-main/C:/escape.txt", r"repo-main/\\server\share.txt"])
def test_fetch_rejects_windows_path_forms(monkeypatch, tmp_path, name):
    patch_github(monkeypatch, {"sha": "abc123", "commit": {"committer": {"date": "2020-01-02T00:00:00Z"}}}, archive_bytes(name))
    with pytest.raises(FetchError, match="unsafe path"):
        fetch.fetch_repo("https://github.com/acme/project", tmp_path / "source")


def test_tree_subdirectory_url_resolves_the_ref(monkeypatch, tmp_path):
    seen = []
    responses = [Response(json.dumps({"sha": "abc123", "commit": {"committer": {"date": "2020-01-02T00:00:00Z"}}}).encode()), Response(archive_bytes())]
    def open_url(request, **kwargs):
        seen.append(request.full_url)
        return responses.pop(0)
    monkeypatch.setattr(fetch.urllib.request, "urlopen", open_url)
    fetch.fetch_repo("https://github.com/acme/project/tree/main/src/lib", tmp_path / "source")
    assert "/commits/main" in seen[0]
