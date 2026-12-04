from __future__ import annotations
import argparse
import sys
from pathlib import Path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="lazarus", description="Revive dead Python code and prove behavior is unchanged.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan", help="fast: list what would break and what can be auto-fixed (no environments)")
    s.add_argument("path")
    r = sub.add_parser("revive", help="full pipeline with differential verification")
    r.add_argument("target", help="local path or public GitHub URL")
    r.add_argument("--old-python", default="3.8")
    r.add_argument("--new-python", default="3.12")
    r.add_argument("--as-of", help="YYYY-MM-DD; default: last commit date")
    r.add_argument("--packages", nargs="*", default=[])
    r.add_argument("--workdir")
    r.add_argument("--cases", type=int, default=12)
    r.add_argument("--json", action="store_true")
    r.add_argument("--sandbox", choices=("docker", "process"), default="process",
                   help="execution boundary; process is only for trusted local fixtures")
    r.add_argument("--probe-file", help="JSONL file with target, args, kwargs, and optional case_id")
    c = sub.add_parser("census", help="Experiment 1: run test suites of many repos on modern Python")
    c.add_argument("repos", help="file with one repo URL or path per line")
    c.add_argument("--out", default="benchmarks/census.md")
    a = ap.parse_args(argv)

    if a.cmd == "scan":
        from .codemods import modernize_dir
        ch, adv = modernize_dir(a.path, write=False)
        total = sum(len(v) for v in ch.values())
        print(f"{total} auto-fixable site(s), {sum(len(v) for v in adv.values())} need a human")
        for f, cs in ch.items():
            for x in cs:
                print(f"  {f}:{x.line} {x.rule_id}: {x.before} -> {x.after}")
        for f, As in adv.items():
            for x in As:
                print(f"  {f}:{x.line} {x.rule_id}: {x.message}  [manual]")
        return 0
    if a.cmd == "revive":
        from .pipeline import revive
        try:
            rec = revive(a.target, a.old_python, a.new_python, a.as_of, a.packages, a.workdir,
                         ncases=a.cases, sandbox=a.sandbox, probe_file=a.probe_file)
        except Exception as error:
            print(f"lazarus: {type(error).__name__}: {error}", file=sys.stderr)
            return 3
        print(rec.to_json() if a.json else rec.to_markdown())
        return 0 if rec.verdict in ("VERIFIED", "VERIFIED_NEAR", "PARTIAL") else 1
    if a.cmd == "census":
        from .census import census, to_markdown
        targets = [ln.strip() for ln in Path(a.repos).read_text().splitlines() if ln.strip() and not ln.startswith("#")]
        md = to_markdown(census(targets))
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(md)
        print(md)
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
