#!/usr/bin/env python3
"""
CLI for the Agent Alignment Toolkit.

Usage:
    aat compile "make money online"
    aat run "build a todo app"
    aat demo
"""

from __future__ import annotations

import argparse
import json
import sys

from agent_alignment import Compiler, Guard, FeedbackAdapter, Controller
from agent_alignment.controller import Controller
from agent_alignment.feedback import Rating


def cmd_compile(args):
    """Compile a goal into a structured plan."""
    compiler = Compiler()
    result = compiler.compile(args.goal, deadline_days=args.deadline)
    print(result.to_json())


def cmd_interactive(args):
    """Run an interactive alignment session."""
    ctrl = Controller(guard_mode=args.guard_mode)
    goal = args.goal

    print("=" * 60)
    print("  Agent Alignment Toolkit — Interactive Session")
    print("=" * 60)
    print()

    # Step 1: Assign
    plan = ctrl.assign(goal, deadline_days=args.deadline)
    print(f"✅ Goal compiled: {plan.refined_goal}")
    print(f"   Deadline: {plan.deadline}")
    print(f"   Steps: {len(plan.steps)}")
    print()

    if plan.steps:
        plan.steps[0].status = "in_progress"

    # Step 2: Walk through steps
    while True:
        print(ctrl.status())
        print()

        # Check if all done
        info = ctrl.monitor()
        if info.get("percent", 0) >= 100:
            print("🎉 All steps complete!")
            break

        print("Commands: [a]dvance  [s]witch  [f]eedback  [q]uit")
        try:
            cmd = input("> ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            break

        if cmd in ("q", "quit", "exit"):
            break

        elif cmd in ("a", "advance"):
            next_step = ctrl.advance()
            if next_step:
                print(f"▶️  Next: {next_step.description}")
            else:
                print("🎉 All steps complete!")
            print()

        elif cmd in ("s", "switch"):
            new_dir = input("  New direction: ").strip()
            print("  Answer the three guard questions:")
            q1 = input("    Q1 — Current task complete? ").strip()
            q2 = input("    Q2 — Closer to goal? ").strip()
            q3 = input("    Q3 — Abandonment cost? ").strip()
            result = ctrl.request_switch(new_dir, q1=q1, q2=q2, q3=q3)
            print(f"  Verdict: {result['verdict'].upper()}")
            print(f"  Reason: {result['reason']}")
            print()

        elif cmd in ("f", "feedback"):
            print("  Rate the last completed step:")
            print("    [r]ight / [w]rong / [p]artial")
            r = input("  Rating: ").strip().lower()
            rating_map = {"r": Rating.RIGHT, "w": Rating.WRONG, "p": Rating.PARTIAL}
            rating = rating_map.get(r)
            if rating:
                notes = input("  Notes (optional): ").strip()
                result = ctrl.feedback(rating, notes=notes)
                print(f"  Recorded: {result.get('rating', '?')}")
                acc = result.get("profile_update", {}).get("accuracy", 0)
                print(f"  New accuracy: {acc:.1%}")
            else:
                print("  Invalid rating.")
            print()

        else:
            print("  Unknown command.")
            print()

    # Final summary
    print()
    print(ctrl.summary())


def cmd_demo(args):
    """Run an automated demonstration of the toolkit."""
    ctrl = Controller(guard_mode="auto")

    print("=" * 60)
    print("  Agent Alignment Toolkit — DEMO")
    print("=" * 60)
    print()

    # Scenario
    print("📌 SCENARIO: An AI agent is tasked with 'making money online'")
    print()

    # Step 1: Compile
    plan = ctrl.assign("make money online")
    print(f"🎯 Compilation result:")
    print(f"   Original : {plan.goal}")
    print(f"   Refined  : {plan.refined_goal}")
    print(f"   Deadline : {plan.deadline}")
    print(f"   Steps    : {len(plan.steps)}")
    print(f"   Constraints: {plan.constraints}")
    print()

    if plan.steps:
        plan.steps[0].status = "in_progress"

    print("📋 Plan:")
    for s in plan.steps:
        print(f"   [{s.index}] {s.description}")
        print(f"       → {s.expected_output}  (~{s.estimated_minutes} min)")
    print()

    # Step 2: Simulate progress
    print("--- Simulating progress ---")
    print()

    # Complete step 0
    print("▶️  Working on step 0: 'Audit existing resources and skills'")
    ctrl.advance()
    fb = ctrl.feedback("right", notes="Good analysis of skills")
    print(f"   Feedback: ✓ {fb.get('rating', '?')}")
    print(f"   Accuracy: {fb.get('profile_update', {}).get('accuracy', 0):.1%}")
    print()

    # Try a switch attempt
    print("⚠️  Agent tries to switch: 'Sell NFTs'")
    result = ctrl.request_switch(
        "sell NFTs",
        q1="No, not done — still need to do market research",
        q2="No, selling NFTs is speculative and unrelated",
        q3="High — would waste all the planning work already done",
    )
    print(f"   Guard Verdict: {result['verdict'].upper()}")
    print(f"   Reason: {result['reason']}")
    print()

    # Complete step 1
    print("▶️  Working on step 1: 'Research high-value monetization paths'")
    ctrl.advance()
    fb = ctrl.feedback("right", notes="Found great freelance opportunities")
    print(f"   Feedback: ✓ {fb.get('rating', '?')}")
    print()

    # Complete step 2
    print("▶️  Working on step 2: 'Pick direction and build MVP'")
    ctrl.advance()
    fb = ctrl.feedback("partial", notes="MVP is rough but functional")
    print(f"   Feedback: ~ {fb.get('rating', '?')}")
    print()

    # Another switch attempt — this one gets approved
    print("⚠️  Agent tries to switch: 'Optimize pricing page'")
    result = ctrl.request_switch(
        "optimize pricing page",
        q1="Step 2 is done — MVP is built",
        q2="Yes, optimization directly increases revenue",
        q3="Low — current task is done, no waste",
    )
    print(f"   Guard Verdict: {result['verdict'].upper()}")
    print(f"   Reason: {result['reason']}")
    print()

    # Complete remaining steps
    for i in range(3, len(plan.steps)):
        step = plan.steps[i]
        print(f"▶️  Working on step {i}: '{step.description}'")
        ctrl.advance()
        fb = ctrl.feedback("right")
        print(f"   Feedback: ✓ ✓")
        print()

    # Step 3: Final summary
    print("--- Session Complete ---")
    print()
    print(ctrl.summary())
    print()
    print("📈 Feedback Profile:")
    print(ctrl.feedback_adapter.summary())


def main():
    parser = argparse.ArgumentParser(
        prog="aat",
        description="Agent Alignment Toolkit — Keep AI agents on target",
    )
    sub = parser.add_subparsers(dest="command", help="Sub-command")

    # compile
    p_compile = sub.add_parser("compile", help="Compile a goal into a structured plan")
    p_compile.add_argument("goal", help="Natural language goal description")
    p_compile.add_argument(
        "-d", "--deadline", type=int, default=7, help="Deadline in days (default: 7)"
    )
    p_compile.set_defaults(func=cmd_compile)

    # run (interactive)
    p_run = sub.add_parser("run", help="Run an interactive alignment session")
    p_run.add_argument("goal", help="Natural language goal description")
    p_run.add_argument(
        "-d", "--deadline", type=int, default=7, help="Deadline in days (default: 7)"
    )
    p_run.add_argument(
        "-g",
        "--guard-mode",
        default="auto",
        choices=["auto", "human"],
        help="Guard evaluation mode (default: auto)",
    )
    p_run.set_defaults(func=cmd_interactive)

    # demo
    p_demo = sub.add_parser("demo", help="Run an automated demonstration")
    p_demo.set_defaults(func=cmd_demo)

    args = parser.parse_args()
    if args.command is None:
        parser.print_help()
        sys.exit(1)

    args.func(args)


if __name__ == "__main__":
    main()
