"""Known-vulnerability counts via the free OSV.dev API (best effort; returns None when offline)."""
from __future__ import annotations
import json
import urllib.request


def osv_count(pkgs: dict):
    """pkgs: {name: version}. Returns total vulnerability ids found, or None on failure."""
    if not pkgs:
        return 0
    body = {"queries": [{"package": {"name": n, "ecosystem": "PyPI"}, "version": v} for n, v in pkgs.items()]}
    req = urllib.request.Request("https://api.osv.dev/v1/querybatch", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            res = json.load(r)
        return sum(len(x.get("vulns", [])) for x in res.get("results", []))
    except Exception:
        return None
