"""Deterministic, AST-guided modernization rules. Pure functions; idempotent by design.

Edits are exact source spans from the AST, so strings and comments are never touched.
"""
from __future__ import annotations
import ast
from dataclasses import dataclass
from pathlib import Path

RULE_DOCS = {
    "LZ-NP-ALIAS": "Removed NumPy aliases (np.float, np.int, np.product, np.float_ ...) -> builtins / current names.",
    "LZ-COLL-ABC": "collections.Mapping etc. were removed in Python 3.10 -> collections.abc.",
    "LZ-COLL-IMPORT": "'from collections import Mapping' -> 'from collections.abc import Mapping'.",
    "LZ-STD-RENAME": "Removed stdlib names (time.clock, inspect.getargspec, base64.encodestring ...).",
    "LZ-UT-ALIAS": "Deprecated unittest aliases removed in 3.12 (assertEquals, assertRaisesRegexp ...).",
    "LZ-REMOVED-MODULE": "Import of a stdlib module removed in 3.12/3.13 (distutils, imp, asyncore ...). Manual fix needed.",
    "LZ-SYNTAX": "File does not parse; skipped.",
}

NUMPY = {"float": "float", "int": "int", "bool": "bool", "object": "object", "str": "str", "complex": "complex",
         "float_": "{a}.float64", "complex_": "{a}.complex128", "NaN": "{a}.nan", "Inf": "{a}.inf",
         "infty": "{a}.inf", "PINF": "{a}.inf", "product": "{a}.prod", "cumproduct": "{a}.cumprod",
         "alltrue": "{a}.all", "sometrue": "{a}.any"}
ABC = {"Mapping", "MutableMapping", "Sequence", "MutableSequence", "Set", "MutableSet", "Iterable", "Iterator",
       "Callable", "Hashable", "Sized", "Container", "Generator", "KeysView", "ValuesView", "ItemsView",
       "MappingView", "Awaitable", "Coroutine"}
STD = {("time", "clock"): "perf_counter", ("inspect", "getargspec"): "getfullargspec",
       ("base64", "encodestring"): "encodebytes", ("base64", "decodestring"): "decodebytes"}
UT = {"assertEquals": "assertEqual", "assertNotEquals": "assertNotEqual", "assert_": "assertTrue",
      "assertRaisesRegexp": "assertRaisesRegex", "assertRegexpMatches": "assertRegex",
      "assertNotRegexpMatches": "assertNotRegex", "failUnless": "assertTrue"}
REMOVED = {"distutils": "removed in 3.12: use setuptools/packaging", "imp": "removed in 3.12: use importlib",
           "pkg_resources": "deprecated: use importlib.metadata / importlib.resources",
           "asyncore": "removed in 3.12: use asyncio", "asynchat": "removed in 3.12: use asyncio",
           "smtpd": "removed in 3.12: use aiosmtpd"}


@dataclass
class Change:
    rule_id: str
    line: int
    before: str
    after: str


@dataclass
class Advice:
    rule_id: str
    line: int
    message: str


def _char_col(lines, lineno, byte_col):
    return len(lines[lineno - 1].encode("utf-8")[:byte_col].decode("utf-8", "ignore"))


