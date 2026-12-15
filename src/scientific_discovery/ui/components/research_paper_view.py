"""
Research Paper Upload, Details, Preview & Extraction Component (Week 3).

Covers Member 5 Week 3 Deliverables:
- Monday: Research paper upload interface (.pdf, .txt, .md, .tex)
- Tuesday: Display uploaded paper details and metadata in dashboard
- Wednesday: Interactive research paper preview page (embedded PDF + page reader)
- Thursday: Display structured extracted research information (abstract, stats, equations, findings)
"""

import base64
import json
import pandas as pd
import streamlit as st

from src.scientific_discovery.memory.agent_monitor import AgentMonitorClient
from src.scientific_discovery.memory.experiment_store import ExperimentMemoryStore
from src.scientific_discovery.memory.models import ExperimentRun, UploadedPaper
from src.scientific_discovery.ui.theme import render_section_header


SAMPLE_PAPER_TEXT = """# PAM-Proximal GC Density Suppresses Cas9 Off-Target Cleavage Dynamics

Authors: Shen, R., Joung, J., Zhang, F.

## Abstract
CRISPR-Cas9 specificity remains a central bottleneck in therapeutic genome editing. We investigate how local GC content in PAM-proximal spacer regions modulates off-target R-loop stabilization and cleavage kinetics. Across n = 10,000 simulated kinetic trajectories and biochemical cleavage assays, elevated proximal GC density strongly suppresses spurious off-target cleavage (r = -0.995, p = 0.0042, 95% CI [-0.999, -0.950]).

## Introduction
Off-target DNA cleavage occurs when Cas9 tolerates guide-target mismatches outside the seed region. Prior work (arxiv:2304.09123; 10.1038/s41587-022-01412-y) suggested thermodynamic barriers in R-loop propagation control mismatch discrimination.

## Methodology
We modeled kinetic proofreading rate constants along a 20-nt protospacer with varying GC fractions from 0.25 to 0.70. Free energy of DNA unwinding was parameterized using nearest-neighbor thermodynamics:

$$\\Delta G_{R\\text{-loop}} = \\sum_{i=1}^{20} \\Delta G_{\\text{bp}}(i) - \\Delta G_{\\text{Cas9}}(i)$$

## Experiments & Results
Figure 1: Inverse correlation between PAM-proximal GC fraction and off-target cleavage frequency.
Table 1: Kinetic cleavage rate constants across varying mismatch positions (accuracy = 96.4%).
Our findings demonstrate a statistically significant reduction in off-target cleavage when GC fraction exceeds 0.60 (p < 0.01, R^2 = 0.990).

## Conclusion
Increasing PAM-proximal GC stabilization improves Cas9 fidelity without compromising on-target editing efficiency.
"""


