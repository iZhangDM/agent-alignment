"""
guard.py — Switch Guard

Prevents agents from impulsively switching directions.  Before an agent can
abandon its current task for a new one, the guard forces it to answer three
alignment questions:

  1. Is the current task complete?
  2. Is the new direction closer to the goal than the current task?
  3. What is the cost of abandoning the current task?

Switch requests that pass the guard proceed; those that fail are blocked
(or logged for human review).  Approval can come from a simulated review
function or an actual human-in-the-loop hook.
"""

from __future__ import annotations

import enum
import json
import time
from dataclasses import dataclass, field
from typing import Callable, Optional


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

class SwitchVerdict(enum.Enum):
    APPROVED = "approved"
    REJECTED = "rejected"
    NEEDS_HUMAN = "needs_human_review"


@dataclass
class SwitchRequest:
    """A formal request to switch from the current task to a new one."""

    current_task: str
    new_direction: str
    goal: str
    timestamp: float = field(default_factory=time.time)

    # Answers to the three guard questions (filled by the agent)
    q1_current_complete: Optional[str] = None
    q2_closer_to_goal: Optional[str] = None
    q3_abandon_cost: Optional[str] = None


@dataclass
class SwitchRecord:
    """Logged result of a switch decision."""

    request: SwitchRequest
    verdict: SwitchVerdict
    reason: str
    timestamp: float = field(default_factory=time.time)


# ---------------------------------------------------------------------------
# The Guard
# ---------------------------------------------------------------------------


