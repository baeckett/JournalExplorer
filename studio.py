#!/usr/bin/env python3
"""
JournalExplorer Studio — User-friendly local Desktop GUI (browser-hosted)
for configuring a journal archive, running NLP/SNA extraction, customizing
appearance, and generating a self-contained static JournalExplorer web app.

Run:
    python3 studio.py
"""
import argparse
import json
import mimetypes
import threading
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from journalexplorer.pipeline import PRESET_THEMES, generate_explorer

ROOT = Path(__file__).resolve().parent
SAMPLE_DIR = ROOT / "sample_journal"
LAST_OUTPUT_DIR = ROOT / "dist_sample"

STUDIO_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>JournalExplorer Studio</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Source+Serif+4:wght@600;700&display=swap">
<style>
:root {
  --bg: #FAF6EC; --surface: #FFFEFA; --alt: #F3EDE0;
  --brown: #5C2E0E; --accent: #A0522D; --text: #2C1E14;
  --dim: #6E5D4A; --line: #E2D7BE; --radius: 10px;
}
* { box-sizing: border-box; }
body {
  margin: 0; background: var(--bg); color: var(--text);
  font-family: "Inter", -apple-system, sans-serif; line-height: 1.55;
}
.wrap { max-width: 980px; margin: 0 auto; padding: 28px 20px 64px; }
header { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; border-bottom: 1px solid var(--line); padding-bottom: 16px; margin-bottom: 24px; }
h1 { font-family: "Source Serif 4", Georgia, serif; margin: 0; font-size: 1.9rem; color: var(--brown); }
.sub { margin: 4px 0 0; color: var(--dim); font-size: 0.92rem; }
.badge { background: var(--alt); border: 1px solid var(--line); color: var(--brown); font-size: 0.76rem; font-weight: 600; padding: 4px 12px; border-radius: 999px; }
.step { background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius); padding: 22px 24px; margin-bottom: 18px; box-shadow: 0 3px 12px rgba(60,32,10,0.05); }
.step-head { display: flex; justify-content: space-between; align-items: baseline; flex-wrap: wrap; gap: 10px; margin-bottom: 14px; border-bottom: 1px solid var(--line); padding-bottom: 8px; }
.step-num { font-size: 0.72rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.1em; color: var(--accent); }
.step h2 { font-family: "Source Serif 4", Georgia, serif; margin: 2px 0 0; font-size: 1.25rem; color: var(--brown); }
.help { font-size: 0.82rem; color: var(--dim); margin: 4px 0 14px; }
.grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
.field { display: flex; flex-direction: column; gap: 5px; margin-bottom: 10px; }
label { font-size: 0.82rem; font-weight: 600; color: var(--brown); display: inline-flex; align-items: center; gap: 6px; }
input[type="text"], input[type="url"], select {
  padding: 9px 12px; border: 1px solid var(--line); border-radius: 6px;
  background: var(--bg); color: var(--text); font: inherit; font-size: 0.88rem;
}
input:focus, select:focus { outline: 2px solid var(--accent); border-color: var(--accent); }
.color-row { display: flex; gap: 14px; flex-wrap: wrap; align-items: center; padding-top: 3px; }
.color-chip { display: inline-flex; align-items: center; gap: 6px; font-size: 0.8rem; position: relative; }
.color-chip input[type="color"] { width: 30px; height: 26px; border: 1px solid var(--line); border-radius: 5px; background: none; padding: 1px; cursor: pointer; }
.check-row { display: inline-flex; align-items: center; gap: 8px; font-weight: 500; cursor: pointer; margin-top: 4px; }

