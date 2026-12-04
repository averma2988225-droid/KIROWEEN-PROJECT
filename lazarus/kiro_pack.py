"""Write a starter .kiro/ pack into the revived repo, with EARS specs drawn from recorded behavior."""
from __future__ import annotations
import json
from pathlib import Path


def write_pack(root, receipt, baseline: dict, max_specs: int = 15) -> list:
    root = Path(root)
    steer, spec = root / ".kiro" / "steering", root / ".kiro" / "specs" / "behavior-lock"
    steer.mkdir(parents=True, exist_ok=True)
    spec.mkdir(parents=True, exist_ok=True)
    mods = sorted({k.rsplit(".", 1)[0] for k in baseline if not k.startswith("<import>")})
    (steer / "product.md").write_text(
        f"---\ninclusion: always\n---\n# Product\nRevived with Lazarus. Behavior was recorded under Python {receipt.old_python} "
        f"(packages as of {receipt.as_of}) and verified on Python {receipt.new_python}.\nRule: never change recorded behavior without updating the behavior-lock spec.\n")
    (steer / "tech.md").write_text(
        f"---\ninclusion: always\n---\n# Tech\n- Target: Python {receipt.new_python}.\n- Packages (new): {', '.join(f'{k}=={v}' for k, v in list(receipt.new_packages.items())[:12]) or 'see requirements'}\n- Verify changes by re-running Lazarus against the baseline.\n")
    (steer / "structure.md").write_text(f"---\ninclusion: always\n---\n# Structure\nModules covered by the behavior lock: {', '.join(mods) or 'none found'}.\n")
    lines = ["# Requirements: Behavior lock", "", "## Requirement 1: Preserve recorded behavior",
             "**User Story:** As a maintainer, I want revived functions to keep their original behavior, so that downstream users are not broken.", "", "#### Acceptance Criteria"]
    n = 0
    for fn, cases in baseline.items():
        if fn.startswith("<import>"):
            continue
        case_list = cases.values() if isinstance(cases, dict) else cases
        for c in case_list:
            if isinstance(c, dict) and "out" in c and "ok" in c["out"] and n < max_specs:
                n += 1
                lines.append(f"{n}. WHEN `{fn}` is called with `{c['args'][:80]}` THEN the system SHALL return `{json.dumps(c['out']['ok'])[:80]}`.")
                break
    (spec / "requirements.md").write_text("\n".join(lines) + "\n")
    (spec / "design.md").write_text("# Design: Behavior lock\n\nRecorded by Lazarus's differential oracle in the original-era environment.\n\n## Correctness Properties\n- Property 1: For every recorded input, the revived function returns the recorded output (within float tolerance) or raises the same exception type.\n")
    (spec / "tasks.md").write_text("# Tasks\n\n- [ ] 1. Convert recorded cases into a pytest/Hypothesis suite\n  - _Requirements: 1.1_\n- [ ] 2. Add CI that re-runs Lazarus on dependency updates\n  - _Requirements: 1.1_\n")
    return [str(p.relative_to(root)) for p in (root / ".kiro").rglob("*") if p.is_file()]
