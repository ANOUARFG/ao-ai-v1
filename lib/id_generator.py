from __future__ import annotations

import itertools


_counters: dict[str, itertools.count] = {}


def next_id(prefix: str) -> str:
    counter = _counters.setdefault(prefix, itertools.count(1))
    return f"{prefix}_{next(counter)}"