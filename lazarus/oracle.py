"""Differential behavior oracle: run the same generated calls in the OLD and NEW environments and diff."""
from __future__ import annotations
import json
import math
import re
import subprocess
import tempfile
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from .sandbox import SandboxError
from .docker_runner import DockerError, run_container

MARK = "@@LAZARUS@@"

# Runs INSIDE the target environment (stdlib only). Deterministic for a given seed.
DRIVER = r'''
import sys, os, json, math, random, inspect, importlib, signal, re, tempfile, io, contextlib, socket, copy, warnings, enum, ast, typing
warnings.simplefilter("ignore")
root, seed, ncases = sys.argv[1], sys.argv[2], int(sys.argv[3])
arguments = sys.argv[4:]
probe_file = None
if "--probe-file" in arguments:
    probe_index = arguments.index("--probe-file")
    probe_file = arguments[probe_index + 1]
    arguments = arguments[:probe_index] + arguments[probe_index + 2:]
explicit = arguments
manual_probes = {}
if probe_file:
    with open(probe_file, encoding="utf-8") as stream:
        for line in stream:
            if line.strip():
                item = json.loads(line)
                manual_probes.setdefault(item["target"], []).append(item)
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
HAS_ALARM = hasattr(signal, "SIGALRM")
if HAS_ALARM:
    signal.signal(signal.SIGALRM, _alarm)

def norm(o, d=0):
    if d > 6:
        return "<deep>"
    if o is None or isinstance(o, (bool, int)):
        return o
    if isinstance(o, str):
        return o[:500]
    if isinstance(o, float):
        if math.isnan(o): return {"__lazarus_type__": "float", "value": "nan"}
        if math.isinf(o): return {"__lazarus_type__": "float", "value": "inf" if o > 0 else "-inf"}
        return o
    if isinstance(o, list):
        return [norm(x, d + 1) for x in o[:200]]
    if isinstance(o, tuple):
        return {"__lazarus_type__": "tuple", "items": [norm(x, d + 1) for x in o[:200]]}
    if isinstance(o, (set, frozenset)):
        return {"__lazarus_type__": "set" if isinstance(o, set) else "frozenset",
                "items": sorted([norm(x, d + 1) for x in list(o)[:200]], key=lambda v: json.dumps(v, sort_keys=True, default=str))}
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
def pool(h, n, annotation=None):
    h, n = (h or "").lower(), n.lower()
    if annotation is not None:
        try:
            if isinstance(annotation, type) and issubclass(annotation, enum.Enum):
                return list(annotation)
        except TypeError:
            pass
        if "literal[" in h:
            try:
                return [ast.literal_eval(x.strip()) for x in h.split("[", 1)[1].rsplit("]", 1)[0].split(",")]
            except (ValueError, SyntaxError):
                pass
        if "union[" in h or "optional[" in h or " | " in h:
            values = []
            for part in re.split(r"[,|]", h.replace("union[", "").replace("optional[", "")):
                values.extend(pool(part, n))
            return values + [None]
    if "bool" in h: return [True, False]
    if "bytes" in h: return [b"", b"a", b"hello world", bytes(range(4))]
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
coverage = {"modules_discovered": [], "functions_discovered": [], "functions_tested": [], "skipped": []}
for name in (explicit or discover()):
    coverage["modules_discovered"].append(name)
    try:
        mod = importlib.import_module(name)
    except BaseException as e:
        results["<import> " + name] = [{"case_id": "import", "args": "", "out": {"exc": type(e).__name__, "message": str(e)[:200]}}]
        continue
    results["<import> " + name] = [{"case_id": "import", "args": "", "out": {"ok": True}}]
    for fname, fn in sorted(vars(mod).items()):
        if fname.startswith("_") or not inspect.isfunction(fn) or fn.__module__ != mod.__name__:
            continue
        coverage["functions_discovered"].append(name + "." + fname)
        if DENY & set(fname.lower().split("_")):
            continue
        try:
            ps = [p for p in inspect.signature(fn).parameters.values() if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD, p.KEYWORD_ONLY)]
        except (ValueError, TypeError):
            continue
        if len(ps) > 4:
            coverage["skipped"].append({"target": name + "." + fname, "reason": "too_many_parameters"})
            continue
        target = name + "." + fname
        rng = random.Random(seed + ":" + target)
        cases = []
        inputs = manual_probes.get(target)
        if inputs is None:
            inputs = []
            for _ in range(ncases):
                args, kwargs = [], {}
                for p in ps:
                    if p.default is not p.empty and p.kind != p.POSITIONAL_ONLY and rng.random() < 0.5:
                        continue
                    pl = pool(str(p.annotation) if p.annotation is not p.empty else None, p.name, p.annotation if p.annotation is not p.empty else None)
                    v = copy.deepcopy(pl[rng.randrange(len(pl))])
                    if p.kind == p.POSITIONAL_ONLY:
                        args.append(v)
                    else:
                        kwargs[p.name] = v
                inputs.append({"case_id": str(len(inputs)), "args": args, "kwargs": kwargs})
        for item in inputs:
            args = item.get("args", [])
            kwargs = item.get("kwargs", {})
            aj = json.dumps(norm([args, kwargs]), sort_keys=True, default=str)
            if HAS_ALARM:
                signal.alarm(2)
            try:
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    r = fn(*args, **kwargs)
                out = {"ok": norm(r)}
            except _T:
                out = {"error": "TIMEOUT"}
            except (Exception, SystemExit) as e:
                message = re.sub(r"[A-Za-z]:\\[^\n]*|/[^\n ]+", "<path>", str(e))[:200]
                out = {"exc": type(e).__name__, "message": message}
            finally:
                if HAS_ALARM:
                    signal.alarm(0)
            cases.append({"case_id": str(item.get("case_id", len(cases))), "args": aj, "out": out})
        results[target] = cases
        coverage["functions_tested"].append(name + "." + fname)
results["__lazarus_meta__"] = {"coverage": coverage, "seed": seed, "ncases": ncases}
print("@@LAZARUS@@" + json.dumps(results, default=str))
'''


