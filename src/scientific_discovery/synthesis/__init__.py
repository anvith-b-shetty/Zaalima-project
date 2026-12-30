"""
Research Synthesis, End-to-End Pipeline Runner, and Holdout Evaluation Module (Week 4).
"""

from .abstract_generator import ResearchSynthesisEngine
from .evaluator import EvaluationEngine, HOLDOUT_HUMAN_BENCHMARKS
from .latex_templates import (
    LATEX_TEMPLATES,
    format_results_latex_table,
    generate_bibtex,
    sanitize_latex,
)
from .pipeline_runner import EndToEndDiscoveryRunner

__all__ = [
    "ResearchSynthesisEngine",
    "EvaluationEngine",
    "HOLDOUT_HUMAN_BENCHMARKS",
    "EndToEndDiscoveryRunner",
    "LATEX_TEMPLATES",
    "format_results_latex_table",
    "generate_bibtex",
    "sanitize_latex",
]
