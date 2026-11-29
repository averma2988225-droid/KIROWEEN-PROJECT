# Lazarus: Context (read this first, 5 minutes)

![map](docs/project-map.svg)

## One line
Lazarus checks that modernized (or AI-edited) code still behaves exactly like the old code. It replays identical probes in the old environment and the new one, then issues a **Revival Receipt** as evidence.

## The problem, in plain words
- Old code stops running when Python and its libraries move on.
- An AI agent can patch it until "tests pass", but old code often has few or no tests, so nobody knows whether behavior silently changed.
- Real example (verified on this machine): `sum([0.1] * 10)` returns `0.9999999999999999` on Python 3.8 and `1.0` on Python 3.12. Same code, different behavior. No test would catch it; a probe replay does.

## What Lazarus is, and is not
| Is | Is not |
|---|---|
| A verification layer: record, change, replay, diff, receipt | A coding agent, or "AI that fixes old Python" |
| Python first, language-neutral core, adapters per language | A Python-only tool by design |
| CLI first, MCP second, static dashboard third | A formal proof system (we claim "same on generated inputs") |
| Usable under Kiro, Claude Code, Codex, Cursor | A replacement for Ruff, pyupgrade, OpenRewrite (we use or sit beside them) |

## Who it is for
- **Primary user:** a developer holding a dormant Python library or repo that blocks a Python upgrade and has few tests. Today they fork it, fix errors by hand, and hope.
- **Secondary:** anyone who asks an AI agent to modernize code and wants evidence instead of trust.
- **Hackathon audience:** Kiro judges. They score Kiro depth, impact, design, innovation and presentation.

## The loop
1. **Scan** for breakages. 2. **Baseline:** run the OLD code in its original-era world and record behavior. 3. **Modernize:** deterministic codemods first, AI only if verified. 4. **Replay** the same probes in the NEW world. 5. **Diff:** exact, near-equal (flagged), different. 6. **Receipt.** If something differs, a **counterexample loop** finds a minimal failing input and sends it back for repair.

## Glossary
- **Old world / New world:** the original-era environment (old Python, packages no newer than the last commit date) / today's environment.
- **Probe:** one generated call (function, inputs). **Observation:** what it returned or raised.
- **Baseline:** all observations recorded in the old world.
- **Drift:** a difference between old and new. Classes: `exact`, `near` (float within tolerance, flagged), `different`, `input_drift` (inputs differed, excluded).
- **Held-out probes:** set A guides repair; set B (different seeds) scores the result, so Lazarus never grades its own homework.
- **Adapter:** the per-language part (build environments, generate probes, run them, apply fixes).
- **Revival Receipt:** the proof artifact (verdict, counts, changes, limits).

## Hackathon facts
- Kiroween 2026 (Devpost). Category: **Resurrection**. Bonus targets: Student, Blog, Social, Demo.
- Deadline: Dec 4, 2026, 2:00 PM PT (about 3:30 AM IST on Dec 5; verify on Devpost). **Our submit date: Dec 2.**
- Team of two, first Kiro project, no hosting budget.
- Needs: public GitHub repo with visible open-source license and `.kiro/` committed (never in `.gitignore`), working app, demo video under 3 minutes on YouTube, written Kiro write-up.

## Stack
Python 3.11+, `ast` (LibCST later), pytest, Hypothesis, uv, Typer, JSON/JSONL storage, Python MCP SDK, Docker (optional sandbox). Zero paid services. No LLM is required for the core.

## Decisions (change one by editing this table)
| # | Decision | Status |
|---|---|---|
| D1 | Verification layer, not an agent | Locked |
| D2 | Python first; core and adapter split from day one | Locked |
| D3 | Deterministic codemods first; AI edits only if the oracle accepts | Locked |
| D4 | Three-bucket comparison (exact / near / different); near is never silently equal | Locked |
| D5 | JSONL run records under `.lazarus/runs/<id>/` | Locked |
| D6 | CLI first, MCP second, static dashboard third | Locked |
| D7 | Pre-built scripted agents with fixed playbooks, no API calls | Locked |
| D8 | Honest claims policy (below) | Locked |
| D9 | Sandbox: documented limits, optional Docker | Locked |
| D-1 | Reuse the earlier prototype as a seed, or write Phase 1 fresh | **OPEN** (recommend reuse) |
| D-2 | Benchmark repo list (5 to 6 real dormant repos) | **OPEN** (owners choose by Nov 21) |

## Claims policy
Say "behavior matched on N generated inputs", never "proved correct". Report skipped or unverified functions. A failed revival is a valid result and goes in the benchmark table. Never show illustrative numbers as results.

## Evidence already gathered (toy scale; treat as hints, not proof)
- `uv --exclude-newer` rebuilt an original-era environment (NumPy 1.18 on Python 3.8) and ran old code there.
- An earlier prototype took a toy dead library from 0% to 100% behavior match (48 generated calls, 6 automatic fixes).
- Hypothesis found a real bug in that prototype: a float tolerance hid large-integer changes.
- The 3.8 vs 3.12 `sum` drift above is real.
- `npm install --before=2020-01-01 lodash` resolved lodash 4.17.15 vs 4.18.1 today, so the time machine ports to JavaScript dependencies. Old Node runtimes and JS probes are untested.

## Known unknowns
How often real dormant repos revive; whether probe generation reaches enough of their behavior; how an agent behaves with and without Lazarus on real repos. The benchmark exists to answer these honestly.
