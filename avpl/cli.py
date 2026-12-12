"""`avpl` command-line interface. Non-interactive; JSON on stdout.

    avpl lint PATH     [options]   -> schemas/lint-result.schema.json
    avpl build PATH    [options]   -> schemas/build-result.schema.json
    avpl explain PATH  [options]   -> schemas/explain-result.schema.json
    avpl validate-data [--root PATH]    (alias: avpl validate)
    avpl list-profiles | list-vocab [--group G] | version

JSON is printed when stdout is not a TTY, or with --json. On a TTY without
--json a short human summary is printed instead (--text forces it).
Exit codes: 0 ok, 1 lint or parse errors, 2 usage, 3 data or schema error,
4 internal error. Offline: no network, no model calls, no billing.
"""

from __future__ import annotations

import argparse
import json
import sys
import traceback
from pathlib import Path
from typing import Any, Sequence

from . import __version__
from .errors import EXIT_INTERNAL, EXIT_USAGE, AvplError, Diagnostic, count

SCHEMA_VERSION = 1


class _ArgError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:  # type: ignore[override]
        raise _ArgError(message)


def _common(p: argparse.ArgumentParser, *, cost: bool = True) -> None:
    p.add_argument("path", help="AVPL document (.avpl), UTF-8")
    p.add_argument("--target", help="profile id; overrides the document TARGET")
    p.add_argument("--project", help="project sheet (TOML); default: the document's PROJECT / USE project=")
    p.add_argument("--config", help="config TOML; default: $AVPL_CONFIG or ./avpl.config.toml if present")
    p.add_argument("--language", default="en", help="output language (MVP: en only)")
    p.add_argument("--root", help="toolkit data root (schemas/, profiles/, vocab/); default: auto")
    p.add_argument("--warn-ratio", type=float, help="AVPL-L136 warning fraction of the cap (0-1)")
    p.add_argument("--prompt-max-chars", type=int, help="lower the prompt cap (never raise it)")
    p.add_argument("--hidden-word-check", choices=["warn", "error"], help="AVPL-L138 severity")
    p.add_argument("--mcrf-stage", choices=["composition", "refine"],
                   help="stills: emit the MCRF stage-one (composition) or stage-two (refine) variant")
    if cost:
        p.add_argument("--cap", type=float, help="cost cap in the profile currency (estimate only)")
        p.add_argument("--cost-cap-mode", choices=["stop", "warn"], help="default: config, else stop")
        p.add_argument("--allow-over-cap", action="store_true", help="downgrade an over-cap stop to a logged warning")
        p.add_argument("--approval-ref", help="recorded project-sheet approval id ([[approvals]], kind cost_cap)")
    p.add_argument("--source-name", help="name to report as 'source' (default: the path relative to the current directory)")
    _output(p)


def _output(p: argparse.ArgumentParser) -> None:
    g = p.add_mutually_exclusive_group()
    g.add_argument("--json", action="store_true", help="force JSON output")
    g.add_argument("--text", action="store_true", help="force human-readable output")


def make_parser() -> argparse.ArgumentParser:
    parser = _Parser(prog="avpl", description="AVPL: parse, lint, and compile still and motion prompts. Offline.")
    parser.add_argument("--version", action="store_true", help="print the version and exit")
    sub = parser.add_subparsers(dest="command", parser_class=_Parser)
    _common(sub.add_parser("lint", help="check a document; JSON lint result"))
    _common(sub.add_parser("build", help="lint, then compile prompts; JSON build result"))
    _common(sub.add_parser("explain", help="show where each compiled line came from"), cost=False)
    v = sub.add_parser("validate-data", aliases=["validate"], help="validate data files against schemas/")
    v.add_argument("--root")
    _output(v)
    lp = sub.add_parser("list-profiles", help="list loaded profiles")
    lp.add_argument("--root")
    _output(lp)
    lv = sub.add_parser("list-vocab", help="list vocab terms")
    lv.add_argument("--group")
    lv.add_argument("--root")
    _output(lv)
    ver = sub.add_parser("version", help="print the package version")
    _output(ver)
    return parser


def _want_json(args: argparse.Namespace | None) -> bool:
    if args is not None and getattr(args, "json", False):
        return True
    if args is not None and getattr(args, "text", False):
        return False
    return not sys.stdout.isatty()