def modernize_source(src: str):
    """Return (new_source, changes, advice)."""
    try:
        tree = ast.parse(src)
    except (SyntaxError, ValueError) as e:
        return src, [], [Advice("LZ-SYNTAX", getattr(e, "lineno", 0) or 0, "file does not parse")]
    lines = src.split("\n")
    names = {"numpy": set(), "collections": set(), "time": set(), "inspect": set(), "base64": set()}
    abc_imported, coll_stmt = False, None
    advice = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                if a.name in names:
                    names[a.name].add(a.asname or a.name)
                    if a.name == "collections" and coll_stmt is None:
                        coll_stmt = n
                if a.name == "collections.abc":
                    abc_imported = True
                root = a.name.split(".")[0]
                if root in REMOVED:
                    advice.append(Advice("LZ-REMOVED-MODULE", n.lineno, f"import {a.name}: {REMOVED[root]}"))
        elif isinstance(n, ast.ImportFrom) and n.module and n.level == 0:
            root = n.module.split(".")[0]
            if root in REMOVED:
                advice.append(Advice("LZ-REMOVED-MODULE", n.lineno, f"from {n.module}: {REMOVED[root]}"))
    edits = []  # (lineno, col, end_lineno, end_col, text, Change)
    need_abc = False

    def seg(n):
        return lines[n.lineno - 1][_char_col(lines, n.lineno, n.col_offset):_char_col(lines, n.end_lineno, n.end_col_offset)]

    def add(n, text, rule):
        if n.lineno != n.end_lineno:
            return False
        c1, c2 = _char_col(lines, n.lineno, n.col_offset), _char_col(lines, n.end_lineno, n.end_col_offset)
        edits.append((n.lineno, c1, n.end_lineno, c2, text, Change(rule, n.lineno, seg(n), text)))
        return True

    coll_ok = coll_stmt is not None and not lines[coll_stmt.lineno - 1][:coll_stmt.col_offset].strip() \
        and coll_stmt.lineno == coll_stmt.end_lineno
    for n in ast.walk(tree):
        if isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Load) and isinstance(n.value, ast.Name):
            v = n.value.id
            if v in names["numpy"] and n.attr in NUMPY:
                add(n, NUMPY[n.attr].format(a=v), "LZ-NP-ALIAS")
            elif v in names["collections"] and n.attr in ABC and (abc_imported or coll_ok):
                if add(n, f"{v}.abc.{n.attr}", "LZ-COLL-ABC"):
                    need_abc = True
            elif v == "self" and n.attr in UT:
                add(n, f"self.{UT[n.attr]}", "LZ-UT-ALIAS")
            else:
                for mod, new in ((m, nw) for (m, a), nw in STD.items() if a == n.attr):
                    if v in names[mod]:
                        add(n, f"{v}.{new}", "LZ-STD-RENAME")
        elif isinstance(n, ast.ImportFrom) and n.module == "collections" and n.level == 0 and n.lineno == n.end_lineno:
            moved = [a for a in n.names if a.name in ABC]
            if moved and not any(a.name == "*" for a in n.names):
                keep = [a for a in n.names if a.name not in ABC]
                fmt = lambda al: ", ".join(a.name + (f" as {a.asname}" if a.asname else "") for a in al)
                indent = lines[n.lineno - 1][:_char_col(lines, n.lineno, n.col_offset)]
                if indent.strip():
                    continue
                text = f"from collections.abc import {fmt(moved)}"
                if keep:
                    text += f"\n{indent}from collections import {fmt(keep)}"
                add(n, text, "LZ-COLL-IMPORT")
    if need_abc and not abc_imported and coll_ok:
        indent = lines[coll_stmt.lineno - 1][:coll_stmt.col_offset]
        add(coll_stmt, seg(coll_stmt) + f"\n{indent}import collections.abc", "LZ-COLL-ABC")
    edits.sort(key=lambda e: (e[0], e[1]), reverse=True)
    for ln, c1, _, c2, text, _c in edits:
        lines[ln - 1] = lines[ln - 1][:c1] + text + lines[ln - 1][c2:]
    changes = sorted((e[5] for e in edits), key=lambda c: c.line)
    return "\n".join(lines), changes, sorted(advice, key=lambda a: a.line)


SKIP = {".git", ".venv", "venv", "env", "node_modules", "__pycache__", "build", "dist", ".tox"}


def modernize_dir(root, write: bool = True):
    """Apply rules to every .py file under root. Returns (changes_by_file, advice_by_file)."""
    root = Path(root)
    ch, adv = {}, {}
    for p in sorted(root.rglob("*.py")):
        if any(part in SKIP or part.endswith(".egg-info") for part in p.relative_to(root).parts):
            continue
        try:
            src = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        new, c, a = modernize_source(src)
        rel = p.relative_to(root).as_posix()
        if c:
            ch[rel] = c
            if write and new != src:
                p.write_text(new, encoding="utf-8")
        if a:
            adv[rel] = a
    return ch, adv
