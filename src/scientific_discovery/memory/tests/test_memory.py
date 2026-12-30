"""
Unit tests for the Memory and Experiment Store Engine.
"""

from pathlib import Path
import tempfile
import pytest

from src.scientific_discovery.memory.experiment_store import ExperimentMemoryStore
from src.scientific_discovery.memory.models import (
    Citation,
    ExperimentRun,
    MultimodalArtifact,
    TokenCostRecord,
    WorkflowStep,
)
from src.scientific_discovery.memory.workflow_tracker import WorkflowTracker
from src.scientific_discovery.memory.agent_monitor import AgentMonitorClient
from src.scientific_discovery.memory.context_manager import ContextWindowManager
from src.scientific_discovery.memory.paper_parser import parse_uploaded_file


@pytest.fixture
def temp_store():
    """Provides a clean temporary ExperimentMemoryStore."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        store_path = Path(tmp_dir) / "test_experiments.json"
        store = ExperimentMemoryStore(storage_path=store_path)
        yield store


def test_create_experiment(temp_store):
    """Test initial creation of an experiment run."""
    exp = temp_store.create_experiment(
        name="CRISPR Kinetic Profiling",
        hypothesis="GC content regulates cleavage kinetics.",
        domain="Genomics",
    )

    assert exp.name == "CRISPR Kinetic Profiling"
    assert exp.status == "in_progress"
    assert exp.domain == "Genomics"
    assert exp.cost.total_tokens == 0
    assert temp_store.get_experiment(exp.experiment_id) is not None


def test_add_workflow_step(temp_store):
    """Test adding workflow steps to an experiment."""
    exp = temp_store.create_experiment(
        name="Step Tracking Test",
        hypothesis="Step test",
    )

    step = WorkflowStep(
        step_id="step-001",
        agent_role="literature_reviewer",
        title="Ingesting Literature",
        description="Querying ArXiv API",
        status="completed",
        duration_ms=450,
        logs=["Found 12 matching papers."],
    )

    updated_exp = temp_store.add_workflow_step(exp.experiment_id, step)
    assert len(updated_exp.workflow_steps) == 1
    assert updated_exp.workflow_steps[0].title == "Ingesting Literature"
    assert updated_exp.workflow_steps[0].duration_ms == 450


def test_add_citation_deduplication(temp_store):
    """Test attaching academic literature citations without duplicates."""
    exp = temp_store.create_experiment(name="Citation Test", hypothesis="Test")

    cit1 = Citation(
        citation_id="arxiv:2401.12345",
        title="Graph Neural Networks in Molecular Design",
        authors=["Author A", "Author B"],
        year=2024,
        source="arxiv",
        similarity_score=0.91,
    )
    cit2 = Citation(
        citation_id="arxiv:2401.12345",  # Duplicate ID
        title="Graph Neural Networks in Molecular Design",
        authors=["Author A", "Author B"],
        year=2024,
        source="arxiv",
    )

    temp_store.add_citation(exp.experiment_id, cit1)
    temp_store.add_citation(exp.experiment_id, cit2)

    updated = temp_store.get_experiment(exp.experiment_id)
    assert len(updated.citations) == 1
    assert updated.citations[0].similarity_score == 0.91


def test_token_cost_calculation(temp_store):
    """Test token summation and USD cost estimation."""
    exp = temp_store.create_experiment(name="Cost Test", hypothesis="Test")

    cost = temp_store.update_cost(
        experiment_id=exp.experiment_id,
        model_name="gemini-1.5-flash",
        prompt_tokens=1_000_000,
        completion_tokens=1_000_000,
    )

    assert cost.total_tokens == 2_000_000
    assert cost.cost_usd == pytest.approx(0.375, rel=1e-3)


def test_summary_metrics(temp_store):
    """Test aggregation of platform-level statistics."""
    exp1 = temp_store.create_experiment(name="Exp 1", hypothesis="H1")
    exp1.status = "completed"
    temp_store.update_experiment(exp1)

    exp2 = temp_store.create_experiment(name="Exp 2", hypothesis="H2")
    exp2.status = "failed"
    temp_store.update_experiment(exp2)

    metrics = temp_store.get_summary_metrics()
    assert metrics["total_experiments"] == 2
    assert metrics["completed"] == 1
    assert metrics["failed"] == 1
    assert metrics["success_rate"] == 50.0


def test_workflow_tracker_lifecycle(temp_store):
    """Test WorkflowTracker start, log, and completion lifecycle."""
    exp = temp_store.create_experiment(name="Tracker Test", hypothesis="Testing")
    tracker = WorkflowTracker(store=temp_store, experiment_id=exp.experiment_id)

    step = tracker.start_step(
        agent_role="code_executor",
        title="Docker Container Run",
        description="Executing generated script",
    )
    assert step.status == "running"

    tracker.log(step.step_id, "Memory allocated: 64MB")
    completed_step = tracker.complete_step(step.step_id, logs=["Finished successfully"])

    assert completed_step.status == "completed"
    assert "Memory allocated: 64MB" in completed_step.logs
    assert "Finished successfully" in completed_step.logs
    assert completed_step.duration_ms >= 0


def test_persistence_reload(temp_store):
    """Test that records persist and reload accurately from JSON file."""
    temp_store.create_experiment(name="Persistent Exp", hypothesis="Testing persistence")
    
    new_store = ExperimentMemoryStore(storage_path=temp_store.storage_path)
    runs = new_store.list_experiments()
    assert len(runs) == 1
    assert runs[0].name == "Persistent Exp"


# ==================== MONDAY DELIVERABLES TESTS ====================

def test_search_and_delete(temp_store):
    """Test searching experiments by query and deleting by ID (Monday)."""
    e1 = temp_store.create_experiment(name="Cancer Immunology", hypothesis="PD-1 expression", domain="Immunology")
    e2 = temp_store.create_experiment(name="Kinase Docking", hypothesis="Inhibitor binding", domain="Biochemistry")

    search_res = temp_store.search_experiments("PD-1")
    assert len(search_res) == 1
    assert search_res[0].experiment_id == e1.experiment_id

    # Test delete
    assert temp_store.delete_experiment(e1.experiment_id) is True
    assert temp_store.get_experiment(e1.experiment_id) is None
    assert len(temp_store.list_experiments()) == 1


def test_export_csv_and_json(temp_store):
    """Test export of research history to CSV and JSON formats (Monday)."""
    temp_store.create_experiment(name="Export Test", hypothesis="Hypothesis for export")

    csv_text = temp_store.export_to_csv()
    assert "experiment_id" in csv_text
    assert "Export Test" in csv_text

    json_text = temp_store.export_to_json()
    assert "Export Test" in json_text
    assert "experiment_id" in json_text


def test_compare_experiments(temp_store):
    """Test side-by-side run comparison calculations (Monday)."""
    e1 = temp_store.create_experiment(name="Run A", hypothesis="H_A")
    e1.p_value = 0.01
    e1.execution_time_ms = 500
    temp_store.update_experiment(e1)

    e2 = temp_store.create_experiment(name="Run B", hypothesis="H_B")
    e2.p_value = 0.05
    e2.execution_time_ms = 800
    temp_store.update_experiment(e2)

    cmp = temp_store.compare_experiments(e1.experiment_id, e2.experiment_id)
    assert cmp is not None
    assert cmp["p_value_diff"] == -0.04
    assert cmp["runtime_diff_ms"] == -300


# ==================== TUESDAY DELIVERABLES TESTS ====================

def test_workflow_tracker_retry_step(temp_store):
    """Test self-debugging retry state transition in WorkflowTracker (Tuesday)."""
    exp = temp_store.create_experiment(name="Retry Test", hypothesis="Testing RL loop")
    tracker = WorkflowTracker(store=temp_store, experiment_id=exp.experiment_id)

    step = tracker.start_step(
        agent_role="code_executor",
        title="Docker Container Run",
        description="Executing generated script",
    )
    assert step.status == "running"

    retried_step = tracker.retry_step(step.step_id, retry_reason="SyntaxError on line 4")
    assert retried_step.status == "retrying"
    assert "RETRY TRIGGERED: SyntaxError on line 4" in retried_step.logs


def test_workflow_summary_metrics(temp_store):
    """Test computation of pipeline progression and stage status map (Tuesday)."""
    exp = temp_store.create_experiment(name="Summary Test", hypothesis="Progression metrics")

    s1 = WorkflowStep(
        step_id="step-1",
        agent_role="literature_reviewer",
        title="Literature Search",
        status="completed",
        duration_ms=500,
    )
    s2 = WorkflowStep(
        step_id="step-2",
        agent_role="hypothesis_generator",
        title="Hypothesis Drafting",
        status="completed",
        duration_ms=1200,
    )
    s3 = WorkflowStep(
        step_id="step-3",
        agent_role="code_executor",
        title="Sandbox Execution",
        status="retrying",
        duration_ms=300,
    )

    temp_store.add_workflow_step(exp.experiment_id, s1)
    temp_store.add_workflow_step(exp.experiment_id, s2)
    temp_store.add_workflow_step(exp.experiment_id, s3)

    summary = WorkflowTracker.get_workflow_summary(exp)
    assert summary["total_stages"] == 5
    assert summary["completed_stages"] == 2
    assert summary["progress_percent"] == 40.0
    assert summary["total_duration_ms"] == 2000
    assert summary["retry_count"] == 1
    assert summary["stage_status"]["literature_reviewer"] == "completed"
    assert summary["stage_status"]["hypothesis_generator"] == "completed"
    assert summary["stage_status"]["code_executor"] == "retrying"
    assert summary["stage_status"]["critic_agent"] == "pending"
    assert summary["stage_status"]["synthesis"] == "pending"
    assert summary["bottleneck_stage"] == "hypothesis_generator"


# ==================== FRIDAY DELIVERABLES TESTS ====================

def test_agent_monitor_client(temp_store):
    """Test agent integration client across discovery stages (Friday)."""
    exp = temp_store.create_experiment(name="Integration Test", hypothesis="Integration")
    client = AgentMonitorClient(store=temp_store)

    # 1. Literature Review
    cit = Citation(citation_id="arxiv:1234", title="Test Paper", source="arxiv")
    client.record_literature_retrieval(exp.experiment_id, [cit], duration_ms=200)

    # 2. Hypothesis
    client.record_hypothesis(exp.experiment_id, "Updated Hypothesis", duration_ms=150)

    # 3. Code Execution
    client.record_code_execution(
        exp.experiment_id,
        code="print('done')",
        stdout="done\n",
        stderr="",
        exit_code=0,
        execution_time_ms=300,
    )

    # 4. Critic Evaluation
    client.record_critic_evaluation(
        exp.experiment_id,
        p_value=0.002,
        verdict="Statistically significant result.",
        confidence_interval=(0.95, 0.99),
        duration_ms=100,
    )

    updated = temp_store.get_experiment(exp.experiment_id)
    assert len(updated.citations) == 1
    assert updated.hypothesis == "Updated Hypothesis"
    assert updated.execution_stdout == "done\n"
    assert updated.p_value == 0.002
    assert updated.status == "completed"
    assert len(updated.workflow_steps) == 4


# ==================== WEEK 3 DELIVERABLES TESTS ====================

def test_context_window_manager_compaction():
    """Test sliding-window compaction and pinned anchor retention (Week 3)."""
    mgr = ContextWindowManager(max_tokens=300, compaction_threshold=0.75, keep_recent=2)

    mgr.add_message(
        role="system",
        agent_role="hypothesis_generator",
        content="HYPOTHESIS: Local GC enrichment suppresses Cas9 off-target cleavage.",
        pinned=True,
    )

    for i in range(6):
        mgr.add_message(
            role="assistant",
            agent_role="code_executor",
            content=(
                f"Iteration {i}: Running bootstrap Monte Carlo batch {i} with 10,000 samples. "
                f"ERROR: Minor tolerance drift resolved on retry; intermediate p-value={0.01 + i * 0.001:.4f}."
            ),
            pinned=False,
        )

    assert mgr.needs_compaction() is True
    result = mgr.compact()
    assert result["compacted"] is True
    assert result["compaction_events"] >= 1
    assert result["saved_tokens"] > 0
    assert "Episodic Compaction" in mgr.episodic_summary

    # Pinned hypothesis must still be retained verbatim
    prompt_ctx = mgr.get_prompt_context()
    assert any("HYPOTHESIS: Local GC enrichment" in m["content"] for m in prompt_ctx)
    assert any("EPISODIC MEMORY SUMMARY" in m["content"] for m in prompt_ctx)


def test_context_manager_from_experiment(temp_store):
    """Test building optimized context directly from a multi-step ExperimentRun (Week 3)."""
    exp = temp_store.create_experiment(name="Long Run", hypothesis="Multi-day gene regulatory shift")
    for i in range(6):
        temp_store.add_workflow_step(
            exp.experiment_id,
            WorkflowStep(
                step_id=f"s-{i}",
                agent_role="code_executor",
                title=f"Epoch {i}",
                description=f"Executing long simulation trace number {i} across chromatin clusters.",
                status="completed",
                duration_ms=500,
                logs=[f"Exit code 0 | Completed pass {i} with p=0.0042 significant signal."],
            ),
        )

    reloaded = temp_store.get_experiment(exp.experiment_id)
    mgr = ContextWindowManager.from_experiment(reloaded, max_tokens=500, keep_recent=2)
    util = mgr.get_utilization()

    assert util["active_tokens"] <= util["raw_tokens"]
    assert any(m.pinned for m in mgr.messages)


def test_multimodal_artifact_storage_and_persistence(temp_store):
    """Test recording and persisting multimodal VLM/chart artifacts (Week 3)."""
    exp = temp_store.create_experiment(name="VLM Figure Test", hypothesis="Dose response curve")
    client = AgentMonitorClient(store=temp_store)

    art = MultimodalArtifact(
        artifact_id="art-001",
        title="Figure 2B: Binding Kinetics",
        artifact_type="pdf_figure",
        source="pdf_vlm",
        vlm_model="llava-1.6-34b",
        vlm_caption="Observed sigmoidal saturation above 120 nM inhibitor concentration.",
        extracted_metrics={"ic50_nm": 42.5, "r_squared": 0.98},
    )
    client.record_multimodal_artifact(exp.experiment_id, art)

    # Reload from disk to verify persistence
    fresh_store = ExperimentMemoryStore(storage_path=temp_store.storage_path)
    loaded = fresh_store.get_experiment(exp.experiment_id)
    assert loaded is not None
    assert len(loaded.multimodal_artifacts) == 1
    assert loaded.multimodal_artifacts[0].vlm_model == "llava-1.6-34b"
    assert loaded.multimodal_artifacts[0].extracted_metrics["ic50_nm"] == 42.5


def test_agent_monitor_context_compression(temp_store):
    """Test AgentMonitorClient.compress_experiment_context persistence (Week 3)."""
    exp = temp_store.create_experiment(name="Compress Persist", hypothesis="Chromatin folding")
    for i in range(5):
        temp_store.add_workflow_step(
            exp.experiment_id,
            WorkflowStep(
                step_id=f"step-{i}",
                agent_role="hypothesis_generator",
                title=f"Refinement {i}",
                description="Iterative hypothesis tightening with grounded literature evidence.",
                status="completed",
                duration_ms=400,
                logs=["Finding: conserved motif detected."],
            ),
        )

    client = AgentMonitorClient(store=temp_store)
    state = client.compress_experiment_context(exp.experiment_id, max_tokens=450, keep_recent=2, force=True)

    assert state is not None
    assert state.compaction_events >= 1
    assert state.compressed_tokens <= state.raw_tokens

    reloaded = temp_store.get_experiment(exp.experiment_id)
    assert reloaded.context_memory.compaction_events >= 1
    assert len(reloaded.context_memory.retained_messages) > 0


# ==================== WEEK 3 PAPER PIPELINE & INTEGRATION TESTS ====================

def test_paper_upload_and_extraction_markdown():
    """Test research paper parsing and structured extraction (Mon-Thu Week 3)."""
    sample_md = b"""# Quantum Dot Cellular Labeling Kinetics
