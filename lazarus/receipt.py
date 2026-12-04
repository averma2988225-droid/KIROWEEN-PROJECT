"""The Revival Receipt: the proof artifact."""
from __future__ import annotations
import json
from dataclasses import dataclass, field


SCHEMA_VERSION = 1
MIN_VERIFIED_CASES = 3


def verdict(b: dict) -> str:
    if not b or b.get("compared", 0) < MIN_VERIFIED_CASES:
        return "UNVERIFIED"
    if b.get("invalid") or b.get("missing_functions") or b.get("new_functions"):
        return "UNVERIFIED"
    if b.get("different"):
        return "FAILED"
    return "VERIFIED_NEAR" if b.get("near") else "VERIFIED"


@dataclass
class Receipt:
    repo: str
    as_of: str
    old_python: str
    new_python: str
    schema_version: int = SCHEMA_VERSION
    environment_confidence: str = "reconstructed"
    old_packages: dict = field(default_factory=dict)
    new_packages: dict = field(default_factory=dict)
    before: dict = field(default_factory=dict)   # behavior diff before codemods (the red state)
    after: dict = field(default_factory=dict)    # behavior diff after codemods (the green state)
    changes: list = field(default_factory=list)  # [{file, rule_id, line, before, after}]
    advice: list = field(default_factory=list)   # [{file, rule_id, line, message}]
    vulns_old: int | None = None
    vulns_new: int | None = None
    notes: list = field(default_factory=list)

    @property
    def verdict(self) -> str:
        return verdict(self.after)

    def to_dict(self) -> dict:
        d = self.__dict__.copy()
        d["verdict"] = self.verdict
        d["counts"] = self._counts(self.after)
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
             f"- Invalid/input drift: {a.get('invalid', 0)}; missing functions: {a.get('missing_functions', 0)}; new functions: {a.get('new_functions', 0)}"]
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
