"""
Data models for Memory, Workflow Tracking, and Experiment History.

Defines schemas used across the Multi-Agent architecture to record
workflow states, citations, token costs, and experiment logs.
"""

from datetime import datetime, timezone
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field

from .config import DEFAULT_MODEL, MAX_CONTEXT_WINDOW_TOKENS, MODEL_PRICING


AgentRole = Literal[
    "literature_reviewer",
    "hypothesis_generator",
    "experiment_designer",
    "code_executor",
    "critic_agent",
    "synthesis",
]

StepStatus = Literal[
    "pending",
    "running",
    "completed",
    "failed",
    "retrying",
]


class WorkflowStep(BaseModel):
    """Represents a single atomic execution step inside the multi-agent pipeline."""

    step_id: str = Field(..., description="Unique step identifier")
    agent_role: AgentRole = Field(..., description="Agent role executing the step")
    title: str = Field(..., description="Short summary of the step action")
    description: str = Field(default="", description="Detailed step context")
    status: StepStatus = Field(default="pending", description="Current step execution status")
    started_at: Optional[datetime] = Field(default=None, description="Start timestamp")
    completed_at: Optional[datetime] = Field(default=None, description="End timestamp")
    duration_ms: int = Field(default=0, ge=0, description="Step duration in milliseconds")
    logs: list[str] = Field(default_factory=list, description="Step execution logs")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Custom metadata")


class Citation(BaseModel):
    """Academic literature citation and source retrieved from ArXiv or PubMed."""

    citation_id: str = Field(..., description="Unique citation identifier")
    title: str = Field(..., description="Paper title")
    authors: list[str] = Field(default_factory=list, description="List of paper authors")
    year: Optional[int] = Field(default=None, description="Publication year")
    source: Literal["arxiv", "pubmed", "biorxiv", "manual"] = Field(
        default="arxiv", description="Repository source"
    )
    url: Optional[str] = Field(default=None, description="Direct URL to paper or PDF")
    doi: Optional[str] = Field(default=None, description="Digital Object Identifier")
    abstract: str = Field(default="", description="Paper abstract")
    similarity_score: float = Field(
        default=0.0, ge=0.0, le=1.0, description="Embedding vector similarity score"
    )
    key_findings: str = Field(default="", description="Summarized relevance or findings")


class TokenCostRecord(BaseModel):
    """Tracks token consumption and financial execution cost for LLM calls."""

    model_name: str = Field(default=DEFAULT_MODEL, description="LLM model identifier")
    prompt_tokens: int = Field(default=0, ge=0, description="Input prompt tokens")
    completion_tokens: int = Field(default=0, ge=0, description="Generated completion tokens")
    total_tokens: int = Field(default=0, ge=0, description="Total tokens consumed")
    cost_usd: float = Field(default=0.0, ge=0.0, description="Calculated cost in USD")

    def calculate_cost(self) -> float:
        """Calculates cost based on model pricing rates."""
        rates = MODEL_PRICING.get(
            self.model_name,
            {"prompt": 1.0, "completion": 2.0}
        )
        prompt_cost = (self.prompt_tokens / 1_000_000) * rates["prompt"]
        completion_cost = (self.completion_tokens / 1_000_000) * rates["completion"]
        self.cost_usd = round(prompt_cost + completion_cost, 6)
        self.total_tokens = self.prompt_tokens + self.completion_tokens
        return self.cost_usd


class MultimodalArtifact(BaseModel):
    """Represents a chart, PDF figure, or VLM-parsed visual output."""

    artifact_id: str = Field(..., description="Unique visual artifact identifier")
    title: str = Field(..., description="Figure or chart title")
    artifact_type: Literal["chart", "pdf_figure", "diagram", "table", "vlm_analysis"] = Field(
        default="chart", description="Category of multimodal artifact"
    )
    source: Literal["code_executor", "pdf_vlm", "upload"] = Field(
        default="code_executor", description="Originating component"
    )
    image_path: Optional[str] = Field(default=None, description="Local path to image file if saved")
    image_base64: Optional[str] = Field(default=None, description="Base64-encoded PNG/JPEG payload")
    vlm_model: str = Field(default="llava-1.6-34b", description="Vision-Language Model used for parsing")
    vlm_caption: str = Field(default="", description="VLM-generated interpretation of the chart or figure")
    extracted_metrics: dict[str, Any] = Field(
        default_factory=dict, description="Structured numeric values extracted from visual media"
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Creation timestamp",
    )


class ContextMemoryState(BaseModel):
    """Persisted snapshot of context window optimization and episodic memory."""

    max_tokens: int = Field(default=MAX_CONTEXT_WINDOW_TOKENS, ge=1, description="Context budget in tokens")
    raw_tokens: int = Field(default=0, ge=0, description="Uncompressed trace token count")
    compressed_tokens: int = Field(default=0, ge=0, description="Active retained + summary token count")
    compaction_events: int = Field(default=0, ge=0, description="Number of sliding-window compactions run")
    episodic_summary: str = Field(default="", description="Compressed summary of evicted historical steps")
    retained_messages: list[dict[str, Any]] = Field(
        default_factory=list, description="Currently active window messages"
    )
    last_compacted_at: Optional[datetime] = Field(default=None, description="Timestamp of last compaction")


