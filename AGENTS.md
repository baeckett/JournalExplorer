# JournalExplorer for AI Agents & LLM Tools

**JournalExplorer** is a zero-dependency Python 3.10+ engine, headless CLI, native MCP server, and guided desktop Studio that converts any academic journal archive (`.csv`, `.bib`, or `.json` metadata plus optional local PDFs) into a **100% static interactive web application** featuring disciplines, canonical themes, author profile cards, bibliometric charts, TF-IDF semantic recommendations, and 1-mode / 2-mode scholarly social networks (with GraphML exports compatible with **AGNA** and **Gephi**).

This guide provides AI agents (Claude, Cursor, GitHub Copilot, ChatGPT, Antigravity) with canonical headless commands, structured JSON interfaces, MCP server registration, exit codes, and error-recovery recipes.

---

## When to Use JournalExplorer

Use JournalExplorer when the user asks to:
1. **Build an interactive web explorer for an academic journal**: generate a static HTML/CSS/JS site from CSV, BibTeX, or JSON metadata (and optionally local PDFs).
2. **Validate or audit a journal's bibliographic archive**: detect missing titles, invalid years, missing authors, duplicate IDs, or broken config paths before building.
3. **Inspect bibliometric summaries token-efficiently**: quickly count works, year span, disciplines, languages, co-authorship pairs, and top-N authors/keywords without reading an entire CSV/BibTeX file into context.
4. **Export scholarly social networks for AGNA or Gephi**: automatically produce `.graphml` files for 2-mode *Authors × Themes*, 1-mode *Authors Co-Authorship*, and 1-mode *Topic Co-Occurrence* networks.
5. **Customize journal branding or NLP taxonomies**: configure hex color palettes, multilingual regex theme taxonomies (`taxonomy.json`), and author canonicalization maps (`author_aliases.json`).

---

## Quickstart & Headless Invocations

JournalExplorer's core engine requires **zero third-party packages** (standard Python 3.10+ only). Optional packages (`pypdf`, `networkx`) enhance PDF full-text mining and spring-force/betweenness calculations when installed, and degrade gracefully when absent.

```bash
# Run directly from the repository root (zero install required):
python3 -m journalexplorer.cli <command> [options]

# Or if installed via pip:
journalexplorer <command> [options]
```

All CLI commands operate **non-interactively** with zero human prompts, deterministic exit codes, and clean `--json` output.

---

## Standard Exit Codes

| Exit Code | Meaning | Typical Cause |
| :---: | :--- | :--- |
| **`0`** | `SUCCESS` | Command completed cleanly (and `valid: true` for `validate`). |
| **`1`** | `USAGE_OR_ARGUMENT_ERROR` | Unknown subcommand or missing required CLI flag. |
| **`2`** | `DATA_VALIDATION_FAILURE` | File not found, unsupported format, invalid JSON, or failed pre-flight validation. |
| **`3`** | `PIPELINE_OR_RUNTIME_ERROR` | Unexpected runtime or I/O error during build. |

---

## Core Recipes for AI Agents

### 1. Capabilities Introspection (`capabilities`)
Check installed optional packages (`pypdf`, `networkx`), supported formats, and valid preset theme names:
```bash
python3 -m journalexplorer.cli capabilities --json
```

### 2. Pre-Flight Validation (`validate`)
Always validate user-supplied metadata (`.csv`, `.bib`, `.json`) or `journal_config.json` before running a build:
```bash
python3 -m journalexplorer.cli validate sample_journal/journal_config.json --json
```

**Expected JSON Response:**
```json
{
  "valid": true,
  "file": ".../sample_journal/sample_metadata.csv",
  "format": "csv",
  "records": 12,
  "year_min": 2021,
  "year_max": 2025,
  "unique_authors": 5,
  "disciplines": 4,
  "languages": {"en": 11, "fr": 1},
  "errors": [],
  "warnings": []
}
```

