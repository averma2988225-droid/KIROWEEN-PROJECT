"""Rot census: does a repo's own test suite pass on a modern Python, and if not, is the cause mechanical?"""
from __future__ import annotations
import re
import tempfile
from pathlib import Path

from . import envs
from .codemods import modernize_dir
from .fetch import fetch_repo

MECH = re.compile(r"has no attribute '(float|int|bool|object|str|complex|float_|product|NaN|Inf|Mapping|Sequence|Iterable|"
                  r"MutableMapping|Callable|clock|getargspec|assertEquals)'|No module named '(distutils|imp|pkg_resources|asyncore)'")


def classify(out: str, rc: int) -> str:
    if rc == 0:
        return "passes"
    if rc == 5 or "no tests ran" in out:
        return "no-tests"
    return "mechanical" if MECH.search(out) else "deep"


def census_one(target: str, python="3.12", timeout=600) -> dict:
    src = target
    if target.startswith(("http://", "https://")):
        src, _ = fetch_repo(target)
    src = Path(src)
    sites = sum(len(v) for v in modernize_dir(src, write=False)[0].values())
    row = {"repo": target, "codemod_sites": sites, "status": "", "detail": ""}
    work = Path(tempfile.mkdtemp(prefix="lz_census_"))
    try:
        req = src / "requirements.txt"
        from .pipeline import unpin
        py = envs.make_env(work / "env", python, None, ["pytest"], unpin(req, work / "r.txt") if req.exists() else None)
        rc, out, err = envs.run([str(py), "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider"], cwd=src, timeout=timeout)
        row["status"] = classify(out + err, rc)
        row["detail"] = (out + err).strip().splitlines()[-1][:120] if (out + err).strip() else ""
    except envs.EnvError as e:
        row["status"], row["detail"] = "install-fail", str(e)[:120]
    except Exception as e:  # timeouts etc.
        row["status"], row["detail"] = "error", f"{type(e).__name__}"
    return row


def census(targets, python="3.12") -> list:
    return [census_one(t, python) for t in targets]


def to_markdown(rows) -> str:
    n = len(rows)
    mech = sum(r["status"] == "mechanical" for r in rows)
    o = [f"# Rot census ({n} repos, Python modern)", "", f"Mechanical failures (codemod candidates): {mech}/{n}", "",
         "| Repo | Status | Codemod sites | Detail |", "|---|---|---|---|"]
    o += [f"| {r['repo']} | {r['status']} | {r['codemod_sites']} | {r['detail']} |" for r in rows]
    return "\n".join(o) + "\n"
