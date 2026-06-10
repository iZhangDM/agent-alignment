#!/usr/bin/env python3
"""
example_basic.py — Basic usage of the Agent Alignment Toolkit.

Shows the core workflow: assign → advance → guard → feedback.
"""

from agent_alignment import Controller, Compiler, Guard, FeedbackAdapter
from agent_alignment.feedback import Rating


def main():
    print("=" * 60)
    print("  Example: Basic Alignment Workflow")
    print("=" * 60)
    print()

    # ---- Create a controller ----
    ctrl = Controller(guard_mode="auto")

    # ---- 1. Assign a goal ----
    print("📌 Step 1: Assign a goal")
    plan = ctrl.assign("学习 Python 机器学习")
    print(f"   Original : {plan.goal}")
    print(f"   Refined  : {plan.refined_goal}")
    print(f"   Deadline : {plan.deadline}")
    print(f"   Steps    : {len(plan.steps)}")
    print(f"   Tags     : {plan.tags}")
    print()

    # ---- 2. Start working ----
    print("📌 Step 2: Progress through steps")
    print()

    # Set first step to in_progress
    plan.steps[0].status = "in_progress"
    print(ctrl.status())
    print()

    # Advance step 0
    print("▶️  Completing step 0...")
    ctrl.advance()
    ctrl.feedback("right", notes="目标明确，SMART标准应用到位")
    print(f"   Status: {ctrl.monitor()['progress']}")
    print()

    # Advance step 1
    print("▶️  Completing step 1...")
    ctrl.advance()
    ctrl.feedback("right", notes="收集了优质课程和书籍")
    print(f"   Status: {ctrl.monitor()['progress']}")
    print()

    # ---- 3. Demonstrate switch guard ----
    print("📌 Step 3: Guard against distractions")
    print()

    # Attempt a bad switch
    print("⚠️  Agent wants to switch: '刷抖音' (scroll TikTok)")
    result = ctrl.request_switch(
        "刷抖音",
        q1="没有，才完成40%",
        q2="不，刷抖音完全远离学习目标",
        q3="很高——会中断学习节奏，浪费已投入的时间",
    )
    print(f"   Verdict: {result['verdict'].upper()}")
    print(f"   Reason : {result['reason']}")
    print()

    # Attempt a reasonable switch
    print("⚠️  Agent wants to switch: '找一个 Kaggle 项目练习'")
    result = ctrl.request_switch(
        "找一个 Kaggle 项目练习",
        q1="完成了学习材料收集，准备进入实践阶段",
        q2="是，项目练习比纯理论学习更接近掌握目标",
        q3="低——正好是下一步该做的事",
    )
    print(f"   Verdict: {result['verdict'].upper()}")
    print(f"   Reason : {result['reason']}")
    print()

    # ---- 4. Complete remaining steps ----
    print("📌 Step 4: Finish remaining steps")
    print()

    for _ in range(len(plan.steps) - 2):
        ctrl.advance()
        ctrl.feedback("right")

    print(ctrl.status())
    print()

    # ---- 5. Final summary ----
    print("📌 Step 5: Session summary")
    print()
    print(ctrl.summary())
    print()
    print("📈 Behaviour Profile:")
    print(ctrl.feedback_adapter.summary())


if __name__ == "__main__":
    main()