def _render_paper_upload_section(experiment: ExperimentRun, store: ExperimentMemoryStore) -> None:
    """Monday Deliverable: Research paper upload interface."""
    st.markdown(
        '<div style="margin-bottom: 12px; font-size: 1.05rem; font-weight: 700; color: #0f172a; display: flex; align-items: center; gap: 8px;">'
        '<span>📤</span><span>Upload Research Paper (.pdf, .md, .tex, .txt)</span>'
        '</div>',
        unsafe_allow_html=True,
    )

    with st.container():
        uploaded_file = st.file_uploader(
            "Select a peer-reviewed paper, preprint, or LaTeX manuscript:",
            type=["pdf", "txt", "md", "tex"],
            key=f"paper_uploader_{experiment.experiment_id}",
        )

        m1, m2, m3 = st.columns([2, 2, 1])
        with m1:
            title_in = st.text_input("Paper Title (auto-detected if blank):", "", key=f"up_title_{experiment.experiment_id}")
        with m2:
            authors_in = st.text_input("Authors (comma-separated):", "", placeholder="e.g. Vaswani, A., Zhang, F.", key=f"up_authors_{experiment.experiment_id}")
        with m3:
            year_in = st.number_input("Year:", min_value=1950, max_value=2035, value=2025, step=1, key=f"up_year_{experiment.experiment_id}")

        m4, m5, m6 = st.columns([1, 2, 2])
        with m4:
            src_in = st.selectbox("Source:", ["upload", "arxiv", "pubmed", "biorxiv"], index=0, key=f"up_src_{experiment.experiment_id}")
        with m5:
            doi_in = st.text_input("DOI / ArXiv URL (optional):", "", placeholder="https://arxiv.org/abs/...", key=f"up_doi_{experiment.experiment_id}")
        with m6:
            tags_in = st.text_input("Tags (comma-separated):", "", placeholder="crispr, genomics, kinetics", key=f"up_tags_{experiment.experiment_id}")

        auto_ground = st.checkbox(
            "Automatically ground uploaded paper into Experiment Citations & Context Memory",
            value=True,
            key=f"up_ground_{experiment.experiment_id}",
        )

        b_up, b_sample = st.columns(2)
        with b_up:
            if st.button("🚀 Upload & Extract Paper", type="primary", width="stretch", key=f"btn_up_paper_{experiment.experiment_id}"):
                if uploaded_file is None:
                    st.warning("Please select a `.pdf`, `.txt`, `.md`, or `.tex` file to upload.")
                else:
                    raw_bytes = uploaded_file.read()
                    authors_list = [a.strip() for a in authors_in.split(",") if a.strip()]
                    tags_list = [t.strip() for t in tags_in.split(",") if t.strip()]
                    client = AgentMonitorClient(store=store)
                    paper = client.record_uploaded_paper(
                        experiment_id=experiment.experiment_id,
                        filename=uploaded_file.name,
                        content_bytes=raw_bytes,
                        auto_ground=auto_ground,
                        title_override=title_in,
                        authors_override=authors_list,
                        year_override=int(year_in),
                        source_override=src_in,
                        doi_or_url=doi_in or None,
                        domain=experiment.domain,
                        tags=tags_list,
                    )
                    if paper:
                        st.session_state[f"selected_paper_{experiment.experiment_id}"] = paper.paper_id
                        st.success(f"Uploaded and extracted '{paper.title}' ({paper.page_count} page(s), {paper.word_count:,} words)!")
                        st.rerun()

        with b_sample:
            if st.button("🧪 Load Sample Research Paper", width="stretch", key=f"btn_sample_paper_{experiment.experiment_id}"):
                client = AgentMonitorClient(store=store)
                paper = client.record_uploaded_paper(
                    experiment_id=experiment.experiment_id,
                    filename="cas9_gc_kinetics_study.md",
                    content_bytes=SAMPLE_PAPER_TEXT.encode("utf-8"),
                    auto_ground=auto_ground,
                    year_override=2024,
                    source_override="arxiv",
                    doi_or_url="https://arxiv.org/abs/2304.09123",
                    domain=experiment.domain,
                    tags=["crispr", "gc-content", "kinetics"],
                )
                if paper:
                    st.session_state[f"selected_paper_{experiment.experiment_id}"] = paper.paper_id
                    st.success(f"Loaded sample paper '{paper.title}'!")
                    st.rerun()


