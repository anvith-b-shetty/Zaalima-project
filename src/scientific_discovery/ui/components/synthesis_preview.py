"""
Research Synthesis, Findings/Figures/Tables & LaTeX Abstract Preview Component (Week 4).

Displays structured research findings, generated figures, formatted results tables,
and publication-ready LaTeX manuscripts (.tex, .bib, .md).
"""

import base64
from typing import Optional
import pandas as pd
import streamlit as st

from src.scientific_discovery.memory.experiment_store import ExperimentMemoryStore
from src.scientific_discovery.memory.models import ExperimentRun
from src.scientific_discovery.synthesis.abstract_generator import ResearchSynthesisEngine
from src.scientific_discovery.synthesis.latex_templates import (
    LATEX_TEMPLATES,
    format_results_latex_table,
)
from src.scientific_discovery.ui.theme import render_section_header


def render_synthesis_preview(
    experiment: ExperimentRun,
    store: Optional[ExperimentMemoryStore] = None,
) -> None:
    """Renders research findings, figures, tables, and LaTeX manuscript synthesis."""
    st.markdown(
        render_section_header(
            title="Research Findings, Figures, Tables & LaTeX Synthesis",
            subtitle="Compilation of validated hypotheses, empirical tables, generated figures, and journal-ready LaTeX manuscripts.",
            icon="📝",
        ),
        unsafe_allow_html=True,
    )

    # Template selector & Synthesis generator bar
    c_tpl, c_btn = st.columns([2, 2])
    with c_tpl:
        template_choice = st.selectbox(
            "Academic Publication Format:",
            options=list(LATEX_TEMPLATES.keys()),
            format_func=lambda k: f"{k} — {LATEX_TEMPLATES[k]['label']}",
            key=f"latex_tpl_{experiment.experiment_id}",
        )
    with c_btn:
        st.write("")
        if st.button("⚡ Generate / Refresh LaTeX Abstract from Workflow", type="primary", width="stretch", key=f"gen_tex_{experiment.experiment_id}"):
            generated = ResearchSynthesisEngine.generate_latex_abstract(experiment)
            experiment.latex_abstract = generated
            if store is not None:
                store.update_experiment(experiment)
            st.success("Compiled LaTeX abstract from current workflow outputs!")
            st.rerun()

    # ==================== FINDINGS, FIGURES & TABLES SUMMARY ====================
    st.markdown(
        '<div style="margin-top: 10px; margin-bottom: 10px; font-size: 1.05rem; font-weight: 700; color: #0f172a; display: flex; align-items: center; gap: 8px;">'
        '<span>🔬</span><span>Consolidated Research Findings & Empirical Table</span>'
        '</div>',
        unsafe_allow_html=True,
    )

    p_str = f"{experiment.p_value:.4f}" if experiment.p_value is not None else "Pending"
    ci_str = (
        f"[{experiment.confidence_interval[0]:.3f}, {experiment.confidence_interval[1]:.3f}]"
        if experiment.confidence_interval
        else "Pending"
    )

    f1, f2, f3, f4 = st.columns(4)
    with f1:
        st.metric("Statistical P-Value", p_str)
    with f2:
        st.metric("95% Confidence Interval", ci_str)
    with f3:
        st.metric("Grounded Citations", len(experiment.citations))
    with f4:
        st.metric("Empirical Figures", len(experiment.multimodal_artifacts))

    findings_rows = [
        {"Metric / Dimension": "Experiment ID", "Observed Result": experiment.experiment_id},
        {"Metric / Dimension": "Research Domain", "Observed Result": experiment.domain},
        {"Metric / Dimension": "Validated Hypothesis", "Observed Result": experiment.hypothesis or "Not formulated"},
        {"Metric / Dimension": "Statistical P-Value", "Observed Result": p_str},
        {"Metric / Dimension": "95% Confidence Interval", "Observed Result": ci_str},
        {"Metric / Dimension": "Critic Verdict", "Observed Result": experiment.critic_verdict or "Awaiting evaluation"},
        {"Metric / Dimension": "Sandbox Execution Time", "Observed Result": f"{experiment.execution_time_ms} ms"},
        {"Metric / Dimension": "Total LLM Compute Cost", "Observed Result": f"${experiment.cost.cost_usd:.5f} ({experiment.cost.total_tokens:,} tokens)"},
    ]
    st.dataframe(pd.DataFrame(findings_rows), width="stretch", hide_index=True)

    # Figures Gallery
    if experiment.multimodal_artifacts:
        st.markdown(
            '<div style="margin-top: 12px; margin-bottom: 8px; font-size: 1.02rem; font-weight: 700; color: #0f172a; display: flex; align-items: center; gap: 8px;">'
            '<span>🖼️</span><span>Research Figures & Visual Evidence</span>'
            '</div>',
            unsafe_allow_html=True,
        )
        fig_cols = st.columns(min(2, len(experiment.multimodal_artifacts)))
        for idx, art in enumerate(experiment.multimodal_artifacts):
            with fig_cols[idx % len(fig_cols)]:
                if art.image_base64:
                    st.image(base64.b64decode(art.image_base64), caption=f"Figure {idx+1}: {art.title}", width="stretch")
                elif art.image_path:
                    st.image(art.image_path, caption=f"Figure {idx+1}: {art.title}", width="stretch")
                if art.vlm_caption:
                    st.caption(art.vlm_caption)

    st.markdown("---")

    # ==================== LATEX ABSTRACT & PAPER PREVIEW ====================
    abstract_source = experiment.latex_abstract or ResearchSynthesisEngine.generate_latex_abstract(experiment)
    clean_text = (
        abstract_source.replace("\\begin{abstract}", "")
        .replace("\\end{abstract}", "")
        .strip()
    )

    st.markdown(
        '<div style="margin-bottom: 12px; font-size: 1.05rem; font-weight: 700; color: #0f172a; display: flex; align-items: center; gap: 8px;">'
        '<span>📄</span><span>Journal Publication Paper Preview</span>'
        '</div>',
        unsafe_allow_html=True,
    )

    domain_tag = experiment.domain or "Multimodal Discovery"
    p_val_tag = f"p = {experiment.p_value:.4f}" if experiment.p_value is not None else "p < 0.05"
    cit_count = len(experiment.citations)

    paper_html = (
        f'<div style="background: #ffffff; border: 1px solid #cbd5e1; border-radius: 10px; padding: 36px 44px; box-shadow: 0 4px 20px rgba(0, 0, 0, 0.06); margin-bottom: 20px;">'
        f'<div style="display: flex; justify-content: space-between; align-items: center; border-bottom: 2px solid #0f172a; padding-bottom: 10px; margin-bottom: 22px;">'
        f'<span style="font-family: \'Times New Roman\', serif; font-size: 0.85rem; font-weight: 700; letter-spacing: 0.1em; color: #475569; text-transform: uppercase;">{template_choice} Manuscript Preview · Autonomous Scientific Discovery</span>'
        f'<span style="font-family: JetBrains Mono, monospace; font-size: 0.75rem; color: #64748b;">RUN ID: {experiment.experiment_id}</span>'
        f'</div>'
        f'<div style="text-align: center; margin-bottom: 20px;">'
        f'<h2 style="font-family: \'Times New Roman\', serif; font-size: 1.5rem; font-weight: 700; color: #0f172a; margin-bottom: 8px; line-height: 1.3;">{experiment.name}</h2>'
        f'<div style="font-family: \'Times New Roman\', serif; font-style: italic; font-size: 0.95rem; color: #475569; margin-bottom: 12px;">Zaalima Autonomous Agent Framework · Multimodal Discovery Cluster</div>'
        f'<div style="display: flex; justify-content: center; gap: 8px; flex-wrap: wrap;">'
        f'<span style="background: #eef2ff; color: #4f46e5; border: 1px solid #c7d2fe; font-size: 0.74rem; font-weight: 600; padding: 3px 10px; border-radius: 9999px;">Domain: {domain_tag}</span>'
        f'<span style="background: #ecfdf5; color: #059669; border: 1px solid #a7f3d0; font-size: 0.74rem; font-weight: 600; padding: 3px 10px; border-radius: 9999px;">Significance: {p_val_tag}</span>'
        f'<span style="background: #f8fafc; color: #475569; border: 1px solid #e2e8f0; font-size: 0.74rem; font-weight: 600; padding: 3px 10px; border-radius: 9999px;">Citations: {cit_count} Grounded</span>'
        f'</div></div>'
        f'<div style="border-top: 1px solid #e2e8f0; border-bottom: 1px solid #e2e8f0; padding: 18px 24px; margin: 18px 0; background-color: #fafafa; border-radius: 4px;">'
        f'<div style="text-align: center; font-family: \'Times New Roman\', serif; font-weight: 700; letter-spacing: 0.15em; font-size: 0.95rem; color: #0f172a; margin-bottom: 12px;">ABSTRACT</div>'
        f'<div style="font-family: \'Times New Roman\', serif; font-size: 1.03rem; line-height: 1.75; color: #1e293b; text-align: justify;">{clean_text}</div>'
        f'</div>'
        f'<div style="font-family: \'Times New Roman\', serif; font-size: 0.88rem; color: #475569; margin-top: 12px;"><strong>Keywords:</strong> Autonomous Scientific Discovery, Multimodal Reasoning, Statistical Verification, Reproducible AI.</div>'
        f'</div>'
    )
    st.markdown(paper_html, unsafe_allow_html=True)

    # Full LaTeX Manuscript, Results Table, BibTeX & Markdown Export
    full_tex = ResearchSynthesisEngine.generate_full_latex_paper(experiment, template_name=template_choice)
    bibtex_str = ResearchSynthesisEngine.build_bibtex(experiment)
    md_report = ResearchSynthesisEngine.generate_markdown_report(experiment)
    latex_table = format_results_latex_table(experiment)

    with st.expander("💻 View Full LaTeX Manuscript, Results Table & BibTeX Source"):
        t_tex, t_tbl, t_bib = st.tabs(["Full .tex Paper", "LaTeX Results Table", "BibTeX (.bib)"])
        with t_tex:
            st.code(full_tex, language="latex")
        with t_tbl:
            st.code(latex_table, language="latex")
        with t_bib:
            st.code(bibtex_str, language="bibtex")

    d1, d2, d3 = st.columns(3)
    with d1:
        st.download_button(
            label="📥 Download Full Paper (.tex)",
            data=full_tex,
            file_name=f"{experiment.experiment_id}_{template_choice.lower()}.tex",
            mime="text/x-tex",
            width="stretch",
            key=f"dl_full_tex_{experiment.experiment_id}",
        )
    with d2:
        st.download_button(
            label="📥 Download References (.bib)",
            data=bibtex_str,
            file_name=f"{experiment.experiment_id}_refs.bib",
            mime="text/plain",
            width="stretch",
            key=f"dl_bib_{experiment.experiment_id}",
        )
    with d3:
        st.download_button(
            label="📥 Download Findings Report (.md)",
            data=md_report,
            file_name=f"{experiment.experiment_id}_report.md",
            mime="text/markdown",
            width="stretch",
            key=f"dl_md_{experiment.experiment_id}",
        )
