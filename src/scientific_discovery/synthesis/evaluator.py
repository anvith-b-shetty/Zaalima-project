"""
Evaluation Roadmap & Holdout Human-Authored Paper Benchmarking Engine (Week 4).

Grades autonomous agent outputs (hypothesis clarity, statistical rigor, citation
grounding, reproducibility, and synthesis quality) against a holdout benchmark
set of recent human-authored peer-reviewed papers.
"""

from typing import Any
from src.scientific_discovery.memory.models import ExperimentRun


HOLDOUT_HUMAN_BENCHMARKS = [
    {
        "paper_id": "holdout-2024-deepcrispr",
        "title": "DeepCRISPR: High-Fidelity Cas9 Guide Design via Kinetic Modeling",
        "domain": "Functional Genomics",
        "venue": "Nature Biotechnology (Holdout)",
        "scores": {
            "Hypothesis Clarity": 92.0,
            "Literature Grounding": 94.0,
            "Statistical Rigor": 95.0,
            "Reproducibility": 90.0,
            "Synthesis Quality": 93.0,
        },
    },
    {
        "paper_id": "holdout-2024-chemcrow",
        "title": "Augmenting Large Language Models with Chemistry Tools for Drug Discovery",
        "domain": "Drug Discovery",
        "venue": "Nature Machine Intelligence (Holdout)",
        "scores": {
            "Hypothesis Clarity": 90.0,
            "Literature Grounding": 91.0,
            "Statistical Rigor": 88.0,
            "Reproducibility": 92.0,
            "Synthesis Quality": 91.0,
        },
    },
    {
        "paper_id": "holdout-2024-esm2",
        "title": "Evolutionary-Scale Prediction of Atomic-Level Protein Structure",
        "domain": "Structural Biology",
        "venue": "Science (Holdout)",
        "scores": {
            "Hypothesis Clarity": 95.0,
            "Literature Grounding": 93.0,
            "Statistical Rigor": 96.0,
            "Reproducibility": 91.0,
            "Synthesis Quality": 94.0,
        },
    },
]


class EvaluationEngine:
    """Grades an ExperimentRun across 5 scientific quality dimensions vs human holdout papers."""

    DIMENSIONS = [
        "Hypothesis Clarity",
        "Literature Grounding",
        "Statistical Rigor",
        "Reproducibility",
        "Synthesis Quality",
    ]

    @classmethod
    def evaluate_experiment(
        cls,
        experiment: ExperimentRun,
        benchmark_id: str | None = None,
    ) -> dict[str, Any]:
        """Compute rubric scores for an ExperimentRun and compare with a holdout paper."""
        # 1. Hypothesis Clarity (length, specificity, scientific framing)
        hypo_len = len(experiment.hypothesis.strip())
        hypo_score = 45.0
        if hypo_len >= 30:
            hypo_score += 25.0
        if hypo_len >= 70:
            hypo_score += 15.0
        if any(w in experiment.hypothesis.lower() for w in ("correlat", "inhibit", "bind", "increase", "suppress", "effect", "rate")):
            hypo_score += 10.0
        hypo_score = min(98.0, hypo_score)

        # 2. Literature Grounding (citations, vector similarity, uploaded papers)
        cit_cnt = len(experiment.citations)
        avg_sim = (
            sum(c.similarity_score for c in experiment.citations) / cit_cnt
            if cit_cnt > 0
            else 0.0
        )
        lit_score = min(98.0, 35.0 + min(4, cit_cnt) * 10.0 + avg_sim * 20.0 + min(2, len(experiment.uploaded_papers)) * 5.0)

        # 3. Statistical Rigor (p-value < 0.05, CI bounds, critic verdict)
        stat_score = 30.0
        if experiment.p_value is not None:
            stat_score += 35.0 if experiment.p_value < 0.05 else 15.0
        if experiment.confidence_interval is not None:
            stat_score += 18.0
        if experiment.critic_verdict:
            stat_score += 12.0
        stat_score = min(98.0, stat_score)

        # 4. Reproducibility (generated code, stdout, zero stderr, multimodal artifacts)
        repro_score = 25.0
        if experiment.generated_code.strip():
            repro_score += 25.0
        if experiment.execution_stdout.strip():
            repro_score += 20.0
        if not experiment.execution_stderr.strip() and experiment.execution_stdout.strip():
            repro_score += 15.0
        if experiment.multimodal_artifacts:
            repro_score += 10.0
        repro_score = min(98.0, repro_score)

        # 5. Synthesis Quality (LaTeX abstract present, workflow steps completed)
        synth_score = 30.0
        if experiment.latex_abstract and "\\begin{abstract}" in experiment.latex_abstract:
            synth_score += 45.0
        elif experiment.latex_abstract:
            synth_score += 30.0
        completed_steps = sum(1 for s in experiment.workflow_steps if s.status == "completed")
        synth_score += min(20.0, completed_steps * 4.0)
        synth_score = min(98.0, synth_score)

        agent_scores = {
            "Hypothesis Clarity": round(hypo_score, 1),
            "Literature Grounding": round(lit_score, 1),
            "Statistical Rigor": round(stat_score, 1),
            "Reproducibility": round(repro_score, 1),
            "Synthesis Quality": round(synth_score, 1),
        }
        overall_agent = round(sum(agent_scores.values()) / len(agent_scores), 1)

        # Select holdout benchmark (match domain or explicit ID)
        benchmark = next(
            (b for b in HOLDOUT_HUMAN_BENCHMARKS if b["paper_id"] == benchmark_id),
            next(
                (b for b in HOLDOUT_HUMAN_BENCHMARKS if b["domain"].lower() == experiment.domain.lower()),
                HOLDOUT_HUMAN_BENCHMARKS[0],
            ),
        )
        human_scores = benchmark["scores"]
        overall_human = round(sum(human_scores.values()) / len(human_scores), 1)

        grade = (
            "A+" if overall_agent >= 92
            else ("A" if overall_agent >= 85
            else ("B+" if overall_agent >= 78
            else ("B" if overall_agent >= 70 else "C")))
        )

        return {
            "agent_scores": agent_scores,
            "human_scores": human_scores,
            "overall_agent_score": overall_agent,
            "overall_human_score": overall_human,
            "parity_percent": round((overall_agent / overall_human) * 100, 1) if overall_human else 0.0,
            "grade": grade,
            "benchmark": benchmark,
        }

    @classmethod
    def evaluate_batch(cls, experiments: list[ExperimentRun]) -> dict[str, Any]:
        """Compute aggregate benchmark parity across multiple experiment runs."""
        if not experiments:
            return {"count": 0, "avg_agent_score": 0.0, "avg_parity_percent": 0.0, "results": []}
        results = [cls.evaluate_experiment(e) for e in experiments]
        avg_score = round(sum(r["overall_agent_score"] for r in results) / len(results), 1)
        avg_parity = round(sum(r["parity_percent"] for r in results) / len(results), 1)
        return {
            "count": len(results),
            "avg_agent_score": avg_score,
            "avg_parity_percent": avg_parity,
            "results": results,
        }
