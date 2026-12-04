"""
Core JournalExplorer pipeline:
  - Author canonicalization & profile enrichment (affiliations, ORCIDs)
  - Theme extraction (customizable taxonomy.json + automatic TF-IDF fallback)
  - Semantic article similarity (TF-IDF cosine)
  - 1-mode (Co-Authorship, Topic Co-Occurrence) & 2-mode (Authors x Themes) SNA
    networks via NetworkX + Agna-compatible GraphML & Pajek .net exports
  - Static web app assembly with customizable branding, colors, and tabs
"""
import html
import json
import math
import re
import shutil
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Callable, Optional

try:
    import networkx as nx
except ImportError:
    nx = None

from .importers import load_archive

PKG_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = PKG_DIR / "templates"

PRESET_THEMES = {
    "archival_paper": {
        "bg": "#FAF6EC",
        "surface": "#FFFEFA",
        "primary": "#5C2E0E",
        "accent": "#A0522D",
        "dim": "#6E5D4A",
        "line": "#E2D7BE",
    },
    "oxford_navy": {
        "bg": "#F4F6FA",
        "surface": "#FFFFFF",
        "primary": "#1B365D",
        "accent": "#9A3412",
        "dim": "#526074",
        "line": "#D6DFEB",
    },
    "modern_slate": {
        "bg": "#F8FAFC",
        "surface": "#FFFFFF",
        "primary": "#0F172A",
        "accent": "#0F766E",
        "dim": "#475569",
        "line": "#E2E8F0",
    },
}


def fold_ascii(s: str) -> str:
    s = s.replace("ş", "ș").replace("ţ", "ț").replace("Ş", "Ș").replace("Ţ", "Ț")
    return "".join(
        c for c in unicodedata.normalize("NFKD", s.lower()) if not unicodedata.combining(c)
    )


STOP_BASIC = {
    "about", "after", "again", "against", "also", "among", "another", "because", "before", "being",
    "between", "could", "during", "every", "first", "from", "have", "having", "however", "into",
    "more", "most", "other", "over", "same", "should", "since", "some", "such", "than", "that",
    "their", "them", "then", "there", "therefore", "these", "they", "this", "those", "through",
    "under", "very", "what", "when", "where", "which", "while", "with", "within", "without", "would",
    "pentru", "despre", "prin", "care", "este", "sunt", "fost", "acest", "aceasta", "aceste", "dintre",
    "dans", "pour", "avec", "plus", "cette", "sont", "entre", "oder", "eine", "einen", "einer", "nicht",
}


def compute_pure_tfidf(docs: list[str]) -> tuple[list[dict[str, float]], list[list[tuple[int, float]]]]:
    """Zero-dependency TF-IDF + cosine similarity in pure Python."""
    n_docs = len(docs)
    tok_docs = []
    df = Counter()
    for doc in docs:
        toks = [t for t in re.findall(r"[A-Za-zÀ-ž]{3,}", doc.lower()) if t not in STOP_BASIC]
        # Unigrams + bigrams
        terms = list(toks)
        for i in range(len(toks) - 1):
            terms.append(f"{toks[i]} {toks[i+1]}")
        c = Counter(terms)
        tok_docs.append(c)
        for t in c:
            df[t] += 1

    max_df = max(2, int(n_docs * 0.65)) if n_docs > 3 else n_docs
    vecs = []
    for c in tok_docs:
        v = {}
        norm_sq = 0.0
        for t, freq in c.items():
            if df[t] > max_df:
                continue
            w = (1.0 + math.log(freq)) * (math.log((n_docs + 1) / (df[t] + 1)) + 1.0)
            v[t] = w
            norm_sq += w * w
        norm = math.sqrt(norm_sq) or 1.0
        vecs.append({t: w / norm for t, w in v.items()})

    # Cosine similarity top-4 related per doc
    related_all = []
    for i in range(n_docs):
        vi = vecs[i]
        scored = []
        for j in range(n_docs):
            if i == j:
                continue
            vj = vecs[j]
            small, big = (vi, vj) if len(vi) < len(vj) else (vj, vi)
            dot = sum(w * big[t] for t, w in small.items() if t in big)
            if dot >= 0.05:
                scored.append((j, dot))
        scored.sort(key=lambda x: -x[1])
        related_all.append(scored[:4])
    return vecs, related_all