def _render_uploaded_paper_details(experiment: ExperimentRun, store: ExperimentMemoryStore) -> None:
    """Tuesday Deliverable: Display uploaded paper details & metadata registry in dashboard."""
    papers = experiment.uploaded_papers

    total_pages = sum(p.page_count for p in papers)
    total_words = sum(p.word_count for p in papers)
    grounded_cnt = sum(1 for p in papers if p.ingestion_status == "grounded")

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        st.metric("Uploaded Papers", len(papers))
    with k2:
        st.metric("Total Pages Parsed", total_pages)
    with k3:
        st.metric("Indexed Words", f"{total_words:,}")
    with k4:
        st.metric("Grounded in RAG", grounded_cnt)

    st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)

    if not papers:
        empty_html = (
            '<div style="background: #ffffff; border: 2px dashed #cbd5e1; border-radius: 14px; padding: 34px 24px; text-align: center; margin-top: 8px;">'
            '<div style="font-size: 2.2rem; margin-bottom: 8px;">📄</div>'
            '<div style="font-weight: 700; color: #0f172a; font-size: 1.08rem; margin-bottom: 4px;">No Research Papers Uploaded Yet</div>'
            '<div style="font-size: 0.86rem; color: #64748b; max-width: 480px; margin: 0 auto;">Use the <strong>Upload Paper</strong> tab above (or click <strong>Load Sample Research Paper</strong>) to ingest a manuscript and inspect its details.</div>'
            '</div>'
        )
        st.markdown(empty_html, unsafe_allow_html=True)
        return

    query = st.text_input("🔍 Filter uploaded papers by title, filename, author, or tag:", "", key=f"filter_papers_{experiment.experiment_id}")
    filtered = papers
    if query:
        q = query.lower()
        filtered = [
            p for p in papers
            if q in p.title.lower()
            or q in p.filename.lower()
            or any(q in a.lower() for a in p.authors)
            or any(q in t.lower() for t in p.tags)
        ]

    for p in filtered:
        size_kb = max(0.1, p.file_size_bytes / 1024)
        authors_str = ", ".join(p.authors) if p.authors else "Unspecified"
        year_str = f"({p.year})" if p.year else ""
        status_bg = "#ecfdf5" if p.ingestion_status == "grounded" else "#eef2ff"
        status_col = "#059669" if p.ingestion_status == "grounded" else "#4f46e5"
        tags_html = "".join(
            f'<span style="background:#f1f5f9; color:#475569; padding:2px 8px; border-radius:9999px; font-size:0.72rem; font-weight:600; margin-right:4px;">#{t}</span>'
            for t in p.tags[:6]
        )

        detail_html = (
            f'<div style="background: #ffffff; border: 1px solid #e2e8f0; border-left: 4px solid #4f46e5; border-radius: 12px; padding: 18px 20px; margin-bottom: 12px; box-shadow: 0 1px 4px rgba(0,0,0,0.04);">'
            f'<div style="display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; flex-wrap: wrap;">'
            f'<div style="flex: 1; min-width: 260px;">'
            f'<div style="font-size: 1.05rem; font-weight: 800; color: #0f172a; margin-bottom: 4px;">{p.title}</div>'
            f'<div style="font-size: 0.82rem; color: #64748b; margin-bottom: 8px;">👥 <strong>{authors_str}</strong> {year_str} &nbsp;·&nbsp; 📁 <code>{p.filename}</code></div>'
            f'<div>{tags_html}</div>'
            f'</div>'
            f'<div style="display: flex; gap: 6px; align-items: center; flex-wrap: wrap;">'
            f'<span style="background: #eef2ff; color: #4f46e5; font-size: 0.74rem; font-weight: 700; padding: 3px 9px; border-radius: 9999px; font-family: JetBrains Mono, monospace;">{p.file_format.upper()}</span>'
            f'<span style="background: {status_bg}; color: {status_col}; font-size: 0.74rem; font-weight: 700; padding: 3px 10px; border-radius: 9999px;">{p.ingestion_status.upper()}</span>'
            f'</div></div>'
            f'<div style="margin-top: 12px; padding-top: 10px; border-top: 1px solid #f1f5f9; display: flex; gap: 18px; flex-wrap: wrap; font-size: 0.78rem; color: #475569; font-family: JetBrains Mono, monospace;">'
            f'<span>ID: {p.paper_id}</span>'
            f'<span>Pages: {p.page_count}</span>'
            f'<span>Words: {p.word_count:,}</span>'
            f'<span>Size: {size_kb:.1f} KB</span>'
            f'<span>SHA-256: {p.sha256}</span>'
            f'<span>Uploaded: {p.uploaded_at.strftime("%Y-%m-%d %H:%M UTC")}</span>'
            f'</div></div>'
        )
        st.markdown(detail_html, unsafe_allow_html=True)

        a1, a2, a3 = st.columns([2, 2, 1])
        with a1:
            if st.button("📖 Select for Preview & Extraction", key=f"sel_{p.paper_id}", width="stretch"):
                st.session_state[f"selected_paper_{experiment.experiment_id}"] = p.paper_id
                st.info(f"Selected '{p.title}'. Switch to **Paper Preview Page** or **Extracted Information** tab above.")
        with a2:
            if p.ingestion_status != "grounded":
                if st.button("🔗 Ground into Citations", key=f"grd_{p.paper_id}", width="stretch"):
                    store.ground_paper_as_citation(experiment.experiment_id, p.paper_id)
                    st.success("Grounded into experiment citations!")
                    st.rerun()
            else:
                st.caption("✓ Grounded in Literature Citations")
        with a3:
            if st.button("🗑️ Delete", key=f"del_{p.paper_id}", width="stretch"):
                store.delete_uploaded_paper(experiment.experiment_id, p.paper_id)
                st.success(f"Removed {p.filename}")
                st.rerun()


