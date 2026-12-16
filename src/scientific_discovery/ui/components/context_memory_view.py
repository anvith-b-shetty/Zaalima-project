"""
Context Window Memory Management View Component (Week 3).

Visualizes long-running multi-day context optimization, token budgets,
sliding-window message retention, and episodic memory compression.
"""

from datetime import datetime, timezone
import plotly.graph_objects as go
import streamlit as st

from src.scientific_discovery.memory.agent_monitor import AgentMonitorClient
from src.scientific_discovery.memory.context_manager import ContextWindowManager
from src.scientific_discovery.memory.experiment_store import ExperimentMemoryStore
from src.scientific_discovery.memory.models import ExperimentRun, WorkflowStep
from src.scientific_discovery.ui.theme import render_section_header


def render_context_memory_view(experiment: ExperimentRun, store: ExperimentMemoryStore) -> None:
    """Renders context window memory utilization, sliding-window controls, and episodic summary."""
    st.markdown(
        render_section_header(
            title="Context Window & Long-Running Memory",
            subtitle="Token budget optimization, pinned scientific anchors, sliding-window retention, and episodic summarization.",
            icon="🧠",
        ),
        unsafe_allow_html=True,
    )

    # Interactive Configuration Controls
    cfg_col1, cfg_col2, cfg_col3 = st.columns([2, 1, 2])
    with cfg_col1:
        budget_tokens = st.slider(
            "Context Budget Limit (Tokens):",
            min_value=400,
            max_value=128000,
            value=min(128000, max(400, int(experiment.context_memory.max_tokens or 128000))),
            step=200,
            help="Lower the budget to test sliding-window compaction live on this experiment's trace.",
            key=f"ctx_budget_{experiment.experiment_id}",
        )
    with cfg_col2:
        keep_recent = st.number_input(
            "Retain Recent Turns:",
            min_value=1,
            max_value=12,
            value=3,
            key=f"ctx_keep_{experiment.experiment_id}",
        )
    with cfg_col3:
        st.write("")
        b1, b2 = st.columns(2)
        with b1:
            if st.button("🗜️ Compact Now", type="primary", width="stretch"):
                client = AgentMonitorClient(store=store)
                client.compress_experiment_context(
                    experiment_id=experiment.experiment_id,
                    max_tokens=budget_tokens,
                    keep_recent=int(keep_recent),
                    force=True,
                )
                st.success("Context compacted & saved!")
                st.rerun()
        with b2:
            if st.button("➕ Add Multi-Day Trace", width="stretch"):
                base_idx = len(experiment.workflow_steps) + 1
                for offset in range(3):
                    step_n = base_idx + offset
                    step = WorkflowStep(
                        step_id=f"step-long-{step_n}",
                        agent_role="code_executor" if offset % 2 == 0 else "critic_agent",
                        title=f"Multi-Day Discovery Epoch {step_n}",
                        description="Long-running hyperparameter sweep and statistical verification pass across bootstrap replicates.",
                        status="completed",
                        started_at=datetime.now(timezone.utc),
                        duration_ms=780 + offset * 120,
                        logs=[
                            f"Epoch {step_n}: Evaluating parameter grid with 10,000 Monte Carlo resamples.",
                            f"Exit code 0 | Intermediate variance stabilized; checking p-value stability.",
                        ],
                    )
                    store.add_workflow_step(experiment.experiment_id, step)
                client = AgentMonitorClient(store=store)
                client.compress_experiment_context(
                    experiment_id=experiment.experiment_id,
                    max_tokens=budget_tokens,
                    keep_recent=int(keep_recent),
                    force=False,
                )
                st.success("Injected 3 multi-day trace steps!")
                st.rerun()

    # Live manager evaluation
    mgr = ContextWindowManager.from_experiment(
        experiment,
        max_tokens=budget_tokens,
        keep_recent=int(keep_recent),
    )
    util = mgr.get_utilization()

    # KPI Row
    m1, m2, m3, m4 = st.columns(4)
    with m1:
        st.metric("Raw Trace Tokens", f"{util['raw_tokens']:,}")
    with m2:
        st.metric("Active Window Tokens", f"{util['active_tokens']:,}")
    with m3:
        st.metric("Tokens Saved", f"{util['saved_tokens']:,}", delta=f"{util['compression_percent']}% saved")
    with m4:
        st.metric("Compaction Events", util["compaction_events"])

    # Utilization Progress Bar
    st.markdown(
        f'<div style="margin-top: 14px; margin-bottom: 6px; display: flex; justify-content: space-between; align-items: center;">'
        f'<span style="font-size: 0.84rem; font-weight: 700; color: #334155; text-transform: uppercase; letter-spacing: 0.04em;">Context Window Occupancy ({util["utilization_percent"]}%)</span>'
        f'<span style="font-size: 0.8rem; font-weight: 700; color: #4f46e5;">Budget: {util["active_tokens"]:,} / {util["max_tokens"]:,} tokens (Trigger at {util["threshold_percent"]}%)</span>'
        f'</div>',
        unsafe_allow_html=True,
    )
    st.progress(min(1.0, util["utilization_percent"] / 100.0))

    st.markdown("<div style='height: 12px;'></div>", unsafe_allow_html=True)

    # Visualization + Episodic Summary
    vis_col, sum_col = st.columns([1, 1])
    with vis_col:
        fig_mem = go.Figure(
            data=[
                go.Bar(
                    name="Token Footprint",
                    x=["Uncompressed Trace", "Active Compacted Window", "Tokens Reclaimed"],
                    y=[util["raw_tokens"], util["active_tokens"], util["saved_tokens"]],
                    marker_color=["#94a3b8", "#4f46e5", "#10b981"],
                    text=[f"{util['raw_tokens']:,}", f"{util['active_tokens']:,}", f"{util['saved_tokens']:,}"],
                    textposition="auto",
                )
            ]
        )
        fig_mem.update_layout(
            title=dict(text="Memory Compression Efficiency (Tokens)", font=dict(size=13, color="#0f172a")),
            height=270,
            margin=dict(l=15, r=15, t=40, b=20),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(family="Plus Jakarta Sans, sans-serif"),
            yaxis=dict(showgrid=True, gridcolor="rgba(226,232,240,0.7)"),
        )
        st.plotly_chart(fig_mem, width="stretch")

    with sum_col:
        summary_text = mgr.episodic_summary or experiment.context_memory.episodic_summary
        display_summary = (
            summary_text.replace("\n", "<br>")
            if summary_text
            else "Context utilization is well below the 80% compaction trigger. Lower the token budget slider or add multi-day trace steps to preview episodic summarization."
        )
        ep_html = (
            f'<div style="background: #ffffff; border: 1px solid #e2e8f0; border-left: 5px solid #4f46e5; border-radius: 10px; padding: 16px 18px; min-height: 240px; box-shadow: 0 1px 3px rgba(0,0,0,0.03);">'
            f'<div style="font-size: 0.78rem; font-weight: 800; text-transform: uppercase; color: #4f46e5; letter-spacing: 0.05em; margin-bottom: 8px;">📜 Episodic Memory Summary (Evicted History)</div>'
            f'<div style="font-size: 0.84rem; color: #334155; line-height: 1.55; font-family: JetBrains Mono, monospace;">{display_summary}</div>'
            f'</div>'
        )
        st.markdown(ep_html, unsafe_allow_html=True)

    st.markdown("---")

    # Active Sliding Window & Pinned Anchors Inspector
    st.markdown(
        '<div style="margin-bottom: 10px; font-size: 1.05rem; font-weight: 700; color: #0f172a; display: flex; align-items: center; gap: 8px;">'
        '<span>🪟</span><span>Active Context Window Buffer (Pinned Anchors + Sliding Window)</span>'
        '</div>',
        unsafe_allow_html=True,
    )

    for idx, msg in enumerate(mgr.messages, start=1):
        pin_badge = "📌 PINNED ANCHOR" if msg.pinned else "🪟 SLIDING WINDOW"
        badge_bg = "#eef2ff" if msg.pinned else "#f1f5f9"
        badge_col = "#4f46e5" if msg.pinned else "#475569"
        role_tag = (msg.agent_role or msg.role).upper()
        preview = msg.content[:260].replace("<", "&lt;").replace(">", "&gt;") + ("..." if len(msg.content) > 260 else "")

        msg_html = (
            f'<div style="background: #ffffff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 12px 16px; margin-bottom: 10px;">'
            f'<div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px; flex-wrap: wrap; gap: 6px;">'
            f'<div style="display: flex; align-items: center; gap: 8px;">'
            f'<span style="font-weight: 700; font-size: 0.82rem; color: #0f172a;">#{idx} · {role_tag}</span>'
            f'<span style="background: {badge_bg}; color: {badge_col}; font-size: 0.72rem; font-weight: 700; padding: 2px 8px; border-radius: 9999px;">{pin_badge}</span>'
            f'</div>'
            f'<span style="font-family: JetBrains Mono, monospace; font-size: 0.75rem; color: #64748b;">{msg.token_count} tokens</span>'
            f'</div>'
            f'<div style="font-size: 0.84rem; color: #334155; line-height: 1.45; white-space: pre-wrap;">{preview}</div>'
            f'</div>'
        )
        st.markdown(msg_html, unsafe_allow_html=True)
