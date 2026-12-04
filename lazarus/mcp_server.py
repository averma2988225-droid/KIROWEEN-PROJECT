"""MCP server: gives Kiro (or any agent) a behavior-equivalence verifier. python -m lazarus.mcp_server"""
from mcp.server.fastmcp import FastMCP

from .codemods import RULE_DOCS, modernize_dir
from .pipeline import revive

mcp = FastMCP("lazarus")


@mcp.tool()
def scan_breakages(path: str = ".") -> str:
    """Fast scan: list code that breaks on modern Python and which fixes Lazarus can apply automatically."""
    ch, adv = modernize_dir(path, write=False)
    lines = [f"{f}:{c.line} {c.rule_id}: {c.before} -> {c.after}" for f, cs in ch.items() for c in cs]
    lines += [f"{f}:{a.line} {a.rule_id}: {a.message} [manual]" for f, As in adv.items() for a in As]
    return "\n".join(lines) or "No known breakages found."


@mcp.tool()
def revive_repo(target: str, old_python: str = "3.8", new_python: str = "3.12", as_of: str = "", packages: list[str] = [], sandbox: str = "docker") -> str:
    """Revive a repo and verify behavior against its original-era environment. Returns the Revival Receipt (markdown)."""
    return revive(target, old_python, new_python, as_of or None, packages, log=lambda *_: None, sandbox=sandbox).to_markdown()


@mcp.tool()
def explain_rule(rule_id: str) -> str:
    """Explain a Lazarus rule id such as LZ-NP-ALIAS."""
    return RULE_DOCS.get(rule_id.upper(), "Unknown rule. Known: " + ", ".join(sorted(RULE_DOCS)))


if __name__ == "__main__":
    mcp.run()
