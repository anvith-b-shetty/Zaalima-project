"""
Research Paper Ingestion, Preview Text Extraction, and Structured Information Extractor.

Supports PDF (via pypdf/PyMuPDF when installed, or built-in zlib PDF stream parser),
Markdown (.md), LaTeX (.tex), and Plain Text (.txt) papers.
"""

import base64
from collections import Counter
import hashlib
import io
import re
from typing import Optional
import uuid
import zlib

from .models import Citation, ExtractedResearchInfo, UploadedPaper


STOPWORDS = {
    "the", "and", "for", "that", "with", "this", "from", "were", "have", "are",
    "was", "into", "using", "such", "also", "been", "than", "more", "which",
    "these", "their", "between", "across", "based", "study", "paper", "results",
    "method", "methods", "data", "analysis", "show", "shown", "our", "can", "may",
    "not", "but", "all", "one", "two", "three", "when", "where", "while", "both",
}

SECTION_PATTERNS = [
    ("Abstract", r"(?im)^\s*(?:#+\s*)?(?:\d+\.?\s*)?(?:\\begin\{abstract\}|abstract)\b[:\s]*$"),
    ("Introduction", r"(?im)^\s*(?:#+\s*)?(?:\d+\.?\s*|I\.?\s*)?(?:\\section\{)?introduction\}?\s*$"),
    ("Related Work", r"(?im)^\s*(?:#+\s*)?(?:\d+\.?\s*|II\.?\s*)?(?:\\section\{)?related\s+work\}?\s*$"),
    ("Methodology", r"(?im)^\s*(?:#+\s*)?(?:\d+\.?\s*|III\.?\s*)?(?:\\section\{)?(?:methodology|methods|materials\s+and\s+methods|approach)\}?\s*$"),
    ("Experiments & Results", r"(?im)^\s*(?:#+\s*)?(?:\d+\.?\s*|IV\.?\s*)?(?:\\section\{)?(?:experiments|results|experimental\s+results|evaluation|experiments\s*&\s*results)\}?\s*$"),
    ("Discussion", r"(?im)^\s*(?:#+\s*)?(?:\d+\.?\s*|V\.?\s*)?(?:\\section\{)?discussion\}?\s*$"),
    ("Conclusion", r"(?im)^\s*(?:#+\s*)?(?:\d+\.?\s*|VI\.?\s*)?(?:\\section\{)?(?:conclusion|conclusions)\}?\s*$"),
    ("References", r"(?im)^\s*(?:#+\s*)?(?:\d+\.?\s*)?(?:\\section\{)?references\}?\s*$"),
]


def _split_authors(raw: str) -> list[str]:
    """Split author string while preserving 'Last, F.' academic initial formatting."""
    raw = raw.strip()
    if not raw:
        return []
    if ";" in raw or "\\and" in raw:
        parts = re.split(r";|\\and", raw)
        return [p.strip() for p in parts if p.strip()][:8]
    if re.search(r"[A-Za-z]+,\s*[A-Z]\.", raw):
        parts = re.split(r"(?<=\.)\s*,\s*", raw)
        return [p.strip().rstrip(",") for p in parts if p.strip()][:8]
    parts = re.split(r",\s*|\s+and\s+", raw)
    return [p.strip() for p in parts if p.strip()][:8]


