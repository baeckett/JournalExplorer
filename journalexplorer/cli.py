"""Command-line interface for JournalExplorer."""
import argparse
import json
from pathlib import Path

from .pipeline import generate_explorer


def main():
    parser = argparse.ArgumentParser(
        prog="journalexplorer",
        description="Build an interactive static JournalExplorer web app from journal metadata and PDFs.",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="Generate the static Explorer web app from a JSON config file.")
    b.add_argument("--config", required=True, help="Path to journal_config.json")
    b.add_argument("--out", default="output", help="Output folder for the generated static web app")

    args = parser.parse_args()
    if args.cmd == "build":
        cfg_path = Path(args.config).resolve()
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        # Resolve relative paths against config directory
        for key in ("metadata_path", "pdf_root", "taxonomy", "author_aliases"):
            if cfg.get(key) and isinstance(cfg[key], str) and not Path(cfg[key]).is_absolute():
                cfg[key] = str((cfg_path.parent / cfg[key]).resolve())
        summary = generate_explorer(cfg, Path(args.out).resolve(), progress_cb=print)
        print("Summary:", json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