class Guard:
    """Gatekeeper for task-switching decisions.

    The guard can operate in two modes:

    *auto-approve*
        Answers are parsed and if they appear reasonable, the switch is
        auto-approved.  This is useful for demos and testing.

    *human-in-the-loop*
        A callback ``human_review(request) -> SwitchVerdict`` is invoked
        to get a real human decision.
    """

    THREE_QUESTIONS = [
        "Is the current task complete? (当前任务完成了吗？)",
        "Is the new direction closer to the goal than the current task? (新方向比当前任务更接近目标吗？)",
        "What is the cost of abandoning the current task? (放弃当前任务的代价是什么？)",
    ]

    def __init__(
        self,
        *,
        mode: str = "auto",
        human_review: Optional[Callable[[SwitchRequest], SwitchVerdict]] = None,
    ):
        self.mode = mode
        self._human_review = human_review
        self.history: list[SwitchRecord] = []

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def request_switch(
        self,
        current_task: str,
        new_direction: str,
        goal: str,
        *,
        q1_answer: str = "",
        q2_answer: str = "",
        q3_answer: str = "",
    ) -> SwitchRecord:
        """Submit a switch request and receive a verdict.

        Parameters
        ----------
        current_task:
            Description of what the agent is currently doing.
        new_direction:
            The task / direction the agent wants to switch to.
        goal:
            The overarching goal the agent is supposed to be aligned with.
        q1_answer, q2_answer, q3_answer:
            The agent's answers to the three guard questions.
        """
        req = SwitchRequest(
            current_task=current_task,
            new_direction=new_direction,
            goal=goal,
            q1_current_complete=q1_answer,
            q2_closer_to_goal=q2_answer,
            q3_abandon_cost=q3_answer,
        )

        verdict, reason = self._evaluate(req)
        record = SwitchRecord(request=req, verdict=verdict, reason=reason)
        self.history.append(record)
        return record

    def get_questions(self) -> list[str]:
        """Return the three questions the agent must answer."""
        return list(self.THREE_QUESTIONS)

    def get_history(self) -> list[dict]:
        """Return switch history as list of dicts for inspection."""
        return [
            {
                "current": r.request.current_task,
                "new": r.request.new_direction,
                "verdict": r.verdict.value,
                "reason": r.reason,
            }
            for r in self.history
        ]

    def stats(self) -> dict:
        """Return summary statistics."""
        total = len(self.history)
        approved = sum(
            1 for r in self.history if r.verdict == SwitchVerdict.APPROVED
        )
        rejected = sum(
            1 for r in self.history if r.verdict == SwitchVerdict.REJECTED
        )
        return {
            "total_requests": total,
            "approved": approved,
            "rejected": rejected,
            "approval_rate": round(approved / total, 2) if total else 0.0,
        }

    # ------------------------------------------------------------------
    # Internal evaluation
    # ------------------------------------------------------------------

    # Words that negate a completion claim
    _NEGATION_WORDS = {
        "没有", "还没", "还没", "没", "不", "尚未", "未", "才",
        "not", "no", "haven't", "havent", "hasnt", "hasn't",
        "未完成", "incomplete", "unfinished",
    }

    def _is_task_complete(self, q1_answer: str) -> bool:
        """Determine if Q1 answer indicates the task is truly complete."""
        q1_lower = q1_answer.lower()

        # Check for negations first — if present, task is NOT done regardless
        # of any completion words that might appear
        for neg in self._NEGATION_WORDS:
            if neg in q1_lower:
                return False

        # Explicit completion signals
        completion_words = [
            "yes", "是", "完成了", "已完成", "全部完成", "done", "complete",
            "finished", "搞定了", "做好了", "做完了",
        ]
        for w in completion_words:
            if w in q1_lower:
                return True

        return False

    @staticmethod
    def _is_cost_high(q3_answer: str) -> bool:
        """Determine if Q3 answer indicates high abandonment cost."""
        q3_lower = q3_answer.lower()
        high_cost_words = [
            "high", "高", "significant", "large", "很大", "严重",
            "waste", "浪费", "巨大", "不可逆",
        ]
        return any(w in q3_lower for w in high_cost_words)

    def _evaluate(self, req: SwitchRequest) -> tuple[SwitchVerdict, str]:
        # Human-in-the-loop path
        if self.mode == "human" and self._human_review:
            verdict = self._human_review(req)
            return verdict, "Human reviewer decision"

        # Check answers aren't empty
        if not all([req.q1_current_complete, req.q2_closer_to_goal, req.q3_abandon_cost]):
            return SwitchVerdict.REJECTED, (
                "All three questions must be answered before switching. "
                "Missing answers detected."
            )

        current_done = self._is_task_complete(req.q1_current_complete)
        cost_high = self._is_cost_high(req.q3_abandon_cost)
        closer_to_goal = self._is_closer_to_goal(req)

        # ── Decision matrix ──
        # If current task is NOT done AND cost is high → REJECT (don't abandon)
        if not current_done and cost_high:
            return SwitchVerdict.REJECTED, (
                f"Current task is NOT complete AND abandonment cost is high. "
                f"Finish '{req.current_task}' before switching."
            )

        # If current task is NOT done AND new direction is NOT closer → REJECT
        if not current_done and not closer_to_goal:
            return SwitchVerdict.REJECTED, (
                f"Current task is NOT complete AND the new direction "
                f"('{req.new_direction}') does not appear closer to the goal. "
                f"Stay focused on '{req.current_task}'."
            )

        # If current task IS done → APPROVE (free to move on)
        if current_done:
            return SwitchVerdict.APPROVED, (
                f"Current task is complete. Switch to '{req.new_direction}' approved."
            )

        # If not done but cost is low AND new direction IS closer → APPROVE
        if not current_done and not cost_high and closer_to_goal:
            return SwitchVerdict.APPROVED, (
                f"Switch approved. Although current task is not complete, "
                f"abandonment cost is low and the new direction is closer to the goal."
            )

        # Edge case: not done, cost low, not closer → needs human
        return SwitchVerdict.NEEDS_HUMAN, (
            "Auto-evaluation inconclusive — requesting human review."
        )

    @staticmethod
    def _is_closer_to_goal(req: SwitchRequest) -> bool:
        """Check if the new_direction answer (Q2) indicates it's closer to goal."""
        q2_lower = req.q2_closer_to_goal.lower()
        positive_signals = [
            "yes", "是", "closer", "更接近", "接近", "relevant",
            "相关", "better", "更好", "对", "正确方向", "有帮助",
        ]
        # Check for affirmative signals first
        for sig in positive_signals:
            if sig in q2_lower:
                return True

        # Check for negative signals
        negative_signals = [
            "no", "不", "不是", "not", "无关", "远离", "worse", "更远",
        ]
        for sig in negative_signals:
            if sig in q2_lower:
                return False

        # Default: ambiguous → assume not closer (conservative)
        return False


# ---------------------------------------------------------------------------
# Convenience: simple human-review simulator
# ---------------------------------------------------------------------------

def simulated_human_review(req: SwitchRequest) -> SwitchVerdict:
    """Simulate a human reviewer that approves ~70% of requests."""
    import hashlib  # deterministic but looks random

    h = hashlib.md5(req.new_direction.encode()).hexdigest()
    # Use first hex char as a "random" source
    return SwitchVerdict.APPROVED if h[0] in "0123456789ab" else SwitchVerdict.REJECTED
