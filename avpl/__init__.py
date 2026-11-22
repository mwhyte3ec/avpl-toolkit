"""AVPL (Audio Visual Prompting Language) library.

Phase 1 MVP: parse, lint, build, and explain AVPL documents, offline, with
the Python 3.12 standard library only. No network, no model calls, no billing;
cost is an estimate only.

    from avpl import api
    result = api.lint("examples/01-single-mover.avpl")
    print(result.to_json())

The CLI is `avpl` (or `python -m avpl`). See README.md, docs/MVP.md, docs/SPEC.md.
"""

__version__ = "0.1.0.dev1"

__all__ = ["__version__"]
