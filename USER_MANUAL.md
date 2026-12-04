# JournalExplorer User Manual

**A friendly, step-by-step guide for journal editors, librarians, and digital humanities researchers.**  
*Developed by Marius Ion Bența ([contact@netanalysis.co.uk](mailto:contact@netanalysis.co.uk) · ORCID [0000-0002-8930-1090](https://orcid.org/0000-0002-8930-1090)) · Live installation at [humanistica.ro](https://humanistica.ro/explorer.html).*

---

## Table of Contents

1. [Welcome: What Is JournalExplorer?](#1-welcome-what-is-journalexplorer)
2. [System Requirements & Installation](#2-system-requirements--installation)
3. [60-Second Quick Start (Try the Sample Journal)](#3-60-second-quick-start-try-the-sample-journal)
4. [Preparing Your Journal's Archive](#4-preparing-your-journals-archive)
5. [Using JournalExplorer Studio (Step by Step)](#5-using-journalexplorer-studio-step-by-step)
6. [Customizing Themes & Merging Author Names](#6-customizing-themes--merging-author-names)
7. [Reader's Guide to the Generated Web App](#7-readers-guide-to-the-generated-web-app)
8. [Installing & Publishing Your Static Web App](#8-installing--publishing-your-static-web-app)
9. [Command-Line Usage (For Automation & Repeat Builds)](#9-command-line-usage-for-automation--repeat-builds)
10. [Troubleshooting & Frequently Asked Questions](#10-troubleshooting--frequently-asked-questions)

---

## 1. Welcome: What Is JournalExplorer?

**JournalExplorer** turns any academic journal archive into a fast, interactive web application where readers can explore:
- **Disciplines & Themes** — browse journal sections, recurring themes, and yearly publication timelines.
- **Authors Directory** — search every contributor and hover over any name to see an instant scholar card (affiliation, ORCID, article/review counts, active years, and top themes).
- **Scholarly Social Networks** — explore interactive 2-mode (*Authors × Themes*), *Authors Co-Authorship*, and *Topic Co-Occurrence* graphs, and export them as `.graphml` files for **Agna** or **Gephi**.
- **Statistics & Charts** — inspect yearly output, articles vs. book reviews, language breakdown, and top authors by discipline.
- **Article Browser** — filter, sort, search across titles/authors/DOIs, and discover semantically related articles.

### How It Works (Two Simple Parts)
1. **JournalExplorer Studio (runs locally on your computer):** A guided 4-step workbench that reads your journal's metadata (and optionally your PDFs), computes themes and social networks, and exports a clean folder of static files.
2. **The Generated Web App (runs anywhere on the web):** A **100% static website** (HTML, CSS, JavaScript, and JSON). It needs **no database, no PHP, and no backend server** — you simply upload the folder to your journal's existing web host, GitHub Pages, or Netlify.

---

## 2. System Requirements & Installation

### What You Need
- **Python 3.10 or newer** (macOS, Windows, or Linux).
- **Zero required third-party packages!** JournalExplorer's core engine — including TF-IDF semantic similarity, keyword extraction, and network generation — runs on standard Python out of the box.

### Optional Enhancements (Recommended for Large Archives)
If you want to extract full text directly from local PDF files or compute NetworkX spring layouts and betweenness centrality, install the two optional packages:

```bash
pip install pypdf networkx
```

*(You can also run `pip install -r requirements.txt` inside the `JournalExplorer` folder.)*

### Downloading JournalExplorer
```bash
git clone https://github.com/YOUR-USERNAME/JournalExplorer.git
cd JournalExplorer
```
Or download the ZIP archive from GitHub / Zenodo and unzip it anywhere on your computer.

---

## 3. 60-Second Quick Start (Try the Sample Journal)

Before preparing your own journal data, test the entire workflow in under a minute using the included 12-article sample journal:

1. Open a terminal (Terminal on macOS/Linux, or PowerShell/Command Prompt on Windows) inside the `JournalExplorer` folder.
2. Launch the Desktop Studio:
   ```bash
   python3 studio.py
   ```
3. Your web browser will automatically open **`http://127.0.0.1:8765/`** with the sample journal pre-loaded.
4. Click **Generate Web App** at the bottom of Step 4.
5. When the green **"Web App Generated!"** banner appears, click **Preview Generated App ↗** to explore your live interactive demo!

> **Tip:** Hover over or click any **`?`** badge next to a field in the Studio for an instant explanation of what that setting does.

---

## 4. Preparing Your Journal's Archive

JournalExplorer accepts bibliographic metadata in **three standard formats**:
- **CSV (`.csv`)** — easiest to create or export from Excel, Google Sheets, LibreOffice Calc, or OJS.
- **BibTeX (`.bib`)** — easy to export from Zotero, JabRef, Mendeley, or Crossref.
- **JSON (`.json`)** — ideal for custom scripts or API exports (either a JSON array of records or `{"records": [...]}`).

### Metadata Fields Reference (CSV / JSON)

You only need `title`, `authors`, and `year` to get started — every other column is optional and enriches the Explorer automatically:

| Column / Field | Required? | Description & Format | Example |
| :--- | :---: | :--- | :--- |
| `id` | Optional | Unique identifier per work (auto-generated if omitted). | `2024_01` |
| `year` | **Recommended** | 4-digit publication year. | `2024` |
| `vol` | Optional | Volume or issue number. | `22` |
| `type` | Optional | `article` (default) or `review` (for book reviews). | `article` |
| `discipline` | Optional | Editorial section / discipline name (defaults to `section` or `General`). | `Philosophy` |
| `authors` | **Recommended** | Author names separated by `;`, `\|`, or ` and ` (e.g., `Elena Vance; Marcus Lind`). Single `"Last, First"` format is automatically converted to `"First Last"`. | `Elena Vance; Marcus Lind` |
| `affiliations` | Optional | Author affiliations in the same order as `authors`, separated by `\|` or `;` *(commas inside institution names are preserved)*. | `University of Cluj \| Sorbonne Université` |
| `orcids` | Optional | 16-digit ORCIDs in the same order as `authors`, separated by `\|` or `;`. | `0000-0001-1111-1111 \| 0000-0002-2222-2222` |
| `title` | **Required** | Original title of the article or book review. | `Phenomenology of Everyday Dialogue` |
| `title_en` | Optional | English translation of the title (displayed beneath non-English titles and included in search). | `The Ethics of Memory` |
| `lang` | Optional | 2-letter ISO language code (`en`, `ro`, `fr`, `de`, `es`, `it`, etc.; defaults to `en`). | `en` |
| `pages` | Optional | Page range. | `7-24` |
| `doi` | Optional | DOI string (without `https://doi.org/`). | `10.5281/zenodo.100001` |
| `url` | Optional | Link to the article's web page. Leave blank or `#` if none (clicking the title will open the built-in Detail Inspector). | `https://example.org/issues/2024/art1.html` |
| `pdf` | Optional | Relative path or URL to the article PDF. | `issues/2024/art1.pdf` |
| `keywords` | Optional | Author keywords separated by `;`, `\|`, or `,`. | `Phenomenology; Dialogue; Hermeneutics` |
| `abstract` | Optional | Article abstract (used for TF-IDF semantic similarity and automatic theme extraction). | `An inquiry into phenomenological structures...` |

> **Encoding Tip:** Always save CSV files as **UTF-8** (`CSV UTF-8` in Excel) so diacritics (`ă, â, î, ș, ț, é, ü, ö`) display accurately.

### Optional: Linking Local PDFs for Full-Text Mining
If your metadata includes relative `pdf` paths (such as `issues/2024/art1.pdf`), set **Local PDF Root Folder** in Step 2 to the parent folder containing `issues/`. When **Extract full text from PDF files** is checked (and `pypdf` is installed), JournalExplorer mines the full text of every PDF to generate much richer theme matches and semantic recommendations.

---

## 5. Using JournalExplorer Studio (Step by Step)

Launch the Studio anytime with `python3 studio.py`.

### Step 1 — Journal Identity & Appearance
- **Journal Title, ISSN, Publisher, Explorer Subtitle:** Brand the header, browser tab, and footer of your generated app.
- **Journal Homepage URL:** Sets where the masthead and *"Journal Homepage"* menu link point. If you plan to host the Explorer in a subfolder like `your-journal.org/explorer/`, you can use `../index.html` or your full `https://...` URL.
- **Color Preset & Custom Brand Colors:** Choose from three scholarly palettes (*Archival Paper*, *Oxford Navy*, *Modern Slate*) or pick exact hex colors for **Primary** (headings, buttons, author nodes), **Accent** (links, book-review bars, theme nodes), and **Canvas** (default background). Readers can still toggle between Paper, Cream, and Dark reading themes at any time.

### Step 2 — Archive & Metadata Source
- **Metadata File Path:** Full path to your `.csv`, `.bib`, or `.json` file.
- **Local PDF Root Folder (optional):** Base directory for relative `pdf` paths. Leave blank for metadata/abstract-only builds.
- **Extract full text from PDF files:** Check to mine full PDF text (requires `pypdf`), or uncheck for an instant metadata-only build.

### Step 3 — Optional NLP Taxonomy & Author Aliases
- Leave both fields blank to use automatic keyword extraction and author names as-is.
- Or point to custom `taxonomy.json` and `author_aliases.json` files (see [Section 6](#6-customizing-themes--merging-author-names)).

### Step 4 — Generate & Install Static Web App
- **Output Folder:** Where the static web app will be saved (created automatically if needed).
- Click **Generate Web App**. The dark console box displays live build logs, and the green banner summarizes the number of works, authors, themes, and disciplines processed.
- Click **Preview Generated App ↗** to test the app immediately in a new tab.
- Use the **4-tab Deployment Guide** right beneath the logs for copy-paste hosting instructions.

---

## 6. Customizing Themes & Merging Author Names

JournalExplorer assigns themes to each article using a **3-tier priority cascade**:
1. **Your Custom Taxonomy (`taxonomy.json`)** — highest precision; maps multilingual stems and concepts to clean, canonical theme labels.
2. **Author-Provided Keywords** — from the `keywords` column in your metadata.
3. **Automatic Pure-Python TF-IDF Fallback** — if an article has fewer than 3 themes, extracts the most distinctive unigrams and bigrams from its title, abstract, and PDF text.

### Creating a `taxonomy.json` File
A taxonomy file is a JSON object where each key is a clean theme name and its value is a list of case-insensitive regular expressions (matching across languages!). See the ready-to-edit template in [`examples/taxonomy.example.json`](examples/taxonomy.example.json):

```json
{
  "Phenomenology": ["\\bphenomenolog\\w*", "\\bfenomenolog\\w*"],
  "Artificial Intelligence": ["\\bartificial intelligence\\b", "\\balgorithm\\w*", "\\binteligen\\w* artificial\\w*"],
  "Cultural Heritage": ["\\bcultural heritage\\b", "\\bpatrimoni\\w*"]
}
```

### Creating an `author_aliases.json` File
Academic archives often contain minor spelling variations (`"J. Doe"`, `"Jane M. Doe"`, `"Jane Doe"`). To merge them into one unified scholar profile and accurate co-authorship centrality, create a JSON mapping from each variant to the canonical name. See [`examples/author_aliases.example.json`](examples/author_aliases.example.json):

```json
{
  "E. Vance": "Elena Vance",
  "Vance, Elena": "Elena Vance",
  "M. Lind": "Marcus Lind"
}
```

*(Matching ignores capitalization and diacritics automatically.)*

---

## 7. Reader's Guide to the Generated Web App

Once published, your readers have five interactive views plus a persistent **Detail Inspector** on the right:

1. **Disciplines & Themes (`#themes`):**
   - Click any discipline pill at the top to filter the entire workspace.
   - Click any theme tag in the weighted cloud to view its publication timeline, key authors, and articles.
   - Click any bar in the yearly timeline to jump straight to that volume in the Article Browser.
2. **Authors Directory (`#authors`):**
   - Browse all contributors sorted by number of publications.
   - **Hover (or keyboard-focus) any author name** anywhere in the app to pop up a scholar card with affiliation, ORCID, article/review breakdown, active years, and top themes.
   - Click an author to inspect their full profile, co-authors, and publications.
3. **Co-Authorship & Theme Network (`#networks`):**
   - Switch between **2-Mode: Authors × Themes**, **Authors Co-Authorship**, and **Topic Co-Occurrence**.
   - Adjust the **Min weight** slider to focus on the strongest links, toggle between **Force-Directed** and **Bipartite Columns** layouts (in 2-mode), zoom/pan the canvas, and click any node to inspect its Degree, Weighted Degree, Betweenness Centrality, and neighbors.
   - Click **Export GraphML (Agna)** to download the currently filtered network for **Agna**, **Gephi**, or **Cytoscape**.
4. **Statistics & Charts (`#stats`):**
   - View stacked yearly output (articles vs. book reviews), average works per volume, language breakdown, co-authorship rate, works by discipline, and **Top Authors by Discipline**.
   - Every chart row and bar is clickable to drill down immediately.
5. **Article Browser (`#articles`):**
   - Filter by year, language, work type (Articles vs. Book Reviews), discipline, or instant full-text search (titles, authors, keywords, DOIs), and sort by newest, oldest, title, or author.
   - Click **Inspect & Related** on any work to see its themes and top **Semantically Related Works** computed via TF-IDF cosine similarity.

### Deep-Linking & Reading Themes
- You can link directly to any tab from your journal website or social media using URL hashes: `#themes`, `#authors`, `#networks`, `#stats`, or `#articles` (for example, `https://your-journal.org/explorer/#networks`).
- Readers can switch between **Paper**, **Cream**, and **Dark** reading themes in the top-right bar; their choice is remembered in the browser.

---

## 8. Installing & Publishing Your Static Web App

Your generated output folder contains:
```text
output/
├── index.html          # Main Explorer page
├── DEPLOY.txt          # Offline copy of deployment instructions
├── css/                # Stylesheets & your custom brand palette
├── js/                 # Interactive app & theme switcher
├── data/               # explorer_data.json & networks_data.json
└── networks/           # Pre-exported .graphml files for Agna/Gephi
```

### Option 1: Install on Your Existing Journal Website (cPanel / FTP / SFTP)
1. Connect to your hosting server with cPanel File Manager, FileZilla, or SFTP.
2. Create a subfolder inside your web root, e.g., `public_html/explorer/`.
3. Upload the entire contents of your output folder into `public_html/explorer/`.
4. Open `https://your-journal.org/explorer/` to verify it loads.
5. Add a link to `/explorer/` from your journal's Homepage or News page. *(You do not need to edit your archived issue or article pages.)*

### Option 2: Free Hosting on GitHub Pages
1. Create a new public GitHub repository (e.g., `my-journal-explorer`).
2. Upload or push the files from your output folder to the repository root.
3. Open **Settings → Pages → Build and deployment → Deploy from a branch**, pick `main` and `/ (root)`, and click **Save**.
4. Your Explorer will be live in ~1 minute at `https://<username>.github.io/my-journal-explorer/`.

### Option 3: Free Hosting on Netlify (Drag & Drop)
1. Go to [app.netlify.com/drop](https://app.netlify.com/drop).
2. Drag and drop your generated output folder onto the page.
3. Netlify publishes it immediately over HTTPS (and lets you attach a custom subdomain such as `explorer.your-journal.org`).

### Option 4: Updating When a New Volume Is Published
Simply add the new volume's rows to your metadata CSV/BibTeX/JSON, re-run **Generate Web App** in Studio (or the CLI), and re-upload the updated `index.html`, `data/`, and `networks/` folders.

---

## 9. Command-Line Usage (For Automation & Repeat Builds)

Once you have a `journal_config.json` (like [`sample_journal/journal_config.json`](sample_journal/journal_config.json)), you can rebuild your Explorer in one command — great for annual updates or GitHub Actions:

```bash
python3 -m journalexplorer.cli build \
  --config sample_journal/journal_config.json \
  --out dist_sample
```

### Studio Launch Options
```bash
# Run Studio on a custom port
python3 studio.py --port 8800

# Start Studio without automatically opening a browser tab
python3 studio.py --no-browser
```

---

## 10. Troubleshooting & Frequently Asked Questions

**Q: When I double-click `index.html` on my computer, I see "Could not load explorer data". Why?**  
Modern browsers block local `file://` pages from reading JSON files via `fetch()` for security. Either click **Preview Generated App ↗** inside JournalExplorer Studio, run `python3 -m http.server 8080` inside the output folder and open `http://localhost:8080/`, or upload the folder to any web server.

**Q: I got a notice saying `'pypdf' is not installed — skipping PDF full-text extraction`.**  
PDF mining is optional. Your Explorer still builds cleanly using titles, keywords, and abstracts. To enable full-text PDF extraction, run `pip install pypdf` and rebuild.

**Q: Why do my network nodes appear in a circle instead of a force-directed layout?**  
When `networkx` is not installed, JournalExplorer uses its built-in zero-dependency circular layout. Install `pip install networkx` and rebuild to get full spring-force layouts and exact betweenness centrality scores.

**Q: Port 8765 is already in use when I start `studio.py`.**  
JournalExplorer Studio automatically tries the next available port (`8766`–`8775`) and prints the active URL in your terminal. You can also specify a port explicitly with `python3 studio.py --port 8800`.

**Q: I uploaded an updated Explorer to my server, but I still see old styles or old data.**  
Your web server (e.g., Apache `.htaccess`) may be caching CSS/JS/JSON files. Press `Ctrl+Shift+R` (Windows/Linux) or `Cmd+Shift+R` (macOS) to force-refresh your browser cache.

**Q: Who developed JournalExplorer, and how should I cite or contact the author?**  
JournalExplorer was developed by **Marius Ion Bența** ([contact@netanalysis.co.uk](mailto:contact@netanalysis.co.uk), ORCID [0000-0002-8930-1090](https://orcid.org/0000-0002-8930-1090)) and first installed in production on [humanistica.ro](https://humanistica.ro/explorer.html).  
**Citation:** Bența, M. I. (2026). *JournalExplorer: Open-Source Desktop Studio & Interactive Scholarly Archive Explorer* (Version 1.0.0) [Computer software]. Zenodo. [https://doi.org/10.5281/zenodo.24842387](https://doi.org/10.5281/zenodo.24842387) (see also [`CITATION.cff`](CITATION.cff)).