def build_network_payload_simple(nodes_dict: dict, edges_list: list) -> dict:
    """Pure-Python fallback network layout & metrics when NetworkX is not installed."""
    n_nodes = len(nodes_dict)
    n_edges = len(edges_list)
    density = round((2.0 * n_edges) / (n_nodes * (n_nodes - 1)), 4) if n_nodes > 1 else 0.0
    deg = Counter()
    wdeg = Counter()
    adj = defaultdict(set)
    for u, v, w in edges_list:
        deg[u] += 1
        deg[v] += 1
        wdeg[u] += w
        wdeg[v] += w
        adj[u].add(v)
        adj[v].add(u)

    # Connected components via BFS
    visited = set()
    components = 0
    for nid in nodes_dict:
        if nid in visited:
            continue
        components += 1
        stack = [nid]
        visited.add(nid)
        while stack:
            cur = stack.pop()
            for nb in adj[cur]:
                if nb not in visited:
                    visited.add(nb)
                    stack.append(nb)

    nodes_out = []
    items = list(nodes_dict.items())
    for i, (nid, attrs) in enumerate(items):
        angle = (2.0 * math.pi * i) / max(1, n_nodes)
        r = 0.36 if attrs.get("kind") == "author" else 0.42
        nodes_out.append({
            "id": nid,
            "label": attrs.get("label", nid),
            "kind": attrs.get("kind", "node"),
            "discipline": attrs.get("discipline", ""),
            "count": int(attrs.get("count", 1)),
            "degree": int(deg[nid]),
            "wdegree": int(wdeg[nid]),
            "betweenness": 0.0,
            "x": round(0.5 + r * math.cos(angle), 4),
            "y": round(0.5 + r * math.sin(angle), 4),
        })
    edges_out = [{"source": u, "target": v, "weight": int(w)} for u, v, w in edges_list]
    top_deg = sorted(nodes_out, key=lambda x: (-x["degree"], -x["wdegree"]))[:5]
    return {
        "metrics": {
            "nodes": n_nodes,
            "edges": n_edges,
            "density": density,
            "components": components,
            "top_degree": [{"id": x["id"], "label": x["label"], "value": x["degree"]} for x in top_deg],
            "top_betweenness": [],
        },
        "nodes": nodes_out,
        "edges": edges_out,
    }


def write_simple_graphml(path: Path, nodes_dict: dict, edges_list: list):
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<graphml xmlns="http://graphml.graphdrawing.org/xmlns">',
        '  <key id="d0" for="node" attr.name="label" attr.type="string"/>',
        '  <key id="d1" for="node" attr.name="kind" attr.type="string"/>',
        '  <key id="d2" for="edge" attr.name="weight" attr.type="int"/>',
        '  <graph id="G" edgedefault="undirected">',
    ]
    for nid, attrs in nodes_dict.items():
        lines.append(f'    <node id="{html.escape(str(nid))}"><data key="d0">{html.escape(str(attrs.get("label", nid)))}</data><data key="d1">{html.escape(str(attrs.get("kind", "node")))}</data></node>')
    for i, (u, v, w) in enumerate(edges_list):
        lines.append(f'    <edge id="e{i}" source="{html.escape(str(u))}" target="{html.escape(str(v))}"><data key="d2">{int(w)}</data></edge>')
    lines += ["  </graph>", "</graphml>"]
    path.write_text("\n".join(lines), encoding="utf-8")


