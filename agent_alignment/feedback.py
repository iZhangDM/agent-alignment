"""
feedback.py — Feedback Adapter

After every task execution, the adapter collects a rating:
  ✓ (right / 对)       → reinforce the behavior pattern
  ✗ (wrong / 不对)     → log the mistake and adjust weighting
  ~ (partial / 部分对) → adjust with partial credit

Over time, the adapter builds a behavioural profile that captures what
works and what doesn't for a given agent, making it progressively more
accurate.
"""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Optional, Sequence


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

class Rating:
    RIGHT = "right"       # 对
    WRONG = "wrong"       # 不对
    PARTIAL = "partial"   # 部分对

    ALL = (RIGHT, WRONG, PARTIAL)

    @classmethod
    def label(cls, rating: str) -> str:
        labels = {cls.RIGHT: "✓ 对", cls.WRONG: "✗ 不对", cls.PARTIAL: "~ 部分对"}
        return labels.get(rating, rating)


@dataclass
class FeedbackEntry:
    """A single piece of feedback tied to a task execution."""

    task_description: str
    rating: str                     # right / wrong / partial
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    notes: str = ""                 # Optional human-readable notes
    context: dict = field(default_factory=dict)  # Additional structured data


@dataclass
class BehaviorProfile:
    """Accumulated behavioural data for an agent over time."""

    total_tasks: int = 0
    right_count: int = 0
    wrong_count: int = 0
    partial_count: int = 0
    accuracy: float = 0.0

    # Pattern tracking: which task descriptions tend to succeed/fail
    pattern_scores: dict = field(default_factory=dict)
    # { "keyword": {"right": N, "wrong": N, "partial": N} }

    # Recent entries for quick inspection
    recent_entries: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


# ---------------------------------------------------------------------------
# The Feedback Adapter
# ---------------------------------------------------------------------------


class FeedbackAdapter:
    """Collect, store, and analyse task feedback to build a behaviour profile.

    The adapter uses simple keyword-based pattern matching to track which
    types of tasks an agent performs well on (and which it doesn't).
    """

    def __init__(self, storage_path: Optional[str] = None):
        self._entries: list[FeedbackEntry] = []
        self._profile = BehaviorProfile()
        self._storage_path = storage_path
        self._keyword_weights: dict[str, float] = defaultdict(float)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def record(
        self,
        task_description: str,
        rating: str,
        *,
        notes: str = "",
        context: Optional[dict] = None,
    ) -> FeedbackEntry:
        """Record feedback for a completed task.

        Parameters
        ----------
        task_description:
            What the task was.
        rating:
            One of ``Rating.RIGHT``, ``Rating.WRONG``, ``Rating.PARTIAL``.
        notes:
            Optional human-readable explanation.
        context:
            Optional structured metadata about the execution.
        """
        if rating not in Rating.ALL:
            raise ValueError(
                f"rating must be one of {Rating.ALL}, got '{rating}'"
            )

        entry = FeedbackEntry(
            task_description=task_description,
            rating=rating,
            notes=notes,
            context=context or {},
        )

        self._entries.append(entry)
        self._update_profile(entry)
        self._maybe_save()

        return entry

    def get_profile(self) -> BehaviorProfile:
        """Return the current behaviour profile."""
        self._rebuild_profile()
        return self._profile

    def summary(self) -> str:
        """Return a human-readable summary string."""
        p = self._profile
        lines = [
            "=" * 50,
            "  Agent Behaviour Profile",
            "=" * 50,
            f"  Total tasks evaluated : {p.total_tasks}",
            f"  ✓ Right              : {p.right_count}",
            f"  ✗ Wrong              : {p.wrong_count}",
            f"  ~ Partial            : {p.partial_count}",
            f"  Accuracy             : {p.accuracy:.1%}",
            "",
        ]

        if p.total_tasks > 0:
            status = (
                "🌟 Excellent, keep going!"
                if p.accuracy >= 0.9
                else "👍 Good, room for improvement"
                if p.accuracy >= 0.7
                else "⚠️  Needs attention"
                if p.accuracy >= 0.5
                else "🚨 Critical — major realignment needed"
            )
            lines.append(f"  Status: {status}")
            lines.append("")

        if p.pattern_scores:
            lines.append("  Pattern analysis (keyword → accuracy):")
            for kw, scores in sorted(
                p.pattern_scores.items(),
                key=lambda x: x[1].get("right", 0) / max(x[1].get("total", 1), 1),
                reverse=True,
            ):
                total = scores.get("total", 0)
                right = scores.get("right", 0)
                acc = right / total if total else 0
                lines.append(f"    {kw:20s}  {acc:.0%}  ({right}/{total})")

        return "\n".join(lines)

    def export(self, path: Optional[str] = None) -> str:
        """Export all feedback data as JSON.  If *path* is given, write to file."""
        data = {
            "entries": [asdict(e) for e in self._entries],
            "profile": asdict(self._profile),
        }
        json_str = json.dumps(data, indent=2, ensure_ascii=False)
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(json_str)
        return json_str

    @classmethod
    def load(cls, path: str) -> "FeedbackAdapter":
        """Load a FeedbackAdapter from a previously exported JSON file."""
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        adapter = cls()
        for entry_data in data.get("entries", []):
            adapter._entries.append(FeedbackEntry(**entry_data))
        adapter._rebuild_profile()
        return adapter

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _update_profile(self, entry: FeedbackEntry) -> None:
        # Extract keywords from task description (simple split on spaces)
        keywords = set(entry.task_description.lower().split())

        # Skip very short/common words
        stopwords = {
            "the", "a", "an", "is", "are", "was", "were", "to", "of", "in",
            "for", "on", "and", "or", "but", "with", "it", "at", "by",
            "的", "了", "在", "是", "我", "有", "和", "就", "不", "人", "都",
            "一", "一个", "上", "也", "很", "到", "说", "要", "去", "你",
        }
        keywords -= stopwords

        for kw in keywords:
            if kw not in self._profile.pattern_scores:
                self._profile.pattern_scores[kw] = {
                    "right": 0, "wrong": 0, "partial": 0, "total": 0
                }
            self._profile.pattern_scores[kw][entry.rating] += 1
            self._profile.pattern_scores[kw]["total"] += 1

        # Update weight for each keyword
        score_delta = {Rating.RIGHT: 1.0, Rating.WRONG: -1.0, Rating.PARTIAL: 0.25}
        delta = score_delta.get(entry.rating, 0)
        for kw in keywords:
            self._keyword_weights[kw] += delta

    def _rebuild_profile(self) -> None:
        p = self._profile
        p.total_tasks = len(self._entries)
        p.right_count = sum(1 for e in self._entries if e.rating == Rating.RIGHT)
        p.wrong_count = sum(1 for e in self._entries if e.rating == Rating.WRONG)
        p.partial_count = sum(1 for e in self._entries if e.rating == Rating.PARTIAL)
        p.accuracy = p.right_count / p.total_tasks if p.total_tasks else 0.0
        p.recent_entries = [
            {
                "task": e.task_description,
                "rating": Rating.label(e.rating),
                "notes": e.notes,
            }
            for e in self._entries[-10:]
        ]

    def _maybe_save(self) -> None:
        if self._storage_path:
            self.export(self._storage_path)
