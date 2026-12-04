"""revive(): old world -> baseline; new world -> red; codemods -> green; receipt."""
from __future__ import annotations
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from . import envs, oracle
from .codemods import modernize_dir
from .fetch import fetch_repo
from .kiro_pack import write_pack
from .receipt import Receipt
from .sandbox import validate
from .vuln import osv_count

IGNORE = shutil.ignore_patterns(".git", ".venv", "venv", "__pycache__", "node_modules", ".kiro")


def resolve(target: str, as_of=None):
    """Return (src_dir, as_of, label)."""
    if target.startswith(("http://", "https://", "github.com")):
        d, found = fetch_repo(target)
        return d, as_of or found, target
    p = Path(target).resolve()
    if not p.is_dir():
        raise FileNotFoundError(target)
    if not as_of:
        meta = p / ".lazarus_meta.json"
        if meta.exists():
            as_of = json.loads(meta.read_text()).get("as_of")
        elif (p / ".git").exists():
            out = subprocess.run(["git", "-C", str(p), "log", "-1", "--format=%cs"], capture_output=True, text=True).stdout.strip()
            as_of = out or None
    if not as_of:
        raise ValueError("Cannot infer the last-commit date; pass --as-of YYYY-MM-DD")
    return str(p), as_of, p.name


def unpin(req_file: Path, out: Path) -> Path:
    """Copy requirements without discarding extras, markers, or installer intent."""
    lines = []
    for ln in req_file.read_text().splitlines():
        stripped = ln.strip()
        if stripped and not stripped.startswith("#"):
            lines.append(ln)
    out.write_text("\n".join(lines) + ("\n" if lines else ""))
    return out


def revive(target, old_python="3.8", new_python="3.12", as_of=None, packages=(), workdir=None,
           seed=1, ncases=12, modules=(), write_kiro=True, log=print, sandbox="process") -> Receipt:
    validate(sandbox, remote=target.startswith(("http://", "https://", "github.com")))
    src, as_of, label = resolve(target, as_of)
    work = Path(workdir or tempfile.mkdtemp(prefix="lz_work_"))
    old_dir, new_dir = work / "old", work / "new"
    for d in (old_dir, new_dir):
        if d.exists():
            shutil.rmtree(d)
        shutil.copytree(src, d, ignore=IGNORE)
    req = old_dir / "requirements.txt"
    log(f"[1/5] Building the old world: Python {old_python}, packages as of {as_of}")
    old_py = envs.make_env(work / "env_old", old_python, as_of, packages, req if req.exists() else None)
    log(f"[2/5] Building the new world: Python {new_python}, latest packages")
    new_req = unpin(req, work / "req_new.txt") if req.exists() else None
    new_py = envs.make_env(work / "env_new", new_python, None, packages, new_req)
    log("[3/5] Recording ground-truth behavior in the old world")
    baseline = oracle.run_driver(old_py, old_dir, seed, ncases, modules, sandbox=sandbox)
    r = Receipt(repo=label, as_of=as_of, old_python=old_python, new_python=new_python,
                old_packages=envs.freeze(old_py), new_packages=envs.freeze(new_py))
    r.notes.append("Environment reconstruction: cutoff-resolved old world; preserved requirement intent for new world.")
    if not baseline:
        r.notes.append("No public functions were discovered; nothing could be verified.")
    log("[4/5] Running the same calls in the new world (before fixes)")
    r.before = oracle.diff(baseline, oracle.run_driver(new_py, new_dir, seed, ncases, modules, sandbox=sandbox)).to_dict()
    log("[5/5] Applying deterministic fixes and re-verifying")
    changes, advice = modernize_dir(new_dir)
    r.changes = [{"file": f, "rule_id": c.rule_id, "line": c.line, "before": c.before, "after": c.after} for f, cs in changes.items() for c in cs]
    r.advice = [{"file": f, "rule_id": a.rule_id, "line": a.line, "message": a.message} for f, As in advice.items() for a in As]
    r.after = oracle.diff(baseline, oracle.run_driver(new_py, new_dir, seed, ncases, modules, sandbox=sandbox)).to_dict()
    r.vulns_old, r.vulns_new = osv_count(r.old_packages), osv_count(r.new_packages)
    if r.vulns_old is None:
        r.notes.append("Vulnerability lookup (OSV.dev) was unreachable; counts omitted.")
    if write_kiro:
        write_pack(new_dir, r, baseline)
    (work / "RECEIPT.md").write_text(r.to_markdown())
    (work / "RECEIPT.json").write_text(r.to_json())
    r.notes.append(f"Revived tree: {new_dir}")
    return r
