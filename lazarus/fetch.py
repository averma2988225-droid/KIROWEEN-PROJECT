"""Download a PUBLIC GitHub repo (codeload zip, no API rate limit) and infer its last-commit date."""
from __future__ import annotations
import io
import hashlib
import json
import re
import tempfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

_URL = re.compile(r"github\.com[/:]([\w.-]+)/([\w.-]+?)(?:\.git)?(?:/|$)")
MAX_ZIP = 60_000_000
MAX_FILES = 10_000
MAX_EXPANDED = 200_000_000
MAX_COMPRESSION_RATIO = 100


class FetchError(Exception):
    pass


def fetch_repo(url: str, dest=None) -> tuple:
    m = _URL.search(url)
    if not m:
        raise FetchError("Not a github.com repository URL.")
    owner, repo = m.groups()
    ref = "HEAD"
    ref_match = re.search(r"/(?:tree|commit)/(.+)$", url.rstrip("/"))
    if ref_match:
        # GitHub tree/commit URLs may append a repository subdirectory.
        ref = ref_match.group(1).split("/", 1)[0]
    api_url = f"https://api.github.com/repos/{owner}/{repo}/commits/{ref}"
    try:
        api_req = urllib.request.Request(api_url, headers={"User-Agent": "lazarus", "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(api_req, timeout=40) as response:
            commit_info = json.load(response)
            commit = commit_info["sha"]
            as_of = commit_info["commit"]["committer"]["date"][:10]
        req = urllib.request.Request(f"https://codeload.github.com/{owner}/{repo}/zip/{commit}", headers={"User-Agent": "lazarus"})
        with urllib.request.urlopen(req, timeout=40) as r:
            data = r.read(MAX_ZIP + 1)
    except urllib.error.HTTPError as e:
        raise FetchError("Repository not found (must be public)." if e.code == 404 else f"GitHub HTTP {e.code}") from e
    except urllib.error.URLError as e:
        raise FetchError(f"Cannot reach GitHub: {e.reason}") from e
    if len(data) > MAX_ZIP:
        raise FetchError("Repository too large for online audit.")
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as e:
        raise FetchError("GitHub returned an invalid archive.") from e
    if len(z.infolist()) > MAX_FILES:
        raise FetchError("Repository contains too many archive entries.")
    out = Path(dest or tempfile.mkdtemp(prefix="lz_src_"))
    expanded = 0
    extracted = set()
    for info in z.infolist():
        rel = info.filename.split("/", 1)[-1]
        mode = (info.external_attr >> 16) & 0o170000
        if mode == 0o120000:
            raise FetchError("Repository archive contains a symlink.")
        if info.is_dir() or not rel or rel.startswith(".git/"):
            continue
        if "\\" in rel or rel.startswith(("//", "\\\\")) or re.match(r"^[A-Za-z]:($|/)", rel):
            raise FetchError("Repository archive contains an unsafe path.")
        rel_path = Path(*rel.split("/"))
        if rel_path.is_absolute() or ".." in rel_path.parts or len(rel_path.parts) > 20:
            raise FetchError("Repository archive contains an unsafe path.")
        if str(rel_path) in extracted:
            raise FetchError("Repository archive contains duplicate entries.")
        extracted.add(str(rel_path))
        if info.file_size > 2_000_000:
            raise FetchError("Repository contains an oversized file.")
        expanded += info.file_size
        if expanded > MAX_EXPANDED:
            raise FetchError("Repository expands beyond the allowed size.")
        if info.compress_size and info.file_size / info.compress_size > MAX_COMPRESSION_RATIO:
            raise FetchError("Repository archive has an unsafe compression ratio.")
        p = (out / rel_path).resolve()
        if out.resolve() not in p.parents:
            raise FetchError("Repository archive escapes its extraction directory.")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(z.read(info))
    archive_sha = hashlib.sha256(data).hexdigest()
    metadata = {"as_of": as_of, "source": url, "commit_sha": commit,
                "archive_sha256": archive_sha, "retrieved_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat()}
    (out / ".lazarus_meta.json").write_text(json.dumps(metadata, indent=2))
    return str(out), as_of
