"""The Revival Receipt: the proof artifact."""
from __future__ import annotations
import json
from dataclasses import dataclass, field


SCHEMA_VERSION = 1
MIN_VERIFIED_CASES = 3


def verdict_details(b: dict) -> tuple[str, list[str]]:
    reasons = []
    if not b or b.get("compared", 0) < MIN_VERIFIED_CASES:
        return "UNVERIFIED", [f"fewer than {MIN_VERIFIED_CASES} valid comparisons"]
    if b.get("invalid"):
        reasons.append(f"{b['invalid']} invalid or drifted cases")
    if b.get("missing_functions"):
        reasons.append(f"{b['missing_functions']} functions missing in the new environment")
    if b.get("new_functions"):
        reasons.append(f"{b['new_functions']} functions only present in the new environment")
    coverage = b.get("coverage", {}).get("old", {})
    discovered = len(coverage.get("functions_discovered", []))
    tested = len(coverage.get("functions_tested", []))
    if discovered and tested / discovered < 0.5:
        return "UNVERIFIED", ["less than half of discovered functions were tested"]
    if b.get("different"):
        reasons.append(f"{b['different']} behavioral differences")
        return "FAILED", reasons
    if reasons:
        return "PARTIAL", reasons
    if b.get("near"):
        return "VERIFIED_NEAR", [f"{b['near']} near matches within configured float tolerance"]
    return "VERIFIED", ["all valid comparisons matched exactly"]


def verdict(b: dict) -> str:
    return verdict_details(b)[0]


@dataclass
class Receipt:
    repo: str
    as_of: str
    old_python: str
    new_python: str
    schema_version: int = SCHEMA_VERSION
    environment_confidence: str = "reconstructed"
    probe_config: dict = field(default_factory=dict)
    coverage: dict = field(default_factory=dict)
    source: dict = field(default_factory=dict)
    environments: dict = field(default_factory=dict)
    old_packages: dict = field(default_factory=dict)
    new_packages: dict = field(default_factory=dict)
    before: dict = field(default_factory=dict)   # behavior diff before codemods (the red state)
    after: dict = field(default_factory=dict)    # behavior diff after codemods (the green state)
    heldout: dict = field(default_factory=dict)
    counterexamples: list = field(default_factory=list)
    changes: list = field(default_factory=list)  # [{file, rule_id, line, before, after}]
    advice: list = field(default_factory=list)   # [{file, rule_id, line, message}]
    vulns_old: int | None = None
    vulns_new: int | None = None
    notes: list = field(default_factory=list)

    @property
    def verdict(self) -> str:
        return verdict(self.heldout or self.after)

    def to_dict(self) -> dict:
        d = self.__dict__.copy()
        d["verdict"] = self.verdict
        d["verdict_reasons"] = verdict_details(self.heldout or self.after)[1]
        d["counts"] = self._counts(self.heldout or self.after)
        d["coverage"] = self.coverage
        d["source"] = self.source
        d["environments"] = self.environments
        return d

    @staticmethod
    def _counts(b: dict) -> dict:
        return {key: b.get(key, 0) for key in (
            "compared", "exact", "near", "different", "invalid", "input_drift",
            "execution_errors", "missing_functions", "new_functions"
        )}

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2, default=str)

    def to_markdown(self) -> str:
        b, a = self.before, self.after
        scored = self.heldout or a
        fmt = lambda x: "n/a" if x is None else x
        o = [f"# Revival Receipt: {self.repo}", "", f"**Verdict: {self.verdict}**  (behavior match after revival: {fmt(a.get('score'))}%)", "",
             "| | Old world | New world |", "|---|---|---|",
             f"| Python | {self.old_python} | {self.new_python} |",
             f"| Packages as of | {self.as_of} | today |",
             f"| Environment confidence | {self.environment_confidence} | {self.environment_confidence} |",
             f"| Known vulnerabilities | {fmt(self.vulns_old)} | {fmt(self.vulns_new)} |", "",
             "## Behavior lock (old code in old world = ground truth)",
             f"- Before revival: {fmt(b.get('score'))}% match ({b.get('compared', 0)} valid calls, {b.get('exact', 0)} exact, {b.get('near', 0)} near, {b.get('different', 0)} different)",
             f"- After revival:  {fmt(a.get('score'))}% match ({a.get('compared', 0)} valid calls, {a.get('exact', 0)} exact, {a.get('near', 0)} near, {a.get('different', 0)} different)",
             f"- Invalid/input drift: {a.get('invalid', 0)}; missing functions: {a.get('missing_functions', 0)}; new functions: {a.get('new_functions', 0)}",
             f"- Held-out score: {fmt(scored.get('score'))}% match ({scored.get('compared', 0)} valid calls)",
             f"- Verdict basis: {', '.join(verdict_details(scored)[1])}"]
        if self.coverage:
            o += [f"- Coverage: {self.coverage}"]
        if self.source:
            o += [f"- Source provenance: {self.source}"]
        if self.environments:
            o += [f"- Environment provenance: {self.environments}"]
        if self.counterexamples:
            o += ["", "## Minimized counterexamples"]
            o += [f"- `{x['func']}`: `{x['minimized']}` ({x['kind']})" for x in self.counterexamples]
        if a.get("mismatches"):
            o += ["", "### Remaining mismatches (first 10)"]
            o += [f"- `{m['func']}` {m['kind']}: old={m['old']} new={m['new']}" for m in a["mismatches"][:10]]
        o += ["", f"## Automatic fixes applied ({len(self.changes)})"]
        o += [f"- `{c['file']}:{c['line']}` {c['rule_id']}: `{c['before']}` -> `{c['after']}`" for c in self.changes[:40]] or ["- none"]
        o += ["", f"## Needs a human ({len(self.advice)})"]
        o += [f"- `{x['file']}:{x['line']}` {x['rule_id']}: {x['message']}" for x in self.advice[:40]] or ["- none"]
        if self.notes:
            o += ["", "## Notes"] + [f"- {n}" for n in self.notes]
        o += ["", "_Behavior is compared on generated inputs only. This is evidence, not a formal proof._"]
        return "\n".join(o) + "\n"
