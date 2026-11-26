#!/usr/bin/env python3
"""Validate AVPL data files against the repo JSON Schemas.

Compatibility wrapper. The implementation moved to `avpl/validate.py` in the
Phase 1 MVP so the library and `avpl validate-data` share one validator.
Run as before: `python tools/validate_data.py [--root PATH] [--json]`.
Exit codes: 0 = all files valid, 3 = data or schema error, 2 = usage.
"""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from avpl.validate import *  # noqa: E402,F401,F403
from avpl.validate import (  # noqa: E402,F401
    SchemaError,
    check_duplicate_ids,
    check_vocab_refs,
    check_prompt_limits,
    find_repo_root,
    format_text,
    iter_data_targets,
    load_json,
    load_prompt_limit_families,
    load_toml,
    main,
    resolve_ref,
    run,
    validate,
)

if __name__ == "__main__":
    sys.exit(main())