def run_driver(py, root, seed: int = 1, ncases: int = 12, modules=(), timeout: int = 300, sandbox="process", docker_environment=None, probe_file=None) -> dict:
    """Execute the driver in env `py` against source tree `root`. Returns {func: [case,...]}."""
    if sandbox == "docker":
        if docker_environment is None:
            raise SandboxError("Docker execution requires a DockerEnvironment; refusing unsafe fallback")
        with tempfile.TemporaryDirectory(prefix="lz_docker_driver_") as driver_dir:
            driver = Path(driver_dir) / "driver.py"
            driver.write_text(DRIVER)
            command = ["python", "/opt/lazarus/driver.py", "/workspace", str(seed), str(ncases)]
            mounts = []
            if probe_file:
                command += ["--probe-file", "/input/probes.jsonl"]
                mounts.append((probe_file, "/input/probes.jsonl"))
            command += list(modules)
            result = run_container(docker_environment, Path(root), command, timeout, driver, mounts)
        if result.returncode:
            raise DockerError(f"Docker probe execution failed: {result.stderr[-800:]}")
        output = result.stdout
        for line in reversed(output.splitlines()):
            if line.startswith(MARK):
                return json.loads(line[len(MARK):])
        raise DockerError("Docker driver produced no valid result")
    if sandbox != "process":
        raise SandboxError(f"unknown sandbox mode: {sandbox}")
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "lz_driver.py"
        f.write_text(DRIVER)
        command = [str(py), str(f), str(root), str(seed), str(ncases)]
        if probe_file:
            command += ["--probe-file", str(Path(probe_file).resolve())]
        command += list(modules)
        p = subprocess.run(command,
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
    discovered_functions: int = 0
    tested_functions: int = 0
    coverage: dict = field(default_factory=dict)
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
            "discovered_functions": self.discovered_functions,
            "tested_functions": self.tested_functions,
            "coverage": self.coverage,
            "score": self.score,
            "kinds": self.kinds(),
            "mismatches": self.mismatches[:50],
        }


def _case_id(case, index):
    return str(case.get("case_id", index))


def _case_map(cases):
    mapped, invalid = {}, []
    for index, case in enumerate(cases or []):
        if not isinstance(case, dict) or "args" not in case or "out" not in case:
            invalid.append((str(index), "malformed_case"))
            continue
        case_id = _case_id(case, index)
        if case_id in mapped:
            invalid.append((case_id, "duplicate_case_id"))
            continue
        mapped[case_id] = case
    return mapped, invalid


def _is_import_failure(out):
    return isinstance(out, dict) and (out.get("error") == "IMPORT_ERROR" or "exc" in out)


def _outcome(old, new, config):
    if old.get("error") or new.get("error"):
        if old.get("error") == new.get("error") == "TIMEOUT":
            return "EXECUTION_ERROR", {"error": "TIMEOUT"}
        return "EXECUTION_ERROR", {}
    if "ok" in old and "ok" in new:
        return _compare_value(old["ok"], new["ok"], config)
    if "exc" in old and "exc" in new:
        return ("EXACT_MATCH", {}) if old.get("exc") == new.get("exc") else ("EXCEPTION_MISMATCH", {})
    return "EXECUTION_ERROR", {}


@dataclass(frozen=True)
class CompareConfig:
    rel_tol: float = 1e-9
    abs_tol: float = 1e-9
    strict: bool = False