/* Accessible instant tooltips */
.tip-btn {
  display: inline-flex; align-items: center; justify-content: center;
  width: 17px; height: 17px; border-radius: 50%;
  background: var(--alt); border: 1px solid var(--line); color: var(--brown);
  font-size: 0.7rem; font-weight: 700; line-height: 1; cursor: help;
  position: relative; flex-shrink: 0; padding: 0; font-family: inherit;
}
.tip-btn:hover, .tip-btn:focus { background: var(--brown); color: #FFFEFA; border-color: var(--brown); outline: none; }
.tip-btn::after {
  content: attr(data-tip);
  position: absolute; left: 50%; bottom: calc(100% + 9px);
  transform: translateX(-50%) translateY(4px);
  width: max-content; max-width: 280px;
  background: #241911; color: #FAF6EC;
  font-size: 0.76rem; font-weight: 400; line-height: 1.45;
  padding: 8px 11px; border-radius: 7px;
  box-shadow: 0 8px 22px rgba(20,10,4,0.28);
  pointer-events: none; opacity: 0; visibility: hidden;
  transition: opacity 0.14s ease, transform 0.14s ease;
  z-index: 60; white-space: normal; text-align: left;
}
.tip-btn::before {
  content: ""; position: absolute; left: 50%; bottom: calc(100% + 3px);
  transform: translateX(-50%); border: 6px solid transparent;
  border-top-color: #241911; pointer-events: none;
  opacity: 0; visibility: hidden; transition: opacity 0.14s ease; z-index: 61;
}
.tip-btn:hover::after, .tip-btn:focus::after,
.tip-btn:hover::before, .tip-btn:focus::before {
  opacity: 1; visibility: visible; transform: translateX(-50%) translateY(0);
}
[data-btn-tip] { position: relative; }
[data-btn-tip]::after {
  content: attr(data-btn-tip);
  position: absolute; left: 50%; bottom: calc(100% + 8px);
  transform: translateX(-50%); width: max-content; max-width: 260px;
  background: #241911; color: #FAF6EC; font-size: 0.75rem; font-weight: 400;
  line-height: 1.4; padding: 7px 10px; border-radius: 6px;
  box-shadow: 0 6px 18px rgba(20,10,4,0.25); pointer-events: none;
  opacity: 0; visibility: hidden; transition: opacity 0.14s ease; z-index: 60; white-space: normal; text-align: left;
}
[data-btn-tip]:hover::after, [data-btn-tip]:focus-visible::after { opacity: 1; visibility: visible; }

.btn {
  display: inline-flex; align-items: center; gap: 6px;
  padding: 10px 20px; border-radius: 7px; border: 1px solid var(--brown);
  background: var(--brown); color: #FFFEFA; font: inherit; font-size: 0.9rem; font-weight: 600;
  cursor: pointer; text-decoration: none;
}
.btn:hover { background: var(--accent); border-color: var(--accent); }
.btn-ghost { background: var(--surface); color: var(--brown); border-color: var(--line); }
.btn-ghost:hover { border-color: var(--brown); background: var(--alt); color: var(--brown); }
.actions { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }
.logbox {
  margin-top: 14px; padding: 14px; background: #1E1813; color: #F2E7D5;
  border-radius: 8px; font-family: ui-monospace, SFMono-Regular, monospace; font-size: 0.8rem;
  white-space: pre-wrap; max-height: 240px; overflow-y: auto; display: none;
}
.result-banner {
  margin-top: 14px; padding: 14px 16px; background: #EEF7EE; border: 1px solid #9EC99E;
  border-radius: 8px; color: #1E4620; display: none; font-size: 0.88rem;
}
.error-banner {
  margin-top: 14px; padding: 14px 16px; background: #FDF2F2; border: 1px solid #E5A3A3;
  border-radius: 8px; color: #7F1D1D; display: none; font-size: 0.88rem;
}

/* Installation guide */
.deploy-guide {
  margin-top: 18px; padding-top: 16px; border-top: 1px dashed var(--line);
}
.deploy-guide h3 {
  font-family: "Source Serif 4", Georgia, serif; margin: 0 0 6px; font-size: 1.08rem; color: var(--brown);
}
.deploy-tabs { display: flex; flex-wrap: wrap; gap: 6px; margin: 10px 0 12px; }
.deploy-tab {
  padding: 6px 12px; border-radius: 999px; border: 1px solid var(--line);
  background: var(--bg); color: var(--brown); font: inherit; font-size: 0.8rem; font-weight: 600;
  cursor: pointer;
}
.deploy-tab[aria-selected="true"] { background: var(--brown); color: #FFFEFA; border-color: var(--brown); }
.deploy-panel {
  background: var(--bg); border: 1px solid var(--line); border-radius: 8px;
  padding: 14px 16px; font-size: 0.84rem;
}
.deploy-panel ol { margin: 6px 0 0; padding-left: 20px; }
.deploy-panel li { margin-bottom: 6px; }
.deploy-panel code {
  background: var(--alt); padding: 2px 6px; border-radius: 4px; font-size: 0.8rem;
  font-family: ui-monospace, SFMono-Regular, monospace;
}
.deploy-panel pre {
  background: #1E1813; color: #F2E7D5; padding: 10px 12px; border-radius: 6px;
  overflow-x: auto; font-size: 0.78rem; margin: 8px 0 4px;
}
@media (max-width: 680px) { .grid2 { grid-template-columns: 1fr; } }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1>JournalExplorer Studio</h1>
      <p class="sub">Guided desktop workbench for turning any academic journal archive into an interactive static web app. Developed by Marius Ion Bența &middot; Live on <a href="https://humanistica.ro/explorer.html" target="_blank" rel="noopener" style="color:var(--accent)">humanistica.ro</a>. Hover or focus any <strong>?</strong> icon for help.</p>
    </div>
    <span class="badge">v1.0 &middot; Open Source (MIT)</span>
  </header>

  <form id="studio-form">
    <section class="step">
      <div class="step-head">
        <div><span class="step-num">Step 1 of 4</span><h2>Journal Identity &amp; Appearance</h2></div>
        <button type="button" class="btn btn-ghost" id="btn-sample" data-btn-tip="Pre-fills all 4 steps with the bundled 12-article sample humanities journal so you can test the full build in one click.">Load Sample Journal</button>
      </div>
      <p class="help">Customize the branding and color palette of your generated Explorer web app.</p>
      <div class="grid2">
        <div class="field">
          <label for="journal_title">Journal Title
            <button type="button" class="tip-btn" aria-label="Help for Journal Title" data-tip="The official name of your academic journal. Displayed in the browser tab, masthead banner, page heading, and footer of the generated Explorer.">?</button>
          </label>
          <input type="text" id="journal_title" name="journal_title" value="Journal of Interdisciplinary Humanities" required>
        </div>
        <div class="field">
          <label for="issn">ISSN
            <button type="button" class="tip-btn" aria-label="Help for ISSN" data-tip="Print or online ISSN (e.g., ISSN 1584-1014 or e-ISSN 2344-5678). Shown in the masthead and footer. Leave blank if not applicable.">?</button>
          </label>
          <input type="text" id="issn" name="issn" value="ISSN 0000-0000">
        </div>
        <div class="field">
          <label for="publisher">Publisher
            <button type="button" class="tip-btn" aria-label="Help for Publisher" data-tip="Publishing house, university press, or sponsoring institute (e.g., Publishing House of the Romanian Academy). Displayed above the masthead title and in the footer.">?</button>
          </label>
          <input type="text" id="publisher" name="publisher" value="University Press">
        </div>
        <div class="field">
          <label for="homepage_url">Journal Homepage URL
            <button type="button" class="tip-btn" aria-label="Help for Journal Homepage URL" data-tip="Link back to your main journal website (e.g., https://humanistica.ro/ or ../index.html when hosted in a subfolder). Used by the masthead and 'Journal Homepage' navigation link.">?</button>
          </label>
          <input type="text" id="homepage_url" name="homepage_url" value="https://example.org">
        </div>
      </div>
      <div class="field">
        <label for="journal_subtitle">Explorer Subtitle
          <button type="button" class="tip-btn" aria-label="Help for Explorer Subtitle" data-tip="A short one-line description shown under the main Explorer heading and used as the HTML meta description for search engines.">?</button>
        </label>
        <input type="text" id="journal_subtitle" name="journal_subtitle" value="Interactive authors, disciplines, themes, statistics &amp; social network workbench.">
      </div>
      <div class="grid2">
        <div class="field">
          <label for="preset">Color Preset
            <button type="button" class="tip-btn" aria-label="Help for Color Preset" data-tip="Choose a curated scholarly color palette. Selecting a preset automatically updates the Primary, Accent, and Canvas color pickers on the right; readers can still switch between Paper, Cream, and Dark modes.">?</button>
          </label>
          <select id="preset" name="preset">
            <option value="archival_paper">Archival Paper (Warm Cream &amp; Espresso)</option>
            <option value="oxford_navy">Oxford Navy (Classic Academic Blue)</option>
            <option value="modern_slate">Modern Slate (Clean Teal &amp; Charcoal)</option>
          </select>
        </div>
        <div class="field">
          <label>Custom Brand Colors
            <button type="button" class="tip-btn" aria-label="Help for Custom Brand Colors" data-tip="Fine-tune your journal's exact brand colors. Primary controls headings, buttons, and author nodes; Accent controls highlights, review bars, and theme nodes; Canvas sets the default background tint.">?</button>
          </label>
          <div class="color-row">
            <span class="color-chip">
              <input type="color" id="color_primary" name="color_primary" value="#5C2E0E" aria-label="Primary color"> Primary
              <button type="button" class="tip-btn" aria-label="Help for Primary color" data-tip="Main brand color used for headings, active tabs, buttons, article bars, and author nodes in networks.">?</button>
            </span>
            <span class="color-chip">
              <input type="color" id="color_accent" name="color_accent" value="#A0522D" aria-label="Accent color"> Accent
              <button type="button" class="tip-btn" aria-label="Help for Accent color" data-tip="Secondary highlight color used for links, hover states, book-review bars, and theme nodes in networks.">?</button>
            </span>
            <span class="color-chip">
              <input type="color" id="color_bg" name="color_bg" value="#FAF6EC" aria-label="Canvas color"> Canvas
              <button type="button" class="tip-btn" aria-label="Help for Canvas color" data-tip="Background page color for the default Paper theme (e.g., warm ivory #FAF6EC or crisp off-white #F8FAFC).">?</button>
            </span>
          </div>
        </div>
      </div>
    </section>

    <section class="step">
      <div class="step-head"><div><span class="step-num">Step 2 of 4</span><h2>Archive &amp; Metadata Source</h2></div></div>
      <p class="help">Provide a local path to your bibliographic metadata (<strong>.csv</strong>, <strong>.bib</strong>, or <strong>.json</strong>) and optionally the root folder containing article PDFs for full-text theme extraction.</p>
      <div class="field">
        <label for="metadata_path">Metadata File Path (.csv, .bib, or .json)
          <button type="button" class="tip-btn" aria-label="Help for Metadata File Path" data-tip="Absolute or relative path to your bibliographic table. Supported columns/fields: id, year, vol, type (article/review), discipline, authors (separated by ; or 'and'), affiliations (separated by | or ;), orcids, title, lang, pages, doi, url, pdf, keywords, abstract.">?</button>
        </label>
        <input type="text" id="metadata_path" name="metadata_path" required placeholder="/path/to/metadata.csv">
      </div>
      <div class="field">
        <label for="pdf_root">Local PDF Root Folder (optional)
          <button type="button" class="tip-btn" aria-label="Help for Local PDF Root Folder" data-tip="Base folder on your computer where the relative 'pdf' paths from your metadata file live (e.g., /path/to/journal_site). Leave blank if you only want to analyze titles, keywords, and abstracts.">?</button>
        </label>
        <input type="text" id="pdf_root" name="pdf_root" placeholder="/path/to/journal_site (leave blank if using metadata/abstracts only)">
      </div>
      <label class="check-row">
        <input type="checkbox" id="extract_pdfs" name="extract_pdfs" checked>
        Extract full text from PDF files when available
        <button type="button" class="tip-btn" aria-label="Help for Extract PDFs" data-tip="When checked (and 'pypdf' is installed), JournalExplorer extracts full text from each linked PDF to improve TF-IDF semantic similarity and taxonomy theme matching. Uncheck for faster metadata-only builds.">?</button>
      </label>
    </section>

    <section class="step">
      <div class="step-head"><div><span class="step-num">Step 3 of 4</span><h2>Optional NLP Taxonomy &amp; Author Aliases</h2></div></div>
      <p class="help">Leave blank to use automatic keyword extraction and author names as-is, or point to custom JSON files to define canonical themes and merge author name variants.</p>
      <div class="grid2">
        <div class="field">
          <label for="taxonomy">Theme Taxonomy JSON (optional)
            <button type="button" class="tip-btn" aria-label="Help for Theme Taxonomy JSON" data-tip="Optional path to a JSON dictionary mapping canonical theme labels to lists of case-insensitive regex patterns, e.g. {&quot;Phenomenology&quot;: [&quot;\\bphenomenolog\\w*&quot;, &quot;\\bfenomenolog\\w*&quot;]}. Matched themes take priority before author keywords and TF-IDF fallback.">?</button>
          </label>
          <input type="text" id="taxonomy" name="taxonomy" placeholder="/path/to/taxonomy.json">
        </div>
        <div class="field">
          <label for="author_aliases">Author Aliases JSON (optional)
            <button type="button" class="tip-btn" aria-label="Help for Author Aliases JSON" data-tip="Optional path to a JSON dictionary merging spelling or diacritic variants into one canonical scholar name, e.g. {&quot;J. Doe&quot;: &quot;Jane Doe&quot;, &quot;Jane M. Doe&quot;: &quot;Jane Doe&quot;}. Ensures unified author profiles and accurate co-authorship centrality.">?</button>
          </label>
          <input type="text" id="author_aliases" name="author_aliases" placeholder="/path/to/author_aliases.json">
        </div>
      </div>
    </section>

    <section class="step">
      <div class="step-head"><div><span class="step-num">Step 4 of 4</span><h2>Generate &amp; Install Static Web App</h2></div></div>
      <p class="help">Choose where to save the generated static site. The exported folder is 100% self-contained (HTML, CSS, JS, JSON, GraphML) and needs no database or backend.</p>
      <div class="field">
        <label for="output_dir">Output Folder
          <button type="button" class="tip-btn" aria-label="Help for Output Folder" data-tip="Destination folder on your computer where index.html, css/, js/, data/, networks/, and DEPLOY.txt will be written. Created automatically if it does not exist.">?</button>
        </label>
        <input type="text" id="output_dir" name="output_dir" required>
      </div>
      <div class="actions">
        <button type="submit" class="btn" id="btn-build" data-btn-tip="Runs the metadata importer, TF-IDF similarity, theme mapper, SNA network builder, and writes the complete static web app to your Output Folder.">Generate Web App</button>
        <a class="btn btn-ghost" id="btn-preview" href="/preview/index.html" target="_blank" style="display:none;" data-btn-tip="Opens the freshly generated Explorer web app in a new browser tab served directly from this local Studio.">Preview Generated App &nearr;</a>
      </div>
      <div class="result-banner" id="result-banner"></div>
      <div class="error-banner" id="error-banner"></div>
      <pre class="logbox" id="logbox"></pre>

      <div class="deploy-guide" id="deploy-guide">
        <h3>How to Install &amp; Publish Your Generated Static Web App</h3>
        <p class="help" style="margin-bottom:8px;">Your generated folder works on any standard web host without PHP, Python, or a database. A copy of these instructions is also saved as <code>DEPLOY.txt</code> inside the output folder.</p>
        <div class="deploy-tabs" role="tablist" aria-label="Deployment options">
          <button type="button" class="deploy-tab" role="tab" data-deploy="server" aria-selected="true">1. Existing Journal Server (cPanel / FTP)</button>
          <button type="button" class="deploy-tab" role="tab" data-deploy="github" aria-selected="false">2. GitHub Pages (Free)</button>
          <button type="button" class="deploy-tab" role="tab" data-deploy="netlify" aria-selected="false">3. Netlify (Drag &amp; Drop)</button>
          <button type="button" class="deploy-tab" role="tab" data-deploy="local" aria-selected="false">4. Preview Locally</button>
        </div>

        <div class="deploy-panel" data-deploy-panel="server">
          <strong>Install alongside your existing journal website (Apache, Nginx, cPanel, FTP/SFTP):</strong>
          <ol>
            <li>Connect to your web host via cPanel File Manager, FileZilla, or SFTP.</li>
            <li>Create a subfolder in your web root (for example, <code>public_html/explorer/</code>).</li>
            <li>Upload the entire contents of <code class="out-path-ref">dist_sample</code> (<code>index.html</code>, <code>css/</code>, <code>js/</code>, <code>data/</code>, and <code>networks/</code>) into that subfolder.</li>
            <li>Open <code>https://your-journal.org/explorer/</code> in your browser to verify it loads cleanly.</li>
            <li>Add a link to <code>explorer/</code> from your journal's Homepage or News page — you do <em>not</em> need to edit your archived issue pages.</li>
          </ol>
        </div>

        <div class="deploy-panel" data-deploy-panel="github" hidden>
          <strong>Host for free on GitHub Pages (ideal for open-access journals &amp; institutional repositories):</strong>
          <ol>
            <li>Create a new public repository on GitHub (e.g., <code>my-journal-explorer</code>).</li>
            <li>Upload all files from <code class="out-path-ref">dist_sample</code> to the root of the repository (or push via Git).</li>
            <li>In GitHub, open <strong>Settings &rarr; Pages</strong>, choose <strong>Deploy from a branch</strong>, select <code>main</code> and <code>/ (root)</code>, then click <strong>Save</strong>.</li>
            <li>Within ~1 minute, your live Explorer will be available at <code>https://&lt;username&gt;.github.io/my-journal-explorer/</code>.</li>
          </ol>
        </div>

        <div class="deploy-panel" data-deploy-panel="netlify" hidden>
          <strong>Publish in 30 seconds with Netlify Drop (no coding or Git required):</strong>
          <ol>
            <li>Open <a href="https://app.netlify.com/drop" target="_blank" rel="noopener">app.netlify.com/drop</a> in your browser.</li>
            <li>Drag and drop your generated folder (<code class="out-path-ref">dist_sample</code>) directly onto the upload box.</li>
            <li>Netlify immediately gives you an HTTPS URL (and lets you connect a custom subdomain such as <code>explorer.your-journal.org</code>).</li>
          </ol>
        </div>

        <div class="deploy-panel" data-deploy-panel="local" hidden>
          <strong>Test locally on your computer without uploading:</strong>
          <ol>
            <li>Click <strong>Preview Generated App</strong> right above after building, <em>or</em> serve the folder with Python's built-in HTTP server:
              <pre>cd "<span class="out-path-ref">dist_sample</span>"
python3 -m http.server 8080</pre>
            </li>
            <li>Open <code>http://localhost:8080/</code> in your browser.</li>
            <li><em>Why not double-click <code>index.html</code>?</em> Modern browsers block local <code>file://</code> pages from loading JSON files via <code>fetch()</code> for security; serving over <code>http://</code> (or uploading to any web host) avoids this restriction.</li>
          </ol>
        </div>
      </div>
    </section>
  </form>
</div>
<script>
const PRESETS = __PRESETS__;

function escHtml(s) {
  return String(s == null ? "" : s)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function updateOutputPathRefs(p) {
  const val = (p || "").trim() || "dist_sample";
  document.querySelectorAll(".out-path-ref").forEach((el) => { el.textContent = val; });
}

document.getElementById("output_dir").addEventListener("input", (e) => updateOutputPathRefs(e.target.value));

document.getElementById("preset").addEventListener("change", (e) => {
  const p = PRESETS[e.target.value];
  if (!p) return;
  document.getElementById("color_primary").value = p.primary;
  document.getElementById("color_accent").value = p.accent;
  document.getElementById("color_bg").value = p.bg;
});

document.querySelectorAll(".deploy-tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    const key = tab.getAttribute("data-deploy");
    document.querySelectorAll(".deploy-tab").forEach((t) => t.setAttribute("aria-selected", t === tab ? "true" : "false"));
    document.querySelectorAll(".deploy-panel").forEach((p) => {
      p.hidden = p.getAttribute("data-deploy-panel") !== key;
    });
  });
});

