# JournalExplorer

**Turn any academic journal archive into an interactive, open-access web application for exploring authors, disciplines, themes, statistics, and scholarly social networks.**

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24842387.svg)](https://doi.org/10.5281/zenodo.24842387)
[![License: MIT](https://img.shields.io/badge/License-MIT-5C2E0E.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-A0522D.svg)](https://www.python.org/)
[![Static Output](https://img.shields.io/badge/Output-100%25%20Static%20HTML%2FJS-6E5D4A.svg)](#)

JournalExplorer is a user-friendly **Desktop Studio + Static Web App Generator** built for editors, librarians, and digital humanities researchers. Developed by **Marius Ion Bența** ([contact@netanalysis.co.uk](mailto:contact@netanalysis.co.uk), ORCID [0000-0002-8930-1090](https://orcid.org/0000-0002-8930-1090)) and first installed in production on [**humanistica.ro**](https://humanistica.ro/explorer.html) (*Yearbook of the “George Barițiu” Institute of History of Cluj-Napoca — Series HUMANISTICA*), it requires **no database and no server-side backend** for the published web app: the local Studio mines your journal's PDFs and metadata, computes themes and social networks, and exports a self-contained static folder you can upload anywhere (Apache, Nginx, GitHub Pages, Netlify).

> **New to JournalExplorer?** Read the friendly, step-by-step [**User Manual (`USER_MANUAL.md`)**](USER_MANUAL.md) covering metadata preparation, Studio walkthrough, custom taxonomies, reader features, hosting guides, and troubleshooting.

---

## Features

### 1. Guided Desktop Studio (`studio.py`)
A local 4-step graphical wizard with built-in tooltips on every field and option, running right on your computer (macOS, Windows, Linux) with **zero required third-party dependencies**:
1. **Journal Identity & Appearance** — Set journal title, ISSN, publisher, website URL, subtitle, color palette presets (*Archival Paper*, *Oxford Navy*, *Modern Slate*), or custom hex colors — or click **"Load Sample Journal"** to test immediately.
2. **Archive & Metadata Source** — Load your archive from **CSV (`.csv`)**, **BibTeX (`.bib`)**, or **JSON (`.json`)**, plus an optional local PDF folder for full-text extraction.
3. **Optional NLP Taxonomy & Author Aliases** — Supply custom `taxonomy.json` regex rules and `author_aliases.json` name merges, or leave blank for automatic pure-Python TF-IDF theme extraction.
4. **Generate & Install Static Web App** — Exports a self-contained static folder (`index.html`, `css/`, `js/`, `data/`, `networks/`, and `DEPLOY.txt`) with one-click live preview and step-by-step hosting guides.

### 2. Generated Interactive Web App
- **Disciplines & Themes** — Clickable discipline sections, weighted theme cloud, and interactive yearly publication timeline.
- **Authors Directory** — Searchable contributor directory with rich **hover profile cards** (affiliation, ORCID, article/review breakdown, active years, top themes).
- **Interactive Networks** — Pan/zoom SVG viewer for 2-Mode, Co-Authorship, and Topic Co-Occurrence graphs with Force-Directed & Bipartite Columns layouts, edge-weight slider, centrality inspector, and live **Export GraphML (Agna)** download.
- **Statistics & Charts** — Stacked yearly output chart, works by discipline, publication languages, and top authors per discipline.
- **Article Browser** — Filterable, sortable archive with one-click reset and semantically related article recommendations.
- **Reading Themes** — Built-in **Paper / Cream / Dark** switcher saved in `localStorage`.

---

## Quick Start

### 1. Install
JournalExplorer's core engine runs on **standard Python 3.10+ with zero external dependencies**.
```bash
git clone https://github.com/baeckett/JournalExplorer.git
cd JournalExplorer
# Optional: install pypdf (for PDF full-text mining) and networkx (for spring layouts & betweenness centrality)
pip install -r requirements.txt
```

### 2. Launch the Desktop Studio
```bash
python3 studio.py
```
Your default browser will open automatically to the **JournalExplorer Studio** (`http://127.0.0.1:8765`). Hover or focus any **`?`** icon for field help, and click **"Generate Web App"** right away to test the bundled sample journal!

### 3. Command-Line Usage & AI Agents / MCP Support
JournalExplorer provides a headless, non-interactive CLI with structured `--json` output, deterministic exit codes (`0`/`1`/`2`/`3`), and a built-in **zero-dependency MCP server** for Claude, Cursor, GitHub Copilot, and Antigravity:

```bash
# Self-describing capability manifest
python3 -m journalexplorer.cli capabilities --json

# Pre-flight validate a metadata file or config
python3 -m journalexplorer.cli validate sample_journal/journal_config.json --json

# Token-efficient archive summary
python3 -m journalexplorer.cli inspect sample_journal/sample_metadata.csv --top 10 --json

# Headless static web app build
python3 -m journalexplorer.cli build --config sample_journal/journal_config.json --out dist_sample --json

# Launch native Model Context Protocol (MCP) JSON-RPC 2.0 stdio server
python3 -m journalexplorer.cli mcp
```

- See [**`llms.txt`**](llms.txt) for LLM discovery and [**`AGENTS.md`**](AGENTS.md) for AI agent recipes, schemas, and MCP setup.

---

## Installing & Deploying the Generated Static Web App

The generated output folder (e.g., `dist_sample/`) is a **100% static web application** containing:
- `index.html` — Main interactive Explorer page
- `css/` — Stylesheets with your custom journal branding
- `js/` — Client-side interactive explorer & Paper/Cream/Dark theme switcher
- `data/` — Pre-computed `explorer_data.json` and `networks_data.json`
- `networks/` — Agna & Gephi compatible `.graphml` network exports
- `DEPLOY.txt` — Offline copy of these installation instructions

It requires **no PHP, no Python on the server, and no database**. Choose any hosting option below:

### Option A: Install on Your Existing Journal Website (Apache, Nginx, cPanel, FTP/SFTP)
1. Connect to your web server via cPanel File Manager, FileZilla, or SFTP.
2. Create a subfolder inside your web root, such as `public_html/explorer/`.
3. Upload the entire contents of the generated output folder (`index.html`, `css/`, `js/`, `data/`, `networks/`) into `public_html/explorer/`.
4. Open `https://your-journal.org/explorer/` in your browser to confirm everything loads.
5. Add a link to `/explorer/` from your journal's Homepage or News page (no changes to archived issue/article pages are required).

> **Tip for Apache `.htaccess` caching:** If your server caches `.css`, `.js`, or `.json` files aggressively, force-refresh (`Ctrl+Shift+R` / `Cmd+Shift+R`) after re-uploading an updated volume.

### Option B: Free Hosting on GitHub Pages
1. Create a public GitHub repository (e.g., `my-journal-explorer`).
2. Upload or push the contents of the generated folder to the repository root.
3. Go to **Settings → Pages → Build and deployment → Deploy from a branch**, select `main` and `/ (root)`, and click **Save**.
4. Your Explorer will be live within ~1 minute at `https://<username>.github.io/my-journal-explorer/`.

### Option C: Free Hosting on Netlify (Drag & Drop)
1. Visit [app.netlify.com/drop](https://app.netlify.com/drop).
2. Drag and drop your generated output folder onto the upload zone.
3. Netlify publishes it immediately over HTTPS (custom domains like `explorer.your-journal.org` are supported).

### Option D: Preview Locally on Your Computer
Either click **"Preview Generated App"** inside JournalExplorer Studio, or run a local HTTP server from the generated folder:
```bash
cd dist_sample
python3 -m http.server 8080
```
Then open `http://localhost:8080/` in your browser. *(Do not double-click `index.html` directly via `file://`, because browsers block local `fetch()` requests to `data/*.json`.)*

---

## Customizing Your Theme Taxonomy & Author Aliases

- Copy and edit [`examples/taxonomy.example.json`](examples/taxonomy.example.json) to add domain-specific concepts, thinkers, and multilingual regex stems for your discipline.
- Copy and edit [`examples/author_aliases.example.json`](examples/author_aliases.example.json) to merge name variants (e.g., `"J. Doe": "Jane Doe"`) so each scholar has a unified profile and accurate network centrality.
- See the [**User Manual**](USER_MANUAL.md#6-customizing-themes--merging-author-names) for full examples and troubleshooting tips.

---

## Author & Live Deployment

- **Author:** Marius Ion Bența — Department of Socio-Human Research, “George Barițiu” Institute of History of the Romanian Academy, Cluj-Napoca
- **E-mail:** [contact@netanalysis.co.uk](mailto:contact@netanalysis.co.uk)
- **ORCID:** [0000-0002-8930-1090](https://orcid.org/0000-0002-8930-1090)
- **Live Production Installation:** [humanistica.ro/explorer.html](https://humanistica.ro/explorer.html)

## Citation

If you use JournalExplorer in your journal or research, please cite it using the Zenodo DOI [**10.5281/zenodo.24842387**](https://doi.org/10.5281/zenodo.24842387) or the metadata in [`CITATION.cff`](CITATION.cff):

> Bența, M. I. (2026). *JournalExplorer: Open-Source Desktop Studio & Interactive Scholarly Archive Explorer* (Version 1.0.0) [Computer software]. Zenodo. https://doi.org/10.5281/zenodo.24842387

## License

Released under the [MIT License](LICENSE) — Copyright © 2026 Marius Ion Bența.
