# Dashboard, Memory & Research Reporting Architecture

## Project
Autonomous Multimodal Scientific Discovery Agent

## Assigned Role
Member 5 – UI and Reporting (Dashboard, Memory & Research Reporting)

## Objective
Provide the supervisor monitoring dashboard, experiment memory management, token and cost telemetry, literature citation grounding displays, and automated research synthesis with LaTeX abstract formatting.

---

## Architectural Workflow

```
[Literature Reviewer (M1/M2)] -> [Hypothesis Generator (M1/M2)] -> [Code Executor (M3)] -> [Statistical Critic (M4)]
                                           │
                                           ▼
                     ┌───────────────────────────────────────────┐
                     │     ExperimentMemoryStore & Tracker      │
                     │  - Step-by-step Execution Traces          │
                     │  - Literature Citations (Vector DB)       │
                     │  - Token Costs & Pricing Analytics       │
                     │  - Experiment State Persistence (JSON)   │
                     └─────────────────────┬─────────────────────┘
                                           │
                       ┌───────────────────┴───────────────────┐
                       ▼                                       ▼
       ┌───────────────────────────────┐       ┌───────────────────────────────┐
       │   Streamlit Live Dashboard    │       │   Research Synthesis Engine   │
       │ - Real-time Workflow Tree     │       │ - Academic Abstract Formatter │
       │ - Paper Citation Explorer     │       │ - LaTeX (.tex) Builder        │
       │ - LLM Token & Cost Auditing   │       │ - Statistical Result Grounding│
       │ - Historical Run Comparison   │       │                               │
       └───────────────────────────────┘       └───────────────────────────────┘
```

---

## Technology Stack

- **Python 3.12+**
- **Streamlit**: Web monitoring dashboard and supervisor controls
- **Plotly & Altair**: Interactive data visualizers and token distribution charts
- **Pydantic v2**: Type-safe data schemas for memory, citations, steps, and costs
- **Pandas**: Run history aggregation and tabulations
- **Pytest**: Automated testing of memory serialization, cost calculation, and workflows

---

## Component Breakdown

### 1. Memory and Storage (`src/scientific_discovery/memory/`)
- `models.py`: Strongly typed Pydantic models for `WorkflowStep`, `Citation`, `TokenCostRecord`, `MultimodalArtifact`, `ContextMemoryState`, `UploadedPaper`, and `ExperimentRun`.
- `experiment_store.py`: Persistent storage manager handling atomic saves, keyword search, side-by-side run comparison, uploaded paper management, and CSV/JSON exports.
- `workflow_tracker.py`: Real-time lifecycle manager with step progression tracking, RL self-debugging retries, and pipeline bottleneck computation.
- `context_manager.py`: Sliding-window token budget optimizer with pinned anchor retention and episodic memory summarization (Week 3).
- `paper_parser.py`: Research paper ingestion and structured extraction for PDF, Markdown, LaTeX, and TXT files (Week 3).
- `agent_monitor.py`: Unified integration client for Members 1–4.
- `config.py`: Storage paths, context window limits, and model pricing table for token cost auditing.

### 2. Research Synthesis & Evaluation (`src/scientific_discovery/synthesis/`)
- `latex_templates.py`: Academic LaTeX templates (`NeurIPS`, `ICML`, `IEEE`), BibTeX generator, and booktabs table formatter (Week 4).
- `abstract_generator.py`: `ResearchSynthesisEngine` compiling abstracts, full manuscripts, and Markdown findings reports (Week 4).
- `pipeline_runner.py`: `EndToEndDiscoveryRunner` executing all 5 stages end-to-end (Week 4).
- `evaluator.py`: `EvaluationEngine` grading agent outputs against holdout human-authored papers (Week 4).

### 3. Streamlit Dashboard (`src/scientific_discovery/ui/`)
- `app.py`: Main 10-tab dashboard application with sidebar experiment selector, E2E workflow trigger, Docker sandbox tester, and simulator.
- `theme.py`: Unified design tokens, typography, animations, and responsive CSS rules.
- `components/workflow_view.py`: Multi-Agent Workflow Monitor with 5-stage pipeline DAG and latency chart.
- `components/research_paper_view.py`: Research Paper Upload, Details, Preview Page, and Extracted Information view.
- `components/multimodal_critic_view.py`: Statistical Critic p-value/CI telemetry and VLM figure explorer.
- `components/context_memory_view.py`: Context window utilization and episodic memory inspector.
- `components/citation_view.py`: Grounded literature cards and switchable Matrix Table.
- `components/execution_logs_view.py`: Real-time developer terminal console with severity filtering and `.log` download.
- `components/cost_view.py`: Prompt/completion token splits and monetary spend ($ USD).
- `components/experiment_history_view.py`: Searchable archive, side-by-side comparison, and CSV/JSON exports.
- `components/synthesis_preview.py`: Findings/figures/tables summary and LaTeX manuscript preview with `.tex`/`.bib`/`.md` downloads.
- `components/evaluation_view.py`: Holdout paper radar comparison, readiness checklist, and presentation package exports.

---

## Inter-Member Data Contract

Other members publish data into the shared memory store as follows:

```python
from src.scientific_discovery.memory import ExperimentMemoryStore, WorkflowStep, Citation

store = ExperimentMemoryStore()

# Member 1 & 2: Log literature and hypothesis
store.add_citation("exp-001", Citation(
    citation_id="arxiv:2401.0001",
    title="Example Discovery Paper",
    source="arxiv",
    similarity_score=0.94
))

# Member 3: Log execution output
store.add_workflow_step("exp-001", WorkflowStep(
    step_id="step-exec",
    agent_role="code_executor",
    title="Docker Sandbox Run",
    status="completed",
    duration_ms=850
))

# Member 4: Record p-value and critic verdict
exp = store.get_experiment("exp-001")
exp.p_value = 0.003
exp.critic_verdict = "Statistically significant."
store.update_experiment(exp)
```
