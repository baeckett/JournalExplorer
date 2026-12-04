"""
Flexible bibliographic metadata & PDF text importers for JournalExplorer.
Supports JSON, CSV, and BibTeX (.bib) metadata files plus optional local PDF
full-text extraction via pypdf.
"""
import csv
import json
import re
from pathlib import Path
from typing import Callable, Optional


def _split_list(val, split_commas: bool = True) -> list[str]:
    if not val:
        return []
    if isinstance(val, list):
        return [str(x).strip() for x in val if str(x).strip()]
    pattern = r"[;|,]" if split_commas else r"[;|]"
    return [x.strip() for x in re.split(pattern, str(val)) if x.strip()]


def _split_authors(val) -> list[str]:
    if not val:
        return []
    if isinstance(val, list):
        return [str(x).strip() for x in val if str(x).strip()]
    s = str(val).strip()
    if " and " in s:
        parts = [p.strip() for p in re.split(r"\s+and\s+", s) if p.strip()]
    elif ";" in s:
        parts = [p.strip() for p in s.split(";") if p.strip()]
    elif "|" in s:
        parts = [p.strip() for p in s.split("|") if p.strip()]
    elif "," in s:
        comma_parts = [p.strip() for p in s.split(",") if p.strip()]
        # Single "Last, First" author (no space in first token) vs comma-separated full names
        if len(comma_parts) == 2 and " " not in comma_parts[0]:
            parts = [s]
        else:
            parts = comma_parts
    else:
        parts = [s]
    out = []
    for p in parts:
        # Convert "Last, First" (BibTeX) to "First Last"
        if "," in p and len(p.split(",")) == 2:
            last, first = [x.strip() for x in p.split(",")]
            out.append(f"{first} {last}".strip())
        else:
            out.append(p)
    return out