async function loadSample() {
  const res = await fetch("/api/sample").then(r => r.json());
  for (const [k, v] of Object.entries(res)) {
    const el = document.getElementById(k);
    if (el) {
      if (el.type === "checkbox") el.checked = !!v;
      else el.value = v;
    }
  }
  updateOutputPathRefs(res.output_dir);
}
document.getElementById("btn-sample").addEventListener("click", loadSample);

document.getElementById("studio-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const btn = document.getElementById("btn-build");
  const log = document.getElementById("logbox");
  const resBanner = document.getElementById("result-banner");
  const errBanner = document.getElementById("error-banner");
  const prev = document.getElementById("btn-preview");
  btn.disabled = true; btn.textContent = "Building…";
  log.style.display = "block"; log.textContent = "Starting JournalExplorer build pipeline...\\n";
  resBanner.style.display = "none"; errBanner.style.display = "none"; prev.style.display = "none";

  const payload = {
    journal_title: document.getElementById("journal_title").value,
    journal_subtitle: document.getElementById("journal_subtitle").value,
    issn: document.getElementById("issn").value,
    publisher: document.getElementById("publisher").value,
    homepage_url: document.getElementById("homepage_url").value,
    preset: document.getElementById("preset").value,
    color_primary: document.getElementById("color_primary").value,
    color_accent: document.getElementById("color_accent").value,
    color_bg: document.getElementById("color_bg").value,
    metadata_path: document.getElementById("metadata_path").value.trim(),
    pdf_root: document.getElementById("pdf_root").value.trim(),
    extract_pdfs: document.getElementById("extract_pdfs").checked,
    taxonomy: document.getElementById("taxonomy").value.trim(),
    author_aliases: document.getElementById("author_aliases").value.trim(),
    output_dir: document.getElementById("output_dir").value.trim(),
  };

  try {
    const r = await fetch("/api/build", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify(payload),
    });
    const data = await r.json();
    log.textContent = (data.logs || []).join("\\n");
    if (!r.ok || data.error) {
      const msg = data.error || r.statusText;
      log.textContent += (log.textContent ? "\\n" : "") + "ERROR: " + msg;
      errBanner.innerHTML = "<strong>Build failed:</strong> " + escHtml(msg);
      errBanner.style.display = "block";
    } else {
      const s = data.summary;
      updateOutputPathRefs(s.output_dir);
      resBanner.innerHTML =
        "<strong>Web App Generated!</strong> " +
        escHtml(s.articles) + " works, " +
        escHtml(s.authors) + " authors, " +
        escHtml(s.themes) + " themes, " +
        escHtml(s.disciplines) + " disciplines.<br>Saved to: <code>" + escHtml(s.output_dir) + "</code> (including <code>DEPLOY.txt</code>).";
      resBanner.style.display = "block";
      prev.style.display = "inline-flex";
    }
  } catch (err) {
    log.textContent += "\\nERROR: " + err.message;
    errBanner.innerHTML = "<strong>Connection error:</strong> " + escHtml(err.message);
    errBanner.style.display = "block";
  } finally {
    btn.disabled = false; btn.textContent = "Generate Web App";
  }
});