def build_network_payload(G) -> dict:
    n_nodes = G.number_of_nodes()
    n_edges = G.number_of_edges()
    density = round(nx.density(G), 4) if n_nodes > 1 else 0.0
    components = nx.number_connected_components(G) if n_nodes > 0 else 0
    deg = dict(G.degree())
    wdeg = dict(G.degree(weight="weight"))
    betw = nx.betweenness_centrality(G, normalized=True) if n_nodes > 2 else {n: 0.0 for n in G.nodes()}

    pos = nx.spring_layout(G, k=1.4 / max(1.0, (n_nodes ** 0.45)), iterations=70, seed=42, weight="weight") if n_nodes else {}
    if pos:
        xs = [p[0] for p in pos.values()]
        ys = [p[1] for p in pos.values()]
        xmin, xmax, ymin, ymax = min(xs), max(xs), min(ys), max(ys)
        xspan, yspan = max(xmax - xmin, 1e-6), max(ymax - ymin, 1e-6)
    else:
        xmin = ymin = 0.0
        xspan = yspan = 1.0

    nodes_out = []
    for nid, attrs in G.nodes(data=True):
        px, py = pos.get(nid, (0.0, 0.0))
        nodes_out.append({
            "id": nid,
            "label": attrs.get("label", nid),
            "kind": attrs.get("kind", "node"),
            "discipline": attrs.get("discipline", ""),
            "count": int(attrs.get("count", 1)),
            "degree": int(deg.get(nid, 0)),
            "wdegree": int(wdeg.get(nid, 0)),
            "betweenness": round(float(betw.get(nid, 0.0)), 4),
            "x": round(0.06 + 0.88 * (px - xmin) / xspan, 4),
            "y": round(0.08 + 0.84 * (py - ymin) / yspan, 4),
        })

    edges_out = [
        {"source": u, "target": v, "weight": int(a.get("weight", 1))}
        for u, v, a in G.edges(data=True)
    ]
    top_deg = sorted(nodes_out, key=lambda x: (-x["degree"], -x["wdegree"]))[:5]
    top_betw = sorted(nodes_out, key=lambda x: (-x["betweenness"], -x["degree"]))[:5]

    return {
        "metrics": {
            "nodes": n_nodes,
            "edges": n_edges,
            "density": density,
            "components": components,
            "top_degree": [{"id": x["id"], "label": x["label"], "value": x["degree"]} for x in top_deg],
            "top_betweenness": [{"id": x["id"], "label": x["label"], "value": x["betweenness"]} for x in top_betw],
        },
        "nodes": nodes_out,
        "edges": edges_out,
    }


