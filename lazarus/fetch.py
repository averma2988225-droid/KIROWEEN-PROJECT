"""Download a PUBLIC GitHub repo (codeload zip, no API rate limit) and infer its last-commit date."""
from __future__ import annotations
import io
import json
import re
import tempfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

_URL = re.compile(r"github\.com[/:]([\w.-]+)/([\w.-]+?)(?:\.git)?(?:/|$)")
MAX_ZIP = 60_000_000


class FetchError(Exception):
    pass


def fetch_repo(url: str, dest=None) -> tuple:
    m = _URL.search(url)
    if not m:
        raise FetchError("Not a github.com repository URL.")
    owner, repo = m.groups()
    req = urllib.request.Request(f"https://codeload.github.com/{owner}/{repo}/zip/HEAD", headers={"User-Agent": "lazarus"})
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            data = r.read(MAX_ZIP + 1)
    except urllib.error.HTTPError as e:
        raise FetchError("Repository not found (must be public)." if e.code == 404 else f"GitHub HTTP {e.code}") from e
    except urllib.error.URLError as e:
        raise FetchError(f"Cannot reach GitHub: {e.reason}") from e
    if len(data) > MAX_ZIP:
        raise FetchError("Repository too large for online audit.")
    z = zipfile.ZipFile(io.BytesIO(data))
    out = Path(dest or tempfile.mkdtemp(prefix="lz_src_"))
    newest = (1980, 1, 1)
    for info in z.infolist():
        rel = info.filename.split("/", 1)[-1]
        if info.is_dir() or not rel or ".." in rel.split("/") or rel.startswith(".git/") or info.file_size > 2_000_000:
            continue
        newest = max(newest, info.date_time[:3])
        p = out / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(z.read(info))
    as_of = "%04d-%02d-%02d" % newest  # codeload stamps files with the commit date
    (out / ".lazarus_meta.json").write_text(json.dumps({"as_of": as_of, "source": url}))
    return str(out), as_of