Authors: Patel, A., Chen, L.

## Abstract
We investigate photostability of CdSe quantum dots across n = 450 live-cell imaging trajectories.
Our experiments demonstrate significant signal persistence (p = 0.0018, 95% CI [0.81, 0.96], R^2 = 0.972).

## Methodology
Decay curves follow $$I(t) = I_0 e^{-\\lambda t}$$ as illustrated in Figure 1 and Table 2.
Prior baseline (arxiv:2402.11223; 10.1021/acsnano.3c01234) reported shorter half-lives.
"""
    paper = parse_uploaded_file("qd_kinetics.md", sample_md, year_override=2025, source_override="arxiv")

    assert paper.file_format == "md"
    assert paper.title == "Quantum Dot Cellular Labeling Kinetics"
    assert paper.authors == ["Patel, A.", "Chen, L."]
    assert "Abstract" in paper.extracted_info.sections
    assert "Methodology" in paper.extracted_info.sections
    assert any("0.0018" in s["value"] for s in paper.extracted_info.statistical_metrics)
    assert any("I(t)" in eq for eq in paper.extracted_info.equations)
    assert any("2402.11223" in ref for ref in paper.extracted_info.references)
    assert any("Figure 1" in fm for fm in paper.extracted_info.figure_mentions)


def test_pdf_upload_parsing_with_zlib_stream():
    """Test built-in PDF parser handling compressed FlateDecode streams and /Info metadata."""
    import zlib

    stream_payload = zlib.compress(
        b"BT /F1 12 Tf (CRISPR Off-Target Study demonstrates significant reduction with p = 0.0042) Tj ET"
    )
    fake_pdf = (
        b"%PDF-1.4\n"
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n"
        b"3 0 obj << /Type /Page /Parent 2 0 R /Contents 4 0 R >> endobj\n"
        b"4 0 obj << /Length " + str(len(stream_payload)).encode() + b" >>\nstream\n"
        + stream_payload
        + b"\nendstream\nendobj\n"
        b"5 0 obj << /Title (CRISPR PDF Study) /Author (Doudna, J.) >> endobj\n"
        b"%%EOF"
    )

    paper = parse_uploaded_file("crispr_study.pdf", fake_pdf)
    assert paper.file_format == "pdf"
    assert paper.title == "CRISPR PDF Study"
    assert "Doudna, J." in paper.authors
    assert "0.0042" in paper.raw_text
    assert any("0.0042" in s["value"] for s in paper.extracted_info.statistical_metrics)


def test_uploaded_paper_store_grounding_and_deletion(temp_store):
    """Test storing, persisting, grounding into citations, and deleting uploaded papers."""
    exp = temp_store.create_experiment(name="Paper Store Test", hypothesis="Test grounding")
    paper = parse_uploaded_file(
        "notes.txt",
        b"Sample Research Note\nAuthors: Rao, K.\nResults demonstrate p < 0.01 correlation across 200 trials.",
    )
    temp_store.add_uploaded_paper(exp.experiment_id, paper)

    fresh_store = ExperimentMemoryStore(storage_path=temp_store.storage_path)
    loaded_paper = fresh_store.get_uploaded_paper(exp.experiment_id, paper.paper_id)
    assert loaded_paper is not None
    assert loaded_paper.filename == "notes.txt"

    cit = fresh_store.ground_paper_as_citation(exp.experiment_id, paper.paper_id)
    assert cit is not None
    reloaded_exp = fresh_store.get_experiment(exp.experiment_id)
    assert len(reloaded_exp.citations) == 1
    assert reloaded_exp.uploaded_papers[0].ingestion_status == "grounded"

    assert fresh_store.delete_uploaded_paper(exp.experiment_id, paper.paper_id) is True
    assert len(fresh_store.get_experiment(exp.experiment_id).uploaded_papers) == 0


def test_full_dashboard_integration_pipeline(temp_store):
    """End-to-end Friday integration test across memory, papers, multimodal, critic & UI modules."""
    exp = temp_store.create_experiment(name="Full Integration", hypothesis="Integrated discovery check")
    client = AgentMonitorClient(store=temp_store)

    paper = client.record_uploaded_paper(
        exp.experiment_id,
        filename="e2e_paper.md",
        content_bytes=b"# E2E Study\n## Abstract\nSignificant gain observed (p = 0.003, n = 120).",
        auto_ground=True,
    )
    assert paper is not None

    client.record_hypothesis(exp.experiment_id, "Validated E2E Hypothesis", duration_ms=100)
    client.record_code_execution(exp.experiment_id, "print(1)", "1\n", "", exit_code=0, execution_time_ms=120)
    client.record_multimodal_artifact(
        exp.experiment_id,
        MultimodalArtifact(artifact_id="art-e2e", title="E2E Plot", vlm_caption="Clear positive slope."),
    )
    client.record_critic_evaluation(exp.experiment_id, p_value=0.003, verdict="Validated", confidence_interval=(0.8, 0.95))
    ctx_state = client.compress_experiment_context(exp.experiment_id, max_tokens=600, keep_recent=2, force=True)

    assert ctx_state is not None
    final_exp = temp_store.get_experiment(exp.experiment_id)
    assert len(final_exp.uploaded_papers) == 1
    assert len(final_exp.citations) == 1
    assert len(final_exp.multimodal_artifacts) == 1
    assert final_exp.p_value == 0.003

    # Verify all 9 dashboard component renderers import cleanly
    from src.scientific_discovery.ui.components import (
        render_citation_view,
        render_context_memory_view,
        render_cost_view,
        render_execution_logs_view,
        render_history_view,
        render_multimodal_critic_view,
        render_research_paper_view,
        render_synthesis_preview,
        render_workflow_view,
    )
    assert all(
        callable(fn)
        for fn in (
            render_citation_view,
            render_context_memory_view,
            render_cost_view,
            render_execution_logs_view,
            render_history_view,
            render_multimodal_critic_view,
            render_research_paper_view,
            render_synthesis_preview,
            render_workflow_view,
        )
    )


def test_context_clear_unpinned_and_paper_search(temp_store):
    """Test ContextWindowManager.clear_unpinned and ExperimentMemoryStore.search_uploaded_papers."""
    mgr = ContextWindowManager(max_tokens=2000)
    mgr.add_message("system", "Pinned Hypothesis", pinned=True)
    mgr.add_message("assistant", "Transient log 1", pinned=False)
    mgr.add_message("assistant", "Transient log 2", pinned=False)

    removed = mgr.clear_unpinned()
    assert removed == 2
    assert len(mgr.messages) == 1
    assert mgr.messages[0].pinned is True

    exp = temp_store.create_experiment(name="Search Papers", hypothesis="Test search")
    p1 = parse_uploaded_file("crispr_cas9.md", b"# CRISPR Kinetics\nAuthors: Zhang, F.\nResults show p=0.01.")
    p2 = parse_uploaded_file("kinase_docking.md", b"# EGFR Inhibitor\nAuthors: Smith, A.\nBinding affinity.")
    temp_store.add_uploaded_paper(exp.experiment_id, p1)
    temp_store.add_uploaded_paper(exp.experiment_id, p2)

    hits = temp_store.search_uploaded_papers(exp.experiment_id, "CRISPR")
    assert len(hits) == 1
    assert hits[0].filename == "crispr_cas9.md"