### 3. Token-Efficient Archive Inspection (`inspect`)
Summarize a large journal archive in ~20 lines of JSON instead of reading hundreds of CSV/BibTeX rows into the LLM context window:
```bash
python3 -m journalexplorer.cli inspect sample_journal/sample_metadata.csv --top 10 --json
```

### 4. Headless Static Web App Build (`build`)
Generate the complete static web application (`index.html`, `DEPLOY.txt`, `css/`, `js/`, `data/`, `networks/*.graphml`) with structured JSON output:
```bash
python3 -m journalexplorer.cli build \
  --config sample_journal/journal_config.json \
  --out dist_sample \
  --json
```

---

## Native Model Context Protocol (MCP) Server

JournalExplorer includes a built-in, zero-dependency **JSON-RPC 2.0 MCP stdio server**:
```bash
python3 -m journalexplorer.cli mcp
```

### Exposed MCP Tools
| Tool Name | Purpose |
| :--- | :--- |
| `journalexplorer_capabilities` | Self-describing manifest of formats, presets, and optional packages. |
| `journalexplorer_validate` | Pre-flight validate a metadata file or `journal_config.json`. |
| `journalexplorer_inspect` | Token-efficient corpus summary (`--top N`). |
| `journalexplorer_build` | Generate the static web app from `config_path` into `output_dir`. |

### Example MCP Client Configuration (Claude Desktop / Cursor / Antigravity)
```json
{
  "mcpServers": {
    "journalexplorer": {
      "command": "python3",
      "args": ["-m", "journalexplorer.cli", "mcp"],
      "cwd": "/path/to/JournalExplorer"
    }
  }
}
```

---

## Configuration & Data Schemas

### `journal_config.json`
```json
{
  "journal_title": "Sample Humanities & Social Sciences Yearbook",
  "journal_subtitle": "Interactive authors, disciplines, themes, statistics & social network workbench.",
  "issn": "ISSN 2026-0001",
  "publisher": "Open Academic Press",
  "homepage_url": "https://example.org/journal",
  "preset": "archival_paper",
  "color_primary": "#5C2E0E",
  "color_accent": "#A0522D",
  "color_bg": "#FAF6EC",
  "metadata_path": "sample_metadata.csv",
  "pdf_root": "",
  "extract_pdfs": false,
  "taxonomy": "",
  "author_aliases": ""
}
```
Valid `preset` values: `"archival_paper"`, `"oxford_navy"`, `"modern_slate"`.

### `taxonomy.json` (Optional)
Maps canonical theme labels to lists of case-insensitive regex patterns:
```json
{
  "Phenomenology": ["\\bphenomenolog\\w*", "\\bfenomenolog\\w*"]
}
```

### `author_aliases.json` (Optional)
Maps variant spellings (matched case- and diacritic-insensitively) to one canonical author name:
```json
{
  "E. Vance": "Elena Vance",
  "Vance, Elena": "Elena Vance"
}
```

---

## Token-Saving & Recovery Tips for Agents
1. **Run `inspect --top 10 --json` before reading raw metadata files** — avoids burning context tokens on multi-megabyte CSV/BibTeX archives.
2. **Always pass `--json` on `build`** — suppresses per-50-record progress log lines and returns a clean JSON object with `summary` and `logs`.
3. **Never open generated `index.html` over `file://`** — browsers block local `fetch("data/explorer_data.json")`. Serve via `python3 -m http.server 8080 --directory <out>` or `python3 studio.py --no-browser`.
4. **If `pypdf` or `networkx` is missing**, the build still succeeds cleanly (falling back to metadata/abstracts and pure-Python circular network layout + GraphML export). Check `capabilities --json` first if the user specifically requests PDF full-text mining or betweenness centrality.
5. **Pair with AGNA (`github.com/baeckett/AGNA`)** — the exported `networks/*.graphml` files can be fed directly into `agna validate` / `agna analyse` for advanced SNA metrics, community detection, and Monte Carlo null-model testing.