def generate_explorer(
    config: dict,
    output_dir: Path,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> dict:
    """
    End-to-end build: import metadata/PDFs -> NLP & SNA -> write static web app.
    Returns summary statistics dict.
    """
    log = progress_cb or (lambda msg: None)

    meta_path = Path(config["metadata_path"])
    pdf_root = Path(config["pdf_root"]) if config.get("pdf_root") else None
    extract_pdfs = bool(config.get("extract_pdfs", True))

    # Optional alias map & taxonomy
    aliases_raw = config.get("author_aliases") or {}
    if isinstance(aliases_raw, str):
        ap = Path(aliases_raw).expanduser()
        if not ap.is_file():
            raise FileNotFoundError(f"Author aliases JSON file not found: {aliases_raw}")
        aliases_raw = json.loads(ap.read_text(encoding="utf-8"))
    if not isinstance(aliases_raw, dict):
        raise ValueError("Author aliases JSON must be a dictionary mapping alias -> canonical name.")
    aliases = {fold_ascii(k): v for k, v in aliases_raw.items()}

    taxonomy_raw = config.get("taxonomy") or {}
    if isinstance(taxonomy_raw, str):
        tp = Path(taxonomy_raw).expanduser()
        if not tp.is_file():
            raise FileNotFoundError(f"Theme taxonomy JSON file not found: {taxonomy_raw}")
        taxonomy_raw = json.loads(tp.read_text(encoding="utf-8"))
    if not isinstance(taxonomy_raw, dict):
        raise ValueError("Theme taxonomy JSON must be a dictionary mapping theme label -> list of regex patterns.")
    compiled_tax = {
        lbl: [re.compile(pat, re.I) for pat in pats]
        for lbl, pats in taxonomy_raw.items()
    }

    records = load_archive(meta_path, pdf_root=pdf_root, extract_pdfs=extract_pdfs, progress_cb=log)
    if not records:
        raise ValueError("No records found in the supplied metadata file.")

    # Compute pure-Python TF-IDF for semantic similarity + automatic keyword fallback
    log("Computing TF-IDF vectors and semantic article similarity...")
    docs = [r.get("text") or r.get("title") or r["id"] for r in records]
    tfidf_vecs, related_all = compute_pure_tfidf(docs)

    # Canonicalize authors, extract themes & disciplines
    log("Canonicalizing authors, mapping themes, and computing statistics...")
    articles_out = []
    author_arts = defaultdict(list)
    author_affil = {}
    author_orcid = {}
    theme_arts = defaultdict(list)
    theme_years = defaultdict(lambda: Counter())
    disc_arts = defaultdict(list)
    coauthor_edges = Counter()
    year_counts = Counter()
    by_year_type = {}
    lang_counts = Counter()

    for idx, rec in enumerate(records):
        canon_aus = []
        for pos_i, raw_a in enumerate(rec["authors"]):
            clean_a = re.sub(r"\s+", " ", raw_a.replace("ş", "ș").replace("ţ", "ț")).strip()
            ca = aliases.get(fold_ascii(clean_a), clean_a)
            if ca and ca not in canon_aus:
                canon_aus.append(ca)
            if pos_i < len(rec.get("affiliations", [])) and rec["affiliations"][pos_i]:
                author_affil.setdefault(ca, rec["affiliations"][pos_i])
            if pos_i < len(rec.get("orcids", [])) and rec["orcids"][pos_i]:
                author_orcid.setdefault(ca, rec["orcids"][pos_i])

        # Themes: taxonomy match -> author keywords -> TF-IDF fallback
        chosen_themes = []
        seen_t = set()
        if compiled_tax:
            blob_f = fold_ascii(rec.get("text", "")[:20000])
            title_f = fold_ascii(rec.get("title", "") + " " + rec.get("title_en", ""))
            scored = []
            for lbl, rxs in compiled_tax.items():
                th = sum(len(rx.findall(title_f)) for rx in rxs)
                bh = sum(len(rx.findall(blob_f)) for rx in rxs)
                if th > 0 or bh >= 2:
                    scored.append((th * 5.0 + min(bh, 10) * 0.7, lbl))
            scored.sort(key=lambda x: (-x[0], x[1]))
            for _, lbl in scored[:7]:
                chosen_themes.append(lbl)
                seen_t.add(fold_ascii(lbl))

        for k in rec.get("keywords", []):
            kf = fold_ascii(k)
            if kf and kf not in seen_t:
                chosen_themes.append(k)
                seen_t.add(kf)
            if len(chosen_themes) >= 8:
                break

        if len(chosen_themes) < 3:
            pairs = sorted(tfidf_vecs[idx].items(), key=lambda x: -x[1])
            for raw_term, _ in pairs:
                term = raw_term.title()
                tf = fold_ascii(term)
                if tf not in seen_t and len(term) >= 4:
                    chosen_themes.append(term)
                    seen_t.add(tf)
                if len(chosen_themes) >= 5:
                    break

        disc = rec.get("discipline") or rec.get("section") or "General"
        disciplines = [disc]

        related = [{"id": records[r_i]["id"], "score": round(sv, 3)} for r_i, sv in related_all[idx]]

        raw_abs = re.sub(r"\s+", " ", rec.get("abstract") or "").strip()
        if len(raw_abs) > 340:
            raw_abs = raw_abs[:340].rsplit(" ", 1)[0].rstrip(",;:- ") + "…"

        art = {
            "id": rec["id"],
            "year": rec["year"],
            "vol": rec["vol"],
            "type": rec["type"],
            "section": rec["section"],
            "disciplines": disciplines,
            "authors": canon_aus,
            "title": rec["title"],
            "title_en": rec["title_en"],
            "lang": rec["lang"],
            "pages": rec["pages"],
            "doi": rec["doi"],
            "url": rec["url"],
            "pdf": rec["pdf"],
            "keywords": chosen_themes,
            "related": related,
        }
        if raw_abs:
            art["abstract"] = raw_abs
        articles_out.append(art)

        y = art["year"]
        if y:
            year_counts[y] += 1
            ys = str(y)
            by_year_type.setdefault(ys, {"articles": 0, "reviews": 0})
            if art["type"] == "article":
                by_year_type[ys]["articles"] += 1
            else:
                by_year_type[ys]["reviews"] += 1
        lang_counts[art["lang"]] += 1
        for d in disciplines:
            disc_arts[d].append(art)
        for au in canon_aus:
            author_arts[au].append(art)
        if len(canon_aus) > 1:
            aus = sorted(canon_aus)
            for i in range(len(aus)):
                for j in range(i + 1, len(aus)):
                    coauthor_edges[(aus[i], aus[j])] += 1
        for kw in chosen_themes[:7]:
            theme_arts[kw].append(art)
            if y:
                theme_years[kw][y] += 1

    # Authors summary
    authors_out = []
    for au, arts in sorted(author_arts.items(), key=lambda x: (-len(x[1]), x[0])):
        d_c = Counter(d for a in arts for d in a["disciplines"])
        k_c = Counter(k for a in arts for k in a["keywords"])
        co_c = Counter(other for a in arts for other in a["authors"] if other != au)
        yrs = sorted({a["year"] for a in arts if a["year"]}) or [0]
        arts_c = sum(1 for a in arts if a["type"] == "article")
        authors_out.append({
            "name": au,
            "aliases": [],
            "affiliation": author_affil.get(au, ""),
            "orcid": author_orcid.get(au, ""),
            "count": len(arts),
            "articles_count": arts_c,
            "reviews_count": len(arts) - arts_c,
            "years": yrs,
            "disciplines": [d for d, _ in d_c.most_common(3)],
            "top_themes": [k for k, _ in k_c.most_common(8)],
            "coauthors": [{"name": c, "count": n} for c, n in co_c.most_common(6)],
            "article_ids": [a["id"] for a in sorted(arts, key=lambda x: -x["year"])],
        })

    # Themes summary
    min_theme_occ = 2 if len(articles_out) >= 20 else 1
    themes_out = []
    for kw, arts in sorted(theme_arts.items(), key=lambda x: (-len(x[1]), x[0])):
        if len(arts) < min_theme_occ:
            continue
        a_c = Counter(au for a in arts for au in a["authors"])
        d_c = Counter(d for a in arts for d in a["disciplines"])
        themes_out.append({
            "term": kw,
            "count": len(arts),
            "disciplines": [d for d, _ in d_c.most_common(2)],
            "top_authors": [au for au, _ in a_c.most_common(6)],
            "by_year": {str(y): c for y, c in sorted(theme_years[kw].items())},
            "article_ids": [a["id"] for a in sorted(arts, key=lambda x: -x["year"])],
        })

    # Disciplines summary
    disciplines_out = []
    for dname, arts in sorted(disc_arts.items(), key=lambda x: -len(x[1])):
        by_y = Counter(a["year"] for a in arts if a["year"])
        arts_c = sum(1 for a in arts if a["type"] == "article")
        au_tot, au_a, au_r, th_c = Counter(), Counter(), Counter(), Counter()
        for a in arts:
            for au in a["authors"]:
                au_tot[au] += 1
                if a["type"] == "article":
                    au_a[au] += 1
                else:
                    au_r[au] += 1
            for kw in a["keywords"]:
                th_c[kw] += 1
        disciplines_out.append({
            "name": dname,
            "count": len(arts),
            "articles_count": arts_c,
            "reviews_count": len(arts) - arts_c,
            "by_year": {str(y): c for y, c in sorted(by_y.items())},
            "top_authors": [
                {"name": au, "count": cnt, "articles": au_a[au], "reviews": au_r[au]}
                for au, cnt in au_tot.most_common(20)
            ],
            "top_themes": [t for t, _ in th_c.most_common(12)],
            "article_ids": [a["id"] for a in sorted(arts, key=lambda x: -x["year"])],
        })

    # Build 3 SNA networks (uses NetworkX when installed, pure-Python fallback otherwise)
    log("Building 2-mode, co-authorship, and topic co-occurrence networks...")
    au_map = {a["name"]: a for a in authors_out}
    th_map = {t["term"]: t for t in themes_out}

    co_nodes, co_edges = {}, []
    for (u, v), w in coauthor_edges.items():
        for name in (u, v):
            co_nodes.setdefault(name, {"label": name, "kind": "author", "discipline": (au_map.get(name, {}).get("disciplines") or [""])[0], "count": au_map.get(name, {}).get("count", 1)})
        co_edges.append((u, v, w))

    top_t_set = {t["term"] for t in themes_out[:75]}
    t_pairs = Counter()
    for a in articles_out:
        kws = sorted({k for k in a["keywords"][:7] if k in top_t_set})
        for i in range(len(kws)):
            for j in range(i + 1, len(kws)):
                t_pairs[(kws[i], kws[j])] += 1
    top_nodes, top_edges = {}, []
    for (u, v), w in t_pairs.items():
        for term in (u, v):
            top_nodes.setdefault(term, {"label": term, "kind": "theme", "discipline": (th_map.get(term, {}).get("disciplines") or [""])[0], "count": th_map.get(term, {}).get("count", 1)})
        top_edges.append((u, v, w))

    top_a_set = {a["name"] for a in authors_out[:45]}
    top_t_2m = {t["term"] for t in themes_out[:55]}
    bi_w = Counter()
    for a in articles_out:
        for au in [x for x in a["authors"] if x in top_a_set]:
            for kw in [x for x in a["keywords"][:6] if x in top_t_2m]:
                bi_w[(au, kw)] += 1
    bi_nodes, bi_edges = {}, []
    for (au, kw), w in bi_w.items():
        aid, tid = f"A::{au}", f"T::{kw}"
        bi_nodes.setdefault(aid, {"label": au, "kind": "author", "discipline": (au_map.get(au, {}).get("disciplines") or [""])[0], "count": au_map.get(au, {}).get("count", 1)})
        bi_nodes.setdefault(tid, {"label": kw, "kind": "theme", "discipline": (th_map.get(kw, {}).get("disciplines") or [""])[0], "count": th_map.get(kw, {}).get("count", 1)})
        bi_edges.append((aid, tid, w))

    # Assemble static output directory
    log(f"Writing static web application to {output_dir}...")
    for sub in ("css", "js", "data", "networks"):
        (output_dir / sub).mkdir(parents=True, exist_ok=True)

    def _to_nx(nd, el):
        G = nx.Graph()
        for nid, a in nd.items():
            G.add_node(nid, **a)
        for u, v, w in el:
            G.add_edge(u, v, weight=w)
        return G

    if nx is not None:
        G_bi, G_co, G_top = _to_nx(bi_nodes, bi_edges), _to_nx(co_nodes, co_edges), _to_nx(top_nodes, top_edges)
        nx.write_graphml(G_bi, output_dir / "networks" / "bipartite_authors_themes.graphml")
        nx.write_graphml(G_co, output_dir / "networks" / "coauthorship.graphml")
        nx.write_graphml(G_top, output_dir / "networks" / "topic_cooccurrence.graphml")
        networks_payload = {
            "bipartite": build_network_payload(G_bi),
            "coauthorship": build_network_payload(G_co),
            "topics": build_network_payload(G_top),
        }
    else:
        write_simple_graphml(output_dir / "networks" / "bipartite_authors_themes.graphml", bi_nodes, bi_edges)
        write_simple_graphml(output_dir / "networks" / "coauthorship.graphml", co_nodes, co_edges)
        write_simple_graphml(output_dir / "networks" / "topic_cooccurrence.graphml", top_nodes, top_edges)
        networks_payload = {
            "bipartite": build_network_payload_simple(bi_nodes, bi_edges),
            "coauthorship": build_network_payload_simple(co_nodes, co_edges),
            "topics": build_network_payload_simple(top_nodes, top_edges),
        }

    total_arts = sum(1 for a in articles_out if a["type"] == "article")
    yrs_all = sorted(year_counts.keys()) or [2026]
    explorer_payload = {
        "journal": config.get("journal_title", "Academic Journal"),
        "stats": {
            "articles": len(articles_out),
            "articles_only": total_arts,
            "reviews_only": len(articles_out) - total_arts,
            "multi_author_works": sum(1 for a in articles_out if len(a["authors"]) > 1),
            "avg_per_volume": round(len(articles_out) / max(1, len(yrs_all)), 1),
            "authors": len(authors_out),
            "themes": len(themes_out),
            "coauthorships": len(coauthor_edges),
            "year_min": yrs_all[0],
            "year_max": yrs_all[-1],
            "languages": dict(lang_counts.most_common()),
            "by_year": {str(y): c for y, c in sorted(year_counts.items())},
            "by_year_type": dict(sorted(by_year_type.items())),
        },
        "disciplines": disciplines_out,
        "authors": authors_out,
        "themes": themes_out[:250],
        "coauthorships": [{"source": a, "target": b, "weight": w} for (a, b), w in coauthor_edges.most_common()],
        "articles": articles_out,
    }

    (output_dir / "data" / "explorer_data.json").write_text(json.dumps(explorer_payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (output_dir / "data" / "networks_data.json").write_text(json.dumps(networks_payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    # Copy JS & CSS templates + inject custom branding palette override
    shutil.copy2(TEMPLATES_DIR / "style.css", output_dir / "css" / "style.css")
    shutil.copy2(TEMPLATES_DIR / "explorer.css", output_dir / "css" / "explorer.css")
    shutil.copy2(TEMPLATES_DIR / "ui.js", output_dir / "js" / "ui.js")
    shutil.copy2(TEMPLATES_DIR / "explorer.js", output_dir / "js" / "explorer.js")

    def _safe_hex(val: Optional[str], fallback: str) -> str:
        if val and re.match(r"^#[0-9A-Fa-f]{3,8}$", str(val).strip()):
            return str(val).strip()
        return fallback

    preset = PRESET_THEMES.get(config.get("preset", "archival_paper"), PRESET_THEMES["archival_paper"])
    brand_css = (
        "\n/* Custom Journal Branding */\n"
        f':root, [data-theme="paper"] {{\n'
        f'  --bg: {_safe_hex(config.get("color_bg"), preset["bg"])};\n'
        f'  --surface: {_safe_hex(config.get("color_surface"), preset["surface"])};\n'
        f'  --brown: {_safe_hex(config.get("color_primary"), preset["primary"])};\n'
        f'  --accent: {_safe_hex(config.get("color_accent"), preset["accent"])};\n'
        f'  --dim: {preset["dim"]};\n'
        f'  --line: {preset["line"]};\n'
        "}\n"
    )
    with (output_dir / "css" / "explorer.css").open("a", encoding="utf-8") as cf:
        cf.write(brand_css)

    # Render branded index.html (explorer entry page)
    j_title = html.escape(config.get("journal_title", "Journal Explorer"))
    j_sub = html.escape(config.get("journal_subtitle", "Interactive authors, disciplines, themes, statistics & social network workbench."))
    j_issn = html.escape(config.get("issn", ""))
    j_pub = html.escape(config.get("publisher", ""))
    j_home = html.escape(config.get("homepage_url", "#"))
    yr_span = f"{yrs_all[0]}–{yrs_all[-1]}"

    tpl = (TEMPLATES_DIR / "index.html").read_text(encoding="utf-8")
    rendered = (
        tpl.replace("{{JOURNAL_TITLE}}", j_title)
        .replace("{{JOURNAL_SUBTITLE}}", j_sub)
        .replace("{{JOURNAL_ISSN}}", j_issn)
        .replace("{{JOURNAL_PUBLISHER}}", j_pub)
        .replace("{{HOMEPAGE_URL}}", j_home)
        .replace("{{YEAR_SPAN}}", yr_span)
        .replace("{{STAT_ARTICLES}}", str(len(articles_out)))
        .replace("{{STAT_AUTHORS}}", str(len(authors_out)))
        .replace("{{STAT_THEMES}}", str(len(themes_out)))
        .replace("{{STAT_COAUTH}}", str(len(coauthor_edges)))
    )
    (output_dir / "index.html").write_text(rendered, encoding="utf-8")

    # Write a deployment & installation guide right inside the exported folder
    deploy_txt = (
        f"================================================================\n"
        f"{config.get('journal_title', 'JournalExplorer')} — Static Web App\n"
        f"================================================================\n\n"
        f"This folder is a 100% static web application (HTML, CSS, JS, JSON).\n"
        f"It requires NO database, NO PHP, and NO backend server.\n\n"
        f"CONTENTS\n"
        f"  index.html          Main Explorer page\n"
        f"  css/                Stylesheets & custom journal palette\n"
        f"  js/                 Interactive viewer & theme switcher\n"
        f"  data/               Pre-computed corpus & network JSON files\n"
        f"  networks/           Agna & Gephi compatible .graphml files\n\n"
        f"OPTION 1: INSTALL ON YOUR EXISTING JOURNAL WEBSITE (cPanel / FTP / SFTP)\n"
        f"  1. Upload this entire folder into a subfolder on your web server,\n"
        f"     for example: public_html/explorer/\n"
        f"  2. Visit https://your-journal.org/explorer/ in your browser.\n"
        f"  3. Add a link to /explorer/ from your journal's Homepage or News page.\n"
        f"     (No need to modify existing issue or article pages.)\n\n"
        f"OPTION 2: FREE HOSTING ON GITHUB PAGES\n"
        f"  1. Create a GitHub repository and upload all files in this folder.\n"
        f"  2. Go to Settings -> Pages -> Deploy from branch (main / root).\n"
        f"  3. Your Explorer will be live at https://<user>.github.io/<repo>/.\n\n"
        f"OPTION 3: FREE HOSTING ON NETLIFY (DRAG & DROP)\n"
        f"  1. Go to https://app.netlify.com/drop\n"
        f"  2. Drag and drop this entire folder onto the page.\n\n"
        f"OPTION 4: PREVIEW LOCALLY ON YOUR COMPUTER\n"
        f"  Note: Double-clicking index.html (file://) is blocked by browsers\n"
        f"  from fetching local JSON files. Instead, run a local HTTP server:\n"
        f"    cd \"{output_dir}\"\n"
        f"    python3 -m http.server 8080\n"
        f"  Then open http://localhost:8080/ in your browser.\n"
    )
    (output_dir / "DEPLOY.txt").write_text(deploy_txt, encoding="utf-8")
    log("Build complete! Static web app and DEPLOY.txt are ready.")

    return {
        "output_dir": str(output_dir),
        "articles": len(articles_out),
        "authors": len(authors_out),
        "themes": len(themes_out),
        "disciplines": len(disciplines_out),
        "coauthorships": len(coauthor_edges),
    }
