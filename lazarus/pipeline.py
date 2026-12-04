"""revive(): old world -> baseline; new world -> red; codemods -> green; receipt."""
from __future__ import annotations
import shutil
import subprocess
import tempfile
import hashlib
import json
from pathlib import Path

from . import envs, oracle
from .codemods import modernize_dir
from .docker_runner import managed_environment
from .fetch import fetch_repo
from .kiro_pack import write_pack
from .receipt import Receipt
from .shrink import minimize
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


def source_metadata(src: str, target: str) -> dict:
    root = Path(src)
    metadata_file = root / ".lazarus_meta.json"
    if metadata_file.exists():
        return json.loads(metadata_file.read_text())
    commit = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    return {"source": target, "commit_sha": commit or None,
            "tree_sha256": hashlib.sha256("\n".join(sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file())).encode()).hexdigest()}


def unpin(req_file: Path, out: Path) -> Path:
    """Copy requirements without discarding extras, markers, or installer intent."""
    lines = []
    for ln in req_file.read_text().splitlines():
        stripped = ln.strip()
        if stripped and not stripped.startswith("#"):
            lines.append(ln)
    out.write_text("\n".join(lines) + ("\n" if lines else ""))
    return out


def _partition_probe_file(probe_file, work):
    """Require explicit, disjoint A/B labels for manually supplied probes."""
    sets = {"A": [], "B": []}
    fingerprints = {"A": [], "B": []}
    seen_ids, seen_inputs = set(), set()
    for line_no, line in enumerate(Path(probe_file).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError as error:
            raise ValueError(f"invalid manual probe JSON on line {line_no}") from error
        target, case_id, set_name = item.get("target"), item.get("case_id"), item.get("set")
        if not target or case_id is None or set_name not in sets:
            raise ValueError("manual probes must include target, case_id, and set A or B")
        id_key = (target, str(case_id))
        if id_key in seen_ids:
            raise ValueError(f"manual probe appears more than once: {target}#{case_id}")
        seen_ids.add(id_key)
        normalized = json.dumps({"target": target, "args": item.get("args", []),
                                 "kwargs": item.get("kwargs", {})}, sort_keys=True, separators=(",", ":"))
        fingerprint = hashlib.sha256(normalized.encode()).hexdigest()
        if fingerprint in seen_inputs:
            raise ValueError(f"manual probes overlap by input: {target}#{case_id}")
        seen_inputs.add(fingerprint)
        sets[set_name].append(json.dumps(item))
        fingerprints[set_name].append(fingerprint)
    if not sets["A"] or not sets["B"]:
        raise ValueError("manual probe file must contain non-empty, disjoint sets A and B")
    paths = {}
    for set_name, lines in sets.items():
        path = Path(work) / f"probes_{set_name}.jsonl"
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        paths[set_name] = path
    return paths, {name: {"count": len(sets[name]), "fingerprints": fingerprints[name]} for name in sets}


def _run_pipeline(src, work, old_dir, new_dir, req, new_req, as_of, label, old_python, new_python,
                  old_runner, new_runner, old_packages, new_packages, seed, ncases, modules,
                  write_kiro, log, sandbox, probe_file=None, heldout_probe_file=None, probe_counts=None):
    log(f"[1/5] Building the old world: Python {old_python}, packages as of {as_of}")
    log(f"[2/5] Building the new world: Python {new_python}, latest packages")
    log("[3/5] Recording ground-truth behavior in the old world")
    baseline = oracle.run_driver(old_runner, old_dir, seed, ncases, modules, sandbox=sandbox,
                                 docker_environment=old_runner if sandbox == "docker" else None,
                                 probe_file=probe_file)
    heldout_baseline = oracle.run_driver(old_runner, old_dir, seed + 1, ncases, modules, sandbox=sandbox,
                                         docker_environment=old_runner if sandbox == "docker" else None,
                                         probe_file=heldout_probe_file or probe_file)
    (work / "baseline.json").write_text(json.dumps(baseline, indent=2, default=str))
    (work / "baseline_heldout.json").write_text(json.dumps(heldout_baseline, indent=2, default=str))
    r = Receipt(repo=label, as_of=as_of, old_python=old_python, new_python=new_python,
                old_packages=old_packages, new_packages=new_packages,
                probe_config={"set_a_seed": seed, "set_b_seed": seed + 1, "cases": ncases, "modules": list(modules),
                              "probe_sets": probe_counts or {"A": {"count": ncases}, "B": {"count": ncases}}})
    r.source = source_metadata(str(src), label)
    if sandbox == "docker":
        r.environments = {
            "old": {"method": "docker", "image": old_runner.image, "python": old_python, "as_of": as_of},
            "new": {"method": "docker", "image": new_runner.image, "python": new_python, "as_of": None},
        }
    else:
        r.environments = {
            "old": envs.metadata(old_runner, as_of=as_of),
            "new": envs.metadata(new_runner),
        }
    r.notes.append("Environment reconstruction: cutoff-resolved old world; preserved requirement intent for new world.")
    if not baseline:
        r.notes.append("No public functions were discovered; nothing could be verified.")
    log("[4/5] Running the same calls in the new world (before fixes)")
    verify_before = oracle.run_driver(new_runner, new_dir, seed, ncases, modules, sandbox=sandbox,
                                      docker_environment=new_runner if sandbox == "docker" else None,
                                      probe_file=probe_file)
    (work / "verify_before.json").write_text(json.dumps(verify_before, indent=2, default=str))
    r.before = oracle.diff(baseline, verify_before).to_dict()
    log("[5/5] Applying deterministic fixes and re-verifying")
    changes, advice = modernize_dir(new_dir)
    r.changes = [{"file": f, "rule_id": c.rule_id, "line": c.line, "before": c.before, "after": c.after} for f, cs in changes.items() for c in cs]
    r.advice = [{"file": f, "rule_id": a.rule_id, "line": a.line, "message": a.message} for f, As in advice.items() for a in As]
    verify_after = oracle.run_driver(new_runner, new_dir, seed, ncases, modules, sandbox=sandbox,
                                     docker_environment=new_runner if sandbox == "docker" else None,
                                     probe_file=probe_file)
    verify_heldout = oracle.run_driver(new_runner, new_dir, seed + 1, ncases, modules, sandbox=sandbox,
                                       docker_environment=new_runner if sandbox == "docker" else None,
                                       probe_file=heldout_probe_file or probe_file)
    (work / "verify_after.json").write_text(json.dumps(verify_after, indent=2, default=str))
    (work / "verify_heldout.json").write_text(json.dumps(verify_heldout, indent=2, default=str))
    r.after = oracle.diff(baseline, verify_after).to_dict()
    r.heldout = oracle.diff(heldout_baseline, verify_heldout).to_dict()
    for mismatch in r.after.get("mismatches", []):
        if mismatch.get("kind") not in {"VALUE_MISMATCH", "EXCEPTION_MISMATCH"}:
            continue
        try:
            encoded = json.loads(mismatch["args"])
            if not isinstance(encoded, list) or len(encoded) != 2:
                continue
            args, kwargs = encoded
            def still_fails(candidate):
                candidate_file = work / "counterexample.jsonl"
                candidate_file.write_text(json.dumps({"target": mismatch["func"], "case_id": "shrink",
                                                       "args": candidate, "kwargs": kwargs}) + "\n")
                left = oracle.run_driver(old_runner, old_dir, seed, 1, modules, sandbox=sandbox,
                                         docker_environment=old_runner if sandbox == "docker" else None,
                                         probe_file=candidate_file)
                right = oracle.run_driver(new_runner, new_dir, seed, 1, modules, sandbox=sandbox,
                                          docker_environment=new_runner if sandbox == "docker" else None,
                                          probe_file=candidate_file)
                return oracle.diff(left, right).different > 0
            minimized = minimize(args, still_fails)
            r.counterexamples.append({"func": mismatch["func"], "original": args,
                                      "minimized": minimized, "kind": mismatch["kind"],
                                      "seed": seed})
        except (KeyError, TypeError, ValueError, json.JSONDecodeError):
            continue
    r.coverage = r.after.get("coverage", {})
    r.vulns_old, r.vulns_new = osv_count(r.old_packages), osv_count(r.new_packages)
    if r.vulns_old is None:
        r.notes.append("Vulnerability lookup (OSV.dev) was unreachable; counts omitted.")
    if write_kiro:
        write_pack(new_dir, r, baseline)
    (work / "RECEIPT.md").write_text(r.to_markdown())
    (work / "RECEIPT.json").write_text(r.to_json())
    r.notes.append(f"Revived tree: {new_dir}")
    return r


def revive(target, old_python="3.8", new_python="3.12", as_of=None, packages=(), workdir=None,
           seed=1, ncases=12, modules=(), write_kiro=True, log=print, sandbox="process", probe_file=None) -> Receipt:
    validate(sandbox, remote=target.startswith(("http://", "https://", "github.com")))
    src, as_of, label = resolve(target, as_of)
    work = Path(workdir or tempfile.mkdtemp(prefix="lz_work_"))
    old_dir, new_dir = work / "old", work / "new"
    for d in (old_dir, new_dir):
        if d.exists():
            shutil.rmtree(d)
        shutil.copytree(src, d, ignore=IGNORE)
    req = old_dir / "requirements.txt"
    new_req = unpin(req, work / "req_new.txt") if req.exists() else None
    probe_a, probe_b, probe_counts = probe_file, probe_file, None
    if probe_file:
        partitioned, probe_counts = _partition_probe_file(probe_file, work)
        probe_a, probe_b = partitioned["A"], partitioned["B"]
    if sandbox == "docker":
        with managed_environment(old_python, req if req.exists() else None, packages, as_of) as old_env:
            with managed_environment(new_python, new_req, packages, None) as new_env:
                return _run_pipeline(src, work, old_dir, new_dir, req, new_req, as_of, label,
                                     old_python, new_python, old_env, new_env, {}, {}, seed, ncases,
                                     modules, write_kiro, log, sandbox, probe_a, probe_b, probe_counts)
    old_py = envs.make_env(work / "env_old", old_python, as_of, packages, req if req.exists() else None)
    new_py = envs.make_env(work / "env_new", new_python, None, packages, new_req)
    return _run_pipeline(src, work, old_dir, new_dir, req, new_req, as_of, label,
                         old_python, new_python, old_py, new_py, envs.freeze(old_py), envs.freeze(new_py),
                         seed, ncases, modules, write_kiro, log, sandbox, probe_a, probe_b, probe_counts)
