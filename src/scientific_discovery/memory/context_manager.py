"""
Context Window Memory Manager for Multi-Day Scientific Discovery.

Optimizes LLM context window usage using token budgeting, pinned scientific
anchor facts (hypotheses, citations, critic verdicts), sliding-window turn retention,
and deterministic episodic summarization of older execution traces.
"""

from datetime import datetime, timezone
import math
import re
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field

from .config import BUFFER_TRIGGER_THRESHOLD, MAX_CONTEXT_WINDOW_TOKENS
from .models import ContextMemoryState, ExperimentRun


class ContextMessage(BaseModel):
    """Single tracked item in the agent context buffer."""

    role: Literal["system", "user", "assistant", "tool", "critic", "vlm"]
    content: str
    agent_role: Optional[str] = None
    pinned: bool = Field(default=False, description="Pinned facts survive compaction verbatim")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    token_count: int = Field(default=0, ge=0)


class ContextWindowManager:
    """Manages token budgets, sliding-window compaction, and episodic memory."""

    def __init__(
        self,
        max_tokens: int = MAX_CONTEXT_WINDOW_TOKENS,
        compaction_threshold: float = BUFFER_TRIGGER_THRESHOLD,
        keep_recent: int = 4,
    ):
        self.max_tokens = max(256, max_tokens)
        self.compaction_threshold = min(0.99, max(0.10, compaction_threshold))
        self.keep_recent = max(1, keep_recent)
        self.messages: list[ContextMessage] = []
        self.episodic_summary: str = ""
        self.compaction_events: int = 0
        self.raw_tokens_total: int = 0
        self.last_compacted_at: Optional[datetime] = None

    @staticmethod
    def estimate_tokens(text: str) -> int:
        """Estimate LLM token count using tiktoken when available, else subword heuristic."""
        if not text:
            return 0
        try:
            import tiktoken  # type: ignore

            enc = tiktoken.get_encoding("cl100k_base")
            return len(enc.encode(text))
        except Exception:
            # Subword-aware fallback (~3.8 chars/token + punctuation/whitespace boundaries)
            chunks = re.findall(r"\w+|[^\w\s]", text)
            char_est = math.ceil(len(text) / 3.8)
            token_est = math.ceil(len(chunks) * 1.15)
            return max(1, max(char_est, token_est))

    def add_message(
        self,
        role: Literal["system", "user", "assistant", "tool", "critic", "vlm"],
        content: str,
        agent_role: Optional[str] = None,
        pinned: bool = False,
        auto_compact: bool = False,
    ) -> ContextMessage:
        """Append a message to the context buffer and update token accounting."""
        toks = self.estimate_tokens(content)
        msg = ContextMessage(
            role=role,
            content=content,
            agent_role=agent_role,
            pinned=pinned,
            token_count=toks,
        )
        self.messages.append(msg)
        self.raw_tokens_total += toks
        if auto_compact and self.needs_compaction():
            self.compact()
        return msg

    def active_tokens(self) -> int:
        """Total tokens currently active (episodic summary + active messages)."""
        summary_tokens = self.estimate_tokens(self.episodic_summary)
        msg_tokens = sum(m.token_count for m in self.messages)
        return summary_tokens + msg_tokens

    def needs_compaction(self) -> bool:
        """Return True when active token usage crosses the buffer trigger threshold."""
        return self.active_tokens() >= int(self.max_tokens * self.compaction_threshold)

    def get_utilization(self) -> dict[str, Any]:
        """Compute live token budget utilization and savings metrics."""
        active = self.active_tokens()
        raw = max(self.raw_tokens_total, active)
        saved = max(0, raw - active)
        util_pct = round(min(100.0, (active / self.max_tokens) * 100), 2) if self.max_tokens else 0.0
        ratio = round((saved / raw) * 100, 1) if raw > 0 else 0.0
        return {
            "max_tokens": self.max_tokens,
            "raw_tokens": raw,
            "active_tokens": active,
            "saved_tokens": saved,
            "compression_percent": ratio,
            "utilization_percent": util_pct,
            "threshold_percent": round(self.compaction_threshold * 100, 1),
            "needs_compaction": self.needs_compaction(),
            "compaction_events": self.compaction_events,
            "active_message_count": len(self.messages),
            "pinned_message_count": sum(1 for m in self.messages if m.pinned),
        }

    def _summarize_evicted(self, evicted: list[ContextMessage]) -> str:
        """Compress evicted execution steps into a structured episodic summary."""
        if not evicted:
            return self.episodic_summary

        prior_lines = (
            [ln for ln in self.episodic_summary.strip().splitlines() if not ln.startswith("[Episodic Compaction")]
            if self.episodic_summary
            else []
        )

        roles_seen: list[str] = []
        key_signals: list[str] = []

        for msg in evicted:
            tag = msg.agent_role or msg.role
            if tag not in roles_seen:
                roles_seen.append(tag)

            # Extract high-signal lines (errors, retries, statistical outputs, findings)
            for line in msg.content.splitlines():
                stripped = line.strip()
                if not stripped:
                    continue
                lower = stripped.lower()
                if any(
                    kw in lower
                    for kw in ("error", "retry", "p-value", "p=", "verdict", "significant", "conclusion", "finding", "exit code")
                ):
                    key_signals.append(f"[{tag}] {stripped[:160]}")

        header = (
            f"[Episodic Compaction #{self.compaction_events + 1}] "
            f"Compressed {len(evicted)} earlier turns across agents ({', '.join(roles_seen)})."
        )

        signal_bullets = list(prior_lines)
        if key_signals:
            seen: set[str] = set(prior_lines)
            for sig in key_signals:
                item = f"• {sig}"
                if item not in seen:
                    seen.add(item)
                    signal_bullets.append(item)
                if len(signal_bullets) >= 10:
                    break
        else:
            sample_preview = evicted[0].content.strip().replace("\n", " ")[:140]
            signal_bullets.append(f"• Archived trace excerpt: {sample_preview}...")

        # Keep latest header intact while trimming oldest bullets if budget is tight
        max_summary_chars = max(500, int(self.max_tokens * 0.25 * 3.5))
        while len("\n".join([header] + signal_bullets)) > max_summary_chars and len(signal_bullets) > 1:
            signal_bullets.pop(0)

        combined = "\n".join([header] + signal_bullets)
        if len(combined) > max_summary_chars:
            combined = combined[:max_summary_chars].rstrip() + "..."
        return combined

    def compact(self, force: bool = False) -> dict[str, Any]:
        """
        Compress older unpinned messages into an episodic summary while retaining
        all pinned anchor messages and the most recent `keep_recent` unpinned turns.
        """
        if not force and not self.needs_compaction():
            return {"compacted": False, **self.get_utilization()}

        pinned_msgs = [m for m in self.messages if m.pinned]
        unpinned_msgs = [m for m in self.messages if not m.pinned]

        if len(unpinned_msgs) <= self.keep_recent and not force:
            return {"compacted": False, **self.get_utilization()}

        evict_count = max(0, len(unpinned_msgs) - self.keep_recent)
        if force and evict_count == 0 and len(unpinned_msgs) > 1:
            # Force at least the oldest unpinned turn into summary when manually compacted
            evict_count = len(unpinned_msgs) - 1

        evicted = unpinned_msgs[:evict_count]
        retained_unpinned = unpinned_msgs[evict_count:]

        if evicted:
            self.episodic_summary = self._summarize_evicted(evicted)
            self.compaction_events += 1
            self.last_compacted_at = datetime.now(timezone.utc)

        # Rebuild chronological order of pinned + retained unpinned
        retained_set = {id(m) for m in pinned_msgs} | {id(m) for m in retained_unpinned}
        self.messages = [m for m in self.messages if id(m) in retained_set]

        # Enforce hard cap if retained unpinned still exceed max_tokens
        while self.active_tokens() > self.max_tokens:
            first_unpinned_idx = next((i for i, m in enumerate(self.messages) if not m.pinned), None)
            if first_unpinned_idx is None:
                break
            extra_evicted = self.messages.pop(first_unpinned_idx)
            self.episodic_summary = self._summarize_evicted([extra_evicted])
            if not evicted:
                self.compaction_events += 1
                self.last_compacted_at = datetime.now(timezone.utc)

        return {"compacted": bool(evicted), "evicted_count": len(evicted), **self.get_utilization()}

    def get_prompt_context(self) -> list[dict[str, str]]:
        """Return LLM-ready context messages including episodic memory summary."""
        prompt_msgs: list[dict[str, str]] = []
        if self.episodic_summary:
            prompt_msgs.append(
                {
                    "role": "system",
                    "content": f"EPISODIC MEMORY SUMMARY:\n{self.episodic_summary}",
                }
            )
        for msg in self.messages:
            prompt_msgs.append(
                {
                    "role": msg.role,
                    "content": msg.content,
                }
            )
        return prompt_msgs

    def clear_unpinned(self) -> int:
        """Remove all unpinned sliding-window messages while preserving pinned anchors."""
        before = len(self.messages)
        self.messages = [m for m in self.messages if m.pinned]
        return before - len(self.messages)

    def to_state(self) -> ContextMemoryState:
        """Serialize current manager state into a ContextMemoryState model."""
        util = self.get_utilization()
        return ContextMemoryState(
            max_tokens=self.max_tokens,
            raw_tokens=util["raw_tokens"],
            compressed_tokens=util["active_tokens"],
            compaction_events=self.compaction_events,
            episodic_summary=self.episodic_summary,
            retained_messages=[
                {
                    "role": m.role,
                    "agent_role": m.agent_role,
                    "pinned": m.pinned,
                    "token_count": m.token_count,
                    "preview": m.content[:220] + ("..." if len(m.content) > 220 else ""),
                }
                for m in self.messages
            ],
            last_compacted_at=self.last_compacted_at,
        )

    @classmethod
    def from_experiment(
        cls,
        experiment: ExperimentRun,
        max_tokens: Optional[int] = None,
        compaction_threshold: float = BUFFER_TRIGGER_THRESHOLD,
        keep_recent: int = 4,
    ) -> "ContextWindowManager":
        """Reconstruct and budget an ExperimentRun's complete multi-agent trace."""
        budget = max_tokens or experiment.context_memory.max_tokens or MAX_CONTEXT_WINDOW_TOKENS
        mgr = cls(
            max_tokens=budget,
            compaction_threshold=compaction_threshold,
            keep_recent=keep_recent,
        )

        # Pinned Core Anchor: Hypothesis & Grounded Literature
        if experiment.hypothesis:
            mgr.add_message(
                role="system",
                agent_role="hypothesis_generator",
                content=f"ACTIVE HYPOTHESIS ({experiment.domain}): {experiment.hypothesis}",
                pinned=True,
            )

        if experiment.citations:
            cit_lines = [
                f"- [{c.citation_id}] {c.title} (sim={c.similarity_score:.2f}): {c.key_findings}"
                for c in experiment.citations
            ]
            mgr.add_message(
                role="tool",
                agent_role="literature_reviewer",
                content="GROUNDED LITERATURE REFERENCES:\n" + "\n".join(cit_lines),
                pinned=True,
            )

        # Chronological workflow steps & logs (eligible for sliding-window compaction)
        for step in experiment.workflow_steps:
            log_block = "\n".join(step.logs) if step.logs else "No detailed logs."
            mgr.add_message(
                role="assistant",
                agent_role=step.agent_role,
                content=(
                    f"Step '{step.title}' [{step.status.upper()} | {step.duration_ms}ms]: "
                    f"{step.description}\nLogs:\n{log_block}"
                ),
                pinned=False,
            )

        # Code execution trace
        if experiment.generated_code or experiment.execution_stdout or experiment.execution_stderr:
            mgr.add_message(
                role="tool",
                agent_role="code_executor",
                content=(
                    f"CODE:\n{experiment.generated_code}\n"
                    f"STDOUT:\n{experiment.execution_stdout}\n"
                    f"STDERR:\n{experiment.execution_stderr}"
                ).strip(),
                pinned=False,
            )

        # Multimodal VLM figure captions
        for art in experiment.multimodal_artifacts:
            mgr.add_message(
                role="vlm",
                agent_role="multimodal_vlm",
                content=f"VLM Artifact '{art.title}' ({art.vlm_model}): {art.vlm_caption}",
                pinned=False,
            )

        # Uploaded research paper extracted abstracts & findings
        for paper in experiment.uploaded_papers:
            findings_str = "; ".join(paper.extracted_info.key_findings[:3])
            mgr.add_message(
                role="tool",
                agent_role="literature_reviewer",
                content=(
                    f"UPLOADED PAPER '{paper.title}' ({paper.file_format.upper()}, {paper.page_count}p): "
                    f"Abstract: {paper.extracted_info.abstract[:300]} | Findings: {findings_str}"
                ).strip(),
                pinned=False,
            )

        # Pinned Statistical Critic Verdict
        if experiment.critic_verdict or experiment.p_value is not None:
            mgr.add_message(
                role="critic",
                agent_role="critic_agent",
                content=(
                    f"CRITIC VERDICT: {experiment.critic_verdict or 'Evaluated'} | "
                    f"p-value={experiment.p_value} | CI={experiment.confidence_interval}"
                ),
                pinned=True,
            )

        # Auto-compact if over threshold
        if mgr.needs_compaction():
            mgr.compact()

        return mgr
