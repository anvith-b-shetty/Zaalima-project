"""
Unit and Integration Tests for Week 4 Synthesis, Evaluation, and End-to-End Workflow.
"""

from pathlib import Path
import tempfile
import pytest

from src.scientific_discovery.memory.experiment_store import ExperimentMemoryStore
from src.scientific_discovery.synthesis import (
    EndToEndDiscoveryRunner,
    EvaluationEngine,
    LATEX_TEMPLATES,
    ResearchSynthesisEngine,
)
from src.scientific_discovery.synthesis.latex_templates import validate_latex_braces


@pytest.fixture
def temp_store():
    """Provides a clean temporary ExperimentMemoryStore."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        store = ExperimentMemoryStore(storage_path=Path(tmp_dir) / "week4_test.json")
        yield store


def test_end_to_end_discovery_runner_actual_outputs(temp_store):
    """Verify full 5-stage workflow runs real computation, plots, critic, memory, and LaTeX."""
    exp = temp_store.create_experiment(
        name="E2E Dose Response Study",
        domain="Drug Discovery",
        hypothesis="Higher inhibitor concentration linearly suppresses target kinase activity.",
    )
    runner = EndToEndDiscoveryRunner(store=temp_store)
    result = runner.run_complete_workflow(exp.experiment_id, use_sandbox_api=False)

    assert result is not None
    assert result.status == "completed"
    assert result.p_value is not None and result.p_value < 0.05
    assert result.confidence_interval is not None
    assert "Regression completed" in result.execution_stdout
    assert len(result.citations) >= 2
    assert len(result.multimodal_artifacts) == 1
    assert result.multimodal_artifacts[0].image_base64
    assert result.latex_abstract is not None and "\\begin{abstract}" in result.latex_abstract
    assert result.context_memory.compressed_tokens > 0
    assert len(result.workflow_steps) >= 5


@pytest.mark.parametrize("template_name", list(LATEX_TEMPLATES.keys()))
def test_latex_paper_generation_templates(temp_store, template_name):
    """Verify full LaTeX paper compilation across NeurIPS, ICML, and IEEE templates."""
    exp = temp_store.create_experiment(name="Template Test", hypothesis="Test modulation rate.")
    runner = EndToEndDiscoveryRunner(store=temp_store)
    completed = runner.run_complete_workflow(exp.experiment_id)

    tex = ResearchSynthesisEngine.generate_full_latex_paper(completed, template_name=template_name)
    bib = ResearchSynthesisEngine.build_bibtex(completed)
    md = ResearchSynthesisEngine.generate_markdown_report(completed)

    assert LATEX_TEMPLATES[template_name]["documentclass"] in tex
    assert "\\begin{table}" in tex
    assert "\\begin{figure}" in tex
    assert "@article{" in bib
    assert "# Template Test" in md


def test_evaluation_engine_holdout_benchmarking(temp_store):
    """Verify grading rubric scores and parity calculation against holdout human papers."""
    exp = temp_store.create_experiment(
        name="CRISPR Benchmark",
        domain="Functional Genomics",
        hypothesis="PAM proximal GC enrichment correlates inversely with off-target cleavage rate.",
    )
    runner = EndToEndDiscoveryRunner(store=temp_store)
    completed = runner.run_complete_workflow(exp.experiment_id)

    eval_res = EvaluationEngine.evaluate_experiment(completed)
    assert eval_res["overall_agent_score"] >= 85.0
    assert eval_res["grade"] in ("A+", "A")
    assert eval_res["parity_percent"] > 80.0
    assert len(eval_res["agent_scores"]) == 5
    assert eval_res["benchmark"]["paper_id"] == "holdout-2024-deepcrispr"


def test_all_ten_dashboard_modules_importable():
    """Verify all 10 Week 1-4 dashboard components and main app export cleanly."""
    from src.scientific_discovery.ui.components import (
        render_citation_view,
        render_context_memory_view,
        render_cost_view,
        render_evaluation_view,
        render_execution_logs_view,
        render_history_view,
        render_multimodal_critic_view,
        render_research_paper_view,
        render_synthesis_preview,
        render_workflow_view,
    )
    import src.scientific_discovery.ui.app as dashboard_app

    assert dashboard_app is not None
    assert all(
        callable(fn)
        for fn in (
            render_citation_view,
            render_context_memory_view,
            render_cost_view,
            render_evaluation_view,
            render_execution_logs_view,
            render_history_view,
            render_multimodal_critic_view,
            render_research_paper_view,
            render_synthesis_preview,
            render_workflow_view,
        )
    )


def test_latex_brace_validation_and_batch_evaluation(temp_store):
    """Test validate_latex_braces and EvaluationEngine.evaluate_batch."""
    assert validate_latex_braces(r"\begin{abstract}Hello $x^{2}$\end{abstract}") is True
    assert validate_latex_braces(r"\begin{abstract} {Unbalanced") is False

    e1 = temp_store.create_experiment(name="Batch 1", hypothesis="Significant rate change in genomics.")
    e2 = temp_store.create_experiment(name="Batch 2", hypothesis="Inhibitor binding suppression.")
    runner = EndToEndDiscoveryRunner(store=temp_store)
    c1 = runner.run_complete_workflow(e1.experiment_id)
    c2 = runner.run_complete_workflow(e2.experiment_id)

    tex = ResearchSynthesisEngine.generate_full_latex_paper(c1)
    assert validate_latex_braces(tex) is True

    batch = EvaluationEngine.evaluate_batch([c1, c2])
    assert batch["count"] == 2
    assert batch["avg_agent_score"] >= 80.0
    assert batch["avg_parity_percent"] > 80.0