def _compare_value(old, new, config: CompareConfig, path=""):
    if isinstance(old, bool) or isinstance(new, bool):
        return ("EXACT_MATCH", {}) if isinstance(old, bool) and isinstance(new, bool) and old is new else ("VALUE_MISMATCH", {"path": path})
    if type(old) is not type(new):
        return "VALUE_MISMATCH", {"path": path, "old_type": type(old).__name__, "new_type": type(new).__name__}
    if isinstance(old, int):
        return ("EXACT_MATCH", {}) if old == new else ("VALUE_MISMATCH", {"path": path})
    if isinstance(old, float):
        if math.isnan(old) or math.isnan(new):
            return ("EXACT_MATCH", {"path": path}) if math.isnan(old) and math.isnan(new) else ("VALUE_MISMATCH", {"path": path})
        if math.isinf(old) or math.isinf(new):
            return ("EXACT_MATCH", {"path": path}) if old == new else ("VALUE_MISMATCH", {"path": path})
        if old == new and math.copysign(1.0, old) == math.copysign(1.0, new):
            return "EXACT_MATCH", {}
        absolute = abs(old - new)
        relative = absolute / max(abs(old), abs(new), 1e-300)
        if math.isclose(old, new, rel_tol=config.rel_tol, abs_tol=config.abs_tol):
            return ("VALUE_MISMATCH", {"absolute": absolute, "relative": relative}) if config.strict else ("NEAR_MATCH", {"absolute": absolute, "relative": relative})
        return "VALUE_MISMATCH", {"absolute": absolute, "relative": relative}
    if isinstance(old, (str, bytes, type(None))):
        return ("EXACT_MATCH", {}) if old == new else ("VALUE_MISMATCH", {"path": path})
    if isinstance(old, (list, tuple)):
        if len(old) != len(new):
            return "VALUE_MISMATCH", {"path": path, "old_length": len(old), "new_length": len(new)}
        statuses = [_compare_value(a, b, config, f"{path}[{i}]") for i, (a, b) in enumerate(zip(old, new))]
        if any(status == "VALUE_MISMATCH" for status, _ in statuses):
            return "VALUE_MISMATCH", {"path": path}
        if any(status == "NEAR_MATCH" for status, _ in statuses):
            return "NEAR_MATCH", {"path": path}
        return "EXACT_MATCH", {}
    if isinstance(old, dict):
        if old.keys() != new.keys():
            return "VALUE_MISMATCH", {"path": path}
        statuses = [_compare_value(old[k], new[k], config, f"{path}.{k}") for k in old]
        if any(status == "VALUE_MISMATCH" for status, _ in statuses):
            return "VALUE_MISMATCH", {"path": path}
        if any(status == "NEAR_MATCH" for status, _ in statuses):
            return "NEAR_MATCH", {"path": path}
        return "EXACT_MATCH", {}
    if isinstance(old, set):
        if old == new:
            return "EXACT_MATCH", {}
        return "VALUE_MISMATCH", {"path": path}
    return ("EXACT_MATCH", {}) if old == new else ("VALUE_MISMATCH", {"path": path})


def diff(old: dict, new: dict, config: CompareConfig | None = None) -> Behavior:
    """Compare complete function and case sets without silently dropping results."""
    b = Behavior()
    config = config or CompareConfig()
    b.discovered_functions = len(set(old) | set(new))
    for key in sorted(set(old) | set(new)):
        if key == "__lazarus_meta__":
            old_meta = old.get(key, {})
            new_meta = new.get(key, {})
            b.coverage = {"old": old_meta.get("coverage", {}), "new": new_meta.get("coverage", {}),
                          "seed": old_meta.get("seed"), "ncases": old_meta.get("ncases")}
            continue
        o, n = old.get(key), new.get(key)
        if key.startswith("<import>"):
            if o is None and n is not None:
                kind = "new_import_error"
            elif n is None and o is not None:
                kind = "fixed"
            else:
                kind = None
            old_out = o and o[0].get("out", {})
            new_out = n and n[0].get("out", {})
            if _is_import_failure(old_out) and _is_import_failure(new_out):
                b.invalid += 1
                b.mismatches.append({"func": key, "args": "", "kind": "IMPORT_FAILURE", "old": old_out, "new": new_out})
            elif kind:
                b.compared += 1
                b.different += 1
                b.mismatches.append({"func": key, "args": "", "kind": kind, "old": old_out, "new": new_out})
            else:
                b.compared += 1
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

        old_cases, old_invalid = _case_map(o)
        new_cases, new_invalid = _case_map(n)
        for case_id, reason in old_invalid + new_invalid:
            b.invalid += 1
            b.mismatches.append({"func": key, "case_id": case_id, "args": "", "kind": "INVALID_CASE", "reason": reason})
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
            status, detail = _outcome(ro, rn, config)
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
                b.mismatches.append({"func": key, "case_id": case_id, "args": co["args"][:200], "kind": status, "detail": detail, "old": ro, "new": rn})
        if old_cases and new_cases:
            b.tested_functions += 1
    return b
