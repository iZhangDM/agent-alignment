"""
controller.py — Main Controller

Orchestrates the Compiler, Guard, and FeedbackAdapter into a unified
alignment workflow:

  1.  controller.assign(goal)      → compile goal, create plan
  2.  controller.monitor()         → track progress, enforce guard
  3.  controller.feedback(rating)  → learn from outcome

The controller is the primary entry-point for the Agent Alignment Toolkit.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from .compiler import Compiler, CompiledGoal, TaskStep
from .guard import Guard, SwitchVerdict
from .feedback import FeedbackAdapter, Rating


@dataclass
class SessionState:
    """Runtime state for an active alignment session."""

    compiled_goal: Optional[CompiledGoal] = None
    current_step_index: int = 0
    step_history: list[dict] = field(default_factory=list)
    switch_attempts: list[dict] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())


class Controller:
    """Top-level controller for agent alignment.

    Usage::

        ctrl = Controller()
        plan = ctrl.assign("make money online")
        ctrl.monitor()                     # shows current status
        ctrl.advance()                     # mark current step as done
        ctrl.request_switch("write blog", "build SaaS", "make money online")
        ctrl.feedback("right")             # rate the completed task
        print(ctrl.summary())
    """

    def __init__(
        self,
        *,
        guard_mode: str = "auto",
        enable_persistence: bool = False,
    ):
        self._compiler = Compiler()
        self._guard = Guard(mode=guard_mode)
        self._feedback = FeedbackAdapter()
        self._state = SessionState()
        self._enable_persistence = enable_persistence

    # ------------------------------------------------------------------
    # Step 1: Assign a goal
    # ------------------------------------------------------------------

    def assign(
        self,
        goal: str,
        *,
        deadline_days: int = 7,
        extra_constraints: Optional[list[str]] = None,
    ) -> CompiledGoal:
        """Assign a goal — compiles it into a structured plan.

        Returns the :class:`CompiledGoal` so callers can inspect the plan.
        """
        compiled = self._compiler.compile(
            goal,
            deadline_days=deadline_days,
            extra_constraints=extra_constraints,
        )
        self._state = SessionState(compiled_goal=compiled)
        return compiled

    # ------------------------------------------------------------------
    # Step 2: Monitor progress
    # ------------------------------------------------------------------

    def monitor(self) -> dict:
        """Return a snapshot of the current alignment session."""
        state = self._state
        if state.compiled_goal is None:
            return {"status": "no_active_goal", "message": "No goal has been assigned yet."}

        cg = state.compiled_goal
        total = len(cg.steps)
        done = sum(1 for s in cg.steps if s.status == "done")
        in_progress = sum(1 for s in cg.steps if s.status == "in_progress")

        return {
            "goal": cg.goal,
            "refined_goal": cg.refined_goal,
            "deadline": cg.deadline,
            "progress": f"{done}/{total} steps complete",
            "percent": round(done / total * 100, 1) if total else 0,
            "current_step": self._current_step_desc(),
            "steps": [
                {
                    "index": s.index,
                    "description": s.description,
                    "expected_output": s.expected_output,
                    "status": s.status,
                    "estimated_minutes": s.estimated_minutes,
                }
                for s in cg.steps
            ],
            "constraints": cg.constraints,
            "switch_attempts": len(self._state.switch_attempts),
            "feedback_entries": self._feedback.get_profile().total_tasks,
        }

    def status(self) -> str:
        """Return a human-readable status string."""
        info = self.monitor()
        if info.get("status") == "no_active_goal":
            return "⚠️  No active goal. Use controller.assign(goal) first."

        lines = [
            f"🎯 Goal: {info['goal']}",
            f"📋 Refined: {info['refined_goal']}",
            f"⏰ Deadline: {info.get('deadline', 'N/A')}",
            f"📊 Progress: {info['progress']} ({info['percent']}%)",
            f"📍 Current: {info['current_step']}",
            f"🛡️  Switch attempts: {info['switch_attempts']}",
            f"📝 Feedback entries: {info['feedback_entries']}",
            "",
            "Steps:",
        ]
        for s in info["steps"]:
            icon = {"done": "✅", "in_progress": "🔄", "pending": "⬜", "blocked": "🚫"}.get(
                s["status"], "⬜"
            )
            lines.append(f"  {icon} [{s['index']}] {s['description']} ({s['estimated_minutes']} min)")
        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Step 3: Advance through steps
    # ------------------------------------------------------------------

    def advance(self) -> Optional[TaskStep]:
        """Mark the current step as done and move to the next one.

        Returns the new current step, or None if all steps are done.
        """
        if self._state.compiled_goal is None:
            raise RuntimeError("No active goal. Call controller.assign() first.")

        steps = self._state.compiled_goal.steps
        idx = self._state.current_step_index

        if idx >= len(steps):
            return None  # All done

        # Mark current as done
        if steps[idx].status != "done":
            self._state.step_history.append(
                {
                    "step": idx,
                    "description": steps[idx].description,
                    "action": "completed",
                    "timestamp": datetime.now().isoformat(),
                }
            )
        steps[idx].status = "done"

        # Advance
        self._state.current_step_index = idx + 1

        if self._state.current_step_index < len(steps):
            steps[self._state.current_step_index].status = "in_progress"
            return steps[self._state.current_step_index]

        return None

    def advance_step(self, step_index: int) -> TaskStep:
        """Mark a specific step as done and move to it."""
        if self._state.compiled_goal is None:
            raise RuntimeError("No active goal.")

        steps = self._state.compiled_goal.steps
        if step_index < 0 or step_index >= len(steps):
            raise IndexError(f"Step index {step_index} out of range [0, {len(steps)-1}]")

        steps[step_index].status = "done"
        self._state.step_history.append(
            {
                "step": step_index,
                "description": steps[step_index].description,
                "action": "completed",
                "timestamp": datetime.now().isoformat(),
            }
        )

        # Set next pending step to in_progress
        for s in steps:
            if s.status == "pending":
                s.status = "in_progress"
                break

        return steps[step_index]

    # ------------------------------------------------------------------
    # Guard integration
    # ------------------------------------------------------------------

    def request_switch(
        self,
        new_direction: str,
        *,
        q1: str = "",
        q2: str = "",
        q3: str = "",
    ) -> dict:
        """Request a task switch.  The guard evaluates it.

        Returns the verdict with a human-readable explanation.
        """
        if self._state.compiled_goal is None:
            return {"verdict": "rejected", "reason": "No active goal."}

        current = self._current_step_desc()

        record = self._guard.request_switch(
            current_task=current,
            new_direction=new_direction,
            goal=self._state.compiled_goal.goal,
            q1_answer=q1,
            q2_answer=q2,
            q3_answer=q3,
        )

        self._state.switch_attempts.append(
            {
                "current": current,
                "new": new_direction,
                "verdict": record.verdict.value,
                "reason": record.reason,
                "timestamp": datetime.now().isoformat(),
            }
        )

        return {
            "verdict": record.verdict.value,
            "reason": record.reason,
            "questions": self._guard.get_questions(),
            "answers_given": {"q1": q1, "q2": q2, "q3": q3},
        }

    # ------------------------------------------------------------------
    # Step 4: Feedback
    # ------------------------------------------------------------------

    def feedback(self, rating: str, *, notes: str = "") -> dict:
        """Submit feedback for the most recently completed task step.

        Parameters
        ----------
        rating:
            One of ``"right"``, ``"wrong"``, ``"partial"``.
        notes:
            Optional human-readable explanation.
        """
        if self._state.compiled_goal is None:
            return {"error": "No active goal."}

        # Find the most recently completed step
        done_steps = [
            s for s in self._state.compiled_goal.steps if s.status == "done"
        ]
        if not done_steps:
            return {"error": "No completed steps to give feedback on."}

        last_done = done_steps[-1]
        task_desc = f"{last_done.description} → {last_done.expected_output}"

        entry = self._feedback.record(
            task_description=task_desc,
            rating=rating,
            notes=notes,
            context={"step_index": last_done.index},
        )

        return {
            "task": task_desc,
            "rating": Rating.label(rating),
            "profile_update": {
                "accuracy": self._feedback.get_profile().accuracy,
                "total": self._feedback.get_profile().total_tasks,
            },
        }

    # ------------------------------------------------------------------
    # Summary & introspection
    # ------------------------------------------------------------------

    def summary(self) -> str:
        """Return a full summary of the session."""
        info = self.monitor()
        guard_stats = self._guard.stats()
        fb_profile = self._feedback.get_profile()

        lines = [
            "=" * 60,
            "  Agent Alignment Session Summary",
            "=" * 60,
            "",
            "  🎯 GOAL",
            f"     {info.get('goal', 'N/A')}",
            f"     Refined: {info.get('refined_goal', 'N/A')}",
            "",
            f"  📊 PROGRESS: {info.get('progress', 'N/A')}",
            "",
            "  🛡️  SWITCH GUARD",
            f"     Requests: {guard_stats['total_requests']}",
            f"     Approved: {guard_stats['approved']}",
            f"     Rejected: {guard_stats['rejected']}",
            "",
            "  📝 FEEDBACK",
            f"     Total: {fb_profile.total_tasks}",
            f"     Accuracy: {fb_profile.accuracy:.1%}",
            f"     Right/Wrong/Partial: {fb_profile.right_count}/{fb_profile.wrong_count}/{fb_profile.partial_count}",
        ]
        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _current_step_desc(self) -> str:
        state = self._state
        if state.compiled_goal is None:
            return "No active goal"
        steps = state.compiled_goal.steps
        idx = state.current_step_index
        if idx >= len(steps):
            return "All steps complete ✅"
        return f"[{idx}] {steps[idx].description}"

    @property
    def guard(self) -> Guard:
        return self._guard

    @property
    def feedback_adapter(self) -> FeedbackAdapter:
        return self._feedback
