"""
Command-line interface for JournalExplorer.

Supports deterministic exit codes and structured --json output for AI agents,
CI pipelines, and reproducible scholarly workflows:
  0 = SUCCESS
  1 = USAGE / ARGUMENT ERROR
  2 = DATA VALIDATION FAILURE
  3 = PIPELINE / RUNTIME ERROR
"""
import argparse
import json
import sys
from pathlib import Path

from .diagnostics import get_capabilities, inspect_archive, validate_target
from .mcp_server import serve_stdio
from .pipeline import generate_explorer


def _dump_json(obj: dict):
    print(json.dumps(obj, indent=2, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(
        prog="journalexplorer",
        description="Headless CLI & MCP server for JournalExplorer (academic journal archive explorer).",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_cap = sub.add_parser("capabilities", help="Print self-describing capabilities manifest.")
    p_cap.add_argument("--json", action="store_true", help="Output structured JSON")

    p_val = sub.add_parser("validate", help="Pre-flight validate a metadata file (.csv/.bib/.json) or journal_config.json.")
    p_val.add_argument("target", help="Path to metadata file or journal_config.json")
    p_val.add_argument("--json", action="store_true", help="Output structured JSON")

    p_ins = sub.add_parser("inspect", help="Token-efficient corpus summary without writing output files.")
    p_ins.add_argument("target", help="Path to metadata file or journal_config.json")
    p_ins.add_argument("--top", type=int, default=10, help="Top-N authors and keywords to display (default: 10)")
    p_ins.add_argument("--json", action="store_true", help="Output structured JSON")

    p_bld = sub.add_parser("build", help="Generate the static Explorer web app from a JSON config file.")
    p_bld.add_argument("--config", required=True, help="Path to journal_config.json")
    p_bld.add_argument("--out", default="output", help="Output folder for the generated static web app")
    p_bld.add_argument("--json", action="store_true", help="Output structured JSON summary only")

    sub.add_parser("mcp", help="Run the zero-dependency JSON-RPC 2.0 MCP stdio server.")

    args = parser.parse_args()

    try:
        if args.cmd == "capabilities":
            cap = get_capabilities()
            if args.json:
                _dump_json(cap)
            else:
                print(f"{cap['name']} v{cap['version']} ({cap['license']})")
                print("Formats:", ", ".join(cap["supported_metadata_formats"]))
                print("Presets:", ", ".join(cap["preset_themes"]))
                print("Optional packages:", cap["optional_dependencies"])
            sys.exit(0)

        if args.cmd == "validate":
            res = validate_target(Path(args.target))
            if args.json:
                _dump_json(res)
            else:
                status = "VALID" if res["valid"] else "INVALID"
                print(f"[{status}] {res['file']} ({res.get('records', 0)} records)")
                for e in res.get("errors", []):
                    print(f"  ERROR: {e}")
                for w in res.get("warnings", []):
                    print(f"  WARNING: {w}")
            sys.exit(0 if res["valid"] else 2)

        if args.cmd == "inspect":
            res = inspect_archive(Path(args.target), top_n=args.top)
            if args.json:
                _dump_json(res)
            else:
                print(f"{res['file']}: {res['records']} works ({res['year_min']}–{res['year_max']}), {res['unique_authors']} authors, {res['coauthorship_pairs']} co-authorships")
                print("Disciplines:", res["disciplines"])
                print("Languages:", res["languages"])
            sys.exit(0)

        if args.cmd == "build":
            cfg_path = Path(args.config).expanduser().resolve()
            if not cfg_path.is_file():
                raise FileNotFoundError(f"Config file not found: {cfg_path}")
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            for key in ("metadata_path", "pdf_root", "taxonomy", "author_aliases"):
                if cfg.get(key) and isinstance(cfg[key], str) and not Path(cfg[key]).is_absolute():
                    cfg[key] = str((cfg_path.parent / cfg[key]).resolve())
            logs = []
            cb = logs.append if args.json else print
            summary = generate_explorer(cfg, Path(args.out).expanduser().resolve(), progress_cb=cb)
            if args.json:
                _dump_json({"status": "ok", "summary": summary, "logs": logs})
            else:
                print("Summary:", json.dumps(summary, indent=2))
            sys.exit(0)

        if args.cmd == "mcp":
            serve_stdio()
            sys.exit(0)

    except (FileNotFoundError, ValueError, json.JSONDecodeError) as exc:
        if getattr(args, "json", False):
            _dump_json({"status": "error", "code": 2, "error": str(exc)})
        else:
            print(f"Validation error: {exc}", file=sys.stderr)
        sys.exit(2)
    except Exception as exc:
        if getattr(args, "json", False):
            _dump_json({"status": "error", "code": 3, "error": str(exc)})
        else:
            print(f"Runtime error: {exc}", file=sys.stderr)
        sys.exit(3)


if __name__ == "__main__":
    main()
