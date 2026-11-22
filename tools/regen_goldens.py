#!/usr/bin/env python3
"""Regenerate the lint, build, and explain goldens from the current implementation.

    python tools/regen_goldens.py          # rewrite goldens, list what changed
    python tools/regen_goldens.py --check  # exit 1 if any golden is out of date

Review every diff before committing: a golden change is a behavior change.
Offline: no network, no model calls, no billing.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from golden_support import all_cases, produce  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="do not write; exit 1 if anything differs")
    args = parser.parse_args(argv)
    changed = 0
    total = 0
    for kind, src, golden, kwargs in all_cases():
        total += 1
        data = produce(kind, src, kwargs)
        old = golden.read_bytes() if golden.is_file() else None
        rel = golden.relative_to(ROOT).as_posix()
        if old != data:
            changed += 1
            print(f"{'differs' if args.check else 'wrote'}: {rel}")
            if not args.check:
                golden.parent.mkdir(parents=True, exist_ok=True)
                golden.write_bytes(data)
    print(f"{total} golden(s), {changed} {'out of date' if args.check else 'updated'}")
    digest = hashlib.sha256()
    for _kind, _src, golden, _kw in all_cases():
        if golden.is_file():
            digest.update(golden.relative_to(ROOT).as_posix().encode() + b"\0" + golden.read_bytes())
    print(f"combined sha256: {digest.hexdigest()}")
    return 1 if (args.check and changed) else 0


if __name__ == "__main__":
    sys.exit(main())
