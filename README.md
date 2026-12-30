# Autonomous Multimodal Scientific Discovery Agent

An enterprise multi-agent research platform that ingests scientific literature and multimodal figures, formulates testable hypotheses, executes Python experiments in an isolated sandbox, audits statistical significance, and synthesizes publication-ready LaTeX manuscripts.

## Key Modules (Member 5 – Dashboard, Memory & Reporting)

- **Supervisor Monitoring Dashboard** (`src/scientific_discovery/ui/app.py`): 10-tab Streamlit command hub covering Agent Workflow DAG, Research Papers (Upload/Details/Preview/Extraction), Multimodal & Statistical Critic, Context Memory, Literature Citations, Execution Logs, Cost & Telemetry, Experiment History, LaTeX Synthesis, and Evaluation & Final Report.
- **Persistent Experiment & Context Memory** (`src/scientific_discovery/memory/`): Pydantic schemas, JSON/CSV persistence, `WorkflowTracker`, `ContextWindowManager` (sliding-window compaction + episodic summary), `paper_parser` (PDF/MD/TEX/TXT extraction), and `AgentMonitorClient`.
- **Research Synthesis & Evaluation** (`src/scientific_discovery/synthesis/`): NeurIPS/ICML/IEEE LaTeX paper generator, BibTeX builder, `EndToEndDiscoveryRunner`, and `EvaluationEngine` grading outputs against human-authored holdout benchmarks.

## Quick Start

```powershell
.venv\Scripts\streamlit run src/scientific_discovery/ui/app.py
```

## Run Tests

```powershell
.venv\Scripts\pytest -v
```
