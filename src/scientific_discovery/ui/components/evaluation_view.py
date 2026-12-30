"""
Evaluation Roadmap & Final Project Report Component (Week 4).

Grades autonomous agent outputs against human-authored holdout benchmarks,
verifies end-to-end workflow outputs, and exports final presentation materials.
"""

import json
from pathlib import Path
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.scientific_discovery.memory.experiment_store import ExperimentMemoryStore
from src.scientific_discovery.memory.models import ExperimentRun
from src.scientific_discovery.synthesis.abstract_generator import ResearchSynthesisEngine
from src.scientific_discovery.synthesis.evaluator import (
    HOLDOUT_HUMAN_BENCHMARKS,
    EvaluationEngine,
)
from src.scientific_discovery.synthesis.pipeline_runner import EndToEndDiscoveryRunner
from src.scientific_discovery.ui.theme import render_section_header


def render_evaluation_view(experiment: ExperimentRun, store: ExperimentMemoryStore) -> None:
    """Renders holdout benchmark evaluation, live workflow verifier, and final report export."""
    st.markdown(
        render_section_header(
            title="Evaluation Roadmap & Final Project Review",
            subtitle="Benchmark agent outputs against holdout human-authored papers, verify live workflow outputs, and export presentation materials.",
            icon="🏆",
        ),
        unsafe_allow_html=True,
    )

    # Benchmark selector & quick E2E execution button
    c_bm, c_run = st.columns([2, 2])
    with c_bm:
        bm_id = st.selectbox(
            "Holdout Human-Authored Benchmark Paper:",
            options=[b["paper_id"] for b in HOLDOUT_HUMAN_BENCHMARKS],
            format_func=lambda bid: next(
                (f"{b['title']} ({b['venue']})" for b in HOLDOUT_HUMAN_BENCHMARKS if b["paper_id"] == bid),
                bid,
            ),
            key=f"eval_bm_{experiment.experiment_id}",
        )
    with c_run:
        st.write("")
        if st.button("🚀 Run End-to-End Discovery Workflow Now", type="primary", width="stretch", key=f"eval_e2e_{experiment.experiment_id}"):
            with st.spinner("Executing 5-stage autonomous pipeline (Literature -> Hypothesis -> Sandbox -> Critic -> Synthesis)..."):
                runner = EndToEndDiscoveryRunner(store=store)
                runner.run_complete_workflow(experiment.experiment_id, use_sandbox_api=False)
            st.success("Complete end-to-end discovery workflow finished!")
            st.rerun()

    eval_res = EvaluationEngine.evaluate_experiment(experiment, benchmark_id=bm_id)
    agent_scores = eval_res["agent_scores"]
    human_scores = eval_res["human_scores"]

    # KPI Scorecards
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        st.metric("Agent Composite Score", f"{eval_res['overall_agent_score']} / 100")
    with k2:
        st.metric("Human Holdout Baseline", f"{eval_res['overall_human_score']} / 100")
    with k3:
        st.metric("Human-Parity Ratio", f"{eval_res['parity_percent']}%")
    with k4:
        st.metric("Evaluation Grade", eval_res["grade"])

    # Radar Chart + Comparison Table
    r_col, t_col = st.columns([3, 2])
    with r_col:
        dims = list(agent_scores.keys())
        a_vals = [agent_scores[d] for d in dims] + [agent_scores[dims[0]]]
        h_vals = [human_scores[d] for d in dims] + [human_scores[dims[0]]]
        theta = dims + [dims[0]]

        fig_radar = go.Figure()
        fig_radar.add_trace(
            go.Scatterpolar(
                r=h_vals,
                theta=theta,
                fill="toself",
                name=f"Human Holdout ({eval_res['benchmark']['venue']})",
                line_color="#94a3b8",
                fillcolor="rgba(148, 163, 184, 0.2)",
            )
        )
        fig_radar.add_trace(
            go.Scatterpolar(
                r=a_vals,
                theta=theta,
                fill="toself",
                name=f"Autonomous Agent ({experiment.experiment_id})",
                line_color="#4f46e5",
                fillcolor="rgba(79, 70, 229, 0.28)",
            )
        )
        fig_radar.update_layout(
            polar=dict(radialaxis=dict(visible=True, range=[0, 100])),
            title=dict(text="Agent vs. Human-Authored Holdout Comparison", font=dict(size=13, color="#0f172a")),
            height=340,
            margin=dict(l=40, r=40, t=50, b=30),
            paper_bgcolor="rgba(0,0,0,0)",
            font=dict(family="Plus Jakarta Sans, sans-serif"),
        )
        st.plotly_chart(fig_radar, width="stretch")

    with t_col:
        st.markdown("#### 📊 Rubric Dimension Breakdown")
        comp_rows = [
            {
                "Dimension": d,
                "Agent": f"{agent_scores[d]:.1f}",
                "Human": f"{human_scores[d]:.1f}",
                "Delta": f"{agent_scores[d] - human_scores[d]:+.1f}",
            }
            for d in agent_scores
        ]
        st.dataframe(pd.DataFrame(comp_rows), width="stretch", hide_index=True)

    st.markdown("---")

    # Live Workflow Output Readiness Checklist
    st.markdown(
        '<div style="margin-bottom: 10px; font-size: 1.05rem; font-weight: 700; color: #0f172a; display: flex; align-items: center; gap: 8px;">'
        '<span>✅</span><span>Final Project Review Readiness Checklist</span>'
        '</div>',
        unsafe_allow_html=True,
    )

    checks = [
        ("End-to-End Discovery Steps", len(experiment.workflow_steps) >= 4, f"{len(experiment.workflow_steps)} steps logged"),
        ("Literature Grounding & Citations", len(experiment.citations) >= 1, f"{len(experiment.citations)} citations attached"),
        ("Code Execution Output (stdout)", bool(experiment.execution_stdout.strip()), f"{experiment.execution_time_ms} ms runtime"),
        ("Multimodal Visual Figures", len(experiment.multimodal_artifacts) >= 1, f"{len(experiment.multimodal_artifacts)} figure(s) attached"),
        ("Statistical Critic Audit (p-value)", experiment.p_value is not None, f"p = {experiment.p_value:.4f}" if experiment.p_value is not None else "Pending"),
        ("LaTeX Research Synthesis", bool(experiment.latex_abstract), "LaTeX abstract ready" if experiment.latex_abstract else "Not generated yet"),
    ]
    chk_df = pd.DataFrame(
        [
            {"Milestone": name, "Status": "PASS ✓" if ok else "PENDING ○", "Observed Detail": detail}
            for name, ok, detail in checks
        ]
    )
    st.dataframe(chk_df, width="stretch", hide_index=True)

    st.markdown("---")

    # Presentation & Final Review Export Package
    st.markdown(
        '<div style="margin-bottom: 10px; font-size: 1.05rem; font-weight: 700; color: #0f172a; display: flex; align-items: center; gap: 8px;">'
        '<span>📦</span><span>Presentation Materials & Final Architectural Package</span>'
        '</div>',
        unsafe_allow_html=True,
    )

    report_path = Path(__file__).resolve().parent.parent.parent.parent.parent / "docs" / "final-project-report.md"
    arch_report = (
        report_path.read_text(encoding="utf-8")
        if report_path.exists()
        else ResearchSynthesisEngine.generate_markdown_report(experiment)
    )
    full_paper_tex = ResearchSynthesisEngine.generate_full_latex_paper(experiment, template_name="NeurIPS")
    scorecard_json = json.dumps(
        {
            "experiment_id": experiment.experiment_id,
            "experiment_name": experiment.name,
            "evaluation": eval_res,
            "readiness": [{"milestone": n, "passed": ok, "detail": d} for n, ok, d in checks],
        },
        indent=2,
    )

    ex1, ex2, ex3 = st.columns(3)
    with ex1:
        st.download_button(
            label="📥 Final Architectural Report (.md)",
            data=arch_report,
            file_name="final_architectural_report.md",
            mime="text/markdown",
            width="stretch",
            key=f"dl_arch_{experiment.experiment_id}",
        )
    with ex2:
        st.download_button(
            label="📥 Simulated Research Paper (.tex)",
            data=full_paper_tex,
            file_name=f"{experiment.experiment_id}_simulated_paper.tex",
            mime="text/x-tex",
            width="stretch",
            key=f"dl_sim_tex_{experiment.experiment_id}",
        )
    with ex3:
        st.download_button(
            label="📥 Evaluation Scorecard (.json)",
            data=scorecard_json,
            file_name=f"{experiment.experiment_id}_evaluation.json",
            mime="application/json",
            width="stretch",
            key=f"dl_eval_json_{experiment.experiment_id}",
        )