class ExtractedResearchInfo(BaseModel):
    """Structured research information extracted from an uploaded scientific paper."""

    title: str = Field(default="", description="Extracted document title")
    authors: list[str] = Field(default_factory=list, description="Extracted authors list")
    abstract: str = Field(default="", description="Extracted abstract text")
    sections: dict[str, str] = Field(default_factory=dict, description="Detected paper sections")
    key_findings: list[str] = Field(default_factory=list, description="Extracted key scientific findings")
    statistical_metrics: list[dict[str, str]] = Field(
        default_factory=list, description="Extracted statistical values (p-values, CIs, sample sizes)"
    )
    equations: list[str] = Field(default_factory=list, description="Extracted mathematical equations")
    references: list[str] = Field(default_factory=list, description="Detected DOIs, ArXiv IDs, and references")
    figure_mentions: list[str] = Field(default_factory=list, description="Detected figure and table references")
    keywords: list[str] = Field(default_factory=list, description="Extracted research keywords")


class UploadedPaper(BaseModel):
    """Represents a user-uploaded research paper (PDF, TXT, MD, TEX) and its parsed state."""

    paper_id: str = Field(..., description="Unique uploaded paper identifier")
    filename: str = Field(..., description="Original uploaded filename")
    file_format: Literal["pdf", "txt", "md", "tex"] = Field(default="pdf", description="Document format")
    file_size_bytes: int = Field(default=0, ge=0, description="File size in bytes")
    sha256: str = Field(default="", description="SHA-256 content hash")
    title: str = Field(default="", description="Paper title")
    authors: list[str] = Field(default_factory=list, description="Paper authors")
    year: Optional[int] = Field(default=None, description="Publication year")
    source: Literal["arxiv", "pubmed", "biorxiv", "upload"] = Field(
        default="upload", description="Paper source repository"
    )
    doi_or_url: Optional[str] = Field(default=None, description="DOI or reference URL")
    domain: str = Field(default="General Science", description="Research domain")
    tags: list[str] = Field(default_factory=list, description="User-assigned classification tags")
    page_count: int = Field(default=1, ge=1, description="Number of pages in document")
    word_count: int = Field(default=0, ge=0, description="Total word count")
    pages_text: list[str] = Field(default_factory=list, description="Extracted text split per page")
    raw_text: str = Field(default="", description="Full extracted text")
    file_base64: Optional[str] = Field(default=None, description="Base64 encoded raw file for live preview")
    ingestion_status: Literal["uploaded", "parsed", "extracted", "grounded"] = Field(
        default="extracted", description="Current processing stage"
    )
    extracted_info: ExtractedResearchInfo = Field(
        default_factory=ExtractedResearchInfo, description="Structured research extraction payload"
    )
    uploaded_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Upload timestamp",
    )


class ExperimentRun(BaseModel):
    """Complete record of an autonomous scientific discovery cycle."""

    experiment_id: str = Field(..., description="Unique identifier for the experiment")
    name: str = Field(..., description="Readable experiment name")
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Creation timestamp",
    )
    domain: str = Field(default="Biology / Medicine", description="Research domain")
    hypothesis: str = Field(default="", description="Scientific hypothesis formulated")
    status: Literal["in_progress", "completed", "failed", "rejected"] = Field(
        default="in_progress", description="Overall experiment outcome"
    )
    generated_code: str = Field(default="", description="Python code written by agent")
    execution_stdout: str = Field(default="", description="Code executor stdout")
    execution_stderr: str = Field(default="", description="Code executor stderr")
    execution_time_ms: int = Field(default=0, ge=0, description="Sandbox run duration")
    p_value: Optional[float] = Field(default=None, description="Calculated p-value")
    confidence_interval: Optional[tuple[float, float]] = Field(
        default=None, description="Statistical confidence interval (e.g. 95%)"
    )
    critic_verdict: Optional[str] = Field(
        default=None, description="Statistical critic agent feedback"
    )
    citations: list[Citation] = Field(
        default_factory=list, description="Referenced literature sources"
    )
    workflow_steps: list[WorkflowStep] = Field(
        default_factory=list, description="Ordered pipeline execution steps"
    )
    cost: TokenCostRecord = Field(
        default_factory=TokenCostRecord, description="Total experiment LLM cost"
    )
    latex_abstract: Optional[str] = Field(
        default=None, description="Generated LaTeX research abstract"
    )
    multimodal_artifacts: list[MultimodalArtifact] = Field(
        default_factory=list, description="Charts, PDF figures, and VLM visual interpretations"
    )
    context_memory: ContextMemoryState = Field(
        default_factory=ContextMemoryState, description="Context window memory optimization state"
    )
    uploaded_papers: list[UploadedPaper] = Field(
        default_factory=list, description="User-uploaded research papers and extracted metadata"
    )
