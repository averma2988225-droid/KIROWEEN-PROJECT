"""Small deterministic counterexample minimizer for JSON-compatible probe inputs."""
from __future__ import annotations


def _simpler(value):
    if isinstance(value, bool):
        return [False] if value else []
    if isinstance(value, int) and not isinstance(value, bool):
        return [0, 1, -1] if value not in (0, 1, -1) else []
    if isinstance(value, float):
        return [0.0, 1.0, -1.0] if value not in (0.0, 1.0, -1.0) else []
    if isinstance(value, str):
        return ["", value[: len(value) // 2]] if value else []
    if isinstance(value, list):
        candidates = [[]] if value else []
        candidates += [value[: len(value) // 2]] if value else []
        for index, item in enumerate(value):
            for replacement in _simpler(item):
                candidate = list(value)
                candidate[index] = replacement
                candidates.append(candidate)
        return candidates
    if isinstance(value, tuple):
        return [tuple(candidate) for candidate in _simpler(list(value))]
    if isinstance(value, dict):
        candidates = [{}] if value else []
        for key, item in value.items():
            for replacement in _simpler(item):
                candidate = dict(value)
                candidate[key] = replacement
                candidates.append(candidate)
        return candidates
    return []


def minimize(value, still_fails):
    """Return the smallest value found while ``still_fails`` remains true."""
    current = value
    changed = True
    while changed:
        changed = False
        for candidate in _simpler(current):
            if candidate != current and still_fails(candidate):
                current = candidate
                changed = True
                break
    return current