def _select_active_paper(experiment: ExperimentRun, scope: str = "default") -> UploadedPaper | None:
    """Shared selector for Preview and Extracted Information views."""
    papers = experiment.uploaded_papers
    if not papers:
        st.info("No uploaded papers found. Upload a research paper or load the sample paper in the Upload tab first.")
        return None

    paper_ids = [p.paper_id for p in papers]
    saved_id = st.session_state.get(f"selected_paper_{experiment.experiment_id}")
    default_idx = paper_ids.index(saved_id) if saved_id in paper_ids else 0

    chosen_id = st.selectbox(
        "Select Uploaded Paper:",
        options=paper_ids,
        index=default_idx,
        format_func=lambda pid: next((f"{p.title[:60]} ({p.filename})" for p in papers if p.paper_id == pid), pid),
        key=f"paper_picker_{scope}_{experiment.experiment_id}",
    )
    st.session_state[f"selected_paper_{experiment.experiment_id}"] = chosen_id
    return next((p for p in papers if p.paper_id == chosen_id), papers[0])


def _render_paper_preview_page(experiment: ExperimentRun) -> None:
    """Wednesday Deliverable: Interactive Research Paper Preview Page."""
    paper = _select_active_paper(experiment, scope="preview")
    if not paper:
        return

    authors_str = ", ".join(paper.authors) if paper.authors else "Unknown Authors"
    banner_html = (
        f'<div style="background: linear-gradient(135deg, #f8fafc 0%, #eef2ff 100%); border: 1px solid #c7d2fe; border-radius: 12px; padding: 16px 20px; margin-bottom: 16px;">'
        f'<div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px;">'
        f'<div>'
        f'<div style="font-size: 1.1rem; font-weight: 800; color: #0f172a;">📖 {paper.title}</div>'
        f'<div style="font-size: 0.82rem; color: #475569; margin-top: 4px;">{authors_str} &nbsp;·&nbsp; {paper.page_count} Page(s) &nbsp;·&nbsp; {paper.word_count:,} Words</div>'
        f'</div>'
        f'<span style="background: #4f46e5; color: #ffffff; font-size: 0.74rem; font-weight: 700; padding: 4px 12px; border-radius: 9999px; font-family: JetBrains Mono, monospace;">{paper.file_format.upper()} READER</span>'
        f'</div></div>'
    )
    st.markdown(banner_html, unsafe_allow_html=True)

    # View toggle depending on format
    if paper.file_format == "pdf" and paper.file_base64:
        mode = st.radio(
            "Preview Mode:",
            ["Split View (PDF + Extracted Page Text)", "Full Embedded PDF Viewer", "Page-by-Page Text Reader"],
            horizontal=True,
            key=f"pdf_mode_{paper.paper_id}",
        )
        pdf_iframe = (
            f'<iframe src="data:application/pdf;base64,{paper.file_base64}" '
            f'width="100%" height="560" style="border: 1px solid #cbd5e1; border-radius: 10px; background: #ffffff;"></iframe>'
        )
        if mode == "Full Embedded PDF Viewer":
            st.markdown(pdf_iframe, unsafe_allow_html=True)
        elif mode == "Split View (PDF + Extracted Page Text)":
            c_pdf, c_txt = st.columns([3, 2])
            with c_pdf:
                st.markdown(pdf_iframe, unsafe_allow_html=True)
            with c_txt:
                _render_page_navigator(paper)
        else:
            _render_page_navigator(paper)
    else:
        fmt_mode = st.radio(
            "Document Reader View:",
            ["Formatted Reader", "Page-by-Page Navigator", "Raw Source"],
            horizontal=True,
            key=f"txt_mode_{paper.paper_id}",
        )
        if fmt_mode == "Formatted Reader":
            st.markdown(
                '<div style="background: #ffffff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 24px 28px; box-shadow: 0 2px 8px rgba(0,0,0,0.03);">',
                unsafe_allow_html=True,
            )
            if paper.file_format == "md":
                st.markdown(paper.raw_text)
            else:
                st.text(paper.raw_text)
            st.markdown("</div>", unsafe_allow_html=True)
        elif fmt_mode == "Page-by-Page Navigator":
            _render_page_navigator(paper)
        else:
            lang = "latex" if paper.file_format == "tex" else ("markdown" if paper.file_format == "md" else "text")
            st.code(paper.raw_text, language=lang)

    # Download actions
    d1, d2 = st.columns(2)
    with d1:
        if paper.file_base64:
            st.download_button(
                label=f"📥 Download Original ({paper.filename})",
                data=base64.b64decode(paper.file_base64),
                file_name=paper.filename,
                mime="application/pdf" if paper.file_format == "pdf" else "text/plain",
                width="stretch",
                key=f"dl_orig_{paper.paper_id}",
            )
    with d2:
        st.download_button(
            label="📥 Download Extracted Plain Text (.txt)",
            data=paper.raw_text,
            file_name=f"{paper.paper_id}_extracted.txt",
            mime="text/plain",
            width="stretch",
            key=f"dl_txt_{paper.paper_id}",
        )