def _clean_pdf_text(raw: str) -> str:
    if not raw:
        return ""
    text = raw.replace("\u00ad", "").replace("\u00a0", " ")
    text = re.sub(r"([A-Za-zÀ-ž])-\s*\n\s*([a-zà-ž])", r"\1\2", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_pdf_text(pdf_path: Path) -> str:
    try:
        from pypdf import PdfReader
        reader = PdfReader(str(pdf_path))
        pages = [(p.extract_text() or "") for p in reader.pages]
        return _clean_pdf_text("\n\n".join(pages))
    except Exception:
        return ""


def load_json_records(path: Path) -> list[dict]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    items = raw["records"] if isinstance(raw, dict) and "records" in raw else raw
    out = []
    for i, r in enumerate(items, 1):
        out.append({
            "id": str(r.get("id") or f"rec_{i:04d}"),
            "year": int(r.get("year") or 0),
            "vol": r.get("vol") or r.get("volume") or "",
            "type": str(r.get("type") or "article").lower(),
            "section": str(r.get("section") or ""),
            "discipline": str(r.get("discipline") or ""),
            "authors": _split_authors(r.get("authors") or r.get("author")),
            "title": str(r.get("title") or ""),
            "title_en": str(r.get("title_en") or ""),
            "lang": str(r.get("lang") or r.get("language") or "en").lower()[:2],
            "pages": str(r.get("pages") or ""),
            "doi": str(r.get("doi") or ""),
            "url": str(r.get("url") or ""),
            "pdf": str(r.get("pdf") or ""),
            "keywords": _split_list(r.get("keywords")),
            "abstract": str(r.get("abstract") or ""),
            "affiliations": _split_list(r.get("affiliations") or r.get("affiliation"), split_commas=False),
            "orcids": _split_list(r.get("orcids") or r.get("orcid")),
        })
    return out


def load_csv_records(path: Path) -> list[dict]:
    out = []
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for i, r in enumerate(reader, 1):
            norm = {k.strip().lower(): (v or "").strip() for k, v in r.items() if k}
            yr = re.search(r"\d{4}", norm.get("year", ""))
            out.append({
                "id": norm.get("id") or f"rec_{i:04d}",
                "year": int(yr.group(0)) if yr else 0,
                "vol": norm.get("vol") or norm.get("volume") or "",
                "type": (norm.get("type") or norm.get("article_type") or "article").lower(),
                "section": norm.get("section") or norm.get("section_en") or "",
                "discipline": norm.get("discipline") or norm.get("section_en") or "",
                "authors": _split_authors(norm.get("authors") or norm.get("author")),
                "title": norm.get("title") or norm.get("title_cuprins") or "",
                "title_en": norm.get("title_en") or "",
                "lang": (norm.get("lang") or norm.get("language") or norm.get("article_language") or "en").lower()[:2],
                "pages": norm.get("pages") or norm.get("page_range") or "",
                "doi": norm.get("doi") or norm.get("zenodo_doi") or "",
                "url": norm.get("url") or "",
                "pdf": norm.get("pdf") or "",
                "keywords": _split_list(norm.get("keywords")),
                "abstract": norm.get("abstract") or "",
                "affiliations": _split_list(norm.get("affiliations") or norm.get("affiliation"), split_commas=False),
                "orcids": _split_list(norm.get("orcids") or norm.get("orcid")),
            })
    return out


def load_bibtex_records(path: Path) -> list[dict]:
    txt = path.read_text(encoding="utf-8", errors="ignore").replace("\r\n", "\n")
    entries = re.split(r"(?m)^(?=\s*@\w+\s*\{)", txt)
    out = []
    for i, block in enumerate(entries, 1):
        m_head = re.match(r"@(\w+)\s*\{\s*([^,\s]+)\s*,", block.strip())
        if not m_head:
            continue
        entry_type = m_head.group(1).lower()
        if entry_type in ("comment", "preamble", "string"):
            continue
        rec_id = m_head.group(2).strip()
        fields = {}
        for fm in re.finditer(r"(\w+)\s*=\s*(?:\{((?:[^{}]|\{[^{}]*\})*)\}|\"([^\"]*)\"|(\d+))", block, re.S):
            k = fm.group(1).lower()
            v = fm.group(2) if fm.group(2) is not None else (fm.group(3) if fm.group(3) is not None else fm.group(4))
            fields[k] = re.sub(r"\s+", " ", (v or "").replace("{", "").replace("}", "")).strip()
        yr = re.search(r"\d{4}", fields.get("year", ""))
        title = fields.get("title", "")
        is_rev = title.lower().startswith("review of:") or "review" in fields.get("note", "").lower()
        out.append({
            "id": rec_id or f"bib_{i:04d}",
            "year": int(yr.group(0)) if yr else 0,
            "vol": fields.get("volume", ""),
            "type": "review" if is_rev else "article",
            "section": fields.get("section", ""),
            "discipline": fields.get("discipline") or fields.get("subject") or "",
            "authors": _split_authors(fields.get("author", "")),
            "title": title,
            "title_en": fields.get("title_en", ""),
            "lang": (fields.get("language") or "en").lower()[:2],
            "pages": fields.get("pages", ""),
            "doi": fields.get("doi", ""),
            "url": fields.get("url", ""),
            "pdf": fields.get("file") or fields.get("pdf") or "",
            "keywords": _split_list(fields.get("keywords", "")),
            "abstract": fields.get("abstract", ""),
            "affiliations": [],
            "orcids": [],
        })
    return out


def load_archive(
    metadata_path: Path,
    pdf_root: Optional[Path] = None,
    extract_pdfs: bool = True,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> list[dict]:
    if not metadata_path.is_file():
        raise FileNotFoundError(f"Metadata file not found: {metadata_path}")

    ext = metadata_path.suffix.lower()
    if ext == ".json":
        records = load_json_records(metadata_path)
    elif ext == ".csv":
        records = load_csv_records(metadata_path)
    elif ext == ".bib":
        records = load_bibtex_records(metadata_path)
    else:
        raise ValueError(f"Unsupported metadata format: {ext} (use .json, .csv, or .bib)")

    if progress_cb:
        progress_cb(f"Loaded {len(records)} bibliographic records from {metadata_path.name}.")

    pypdf_available = True
    if extract_pdfs and pdf_root:
        try:
            import pypdf  # noqa: F401
        except ImportError:
            pypdf_available = False
            if progress_cb:
                progress_cb("Notice: 'pypdf' is not installed — skipping PDF full-text extraction (install with 'pip install pypdf' to enable).")

    extracted = 0
    for idx, rec in enumerate(records, 1):
        text_parts = [rec.get("title", ""), rec.get("title_en", ""), rec.get("abstract", "")]
        if extract_pdfs and pypdf_available and pdf_root and rec.get("pdf"):
            pdf_file = pdf_root / rec["pdf"].split("#")[0]
            if pdf_file.is_file() and pdf_file.suffix.lower() == ".pdf":
                body = extract_pdf_text(pdf_file)
                if body:
                    text_parts.append(body)
                    extracted += 1
        rec["text"] = "\n\n".join(p for p in text_parts if p).strip()
        if progress_cb and idx % 50 == 0:
            progress_cb(f"Processed {idx}/{len(records)} records ({extracted} PDFs extracted)...")

    if progress_cb:
        progress_cb(f"Finished text preparation ({extracted} PDFs extracted).")
    return records
