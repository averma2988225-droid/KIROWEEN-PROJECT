"""Differential behavior oracle: run the same generated calls in the OLD and NEW environments and diff."""
from __future__ import annotations
import json
import math
import subprocess
import tempfile
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from .sandbox import SandboxError

MARK = "@@LAZARUS@@"

# Runs INSIDE the target environment (stdlib only). Deterministic for a given seed.
DRIVER = r'''
import sys, os, json, random, inspect, importlib, signal, re, tempfile, io, contextlib, socket, copy, warnings
warnings.simplefilter("ignore")
root, seed, ncases = sys.argv[1], sys.argv[2], int(sys.argv[3])
explicit = sys.argv[4:]
for p in (root, os.path.join(root, "src")):
    if os.path.isdir(p):
        sys.path.insert(0, p)
os.chdir(tempfile.mkdtemp(prefix="lz_"))

def _blocked(*a, **k):
    raise OSError("network blocked by lazarus")
socket.socket.connect = _blocked

DENY = set("delete remove unlink rmtree write save dump open send post put run exec system kill shutdown download upload install connect serve main input sleep wait login mail fetch request".split())
SKIP_DIRS = {"tests","test","docs","doc","examples","example","build","dist","venv","env","node_modules","benchmarks","scripts","demo"}

class _T(Exception):
    pass
def _alarm(*a):
    raise _T()
signal.signal(signal.SIGALRM, _alarm)

def norm(o, d=0):
    if d > 6:
        return "<deep>"
    if o is None or isinstance(o, (bool, int)):
        return o
    if isinstance(o, str):
        return o[:500]
    if isinstance(o, float):
        if o != o: return "nan"
        if o == float("inf"): return "inf"
        if o == float("-inf"): return "-inf"
        return o
    if isinstance(o, (list, tuple)):
        return [norm(x, d + 1) for x in list(o)[:200]]
    if isinstance(o, (set, frozenset)):
        return sorted([norm(x, d + 1) for x in list(o)[:200]], key=lambda v: json.dumps(v, sort_keys=True, default=str))
    if isinstance(o, dict):
        return {str(k): norm(v, d + 1) for k, v in sorted(o.items(), key=lambda kv: str(kv[0]))[:200]}
    for attr in ("tolist", "item"):
        if hasattr(o, attr):
            try:
                return norm(getattr(o, attr)(), d + 1)
            except Exception:
                pass
    return "<" + type(o).__name__ + ">"

MIXED = [0, 1, -1, 2, 3.5, "abc", "", [1, 2, 3], [], {"a": 1}, None, True]
def pool(h, n):
    h, n = (h or "").lower(), n.lower()
    if "bool" in h: return [True, False]
    if "str" in h: return ["", "a", "Hello World", "abc123", "  x "]
    if "list" in h or "sequence" in h or "iterable" in h or n in ("xs","values","items","data","arr","seq","nums","numbers"):
        return [[], [1, 2, 3], [3.5, -1.0, 2.0], [0], [5, 5, 5], ["a", "b"]]
    if "dict" in h or "mapping" in h: return [{}, {"a": 1}, {"x": [1, 2]}]
    if "float" in h: return [0.0, 1.5, -2.25, 3.14159, 1000.0]
    if "int" in h: return [0, 1, -1, 2, 7, 100]
    return MIXED

def discover():
    names = []
    bases = [root] + ([os.path.join(root, "src")] if os.path.isdir(os.path.join(root, "src")) else [])
    for base in bases:
        for dp, dns, fns in os.walk(base):
            dns[:] = sorted(d for d in dns if not d.startswith((".", "_")) and d.lower() not in SKIP_DIRS and not d.endswith(".egg-info"))
            rel = os.path.relpath(dp, base)
            parts = [] if rel == "." else rel.split(os.sep)
            if parts and not os.path.isfile(os.path.join(dp, "__init__.py")):
                dns[:] = []
                continue
            for fn in sorted(fns):
                if not fn.endswith(".py") or fn.startswith("test_") or fn in ("setup.py", "conftest.py"):
                    continue
                stem = fn[:-3]
                if stem == "__init__":
                    if parts: names.append(".".join(parts))
                else:
                    names.append(".".join(parts + [stem]))
    return sorted(set(names))

results = {}
for name in (explicit or discover()):
    try:
        mod = importlib.import_module(name)
    except BaseException as e:
        results["<import> " + name] = [{"args": "", "out": {"exc": type(e).__name__}}]
        continue
    for fname, fn in sorted(vars(mod).items()):
        if fname.startswith("_") or not inspect.isfunction(fn) or fn.__module__ != mod.__name__:
            continue
        if DENY & set(fname.lower().split("_")):
            continue
        try:
            ps = [p for p in inspect.signature(fn).parameters.values() if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD, p.KEYWORD_ONLY)]
        except (ValueError, TypeError):
            continue
        if len(ps) > 4:
            continue
        rng = random.Random(seed + ":" + name + "." + fname)
        cases = []
        for _ in range(ncases):
            args, kwargs = [], {}
            for p in ps:
                if p.default is not p.empty and p.kind != p.POSITIONAL_ONLY and rng.random() < 0.5:
                    continue
                pl = pool(str(p.annotation) if p.annotation is not p.empty else None, p.name)
                v = copy.deepcopy(pl[rng.randrange(len(pl))])
                if p.kind == p.POSITIONAL_ONLY:
                    args.append(v)
                else:
                    kwargs[p.name] = v
            aj = json.dumps(norm([args, kwargs]), sort_keys=True, default=str)
            signal.alarm(2)
            try:
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    r = fn(*args, **kwargs)
                out = {"ok": norm(r)}
            except (Exception, SystemExit) as e:
                out = {"exc": type(e).__name__}
            finally:
                signal.alarm(0)
            cases.append({"case_id": str(len(cases)), "args": aj, "out": out})
        results[name + "." + fname] = cases
print("@@LAZARUS@@" + json.dumps(results, default=str))
'''


