# 🪦 Lazarus

**Verify that modernized code still behaves like the old code.**
Lazarus records what old code does in its original-era environment, replays the same probes after modernization, and issues a Revival Receipt. Python first; language-neutral core.

![map](docs/project-map.svg)

| Read | For |
|---|---|
| [CONTEXT.md](CONTEXT.md) | Why, what, decisions (start here) |
| [ARCHITECTURE.md](ARCHITECTURE.md) | How the pieces fit |
| [IMPLEMENTATION.md](IMPLEMENTATION.md) | Exactly what to build |
| [PLAN.md](PLAN.md) | 15-day schedule, gates, benchmark, submission |

Status: Python-first verification prototype with tested oracle, receipt, fetch, and fail-closed Docker execution paths. Docker integration requires a running Docker daemon. Generated probes are evidence, not formal proof. See `TESTING.md` and `SECURITY.md` for limits. MIT licensed.
