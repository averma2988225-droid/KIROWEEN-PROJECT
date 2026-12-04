# Lazarus: Implementation Spec

Build exactly this. Anything not listed here is out of scope until the owners add it. Context is in `CONTEXT.md`, structure in `ARCHITECTURE.md`, schedule in `PLAN.md`.

## 1. MVP scope
**In:** pure-Python functions as the probed surface; old/new environments via uv or Docker; deterministic AST codemods; explicit comparison statuses; coverage-aware Revival Receipt; CLI; MCP server; static receipt viewer. Held-out probe sets and automated counterexample shrinking remain planned until the pipeline stores and executes them independently.
**Out (for now):** classes and methods (add only if the real-repo census demands), C extensions, other languages, hosted service, user accounts, a full web app, AI patch generation beyond the optional gated hook, formal verification.

## 2. Interfaces

### CLI (`lazarus`, Typer)
| Command | Does | Exit codes |
|---|---|---|
| `scan PATH` | Static list of breakages and auto-fixable sites | 0 |
| `baseline PATH --as-of D --python V [--seed N --cases N]` | Build old world, record `baseline.jsonl` | 0 ok, 2 unverified |
| `verify PATH --baseline FILE [--python V --strict]` | Replay probes in the current/new world, diff, write receipt | 0 verified, 1 regression, 2 unverified |
| `revive PATH [--as-of D --old-python V --new-python V --rounds N]` | baseline + modernize + verify (+ loop) | same as verify |
| `receipt RUN_ID [--format md\|json]` | Print a stored receipt | 0 |
| `census FILE` | Run repos' own tests on modern Python; classify failures | 0 |
| `agent run PLAYBOOK PATH` | Execute a scripted playbook (no LLM) | follows steps |
| `mcp serve` | Start the MCP server | 0 |
`PATH` may be a local directory or a public GitHub URL. `--as-of` defaults to the last-commit date. Exit code 3 = usage or internal error.

### MCP tools (read-only ones are safe to auto-approve)
`scan_breakages(path)`, `record_baseline(path, as_of, python)`, `verify_behavior(path, baseline)`, `revive_repo(target, as_of, old_python, new_python)`, `explain_drift(run_id, probe_id)`, `get_receipt(run_id)`. All return compact JSON plus a short text summary.

### Adapter protocol (`core/adapter.py`)
```python
class Adapter(Protocol):
    name: str
    def scan(self, root: Path) -> list[Breakage]: ...
    def build_env(self, spec: EnvSpec) -> Env: ...          # spec: language version, as_of date, deps
    def discover(self, env: Env, root: Path) -> Surface: ... # callable targets + signatures
    def generate_probes(self, surface: Surface, seed: int, n: int, set_name: str) -> list[Probe]: ...
    def run_probes(self, env: Env, root: Path, probes: list[Probe]) -> list[Observation]: ...
    def modernize(self, root: Path, plan: Plan) -> list[Change]: ...
```

## 3. Data models (JSON; dataclasses in `core/models.py`)
```jsonc
// Probe
{"id":"p-3fa2","target":"deadlib.stats.mean_ratio","args":[[1,2,3]],"kwargs":{},"set":"A","seed":1}
// Observation (one line of baseline.jsonl / verify.jsonl)
{"probe":"p-3fa2","env":"old","status":"ok","value":2.0,"exc_type":null,"duration_ms":3}
// status: ok | exc | timeout | skipped
// Baseline header (first line of baseline.jsonl)
{"kind":"header","lazarus":"0.1","adapter":"python","python":"3.8.20","as_of":"2020-01-01",
 "packages":{"numpy":"1.18.0"},"root_hash":"sha256:...","seed":1,"created":"2026-11-20T10:00:00Z"}
// DriftRecord (drift.jsonl)
{"probe":"p-9c1d","target":"deadlib.stats.mean","class":"near","old":0.9999999999999999,"new":1.0,
 "detail":"float, relative diff 1.1e-16","set":"B"}
// Receipt (receipt.json)
{"verdict":"VERIFIED_NEAR","reason":null,
 "counts":{"probes":120,"exact":112,"near":8,"different":0,"input_drift":0,"skipped":4},
 "heldout":{"probes":60,"exact":55,"near":5,"different":0},
 "env":{"old":{"python":"3.8.20","as_of":"2020-01-01"},"new":{"python":"3.12.3"}},
 "changes":[{"file":"deadlib/stats.py","line":6,"rule":"LZ-NP-ALIAS","before":"np.float","after":"float"}],
 "advice":[], "counterexamples":[], "limits":["generated inputs only","4 functions skipped (side-effect names)"]}
```

## 4. Comparison semantics (the heart of the product)
- Values are normalized (numpy to Python, sets sorted, dict keys sorted, floats `nan`/`inf` tokenized, long strings truncated, unknown objects reduced to their type name).
- **exact:** equal after normalization. Integers compare exactly always.
- **near:** floats equal within relative 1e-9 but not bit-identical. Counted and **listed**; never silently merged into exact. `--strict` promotes near to different.
- **different:** values differ, one world raises and the other does not, or exception types differ.
- **input_drift:** the two worlds generated different inputs for the same probe id; excluded and reported.
- Exceptions compare by type name only (messages change between versions).
- **Verdicts** (computed on reported comparable probes): `VERIFIED` (different = 0, near = 0), `VERIFIED_NEAR` (different = 0, near > 0), `PARTIAL` (valid matches with limited evidence), `FAILED` (different > 0), `UNVERIFIED` (too few valid probes or an environment/baseline failure; always with reasons).
- Demo fact: the `sum([0.1]*10)` drift is `near` (relative diff ~1e-16): flagged by default, a regression under `--strict`.

