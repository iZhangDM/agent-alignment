#!/usr/bin/env python3
"""
example_advanced.py — Advanced usage patterns.

Shows:
  - Compiling a goal with custom steps
  - Using different guard modes
  - Exporting and loading feedback data
  - Programmatic inspection of alignment state
"""

import json
import tempfile
import os

from agent_alignment import Compiler, Guard, FeedbackAdapter, Controller
from agent_alignment.feedback import Rating


def demo_custom_compilation():
    """Compile a goal with fully custom steps."""
    print("─" * 50)
    print("  Custom Compilation")
    print("─" * 50)
    print()

    compiler = Compiler()

    # Use compile_custom for full control
    plan = compiler.compile_custom(
        "prepare for technical interview",
        steps_spec=[
            {
                "description": "Review data structures",
                "expected_output": "Can explain and code arrays, linked lists, trees, graphs, hash tables",
                "estimated_minutes": 120,
            },
            {
                "description": "Review algorithms",
                "expected_output": "Can implement sorting, searching, DP, graph traversal",
                "estimated_minutes": 180,
            },
            {
                "description": "System design practice",
                "expected_output": "Can design a scalable URL shortener, chat system, etc.",
                "estimated_minutes": 240,
            },
            {
                "description": "Mock interviews",
                "expected_output": "3 successful mock interviews with peers",
                "estimated_minutes": 180,
            },
        ],
    )

    print(plan.to_json())
    print()


def demo_guard_modes():
    """Demonstrate different guard evaluation modes."""
    print("─" * 50)
    print("  Guard Modes")
    print("─" * 50)
    print()

    # Auto mode
    print("--- Auto mode ---")
    guard_auto = Guard(mode="auto")
    result = guard_auto.request_switch(
        current_task="Write API docs",
        new_direction="Refactor the database",
        goal="Ship the product",
        q1_answer="No, docs are not done",
        q2_answer="No, refactoring DB is unrelated to docs",
        q3_answer="High — would delay the release by a week",
    )
    print(f"  Verdict: {result.verdict.value}")
    print(f"  Reason:  {result.reason}")
    print()

    # Human mode with simulator
    print("--- Human mode (simulated) ---")
    from agent_alignment.guard import simulated_human_review

    guard_human = Guard(mode="human", human_review=simulated_human_review)
    result = guard_human.request_switch(
        current_task="Write tests",
        new_direction="Add a new feature",
        goal="Improve code quality",
        q1_answer="Not done",
        q2_answer="Maybe",
        q3_answer="Some",
    )
    print(f"  Verdict: {result.verdict.value}")
    print()

    # Stats
    print("--- Guard Statistics ---")
    stats = guard_auto.stats()
    print(f"  {json.dumps(stats, indent=2)}")
    print()


def demo_feedback_persistence():
    """Demonstrate saving and loading feedback data."""
    print("─" * 50)
    print("  Feedback Persistence")
    print("─" * 50)
    print()

    # Build up some feedback
    fb = FeedbackAdapter()
    fb.record("Write unit tests for auth module", "right")
    fb.record("Implement login endpoint", "right")
    fb.record("Design database schema", "right")
    fb.record("Add caching layer", "wrong", notes="Forgot to handle cache invalidation")
    fb.record("Refactor user service", "partial", notes="Better but still messy")
    fb.record("Write unit tests for payment module", "right")
    fb.record("Implement payment endpoint", "right")
    fb.record("Add rate limiting", "right")

    print("  Before export:")
    print(f"    Tasks: {fb.get_profile().total_tasks}")
    print(f"    Accuracy: {fb.get_profile().accuracy:.1%}")
    print()

    # Export to temp file
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".json", delete=False, encoding="utf-8"
    ) as f:
        tmp_path = f.name
        fb.export(tmp_path)
        print(f"  Exported to: {tmp_path}")
    print()

    # Load back
    fb2 = FeedbackAdapter.load(tmp_path)
    print("  After reload:")
    print(f"    Tasks: {fb2.get_profile().total_tasks}")
    print(f"    Accuracy: {fb2.get_profile().accuracy:.1%}")
    print()

    # Show the profile
    print(fb2.summary())

    # Cleanup
    os.unlink(tmp_path)
    print()


def demo_controller_inspection():
    """Show how to programmatically inspect alignment state."""
    print("─" * 50)
    print("  Controller Inspection API")
    print("─" * 50)
    print()

    ctrl = Controller()
    ctrl.assign("build a REST API for a todo app")

    # Inspect
    info = ctrl.monitor()
    print(f"  Goal: {info['goal']}")
    print(f"  Progress: {info['progress']}")
    print(f"  Current step: {info['current_step']}")
    print(f"  Constraints: {info['constraints']}")
    print()

    # Programmatically advance
    for _ in range(3):
        ctrl.advance()
        ctrl.feedback("right")

    info = ctrl.monitor()
    print(f"  After 3 advances: {info['progress']}")
    print(f"  Current step: {info['current_step']}")
    print()

    # Get guard stats
    ctrl.request_switch("add WebSocket support", q1="not done", q2="no", q3="high")
    ctrl.request_switch("add user auth", q1="yes, core CRUD works", q2="yes, auth is part of the plan", q3="low")
    print(f"  Guard stats: {ctrl.guard.stats()}")


def main():
    print("=" * 60)
    print("  Agent Alignment Toolkit — Advanced Examples")
    print("=" * 60)
    print()

    demo_custom_compilation()
    demo_guard_modes()
    demo_feedback_persistence()
    demo_controller_inspection()

    print("=" * 60)
    print("  All examples complete!")
    print("=" * 60)


if __name__ == "__main__":
    main()
