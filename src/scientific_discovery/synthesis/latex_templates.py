"""
Academic LaTeX Templates and BibTeX Citation Builder (Week 4).

Supports NeurIPS, ICML, and IEEE publication styles for formatting
autonomous scientific discovery outputs.
"""

from typing import Iterable
from src.scientific_discovery.memory.models import Citation, ExperimentRun


LATEX_TEMPLATES = {
    "NeurIPS": {
        "documentclass": r"\documentclass[final]{neurips_2025}",
        "packages": r"\usepackage[utf8]{inputenc}\n\usepackage{amsmath,amssymb,graphicx,booktabs,hyperref}",
        "label": "NeurIPS 2025 Conference Format",
    },
    "ICML": {
        "documentclass": r"\documentclass{icml2025}",
        "packages": r"\usepackage[utf8]{inputenc}\n\usepackage{amsmath,amssymb,graphicx,booktabs,hyperref}",
        "label": "ICML 2025 Proceedings Format",
    },
    "IEEE": {
        "documentclass": r"\documentclass[conference]{IEEEtran}",
        "packages": r"\usepackage[utf8]{inputenc}\n\usepackage{amsmath,amssymb,graphicx,booktabs,cite,hyperref}",
        "label": "IEEE Conference Two-Column Format",
    },
}


def sanitize_latex(text: str) -> str:
    """Escape common special characters in plain prose for safe LaTeX compilation."""
    if not text:
        return ""
    replacements = [
        ("&", r"\&"),
        ("%", r"\%"),
        ("#", r"\#"),
    ]
    out = text
    for old, new in replacements:
        # Avoid double-escaping already escaped tokens
        out = out.replace(f"\\{old}", old).replace(old, new)
    return out


def generate_bibtex(citations: Iterable[Citation]) -> str:
    """Generate BibTeX entries from grounded literature citations."""
    entries: list[str] = []
    for idx, cit in enumerate(citations, start=1):
        cite_key = cit.citation_id.replace(":", "_").replace("-", "_").replace("/", "_")
        if not cite_key:
            cite_key = f"ref_{idx}"
        authors = " and ".join(cit.authors) if cit.authors else "Autonomous Literature Index"
        year = cit.year or 2024
        venue = (
            "arXiv preprint"
            if cit.source == "arxiv"
            else ("PubMed Indexed Journal" if cit.source == "pubmed" else "bioRxiv preprint")
        )
        url_line = f"  url          = {{{cit.url}}},\n" if cit.url else ""
        entry = (
            f"@article{{{cite_key},\n"
            f"  title        = {{{cit.title}}},\n"
            f"  author       = {{{authors}}},\n"
            f"  year         = {{{year}}},\n"
            f"  journal      = {{{venue}}},\n"
            f"{url_line}"
            f"  note         = {{Similarity: {cit.similarity_score:.2f}}}\n"
            f"}}"
        )
        entries.append(entry)
    return "\n\n".join(entries) if entries else "% No grounded citations recorded."


def format_results_latex_table(experiment: ExperimentRun) -> str:
    """Build a LaTeX booktabs table summarizing experimental telemetry and outcomes."""
    p_str = f"{experiment.p_value:.4f}" if experiment.p_value is not None else "N/A"
    ci_str = (
        f"[{experiment.confidence_interval[0]:.3f}, {experiment.confidence_interval[1]:.3f}]"
        if experiment.confidence_interval
        else "N/A"
    )
    return (
        "\\begin{table}[h]\n"
        "\\centering\n"
        f"\\caption{{Empirical Summary for {sanitize_latex(experiment.name)}}}\n"
        "\\begin{tabular}{ll}\n"
        "\\toprule\n"
        "\\textbf{Metric} & \\textbf{Observed Value} \\\\\n"
        "\\midrule\n"
        f"Experiment ID & \\texttt{{{experiment.experiment_id}}} \\\\\n"
        f"Research Domain & {sanitize_latex(experiment.domain)} \\\\\n"
        f"Statistical $p$-value & {p_str} \\\\\n"
        f"95\\% Confidence Interval & {ci_str} \\\\\n"
        f"Sandbox Runtime & {experiment.execution_time_ms} ms \\\\\n"
        f"Grounded Citations & {len(experiment.citations)} \\\\\n"
        f"Multimodal Figures & {len(experiment.multimodal_artifacts)} \\\\\n"
        f"LLM Token Cost & \\${experiment.cost.cost_usd:.5f} \\\\\n"
        "\\bottomrule\n"
        "\\end{tabular}\n"
        "\\end{table}"
    )


def validate_latex_braces(tex_source: str) -> bool:
    """Return True if curly braces in generated LaTeX source are balanced."""
    depth = 0
    escaped = False
    for ch in tex_source:
        if escaped:
            escaped = False
            continue
        if ch == "\\":
            escaped = True
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth < 0:
                return False
    return depth == 0