def _emit(data: dict[str, Any], as_json: bool, text: str | None = None) -> None:
    if as_json or text is None:
        sys.stdout.write(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    else:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
    sys.stdout.flush()


def _error_result(command: str | None, err: AvplError, source: str | None) -> dict[str, Any]:
    diag = err.to_diagnostic()
    data: dict[str, Any] = {"schema_version": SCHEMA_VERSION, "ok": False}
    if source:
        data["source"] = source
    data["exit_hint"] = err.exit_code
    data["diagnostics"] = [diag.to_dict()]
    data["counts"] = count([diag])
    return data


def _source(path: str) -> str:
    p = Path(path)
    try:
        return p.resolve().relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:
        return p.name


def _human(command: str, data: dict[str, Any]) -> str:
    lines = []
    src = data.get("source", "")
    for d in data.get("diagnostics", []):
        loc = f"{src}:{d['line']}:{d.get('column', 1)}" if d.get("line") else src
        clip = f" [clip {d['clip']}]" if d.get("clip") else ""
        lines.append(f"{loc}:{clip} {d['severity']} {d['code']}: {d['message']}")
    if command == "build" and data.get("ok"):
        for clip in data.get("clips", []):
            lines.append(f"--- clip {clip['clip']} ({clip['char_count']} chars, {clip['target']})")
            lines.append(clip.get("prompt") or "")
    if command == "explain":
        for clip in data.get("clips", []):
            lines.append(f"--- clip {clip['index']}")
            for line in clip.get("lines", []):
                srcs = ", ".join(f"{s['key']}" + (f"@{s['line']}" if 'line' in s else "") for s in line["sources"])
                lines.append(f"  {line['text']}\n      <- {srcs}; rules: {', '.join(line['rules'])}")
    c = data.get("counts", {})
    lines.append(f"{'ok' if data.get('ok') else 'FAILED'}: {c.get('error', 0)} error(s), "
                 f"{c.get('warning', 0)} warning(s), {c.get('info', 0)} info")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", newline="\n")  # type: ignore[attr-defined]
        except (AttributeError, ValueError):  # pragma: no cover
            pass
    parser = make_parser()
    args: argparse.Namespace | None = None
    try:
        args = parser.parse_args(list(argv) if argv is not None else None)
    except _ArgError as exc:
        code = "AVPL-U002" if "invalid choice" in str(exc) and "command" in str(exc) else "AVPL-U001"
        err = AvplError(str(exc), code=code)
        err.exit_code = EXIT_USAGE
        data = _error_result(None, err, None)
        data["diagnostics"][0]["hint"] = "Run avpl --help."
        _emit(data, True)
        return EXIT_USAGE
    except SystemExit as exc:  # --help
        return int(exc.code or 0)

    if args.version or args.command == "version":
        _emit({"schema_version": SCHEMA_VERSION, "ok": True, "version": __version__}, _want_json(args),
              f"avpl {__version__}")
        return 0
    if args.command is None:
        err = AvplError("No command given. Use lint, build, explain, validate-data, list-profiles, list-vocab, or version.",
                        code="AVPL-U002")
        err.exit_code = EXIT_USAGE
        _emit(_error_result(None, err, None), True)
        return EXIT_USAGE

    source = None
    try:
        if args.command in {"lint", "build", "explain"}:
            return _run_doc(args)
        if args.command in {"validate-data", "validate"}:
            from .data import find_root
            from .validate import format_text, run

            root = find_root(args.root)
            result = run(root)
            result["root"] = "."
            _emit(result, _want_json(args), format_text(result))
            return 0 if result["ok"] else 3
        if args.command == "list-profiles":
            from .data import is_compile_target, load_repo

            repo = load_repo(args.root)
            items = [{"id": p["id"], "kind": p.get("kind"), "status": p.get("status"),
                      "compile_target": is_compile_target(p), "display_name": p.get("display_name")}
                     for p in sorted(repo.profiles.values(), key=lambda p: p["id"])]
            text = "\n".join(f"{i['id']:<42} {i['kind']:<6} {'compile' if i['compile_target'] else 'data-only'}" for i in items)
            _emit({"schema_version": SCHEMA_VERSION, "ok": True, "profiles": items}, _want_json(args), text)
            return 0
        if args.command == "list-vocab":
            from .data import load_repo
            from .errors import UsageError

            repo = load_repo(args.root)
            groups = repo.vocab.groups
            if args.group and args.group not in groups:
                raise UsageError(f"Unknown vocab group {args.group!r}. Groups: {', '.join(sorted(groups))}.")
            items = []
            for group in sorted(groups):
                if args.group and group != args.group:
                    continue
                for term in groups[group]:
                    items.append({"group": group, "id": term["id"], "en": term["en"],
                                  "aliases": term.get("aliases", [])})
            text = "\n".join(f"{i['group']:<14} {i['id']:<22} {i['en']}" for i in items)
            _emit({"schema_version": SCHEMA_VERSION, "ok": True, "terms": items}, _want_json(args), text)
            return 0
    except AvplError as err:
        _emit(_error_result(getattr(args, "command", None), err, source), True)
        return err.exit_code
    except Exception as exc:  # noqa: BLE001
        err = AvplError(f"Internal error: {type(exc).__name__}: {exc}", code="AVPL-I001")
        err.exit_code = EXIT_INTERNAL
        traceback.print_exc(file=sys.stderr)
        _emit(_error_result(getattr(args, "command", None), err, source), True)
        return EXIT_INTERNAL
    return EXIT_USAGE  # pragma: no cover


def _run_doc(args: argparse.Namespace) -> int:
    from . import api
    from .errors import UsageError

    path = Path(args.path)
    source = args.source_name or _source(args.path)
    try:
        if not path.is_file():
            raise UsageError(f"No such file: {source}.", code="AVPL-U001")
        common = dict(target=args.target, project=args.project, config=args.config, language=args.language,
                      root=args.root, warn_ratio=args.warn_ratio, prompt_max_chars=args.prompt_max_chars,
                      hidden_word_check=args.hidden_word_check, mcrf_stage=args.mcrf_stage, source=source)
        if args.command == "explain":
            result = api.explain(path, **common)
        else:
            cost = dict(cap=args.cap, cost_cap_mode=args.cost_cap_mode, allow_over_cap=args.allow_over_cap,
                        approval_ref=args.approval_ref)
            fn = api.lint if args.command == "lint" else api.build
            result = fn(path, **common, **cost)
    except AvplError as err:
        _emit(_error_result(args.command, err, source), True)
        return err.exit_code
    except Exception as exc:  # noqa: BLE001
        err = AvplError(f"Internal error: {type(exc).__name__}: {exc}", code="AVPL-I001")
        err.exit_code = EXIT_INTERNAL
        traceback.print_exc(file=sys.stderr)
        _emit(_error_result(args.command, err, source), True)
        return EXIT_INTERNAL
    data = result.to_dict()
    _emit(data, _want_json(args), _human(args.command, data))
    return result.exit_code


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