def _render_page_navigator(paper: UploadedPaper) -> None:
    """Renders page selector and individual page text viewer."""
    pages = paper.pages_text or [paper.raw_text]
    total_pages = len(pages)
    if total_pages > 1:
        page_num = st.slider("Page:", min_value=1, max_value=total_pages, value=1, key=f"pg_slider_{paper.paper_id}")
    else:
        page_num = 1

    page_content = pages[page_num - 1] or "(No selectable text on this page.)"
    page_words = len(page_content.split())
    safe_content = page_content.replace("<", "&lt;").replace(">", "&gt;")

    page_html = (
        f'<div style="background: #ffffff; border: 1px solid #cbd5e1; border-radius: 10px; padding: 20px 24px; max-height: 520px; overflow-y: auto; box-shadow: 0 1px 4px rgba(0,0,0,0.04);">'
        f'<div style="display: flex; justify-content: space-between; border-bottom: 1px solid #e2e8f0; padding-bottom: 8px; margin-bottom: 12px; font-size: 0.78rem; color: #64748b; font-family: JetBrains Mono, monospace;">'
        f'<span>PAGE {page_num} OF {total_pages}</span><span>{page_words} words</span>'
        f'</div>'
        f'<div style="font-size: 0.9rem; color: #1e293b; line-height: 1.65; white-space: pre-wrap;">{safe_content}</div>'
        f'</div>'
    )
    st.markdown(page_html, unsafe_allow_html=True)


