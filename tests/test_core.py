#!/usr/bin/env python3
"""Quick smoke tests for the Agent Alignment Toolkit."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from agent_alignment import Compiler, Guard, FeedbackAdapter, Controller
from agent_alignment.feedback import Rating


def test_compiler():
    """Compiler turns vague goals into structured plans."""
    c = Compiler()
    plan = c.compile("make money")
    assert plan.goal == "make money"
    assert len(plan.steps) == 5
    assert plan.steps[0].description == "Audit existing resources and skills"
    assert len(plan.constraints) >= 2
    assert plan.deadline is not None

    # Custom compilation
    plan2 = c.compile_custom("test", [{"description": "do x", "expected_output": "y"}])
    assert len(plan2.steps) == 1
    assert plan2.steps[0].expected_output == "y"

    print("  ✓ Compiler")


def test_guard_reject_bad_switch():
    """Guard rejects switches where task isn't done and cost is high."""
    g = Guard(mode="auto")
    result = g.request_switch(
        current_task="Write docs",
        new_direction="Play games",
        goal="Ship product",
        q1_answer="没有，才完成40%",
        q2_answer="不，打游戏完全无关",
        q3_answer="很高，会浪费一周进度",
    )
    assert result.verdict.value == "rejected", f"Expected rejected, got {result.verdict.value}"
    print("  ✓ Guard rejects bad switch")


def test_guard_approve_good_switch():
    """Guard approves switches where task IS done."""
    g = Guard(mode="auto")
    result = g.request_switch(
        current_task="Refactor auth",
        new_direction="Add 2FA",
        goal="Improve security",
        q1_answer="完成了，auth 重构已完成",
        q2_answer="是，2FA直接提升安全性",
        q3_answer="低，当前任务已完成",
    )
    assert result.verdict.value == "approved", f"Expected approved, got {result.verdict.value}"
    print("  ✓ Guard approves good switch")


def test_guard_reject_not_closer():
    """Guard rejects switches where new direction is NOT closer to goal."""
    g = Guard(mode="auto")
    result = g.request_switch(
        current_task="Code review",
        new_direction="Rewrite README",
        goal="Fix critical bugs",
        q1_answer="还没做完",
        q2_answer="不，rewrite README与修bug无关",
        q3_answer="一般",
    )
    # Not done, cost not high, but NOT closer → REJECTED
    assert result.verdict.value == "rejected", f"Expected rejected, got {result.verdict.value}"
    print("  ✓ Guard rejects non-aligned switch")


def test_feedback():
    """Feedback adapter tracks ratings and builds profiles."""
    fb = FeedbackAdapter()
    fb.record("task A", "right")
    fb.record("task B", "wrong")
    fb.record("task C", "right")
    fb.record("task D", "partial")

    profile = fb.get_profile()
    assert profile.total_tasks == 4
    assert profile.right_count == 2
    assert profile.wrong_count == 1
    assert profile.partial_count == 1
    assert profile.accuracy == 0.5

    # Export / reload
    fb.export("/tmp/test_feedback_aat.json")
    fb2 = FeedbackAdapter.load("/tmp/test_feedback_aat.json")
    assert fb2.get_profile().total_tasks == 4

    print("  ✓ Feedback")


def test_controller():
    """Controller orchestrates the full workflow."""
    ctrl = Controller()
    plan = ctrl.assign("build a CLI tool")
    assert len(plan.steps) > 0

    plan.steps[0].status = "in_progress"

    info = ctrl.monitor()
    assert info["progress"] == "0/5 steps complete"

    # Advance and give feedback
    ctrl.advance()
    ctrl.feedback("right")

    info = ctrl.monitor()
    assert "1/5" in info["progress"]

    # Switch guard
    result = ctrl.request_switch("play games", q1="没有", q2="不", q3="高")
    assert result["verdict"] == "rejected"

    print("  ✓ Controller")


if __name__ == "__main__":
    print("Running Agent Alignment Toolkit tests...\n")
    test_compiler()
    test_guard_reject_bad_switch()
    test_guard_approve_good_switch()
    test_guard_reject_not_closer()
    test_feedback()
    test_controller()
    print("\n✅ All tests passed!")