def _extract_pdf_text_fallback(pdf_bytes: bytes) -> tuple[list[str], dict[str, str]]:
    """Pure-Python PDF text and /Info metadata extractor using zlib stream decompression."""
    metadata: dict[str, str] = {}

    for key in ("Title", "Author", "Subject"):
        m = re.search(
            rf"/{key}\s*\(([^)]+)\)",
            pdf_bytes.decode("latin-1", errors="ignore")
        )
        if m:
            metadata[key.lower()] = m.group(1).strip()

    raw_latin = pdf_bytes.decode("latin-1", errors="ignore")
    page_matches = re.findall(r"/Type\s*/Page(?!s)\b", raw_latin)
    page_count = max(1, len(page_matches))

    text_chunks: list[str] = []

    def _parse_pdf_operators(stream_text: str) -> list[str]:
        found: list[str] = []

        for match in re.finditer(
            r"\(([^()\\]*(?:\\.[^()\\]*)*)\)\s*Tj",
            stream_text
        ):
            cleaned = (
                match.group(1)
                .replace(r"\(", "(")
                .replace(r"\)", ")")
                .replace(r"\\", "\\")
            )
            if cleaned.strip():
                found.append(cleaned)

        for arr_match in re.finditer(r"\[([^\]]+)\]\s*TJ", stream_text):
            parts = re.findall(
                r"\(([^()\\]*(?:\\.[^()\\]*)*)\)",
                arr_match.group(1)
            )
            joined = "".join(
                p.replace(r"\(", "(").replace(r"\)", ")")
                for p in parts
            )
            if joined.strip():
                found.append(joined)

        return found

    # Extract from uncompressed and FlateDecode streams.
    for stream_match in re.finditer(
        rb"stream\r?\n(.*?)\r?\nendstream",
        pdf_bytes,
        re.DOTALL
    ):
        stream_data = stream_match.group(1)
        decoded_stream: Optional[str] = None

        try:
            decompressed = zlib.decompress(stream_data)
            decoded_stream = decompressed.decode("latin-1", errors="ignore")
        except Exception:
            decoded_stream = stream_data.decode("latin-1", errors="ignore")

        if decoded_stream:
            ops = _parse_pdf_operators(decoded_stream)
            if ops:
                text_chunks.append(" ".join(ops))

    if not text_chunks:
        for bt in re.finditer(r"BT(.*?)ET", raw_latin, re.DOTALL):
            ops = _parse_pdf_operators(bt.group(1))
            if ops:
                text_chunks.append(" ".join(ops))

    full_text = "\n\n".join(text_chunks).strip()

    if not full_text:
        full_text = (
            "(Binary PDF uploaded; scanned or image-only PDF pages "
            "can be previewed in the embedded PDF viewer.)"
        )

    if len(text_chunks) >= page_count and page_count > 1:
        per_page = max(1, len(text_chunks) // page_count)
        pages = [
            "\n".join(
                text_chunks[
                    i * per_page:
                    (i + 1) * per_page if i < page_count - 1
                    else len(text_chunks)
                ]
            )
            for i in range(page_count)
        ]
    else:
        pages = (
            [full_text] + [""] * (page_count - 1)
            if page_count > 1 else [full_text]
        )

    return [p.strip() for p in pages], metadata


def extract_pdf_pages(pdf_bytes: bytes) -> tuple[list[str], dict[str, str]]:
    """Extract per-page text and metadata, falling back when PDF libraries return no useful data."""

    # 1. Try pypdf.
    try:
        import pypdf

        reader = pypdf.PdfReader(io.BytesIO(pdf_bytes))
        pages = [(page.extract_text() or "").strip() for page in reader.pages]
        meta_raw = reader.metadata or {}

        meta = {
            "title": str(meta_raw.get("/Title", "") or "").strip(),
            "author": str(meta_raw.get("/Author", "") or "").strip(),
        }

        if any(pages) or any(meta.values()):
            return (pages or [""], meta)

    except Exception:
        pass

    # 2. Try PyMuPDF.
    try:
        import fitz

        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        pages = [page.get_text("text").strip() for page in doc]
        meta_raw = doc.metadata or {}

        meta = {
            "title": str(meta_raw.get("title", "") or "").strip(),
            "author": str(meta_raw.get("author", "") or "").strip(),
        }

        if any(pages) or any(meta.values()):
            return (pages or [""], meta)

    except Exception:
        pass

    # 3. Pure-Python zlib fallback.
    return _extract_pdf_text_fallback(pdf_bytes)


def extract_research_information(text: str, filename: str = "") -> ExtractedResearchInfo:
    """Extract structured sections, findings, statistics, equations, and refs from paper text."""
    if not text or not text.strip():
        return ExtractedResearchInfo(title=filename)

    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    title = ""
    tex_title = re.search(r"\\title\{([^}]+)\}", text)
    md_title = re.search(r"(?m)^#\s+(.+)$", text)

    if tex_title:
        title = tex_title.group(1).strip()
    elif md_title:
        title = md_title.group(1).strip()
    elif lines:
        title = lines[0][:140]
    else:
        title = filename

    authors: list[str] = []
    tex_author = re.search(r"\\author\{([^}]+)\}", text)
    line_author = re.search(r"(?im)^(?:authors?|by)\s*[:\-]\s*(.+)$", text)

    if tex_author:
        authors = _split_authors(tex_author.group(1))
    elif line_author:
        authors = _split_authors(line_author.group(1))

    sections: dict[str, str] = {}
    heading_positions: list[tuple[int, str, int]] = []

    for sec_name, pat in SECTION_PATTERNS:
        for m in re.finditer(pat, text):
            heading_positions.append((m.start(), sec_name, m.end()))

    heading_positions.sort(key=lambda x: x[0])

    for idx, (_, sec_name, end_pos) in enumerate(heading_positions):
        next_start = (
            heading_positions[idx + 1][0]
            if idx + 1 < len(heading_positions)
            else len(text)
        )

        body = text[end_pos:next_start].strip()
        body = body.replace("\\end{abstract}", "").strip()

        if body and sec_name not in sections:
            sections[sec_name] = body[:1800]

    abstract = sections.get("Abstract", "")

    if not abstract:
        abs_tex = re.search(
            r"\\begin\{abstract\}(.*?)\\end\{abstract\}",
            text,
            re.DOTALL
        )
        if abs_tex:
            abstract = abs_tex.group(1).strip()
        elif len(lines) > 1:
            abstract = " ".join(lines[1:5])[:650]

    sentences = re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", text))

    finding_markers = (
        "demonstrate", "significant", "correlat", "outperform", "confirm",
        "novel", "evidence", "p <", "p=", "improve", "reduce", "suppress",
        "increase",
    )

    key_findings: list[str] = []

    for sent in sentences:
        clean_s = sent.strip()

        if 35 <= len(clean_s) <= 280 and any(
            k in clean_s.lower() for k in finding_markers
        ):
            if clean_s not in key_findings:
                key_findings.append(clean_s)

        if len(key_findings) >= 6:
            break

    stat_metrics: list[dict[str, str]] = []
    seen_stats: set[str] = set()

    stat_patterns = [
        ("P-Value", r"(?i)\bp\s*[=<>≤]\s*0?\.\d+(?:e-?\d+)?"),
        ("Correlation / R²", r"(?i)(?:r\^?2|pearson\s*r|r)\s*=\s*-?\d+\.\d+"),
        ("Confidence Interval", r"(?i)\d{2}%\s*CI\s*[:\[]?\s*-?\d+\.\d+\s*(?:,|to|-|–)\s*-?\d+\.\d+\]?"),
        ("Sample Size", r"(?i)\bn\s*=\s*\d[\d,]*"),
        ("Accuracy / Score", r"(?i)(?:accuracy|f1|auc|ic50)\s*[=:]\s*\d+(?:\.\d+)?\s*%"),
    ]

    for metric_type, pat in stat_patterns:
        for m in re.finditer(pat, text):
            val = m.group(0).strip()

            if val not in seen_stats:
                seen_stats.add(val)
                stat_metrics.append({"metric": metric_type, "value": val})

            if len(stat_metrics) >= 12:
                break

    equations: list[str] = []

    for eq in re.findall(
        r"\$\$([^$]+)\$\$|\\begin\{equation\*?\}(.*?)\\end\{equation\*?\}",
        text,
        re.DOTALL
    ):
        expr = (eq[0] or eq[1]).strip()

        if expr and expr not in equations:
            equations.append(expr)

    if not equations:
        for inline_eq in re.findall(r"\$([^$\n]{4,80})\$", text):
            if any(op in inline_eq for op in ("=", "<", ">", "\\", "^", "_")):
                if inline_eq.strip() not in equations:
                    equations.append(inline_eq.strip())

                if len(equations) >= 5:
                    break

    references: list[str] = []

    for pat in (
        r"(?i)arxiv:\s*\d{4}\.\d{4,5}",
        r"(?i)10\.\d{4,9}/[-._;()/:A-Z0-9]+",
        r"(?i)pmid:\s*\d{6,10}",
    ):
        for m in re.finditer(pat, text):
            ref = m.group(0).strip().rstrip(".")

            if ref not in references:
                references.append(ref)

    figure_mentions: list[str] = []

    for m in re.finditer(
        r"(?i)(?:figure|fig\.|table)\s+\d+[a-z]?(?:\s*[:\-]\s*[^\n.]{5,100})?",
        text
    ):
        mention = re.sub(r"\s+", " ", m.group(0).strip())

        if mention not in figure_mentions:
            figure_mentions.append(mention)

        if len(figure_mentions) >= 10:
            break

    words = [
        w.lower()
        for w in re.findall(r"[A-Za-z]{4,}", text)
        if w.lower() not in STOPWORDS
    ]

    keywords = [w for w, _ in Counter(words).most_common(8)]

    return ExtractedResearchInfo(
        title=title,
        authors=authors,
        abstract=abstract,
        sections=sections,
        key_findings=key_findings,
        statistical_metrics=stat_metrics,
        equations=equations[:8],
        references=references[:12],
        figure_mentions=figure_mentions,
        keywords=keywords,
    )


def parse_uploaded_file(
    filename: str,
    content_bytes: bytes,
    title_override: str = "",
    authors_override: Optional[list[str]] = None,
    year_override: Optional[int] = None,
    source_override: str = "upload",
    doi_or_url: Optional[str] = None,
    domain: str = "General Science",
    tags: Optional[list[str]] = None,
) -> UploadedPaper:
    """Parse an uploaded research paper file and return a populated UploadedPaper record."""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "txt"
    fmt = ext if ext in ("pdf", "txt", "md", "tex") else "txt"

    meta: dict[str, str] = {}

    if fmt == "pdf":
        pages_text, meta = extract_pdf_pages(content_bytes)
        raw_text = "\n\n".join(p for p in pages_text if p).strip()

        if not raw_text:
            raw_text = "(PDF content uploaded; preview available in embedded reader.)"
    else:
        raw_text = content_bytes.decode("utf-8", errors="replace").strip()

        if len(raw_text) > 2200:
            pages_text = [
                raw_text[i:i + 2200]
                for i in range(0, len(raw_text), 2200)
            ]
        else:
            pages_text = [raw_text]

    extracted = extract_research_information(raw_text, filename=filename)

    resolved_title = (
        title_override.strip()
        or meta.get("title")
        or extracted.title
        or filename
    )

    resolved_authors = (
        authors_override
        if authors_override
        else (_split_authors(meta.get("author", "")) or extracted.authors)
    )

    extracted.title = resolved_title

    if resolved_authors:
        extracted.authors = resolved_authors

    src_val = (
        source_override
        if source_override in ("arxiv", "pubmed", "biorxiv", "upload")
        else "upload"
    )

    sha = hashlib.sha256(content_bytes).hexdigest()[:16]
    words = len(re.findall(r"\S+", raw_text))

    return UploadedPaper(
        paper_id=f"paper-{uuid.uuid4().hex[:8]}",
        filename=filename,
        file_format=fmt,  # type: ignore[arg-type]
        file_size_bytes=len(content_bytes),
        sha256=sha,
        title=resolved_title,
        authors=resolved_authors,
        year=year_override,
        source=src_val,  # type: ignore[arg-type]
        doi_or_url=doi_or_url.strip() if doi_or_url else None,
        domain=domain,
        tags=tags or extracted.keywords[:4],
        page_count=max(1, len(pages_text)),
        word_count=words,
        pages_text=pages_text,
        raw_text=raw_text,
        file_base64=base64.b64encode(content_bytes).decode("utf-8"),
        ingestion_status="extracted",
        extracted_info=extracted,
    )


def paper_to_citation(
    paper: UploadedPaper,
    similarity_score: float = 0.90
) -> Citation:
    """Convert an UploadedPaper and its extracted findings into a Citation record."""
    findings = (
        " ".join(paper.extracted_info.key_findings[:2])
        if paper.extracted_info.key_findings
        else (
            paper.extracted_info.abstract[:220]
            or f"Uploaded research paper ({paper.filename})."
        )
    )

    src = paper.source if paper.source in ("arxiv", "pubmed", "biorxiv") else "manual"

    return Citation(
        citation_id=paper.paper_id,
        title=paper.title or paper.filename,
        authors=paper.authors,
        year=paper.year,
        source=src,  # type: ignore[arg-type]
        url=paper.doi_or_url,
        abstract=paper.extracted_info.abstract or paper.raw_text[:600],
        similarity_score=similarity_score,
        key_findings=findings,
    )