def run_driver(py, root, seed: int = 1, ncases: int = 12, modules=(), timeout: int = 300, sandbox="process") -> dict:
    """Execute the driver in env `py` against source tree `root`. Returns {func: [case,...]}."""
    if sandbox == "docker":
        raise SandboxError("Docker execution is not available for host-created virtual environments; refusing unsafe fallback")
    if sandbox != "process":
        raise SandboxError(f"unknown sandbox mode: {sandbox}")
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "lz_driver.py"
        f.write_text(DRIVER)
        p = subprocess.run([str(py), str(f), str(root), str(seed), str(ncases), *modules],
                           capture_output=True, text=True, timeout=timeout)
    for ln in reversed(p.stdout.splitlines()):
        if ln.startswith(MARK):
            return json.loads(ln[len(MARK):])
    raise RuntimeError("driver produced no result: " + (p.stderr.strip()[-400:] or "empty output"))


def _eq(a, b) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b if isinstance(a, bool) and isinstance(b, bool) else False
    if isinstance(a, int) and isinstance(b, int):
        return a == b  # integers are compared exactly; tolerance applies only to floats
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_eq(a[k], b[k]) for k in a)
    return a == b


@dataclass
class Behavior:
    compared: int = 0
    equal: int = 0
    exact: int = 0
    near: int = 0
    different: int = 0
    input_drift: int = 0
    invalid: int = 0
    execution_errors: int = 0
    missing_functions: int = 0
    new_functions: int = 0
    mismatches: list = field(default_factory=list)

    @property
    def score(self):
        return round(100 * self.equal / self.compared, 1) if self.compared else None

    def kinds(self) -> dict:
        return dict(Counter(m["kind"] for m in self.mismatches))

    def to_dict(self) -> dict:
        return {
            "compared": self.compared,
            "equal": self.equal,
            "exact": self.exact,
            "near": self.near,
            "different": self.different,
            "input_drift": self.input_drift,
            "invalid": self.invalid,
            "execution_errors": self.execution_errors,
            "missing_functions": self.missing_functions,
            "new_functions": self.new_functions,
            "score": self.score,
            "kinds": self.kinds(),
            "mismatches": self.mismatches[:50],
        }


def _case_id(case, index):
    return str(case.get("case_id", index))


def _outcome(old, new):
    if "ok" in old and "ok" in new:
        if _eq(old["ok"], new["ok"]):
            return "EXACT_MATCH" if old["ok"] == new["ok"] else "NEAR_MATCH"
        return "VALUE_MISMATCH"
    if "exc" in old and "exc" in new:
        return "EXACT_MATCH" if old == new else "EXCEPTION_MISMATCH"
    return "EXECUTION_ERROR"


def diff(old: dict, new: dict) -> Behavior:
    """Compare complete function and case sets without silently dropping results."""
    b = Behavior()
    for key in sorted(set(old) | set(new)):
        o, n = old.get(key), new.get(key)
        if key.startswith("<import>"):
            if o is None and n is not None:
                kind = "new_import_error"
            elif n is None and o is not None:
                kind = "fixed"
            else:
                kind = None
            b.compared += 1
            if kind:
                b.different += 1
                b.mismatches.append({"func": key, "args": "", "kind": kind, "old": o and o[0]["out"], "new": n and n[0]["out"]})
            else:
                b.exact += 1
                b.equal += 1
            continue
        if o is None:
            b.new_functions += 1
            b.different += 1
            b.mismatches.append({"func": key, "args": "", "kind": "new_function", "old": "absent", "new": "present"})
            continue
        if n is None:
            b.missing_functions += 1
            b.different += 1
            b.mismatches.append({"func": key, "args": "", "kind": "missing_in_new", "old": "present", "new": "absent"})
            continue

        old_cases = {_case_id(case, i): case for i, case in enumerate(o)}
        new_cases = {_case_id(case, i): case for i, case in enumerate(n)}
        for case_id in sorted(set(old_cases) | set(new_cases)):
            co, cn = old_cases.get(case_id), new_cases.get(case_id)
            if co is None or cn is None:
                b.invalid += 1
                b.input_drift += 1
                b.mismatches.append({"func": key, "case_id": case_id, "args": "", "kind": "INVALID_CASE", "old": co, "new": cn})
                continue
            if co["args"] != cn["args"]:
                b.invalid += 1
                b.input_drift += 1
                b.mismatches.append({"func": key, "case_id": case_id, "args": co["args"][:200], "kind": "INPUT_DRIFT", "old": co["args"], "new": cn["args"]})
                continue
            b.compared += 1
            ro, rn = co["out"], cn["out"]
            status = _outcome(ro, rn)
            if status == "EXACT_MATCH":
                b.exact += 1
                b.equal += 1
            elif status == "NEAR_MATCH":
                b.near += 1
                b.equal += 1
            else:
                b.different += 1
                if status == "EXECUTION_ERROR":
                    b.execution_errors += 1
                b.mismatches.append({"func": key, "case_id": case_id, "args": co["args"][:200], "kind": status, "old": ro, "new": rn})
    return b
