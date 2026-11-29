"""The Revival Receipt: the proof artifact."""
from __future__ import annotations
import json
from dataclasses import dataclass, field


def verdict(b: dict) -> str:
    if not b or not b.get("compared"):
        return "UNVERIFIED"
    s = b["score"]
    return "REVIVED" if s == 100 else "PARTIAL" if s >= 80 else "FAILED"


@dataclass
class Receipt:
    repo: str
    as_of: str
    old_python: str
    new_python: str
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
        return d

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2, default=str)

    def to_markdown(self) -> str:
        b, a = self.before, self.after
        fmt = lambda x: "n/a" if x is None else x
        o = [f"# Revival Receipt: {self.repo}", "", f"**Verdict: {self.verdict}**  (behavior match after revival: {fmt(a.get('score'))}%)", "",
             "| | Old world | New world |", "|---|---|---|",
             f"| Python | {self.old_python} | {self.new_python} |",
             f"| Packages as of | {self.as_of} | today |",
             f"| Known vulnerabilities | {fmt(self.vulns_old)} | {fmt(self.vulns_new)} |", "",
             "## Behavior lock (old code in old world = ground truth)",
             f"- Before revival: {fmt(b.get('score'))}% match ({b.get('compared', 0)} calls compared, mismatch kinds: {b.get('kinds', {})})",
             f"- After revival:  {fmt(a.get('score'))}% match ({a.get('compared', 0)} calls compared, mismatch kinds: {a.get('kinds', {})})"]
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
