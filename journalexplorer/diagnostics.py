"""
AI-friendly introspection, pre-flight validation, and token-efficient
archive inspection helpers for JournalExplorer CLI and MCP server.
"""
import importlib.util
import json
from collections import Counter
from pathlib import Path

from . import __author__, __email__, __orcid__, __version__
from .importers import load_archive
from .pipeline import PRESET_THEMES


def _has_module(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


def get_capabilities() -> dict:
    """Self-describing capability manifest for AI agents and automation."""
    return {
        "name": "JournalExplorer",
        "version": __version__,
        "author": __author__,
        "email": __email__,
        "orcid": __orcid__,
        "license": "MIT",
        "repository": "https://github.com/baeckett/JournalExplorer",
        "doi": "10.5281/zenodo.24842387",
        "optional_dependencies": {
            "pypdf": _has_module("pypdf"),
            "networkx": _has_module("networkx"),
        },
        "supported_metadata_formats": [".csv", ".bib", ".json"],
        "preset_themes": list(PRESET_THEMES.keys()),
        "generated_outputs": [
            "index.html",
            "DEPLOY.txt",
            "css/style.css",
            "css/explorer.css",
            "js/ui.js",
            "js/explorer.js",
            "data/explorer_data.json",
            "data/networks_data.json",
            "networks/bipartite_authors_themes.graphml",
            "networks/coauthorship.graphml",
            "networks/topic_cooccurrence.graphml",
        ],
        "cli_commands": {
            "capabilities": "Self-describing JSON manifest of formats, presets, and optional packages.",
            "validate": "Pre-flight validate a metadata file (.csv/.bib/.json) or journal_config.json.",
            "inspect": "Token-efficient summary of works, years, disciplines, languages, and top-N authors/keywords.",
            "build": "Generate the complete 100% static JournalExplorer web app from journal_config.json.",
            "mcp": "Start the zero-dependency JSON-RPC 2.0 MCP stdio server.",
        },
        "exit_codes": {
            "0": "SUCCESS",
            "1": "USAGE_OR_ARGUMENT_ERROR",
            "2": "DATA_VALIDATION_FAILURE",
            "3": "PIPELINE_OR_RUNTIME_ERROR",
        },
        "config_schema_keys": [
            "journal_title",
            "journal_subtitle",
            "issn",
            "publisher",
            "homepage_url",
            "preset",
            "color_primary",
            "color_accent",
            "color_bg",
            "metadata_path",
            "pdf_root",
            "extract_pdfs",
            "taxonomy",
            "author_aliases",
        ],
    }


def _resolve_target(path: Path) -> tuple[Path, dict | None]:
    """Accept either a metadata file (.csv/.bib/.json) or a journal_config.json."""
    p = path.expanduser().resolve()
    if not p.is_file():
        raise FileNotFoundError(f"File not found: {p}")
    if p.suffix.lower() == ".json":
        raw = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(raw, dict) and "metadata_path" in raw:
            meta_raw = Path(raw["metadata_path"])
            meta_path = meta_raw if meta_raw.is_absolute() else (p.parent / meta_raw).resolve()
            return meta_path, raw
    return p, None


def validate_target(path: Path) -> dict:
    """Pre-flight validation with structured diagnostics and warnings."""
    errors = []
    warnings = []
    try:
        meta_path, cfg = _resolve_target(path)
    except Exception as exc:
        return {
            "valid": False,
            "file": str(path),
            "errors": [str(exc)],
            "warnings": [],
        }

    if cfg:
        for opt_key in ("taxonomy", "author_aliases"):
            val = cfg.get(opt_key)
            if val and isinstance(val, str):
                op = Path(val) if Path(val).is_absolute() else (path.expanduser().resolve().parent / val).resolve()
                if not op.is_file():
                    errors.append(f"Configured {opt_key} file not found: {op}")

    if not meta_path.is_file():
        return {
            "valid": False,
            "file": str(meta_path),
            "errors": errors + [f"Metadata file not found: {meta_path}"],
            "warnings": warnings,
        }

    try:
        records = load_archive(meta_path, pdf_root=None, extract_pdfs=False)
    except Exception as exc:
        return {
            "valid": False,
            "file": str(meta_path),
            "errors": errors + [f"Failed to parse metadata: {exc}"],
            "warnings": warnings,
        }

    if not records:
        errors.append("No bibliographic records found in metadata file.")

    ids = [r["id"] for r in records]
    dup_ids = [k for k, v in Counter(ids).items() if v > 1]
    if dup_ids:
        warnings.append(f"{len(dup_ids)} duplicate record IDs found (e.g., {', '.join(dup_ids[:5])}).")

    missing_titles = sum(1 for r in records if not r.get("title"))
    missing_years = sum(1 for r in records if not r.get("year"))
    missing_authors = sum(1 for r in records if not r.get("authors"))
    if missing_titles:
        warnings.append(f"{missing_titles} records have an empty title.")
    if missing_years:
        warnings.append(f"{missing_years} records have no valid 4-digit year.")
    if missing_authors:
        warnings.append(f"{missing_authors} records have no listed authors.")

    years = sorted({r["year"] for r in records if r.get("year")})
    return {
        "valid": len(errors) == 0,
        "file": str(meta_path),
        "format": meta_path.suffix.lower().lstrip("."),
        "records": len(records),
        "year_min": years[0] if years else None,
        "year_max": years[-1] if years else None,
        "unique_authors": len({a for r in records for a in r.get("authors", [])}),
        "disciplines": len({(r.get("discipline") or r.get("section") or "General") for r in records}),
        "languages": dict(Counter(r.get("lang", "en") for r in records)),
        "errors": errors,
        "warnings": warnings,
    }


def inspect_archive(path: Path, top_n: int = 10) -> dict:
    """Token-efficient summary of a journal archive without writing output files."""
    meta_path, _ = _resolve_target(path)
    records = load_archive(meta_path, pdf_root=None, extract_pdfs=False)
    years = sorted({r["year"] for r in records if r.get("year")})
    author_c = Counter(a for r in records for a in r.get("authors", []))
    kw_c = Counter(k for r in records for k in r.get("keywords", []))
    disc_c = Counter((r.get("discipline") or r.get("section") or "General") for r in records)
    lang_c = Counter(r.get("lang", "en") for r in records)
    type_c = Counter(r.get("type", "article") for r in records)
    coauth = Counter()
    for r in records:
        aus = sorted(set(r.get("authors", [])))
        for i in range(len(aus)):
            for j in range(i + 1, len(aus)):
                coauth[(aus[i], aus[j])] += 1

    return {
        "file": str(meta_path),
        "records": len(records),
        "types": dict(type_c),
        "year_min": years[0] if years else None,
        "year_max": years[-1] if years else None,
        "unique_authors": len(author_c),
        "coauthorship_pairs": len(coauth),
        "disciplines": dict(disc_c.most_common()),
        "languages": dict(lang_c.most_common()),
        "top_authors": [{"name": k, "works": v} for k, v in author_c.most_common(top_n)],
        "top_keywords": [{"term": k, "count": v} for k, v in kw_c.most_common(top_n)],
    }
