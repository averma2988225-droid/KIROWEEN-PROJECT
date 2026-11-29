# Lazarus roadmap: from prototype to submission

**One line:** Lazarus brings dead Python code back to life and proves nothing broke.
**Targets:** Resurrection category + Student Resurrection + Blog / Social / Demo bonuses. Overall top-3 is a stretch goal. Startup prize only if you genuinely run a startup.
**Deadline:** Dec 4, 2026, 2:00 PM PT (about 3:30 AM IST on Dec 5; verify on Devpost). **Plan to submit by Dec 2.**

## 0. Where you are now
| Built and tested | Not built yet |
|---|---|
| Time-machine environments, differential oracle, 5 codemod rule families (about 45 patterns), Revival Receipt, `.kiro` pack generator, CLI, MCP server, demo dead library, 20 passing tests (unit + Hypothesis) | Class/method coverage, benchmark on real repos, haunted receipt UI, GitHub Action, video, write-up, blog |

The demo library is a toy. **Everything real starts with Gate 0.**

## 1. Gates (hard decisions, not suggestions)
| Gate | When | Test | Pass | Fail |
|---|---|---|---|---|
| **G0 Reality** | Nov 11 | `lazarus census` on 12 dormant repos (see section 5) | At least 4 of 12 fail for mechanical reasons AND `revive` reaches 100% match on at least 2 | Fewer than 2 revive: narrow to a smaller verified set and be honest, or pivot to FaxGhost |
| **G1 Engine** | Nov 19 | `revive` runs unattended on 6 repos without crashing | 5 of 6 produce a receipt (any verdict) | Cut scope: drop new features, fix reliability |
| **G2 Benchmark** | Nov 28 | 10 to 15 repos run | A results table exists, with failures shown | Do not hide failures; shrink the claim |
| **G3 Freeze** | Nov 29 | Code freeze | Only bug fixes after this | Video and write-up are the priority now |

## 2. Schedule (two people: A = engine, B = Kiro, UI, content)
**Phase 0, Nov 8 to 11: reality check (both).** Collect 12 repos, run census, hand-fix 3 to learn the real breakage patterns. Output: `benchmarks/census.md`, a list of the top failure causes.

**Phase 1, Nov 12 to 19: engine.**
- A: class/method discovery; use the repo's own doctests as extra inputs; handle `setup.py`/`pyproject` installs; add 10 rules driven by census results; timeouts and crash isolation.
- B: set up Kiro IDE on this repo; **regenerate each spec in Kiro** (see section 6); first hook runs; connect the MCP server inside Kiro.
- Done when: G1 passes.

**Phase 2, Nov 20 to 24: Kiro depth and trust.**
- A: test-gated AI fixer for leftovers (AI proposes, the oracle accepts or rejects); Hypothesis properties on every rule.
- B: Kiro workflow demo: Kiro calls `revive_repo` and `verify` through MCP; steering rules tuned; custom agent and/or Power if available to you; GitHub Action that posts a receipt on PRs.

**Phase 3, Nov 25 to 28: proof and polish.**
- A: run the full benchmark; write `benchmarks/RESULTS.md` with the honest table.
- B: haunted receipt UI (3 states: sealed coffin = diagnosis, red = old vs new run, risen = green receipt); "Lazarus-verified" badge; README polish.
- Done when: G2 passes.

**Phase 4, Nov 29 to Dec 1: ship.** B: video (under 3 min), write-up, blog, social post (`#KiroweenHackathon26`). A: fresh-clone install test on a clean machine, bug fixes only. Both: student proofs (LinkedIn, student email, year/degree, school; enrollment proof may be requested).

**Dec 2: submit.** Dec 3 to 4: buffer only.

## 3. Maximize each judging criterion
| Criterion | What judges must see | Your proof |
|---|---|---|
| Potential impact | A real problem, a real audience | Benchmark table; 3 short quotes from real developers (interviews) |
| Technological implementation (Kiro) | Deep, varied Kiro use with strategy | Section 6 evidence: specs, steering, hooks, MCP, PBT, comparison with vibe coding |
| Design | Complete, polished, intentional | Haunted receipt UI; consistent CLI output; clean README |
| Innovation | Not "AI upgrades your code" | Time-machine oracle: ground truth from the past, no tests needed |
| Presentation | End-to-end working demo, clear pitch | Storyboard below, rehearsed 5 times |