def _render_extracted_research_info(experiment: ExperimentRun, store: ExperimentMemoryStore) -> None:
    """Thursday Deliverable: Display structured extracted research information."""
    paper = _select_active_paper(experiment, scope="extract")
    if not paper:
        return

    info = paper.extracted_info

    # Summary Metrics
    e1, e2, e3, e4 = st.columns(4)
    with e1:
        st.metric("Detected Sections", len(info.sections))
    with e2:
        st.metric("Key Findings", len(info.key_findings))
    with e3:
        st.metric("Statistical Metrics", len(info.statistical_metrics))
    with e4:
        st.metric("Equations & Refs", len(info.equations) + len(info.references))

    st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)

    # Abstract
    if info.abstract:
        abs_html = (
            f'<div style="background: linear-gradient(135deg, #eff6ff 0%, #f8fafc 100%); border: 1px solid #bfdbfe; border-left: 5px solid #4f46e5; border-radius: 10px; padding: 16px 20px; margin-bottom: 16px;">'
            f'<div style="font-size: 0.75rem; font-weight: 800; text-transform: uppercase; color: #4f46e5; letter-spacing: 0.05em; margin-bottom: 6px;">Extracted Abstract</div>'
            f'<div style="font-size: 0.92rem; color: #1e293b; line-height: 1.6;">{info.abstract}</div>'
            f'</div>'
        )
        st.markdown(abs_html, unsafe_allow_html=True)

    # Two-column layout: Findings & Statistical Metrics
    col_find, col_stat = st.columns(2)
    with col_find:
        st.markdown("#### 💡 Extracted Key Findings")
        if info.key_findings:
            for finding in info.key_findings:
                f_html = (
                    f'<div style="background: #ffffff; border: 1px solid #e2e8f0; border-left: 3px solid #10b981; border-radius: 8px; padding: 10px 14px; margin-bottom: 8px; font-size: 0.86rem; color: #334155; line-height: 1.45;">'
                    f'✓ {finding}</div>'
                )
                st.markdown(f_html, unsafe_allow_html=True)
        else:
            st.info("No explicit empirical finding sentences detected.")

    with col_stat:
        st.markdown("#### 📊 Extracted Statistical Metrics")
        if info.statistical_metrics:
            df_stats = pd.DataFrame(info.statistical_metrics)
            df_stats.columns = ["Metric Category", "Extracted Expression"]
            st.dataframe(df_stats, width="stretch", hide_index=True)
        else:
            st.info("No statistical test values (`p=`, `CI`, `R²`, `n=`) detected in document text.")

    # Equations & References / Figures
    col_eq, col_ref = st.columns(2)
    with col_eq:
        st.markdown("#### 🧮 Extracted Mathematical Equations")
        if info.equations:
            for eq in info.equations:
                st.latex(eq)
        else:
            st.caption("No LaTeX equations detected.")

    with col_ref:
        st.markdown("#### 🔗 Citations, Figures & Keywords")
        if info.references:
            st.markdown("**Detected DOIs / ArXiv / PMID References:**")
            st.write(", ".join(f"`{r}`" for r in info.references))
        if info.figure_mentions:
            st.markdown("**Referenced Figures & Tables:**")
            for fm in info.figure_mentions:
                st.markdown(f"- {fm}")
        if info.keywords:
            kw_pills = "".join(
                f'<span style="background:#eef2ff; color:#4f46e5; padding:3px 10px; border-radius:9999px; font-size:0.75rem; font-weight:600; margin-right:6px; display:inline-block; margin-bottom:6px;">{kw}</span>'
                for kw in info.keywords
            )
            st.markdown(f"<div style='margin-top:8px;'>{kw_pills}</div>", unsafe_allow_html=True)

    # Detected Sections Accordion
    if info.sections:
        st.markdown("#### 📑 Extracted Paper Sections")
        for sec_name, sec_body in info.sections.items():
            with st.expander(f"Section: {sec_name}", expanded=(sec_name == "Methodology")):
                st.write(sec_body)

    # Action bar: Export JSON & Promote to Citations
    st.markdown("---")
    ex1, ex2 = st.columns(2)
    with ex1:
        st.download_button(
            label="📥 Export Extracted Information (JSON)",
            data=json.dumps(info.model_dump(mode="json"), indent=2),
            file_name=f"{paper.paper_id}_extracted_research_info.json",
            mime="application/json",
            width="stretch",
            key=f"dl_json_{paper.paper_id}",
        )
    with ex2:
        if st.button("🔗 Ground Extracted Info into Experiment Citations", type="primary", width="stretch", key=f"promote_{paper.paper_id}"):
            store.ground_paper_as_citation(experiment.experiment_id, paper.paper_id)
            st.success("Grounded into Literature Citations tab!")
            st.rerun()


def render_research_paper_view(experiment: ExperimentRun, store: ExperimentMemoryStore) -> None:
    """Main Research Paper workspace uniting Upload, Details, Preview, and Extracted Info."""
    st.markdown(
        render_section_header(
            title="Research Paper Upload, Preview & Knowledge Extraction",
            subtitle="Ingest PDF/LaTeX/Markdown papers, inspect document metadata, preview pages interactively, and extract structured scientific evidence.",
            icon="📄",
        ),
        unsafe_allow_html=True,
    )

    sub1, sub2, sub3, sub4 = st.tabs(
        [
            "📤 Upload Paper",
            "📋 Uploaded Paper Details",
            "📖 Paper Preview Page",
            "🔬 Extracted Research Information",
        ]
    )

    with sub1:
        _render_paper_upload_section(experiment, store)

    with sub2:
        _render_uploaded_paper_details(experiment, store)

    with sub3:
        _render_paper_preview_page(experiment)

    with sub4:
        _render_extracted_research_info(experiment, store)