// Pre-fill sample paths on first open so users can test in 1 click
loadSample();
</script>
</body>
</html>
"""


class StudioHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        return

    def _send_json(self, code: int, obj: dict):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        global LAST_OUTPUT_DIR
        path = urllib.parse.urlparse(self.path).path
        if path in ("/", "/index.html"):
            page = STUDIO_HTML.replace("__PRESETS__", json.dumps(PRESET_THEMES)).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(page)))
            self.end_headers()
            self.wfile.write(page)
            return

        if path == "/api/sample":
            cfg = json.loads((SAMPLE_DIR / "journal_config.json").read_text(encoding="utf-8"))
            cfg["metadata_path"] = str((SAMPLE_DIR / cfg["metadata_path"]).resolve())
            cfg["output_dir"] = str((ROOT / "dist_sample").resolve())
            self._send_json(200, cfg)
            return

        if path.startswith("/preview/"):
            rel = urllib.parse.unquote(path[len("/preview/"):]) or "index.html"
            base = LAST_OUTPUT_DIR.resolve()
            target = (base / rel).resolve()
            if not target.is_relative_to(base) or not target.is_file():
                self.send_error(404, "Preview file not found. Run Generate Web App first.")
                return
            mime, _ = mimetypes.guess_type(str(target))
            data = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", mime or "application/octet-stream")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        self.send_error(404)

    def do_POST(self):
        global LAST_OUTPUT_DIR
        if self.path != "/api/build":
            self.send_error(404)
            return
        logs = []
        try:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8")
            payload = json.loads(raw)
            out_raw = (payload.get("output_dir") or "").strip()
            if not out_raw:
                raise ValueError("Output Folder is required.")
            out_dir = Path(out_raw).expanduser().resolve()
            summary = generate_explorer(payload, out_dir, progress_cb=logs.append)
            LAST_OUTPUT_DIR = out_dir
            self._send_json(200, {"summary": summary, "logs": logs})
        except Exception as exc:
            self._send_json(400, {"error": str(exc), "logs": logs})


def main(port: int = 8765, open_browser: bool = True):
    server = None
    chosen_port = port
    for candidate in range(port, port + 11):
        try:
            server = ThreadingHTTPServer(("127.0.0.1", candidate), StudioHandler)
            chosen_port = candidate
            break
        except OSError:
            continue
    if server is None:
        raise RuntimeError(f"Could not bind any port between {port} and {port + 10}.")

    url = f"http://127.0.0.1:{chosen_port}/"
    print(f"JournalExplorer Studio running at {url} (Press Ctrl+C to stop)")
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped JournalExplorer Studio.")
    finally:
        server.server_close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Launch the local JournalExplorer Studio GUI.")
    parser.add_argument("--port", type=int, default=8765, help="Local port to bind (default: 8765)")
    parser.add_argument("--no-browser", action="store_true", help="Do not automatically open the browser")
    cli_args = parser.parse_args()
    main(port=cli_args.port, open_browser=not cli_args.no_browser)
