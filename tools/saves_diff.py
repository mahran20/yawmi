#!/usr/bin/env python3
"""What an old save had that is gone or different in a new one. Added fields are fine. `saves_diff.py OLD.json NEW.json` prints it."""
import json
import sys


OWN = {".meta.lastPing"}      # the app's own note of the last day it was opened, not something of the user's


def lost(old, new, path=""):
    if path in OWN:
        return []
    if isinstance(old, dict) and isinstance(new, dict):
        return [x for k, v in old.items() for x in (lost(v, new[k], f"{path}.{k}") if k in new else [f"{path}.{k} is gone"])]
    if isinstance(old, list) and isinstance(new, list) and len(old) == len(new):
        return [x for i, v in enumerate(old) for x in lost(v, new[i], f"{path}[{i}]")]
    return [] if old == new else [f"{path}: {old!r} became {new!r}"]


if __name__ == "__main__":
    out = lost(*(json.load(open(f, encoding="utf-8")) for f in sys.argv[1:3]))
    print("\n".join(out[:20]) or "nothing lost")
    sys.exit(bool(out))