## 5. Probe generation (Python adapter)
- Discover public module-level functions (not `_private`), at most 4 parameters, skip names containing side-effect tokens (`delete write save send run exec open fetch install ...`).
- Inputs come from type hints, defaults, parameter-name hints and a small mixed pool; a seeded RNG makes them reproducible. Sets A and B use different seeds.
- Extra probe sources (Phase 2): the repo's doctests and the arguments found in its own tests.
- Each call has a 2 s timeout, stdout/stderr captured, network blocked, temp working directory.

## 6. Counterexample loop
On `different` in set A: (1) shrink the failing input (Hypothesis-style shrinking toward the smallest reproducer), (2) add boundary neighbors (0, -1, empty, large) for that target, (3) re-run both worlds, (4) store the minimal counterexample in the receipt, (5) hand the failing target and counterexample to the repair step (deterministic rule first, optional gated AI hook second), (6) verify again; stop after `--rounds` (default 3). Only set B decides the verdict.

## 7. Codemods
AST-span edits (never regex over raw text), each rule idempotent and parse-safe, each requires its import to be present. Start families: removed NumPy aliases, `collections` ABCs, removed stdlib names, unittest aliases, removed-module advice. Add rules **only** from census findings. Optional later: wrap Ruff/pyupgrade as additional fix sources.

## 8. Scripted agents (no LLM, fixed path)
A playbook is a TOML file listing steps; the harness runs them in order and logs `trace.jsonl`. Agents: **Scout** (scan), **Recorder** (baseline), **Fixer** (codemods), **Verifier** (verify + loop), **Reporter** (receipt + pack). Stretch: **Adversary** (inject known mutations such as operator swaps and report the catch rate of the verifier; presented as a measured rate, not a staged bug).
```toml
name = "revive"
[[step]]  agent = "scout"     run = "scan {path}"
[[step]]  agent = "recorder"  run = "baseline {path}"
[[step]]  agent = "fixer"     run = "modernize {path}"
[[step]]  agent = "verifier"  run = "verify {path}"   on_fail = "loop"
[[step]]  agent = "reporter"  run = "receipt {run}"
```

## 9. Dashboard
One static `viewer/index.html` that loads `receipt.json` (file picker or `?run=` path) and renders three states: **diagnosis** (breakages), **red** (old vs new, before fixes), **green** (receipt). Haunted theme, readable contrast, no server, no build step. Hosted free on GitHub Pages.

## 10. Testing
- Unit tests per module. Fixtures: `demo/deadlib` (breaks on 3.12) and `demo/driftlib` (contains the `sum` drift).
- **Hypothesis properties:** P1 diff(R, R) is always perfect; P2 changing any recorded integer is always detected; P3 calls with different inputs are never compared; P4 codemods are idempotent; P5 codemod output always parses; P6 string literals are never edited; P7 a receipt with zero comparable probes is never VERIFIED; P8 verdict is monotonic in `different` count.
- End-to-end (needs uv and network): `revive demo/deadlib` goes red to green; `verify` flags the `sum` drift.
- Benchmark harness: see `PLAN.md` section 5.

## 11. Phases, tasks, acceptance
| Phase | Dates | Tasks | Acceptance |
|---|---|---|---|
| P0 Setup | Nov 19 | Repo from this kit; install uv and Kiro; import steering; decide D-1 | `pytest` runs (empty); Kiro opens the repo |
| **P1 Core demo** (smallest milestone) | Nov 20-22 | T1.1 models + store; T1.2 python env builder; T1.3 discover/probes (A/B); T1.4 diff + verdict; T1.5 codemods; T1.6 receipt; T1.7 CLI scan/baseline/verify/revive; T1.8 demo libs | `revive demo/deadlib` red to green with a receipt; `verify` flags the `sum` drift |
| P2 Real repos | Nov 23-26 | T2.1 census; T2.2 doctest/test probes; T2.3 counterexample loop; T2.4 failure taxonomy; T2.5 rules from census | **Gate 0** (Nov 24): at least 2 real repos revived, else narrow the claim |
| P3 MCP + agents | Nov 26-28 | T3.1 MCP server; T3.2 playbook harness; T3.3 Kiro hooks, steering, specs; T3.4 mutation check (stretch) | **Gate 1** (Nov 27): 5 repos end to end; Kiro calls the MCP tools |
| P4 Benchmark + viewer | Nov 28-30 | T4.1 agent vs agent+Lazarus; T4.2 static viewer; T4.3 README and badge | **Gate 2** (Nov 29): results table exists, failures included; freeze Nov 30 |
| P5 Ship | Dec 1-2 | Video, write-up, blog, social, student proofs, submit | Checklist in `PLAN.md` complete |

## 12. Definition of done (MVP)
Fresh clone installs in under 5 minutes; the demo runs from the README; receipts always state their limits; every claim in the video is backed by a stored run; `.kiro/` is committed with specs, steering, hooks and MCP config actually used while building.