## 4. Demo storyboard (2:45)
- 0:00 Hook: "This library last shipped in 2020. Watch it die." Run on modern Python: crash.
- 0:20 Problem: abandoned code blocks upgrades; AI edits are unverifiable.
- 0:40 Lazarus run: old world built live (Python 3.8, 2020 packages), baseline recorded.
- 1:10 Red: 0% match. Then fixes applied: list of changes.
- 1:35 Green: 100% match; open the Revival Receipt.
- 1:55 Inside Kiro: ask Kiro to revive a repo through the MCP tool; show `.kiro` pack.
- 2:15 Benchmark table: "X of 12 real repos revived; Y failed, here is why."
- 2:35 Close: why it matters, how to use it.
Rules: show it on the machine it was built for; no copyrighted music; upload public to YouTube.

## 5. Benchmark repos (you must choose; I deliberately did not invent a list)
Criteria: pure-Python or light deps; has a test suite; last commit at least 2 years ago; fewer than 5,000 lines; not GPU-bound. GitHub search to start: `language:python pushed:<2022-01-01 stars:50..2000 size:<3000` then open the candidates and check for `tests/`. Record each in `benchmarks/repos.txt` (one URL per line, `#` comments allowed) and run `python -m lazarus census benchmarks/repos.txt`. Include at least 2 research/paper repos and 2 libraries. **Never drop a repo because it failed.**
Table to publish: repo | fails on 3.12? | cause | auto-fixed | match after | verdict.

## 6. Kiro usage playbook (what judges score; do these for real)
1. **Specs:** Rebuild each of the three specs in Kiro's spec flow (requirements, design, tasks) and let Kiro implement at least one task per spec. Keep the chat/commit history. Write what spec-driven did better than vibe coding for the same feature (try one feature both ways and compare time and bugs).
2. **Steering:** Keep the five steering files; add one that was a response to Kiro making a mistake. Record the before/after.
3. **Hooks:** Run the two hooks; log one case where a hook caught a real regression.
4. **MCP:** Register `lazarus` in Kiro; screen-record Kiro calling `scan_breakages` and `revive_repo`. Add one third-party MCP (for example a GitHub one) if useful and say what it enabled.
5. **Property-based testing:** Keep the Hypothesis suite; the integer-tolerance bug it caught is a real story ("the oracle was hiding large-integer changes"). Find one more.
6. **IDE vs CLI vs others:** Use at least two Kiro surfaces and note the difference. Create a custom agent or Power only if it genuinely helps.
7. **Write-up:** `python -m cryptkeeper writeup .` (from the Crypt-Keeper repo) drafts the facts; you add the story.

## 7. Submission checklist
- [ ] Public GitHub repo, MIT license visible in the About box, `.kiro/` committed (not in `.gitignore`)
- [ ] README with install and a 60-second demo; works from a fresh clone
- [ ] Working app or CLI plus a public URL for the receipt viewer (free: Streamlit Community Cloud or GitHub Pages)
- [ ] Video under 3 minutes, public on YouTube
- [ ] Kiro write-up covering each feature in section 6
- [ ] Category: Resurrection; bonuses: Student, Blog, Social, Demo. (Ghost of Kiroween Past only if you registered in 2025.)
- [ ] Blog post on a third-party platform that says it is part of Kiroween 2026
- [ ] Social post starting with `#KiroweenHackathon26`, link added to the submission
- [ ] Student proofs for every team member

## 8. Top risks and how to handle them
| Risk | Mitigation |
|---|---|
| Real repos fail for deep reasons | Pick the benchmark honestly; report failures; make the narrative "triage plus proof" |
| Old wheels or C extensions will not build in the old world | Record as UNVERIFIED with the reason; never fake a pass |
| Executing untrusted code | Demo only on curated repos; say so in the README; CI or container for anything else |
| "Kiro already does this" | Position as the verification layer Kiro calls (MCP), not an editor |
| First Kiro project, time pressure | Gate-driven scope; cut features before cutting the video |
| Free-tier AI limits | The core needs no AI; the AI fixer is optional and test-gated |

## 9. Operating rhythm
15-minute daily sync: what is done, what is blocked, which gate is next. One shared checklist (this file). Commit small and often with Kiro-related messages; a visible history is part of your evidence. If a gate fails, change scope the same day.
