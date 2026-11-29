# Lazarus: 15-Day Plan (Nov 19 to Dec 2)

Deadline Dec 4, 2:00 PM PT (about 3:30 AM IST Dec 5; verify on Devpost). **We submit Dec 2.** Dec 3 and 4 are buffer only. Assumed capacity: about 4 hours a day each. Roles: **A = engine** (core, adapter, diff), **B = Kiro, interfaces, content** (CLI polish, MCP, viewer, video).

## 1. Day by day
| Day | A (engine) | B (Kiro, interfaces, content) | Gate / output |
|---|---|---|---|
| Thu Nov 19 | Repo skeleton, `core/models`, `store` | Install uv and Kiro; import steering; create the three main specs in Kiro; decide D-1 | P0 done |
| Fri Nov 20 | Python env builder; discover + probes (A/B) | `demo/deadlib` and `demo/driftlib`; port codemods | |
| Sat Nov 21 | Diff, verdict, receipt | Typer CLI (scan, baseline, verify); choose benchmark repos (D-2) | |
| Sun Nov 22 | `revive` integration; Hypothesis P1-P8 | Record a backup screen capture of the demo | **P1 core demo** |
| Mon Nov 23 | Run `census` on 8 to 10 real repos | Tests/doctests as probe sources | |
| Tue Nov 24 | Fix top failure causes; add rules from census | Failure taxonomy and reason codes | **Gate 0** |
| Wed Nov 25 | Counterexample loop | More rules; error messages | |
| Thu Nov 26 | MCP server | Playbook harness skeleton | |
| Fri Nov 27 | 5 repos end to end | Kiro calls MCP tools (record it); hooks | **Gate 1** |
| Sat Nov 28 | Benchmark arm 1 (agent alone) | Static viewer (3 states) | |
| Sun Nov 29 | Benchmark arm 2 (agent + Lazarus); held-out scoring | Viewer polish; README | **Gate 2** |
| Mon Nov 30 | Fresh-clone install test; bug fixes only | Write-up draft; video script | **Code freeze** |
| Tue Dec 1 | Final fixes | Video, blog, social post (`#KiroweenHackathon26`), student proofs | |
| Wed Dec 2 | Verify links, license, `.kiro/` | **Submit** | Done |

## 2. Gates (decisions, not suggestions)
| Gate | Pass | If it fails |
|---|---|---|
| G0 (Nov 24) real repos | At least 2 of 8 to 10 dormant repos revive to VERIFIED or VERIFIED_NEAR; at least 4 fail for mechanical reasons | Narrow the claim to what works; be honest in the pitch; still publish the table |
| G1 (Nov 27) | 5 repos run unattended and each produces a receipt (any verdict) | Cut features, fix reliability |
| G2 (Nov 29) | Benchmark table with failures shown | Shrink the claim; do not hide results |

## 3. Cut list (cut in this order if time runs short)
1. Dashboard becomes a printed markdown receipt only. 2. Mutation check. 3. Playbooks beyond `revive`. 4. Benchmark from 6 repos to 4. 5. MCP tools reduced to `scan_breakages` and `verify_behavior`. **Never cut:** the core loop, the demo, the video, the honest benchmark.

## 4. Kiro usage (judges score this directly)
- **Specs:** create one spec per component in Kiro from `IMPLEMENTATION.md` (oracle, codemods, receipt, MCP); let Kiro implement at least one task per spec; keep the history. Implement one feature both spec-driven and vibe-coded and compare time and bugs.
- **Steering:** keep `.kiro/steering/*`; add one rule written in response to a mistake Kiro made, with before and after.
- **Hooks:** run tests on save; a rule checklist hook for `codemods`. Log one regression a hook caught.
- **MCP:** register `lazarus` in Kiro; record Kiro calling `scan_breakages` and `verify_behavior`.
- **Property-based testing:** the Hypothesis suite in `IMPLEMENTATION.md` section 10.
- **Surfaces and extras:** use at least two Kiro surfaces and note the difference; custom agents or Powers only if available and genuinely useful.
- **Write-up:** facts from the repo plus the story of each of the above.

## 5. Benchmark: agent alone vs agent + Lazarus (the proof)
- **Repos:** 5 to 6 real dormant Python repos with tests or doctests, last commit at least 2 years ago, small, not GPU-bound. Owners pick by Nov 21; record in `benchmarks/repos.txt`. Never drop a repo for failing.
- **Arm 1 (agent alone):** Kiro with a fixed prompt: "Modernize this repo to run on Python 3.12 and make its tests pass." Record transcript and diff.
- **Arm 2 (agent + Lazarus):** same prompt, plus access to the MCP tools and a rule to call `verify_behavior` and fix reported regressions, max 3 rounds.
- **Metrics:** imports cleanly; own tests pass; **behavior preserved on held-out set B (%)**; regressions found; turns and time.
- **Fairness:** same agent, same prompt, same starting commit; each arm run twice; set B probes are never visible to either arm; report medians and every raw run.
- **Threats to validity (state them):** small N; Lazarus is both the aid and the judge, so also report the repos' own tests and a manual spot check of 10 probes; agent variance.
- **Publish:** a table (repo, fails on 3.12?, cause, arm 1 result, arm 2 result), plus 2 or 3 concrete regressions explained.

## 6. Demo storyboard (2:45, shown on the machine it was built on)
0:00 "This library last shipped in 2020. Watch it die on Python 3.12." 0:20 The problem: agents patch until tests pass, but did behavior survive? 0:40 `lazarus revive`: old world built, baseline recorded. 1:10 Red: probes fail, fixes applied. 1:35 Green: receipt opens. 1:50 The `sum` drift: same code, different behavior, flagged. 2:05 Inside Kiro: ask it to modernize a repo and call Lazarus through MCP. 2:25 Benchmark table, failures included. 2:40 Close: the verification layer under AI modernization; Python first, more languages next. No copyrighted music; public on YouTube.

## 7. Submission checklist
- [ ] Public GitHub repo; MIT license visible in the About box; `.kiro/` committed and not ignored
- [ ] README: install, 60-second demo, honest limits
- [ ] Working app or CLI and a public URL for the viewer (GitHub Pages)
- [ ] Video under 3 minutes, public on YouTube
- [ ] Kiro write-up covering section 4
- [ ] Category Resurrection; bonuses Student, Blog, Social, Demo
- [ ] Blog post on a third-party platform stating it is for Kiroween 2026
- [ ] Social post starting `#KiroweenHackathon26`; link added to the submission
- [ ] Student proofs for each member (LinkedIn, student email, year/degree, school; proof of enrollment may be requested)
- [ ] Fresh-clone test on a clean machine

## 8. Risks
| Risk | Mitigation |
|---|---|
| Real repos fail for deep reasons | Honest benchmark; narrative is "triage plus proof" |
| Old wheels or C extensions will not build | Mark UNVERIFIED with a reason code; never fake a pass |
| Executing untrusted code | Curated repos for demos; Docker option; state the limit |
| "Kiro or an agent can do this" | We are the verification layer agents call, with benchmark evidence |
| Coursework collides with the plan | Use the cut list in order; protect the video days |
| First Kiro project | Gate-driven scope; Kiro setup on day 1 |

## 9. Rhythm
15-minute daily sync: done, blocked, next gate. This file is the single checklist. Commit small and often; a visible history is part of the Kiro evidence. If a gate fails, change scope the same day.
