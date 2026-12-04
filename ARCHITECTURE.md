# Lazarus: Architecture

See `docs/project-map.svg` for the picture. This file explains it.

## Layers
```
 CALLERS      CLI (Typer)   |   MCP server   |   scripted agents (playbooks)   |   CI later
                 \              |                    /
 CORE         orchestrator -> baseline store -> differ -> verdict -> receipt
 (neutral)    counterexample minimization, held-out probe sets, mutation check (later)
                 |  Adapter protocol (build_env, discover, generate_probes, run_probes, modernize)
 ADAPTERS     python (MVP)   |   javascript/ts (later)   |   java (later)
                 |                          |
 WORLDS       OLD (py3.8 + pkgs as of date)   NEW (py3.12 + latest)
```
Rule: **core never imports an adapter**. Adapters are loaded by name. This is what makes "add a language later" real.

## Data flow for `lazarus revive PATH`
1. `scan`: adapter lists breakages statically (removed APIs, imports).
2. `build_env(old)`: Python and packages as of the repo's last-commit date.
3. `discover` + `generate_probes`: public functions, deterministic inputs, split into set A and set B.
4. `run_probes(old)` -> `baseline.jsonl`.
5. `modernize`: deterministic codemods write to a working copy (never the original).
6. `build_env(new)`, `run_probes(new)` -> `verify.jsonl`.
7. `diff`: classify each probe as exact, near, different, or input_drift.
8. Differences are classified and JSON-compatible set-A counterexamples are minimized and recorded.
9. An independent second seed is replayed as held-out set B, and the verdict is based on set B while set A remains diagnostic; `receipt.json` and `receipt.md` are written.

## Storage layout
```
.lazarus/runs/<run-id>/
  baseline.json       old-world observations
  verify_before.json  new-world observations before codemods
  verify_after.json   new-world observations after codemods
  verify_heldout.json new-world held-out observations
  drift.jsonl         one DriftRecord per non-exact probe
  receipt.json        machine-readable proof
  receipt.md          human-readable proof
  trace.jsonl         steps taken (agents and orchestrator)
  work/               modified copy of the source tree
```
Run ids are timestamp plus short hash. Nothing outside `.lazarus/` is written unless the user passes `--apply`.

## Trust boundaries
- Running a repo executes its code. Remote targets require Docker; the Docker runner uses a read-only source mount, no network, non-root execution, dropped capabilities, resource limits, and cleanup. Trusted local fixtures may explicitly use process mode. Docker integration is fail-closed when the daemon is unavailable.
- AI output is never trusted; the current pipeline has no AI patch-generation path.
- Receipts always list limits (skipped functions, input drift, near-equal counts).

## Environment caching
Environments are keyed by (python version, as-of date, dependency hash) and reused across runs. Rebuilding on every run would dominate runtime.

## Failure taxonomy (never fake a pass)
`UNVERIFIED` carries a reason code: `ENV_OLD_FAILED`, `ENV_NEW_FAILED`, `NO_PUBLIC_FUNCTIONS`, `TOO_FEW_PROBES`, `BASELINE_CRASH`, `TIMEOUT`.

## Extension path
JavaScript/TypeScript adapter: `npm install --before=<date>` for the old dependency tree, a small Node driver, same JSONL contract. Java and legacy languages follow the same four-function contract. Core, storage, diff, receipt and MCP stay unchanged.

## Key trade-offs
- Generated probes find drift but cannot prove equivalence; we say so.
- Float tolerance trades noise for sensitivity; hence three buckets and a `--strict` flag.
- Python only in 15 days trades breadth for a demo that works; the adapter boundary keeps the door open.
