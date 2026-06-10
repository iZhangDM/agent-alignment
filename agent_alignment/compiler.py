"""
compiler.py — Goal Compiler

Takes a vague natural-language goal (e.g. "make money") and produces a
structured plan with concrete steps, success criteria, deadlines, and
constraints.

The compiler decomposes high-level goals into executable sub-tasks by
applying domain templates and heuristics. Each sub-task gets its own
structured descriptor, creating a dependency chain the Controller
can monitor.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from typing import Optional, Sequence


@dataclass
class TaskStep:
    """A single executable step within a compiled goal."""

    index: int
    description: str                        # What to do
    expected_output: str                    # What success looks like for this step
    estimated_minutes: int = 30             # How long it should roughly take
    depends_on: list[int] = field(default_factory=list)  # Indices of prerequisite steps
    status: str = "pending"                 # pending | in_progress | done | blocked


@dataclass
class CompiledGoal:
    """The structured output of the goal compiler."""

    goal: str                               # Original natural-language input
    refined_goal: str                       # Disambiguated / sharpened version
    success_criteria: list[str]             # How we'll know we succeeded
    deadline: Optional[str] = None          # ISO-format timestamp or human-readable
    constraints: list[str] = field(default_factory=list)
    steps: list[TaskStep] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())

    def to_dict(self) -> dict:
        d = asdict(self)
        return d

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2, ensure_ascii=False)


# ---------------------------------------------------------------------------
# Domain templates: map keyword → expansion hints
# ---------------------------------------------------------------------------

_DOMAIN_TEMPLATES: dict[str, dict] = {
    "赚钱": {
        "refined_prefix": "通过合法合规的方式增加个人 / 团队收入",
        "generic_steps": [
            ("盘点现有资源与技能", "技能清单 + 可投入时间", 30),
            ("调研高价值变现方向", "3-5 个候选方向对比表", 60),
            ("选择一个方向并做出最小可行产品 / 服务", "可展示的 MVP", 120),
            ("获取前 10 个付费用户", "支付截图或合同", 480),
            ("复盘并优化转化漏斗", "优化后的获客流程", 60),
        ],
        "constraints": ["合法合规", "不涉及灰产 / 黑产", "可规模化或可持续"],
        "tags": ["商业", "变现"],
    },
    "make money": {
        "refined_prefix": "Increase personal/team income through legal means",
        "generic_steps": [
            ("Audit existing resources and skills", "Skills inventory + available time", 30),
            ("Research high-value monetization paths", "3-5 candidate comparison", 60),
            ("Pick one direction and build MVP", "Demonstrable MVP", 120),
            ("Acquire first 10 paying users", "Payment proof or contract", 480),
            ("Review and optimize conversion funnel", "Optimized acquisition flow", 60),
        ],
        "constraints": ["Legal and compliant", "No black/grey market", "Scalable or sustainable"],
        "tags": ["business", "monetization"],
    },
    "学习": {
        "refined_prefix": "系统性地掌握一项新知识或技能",
        "generic_steps": [
            ("明确学习目标和衡量标准", "SMART 目标陈述", 20),
            ("收集高质量学习材料", "书单 / 课程 / 文档清单", 40),
            ("制定学习计划与时间表", "周计划表", 30),
            ("执行学习并做笔记 / 练习", "笔记仓库 + 练习记录", 600),
            ("通过项目 / 考试验证掌握程度", "项目成品或考试成绩", 120),
        ],
        "constraints": ["以输出倒逼输入", "定期复盘"],
        "tags": ["学习", "成长"],
    },
    "learn": {
        "refined_prefix": "Systematically acquire new knowledge or a skill",
        "generic_steps": [
            ("Define learning goal and success metrics", "SMART goal statement", 20),
            ("Gather high-quality materials", "Book/course/doc list", 40),
            ("Create study plan and schedule", "Weekly plan", 30),
            ("Execute learning with notes/practice", "Note repo + exercise log", 600),
            ("Validate mastery via project/exam", "Project artifact or exam score", 120),
        ],
        "constraints": ["Output-driven learning", "Regular review"],
        "tags": ["learning", "growth"],
    },
    "build": {
        "refined_prefix": "Design and implement a software system or product",
        "generic_steps": [
            ("Define requirements and scope", "Requirements doc", 30),
            ("Design architecture and choose stack", "Architecture diagram + tech choices", 60),
            ("Implement core functionality", "Working prototype", 240),
            ("Write tests and fix bugs", "Test suite passing", 120),
            ("Deploy and document", "Live deployment + README", 60),
        ],
        "constraints": ["Production-quality", "Tested", "Documented"],
        "tags": ["engineering", "product"],
    },
}


class Compiler:
    """Compile a vague natural-language goal into a structured plan."""

    # Keywords that signal the goal may be a known domain
    _KEYWORD_MAP: dict[str, str] = {
        "赚钱": "赚钱", "挣钱": "赚钱", "收入": "赚钱", "变现": "赚钱",
        "make money": "make money", "earn": "make money", "income": "make money",
        "monetize": "make money", "revenue": "make money",
        "学习": "学习", "学": "学习", "掌握": "学习",
        "learn": "learn", "study": "learn", "master": "learn",
        "build": "build", "构建": "build", "开发": "build", "写": "build",
        "create": "build", "app": "build",
    }

    def __init__(self, templates: Optional[dict] = None):
        self._templates = templates or _DOMAIN_TEMPLATES

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def compile(
        self,
        goal: str,
        *,
        deadline_days: int = 7,
        extra_constraints: Optional[Sequence[str]] = None,
        custom_steps: Optional[Sequence[tuple[str, str, int]]] = None,
    ) -> CompiledGoal:
        """Compile *goal* into a :class:`CompiledGoal`.

        Parameters
        ----------
        goal:
            Vague natural-language description.
        deadline_days:
            If no explicit deadline is given, default to this many days from now.
        extra_constraints:
            Additional constraints to merge with domain defaults.
        custom_steps:
            Override the template steps entirely.  Each tuple is
            ``(description, expected_output, estimated_minutes)``.
        """
        domain = self._match_domain(goal)
        template = self._templates.get(domain, {})

        refined = self._refine(goal, template)

        constraints = list(template.get("constraints", []))
        if extra_constraints:
            constraints.extend(extra_constraints)

        deadline = (datetime.now() + timedelta(days=deadline_days)).isoformat()

        steps_data = custom_steps or template.get("generic_steps", [])
        steps = []
        for i, step_info in enumerate(steps_data):
            desc, expected, est_min = step_info[0], step_info[1], step_info[2]
            steps.append(
                TaskStep(
                    index=i,
                    description=desc,
                    expected_output=expected,
                    estimated_minutes=est_min,
                )
            )

        return CompiledGoal(
            goal=goal,
            refined_goal=refined,
            success_criteria=self._derive_success_criteria(steps, template),
            deadline=deadline,
            constraints=constraints,
            steps=steps,
            tags=list(template.get("tags", [])),
        )

    def compile_custom(self, goal: str, steps_spec: list[dict]) -> CompiledGoal:
        """Compile with user-supplied step specifications.

        Each dict in *steps_spec* should have keys:
        ``description``, ``expected_output``, and optionally ``estimated_minutes``.
        """
        steps = []
        for i, spec in enumerate(steps_spec):
            steps.append(
                TaskStep(
                    index=i,
                    description=spec["description"],
                    expected_output=spec.get("expected_output", spec["description"]),
                    estimated_minutes=spec.get("estimated_minutes", 30),
                )
            )

        return CompiledGoal(
            goal=goal,
            refined_goal=goal,
            success_criteria=[s.description for s in steps],
            deadline=(datetime.now() + timedelta(days=7)).isoformat(),
            steps=steps,
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _match_domain(self, goal: str) -> Optional[str]:
        """Return the best-matching domain key (or None)."""
        goal_lower = goal.lower()
        for keyword, domain in sorted(
            self._KEYWORD_MAP.items(), key=lambda x: -len(x[0])
        ):
            if keyword in goal_lower:
                return domain
        return None

    def _refine(self, goal: str, template: dict) -> str:
        prefix = template.get("refined_prefix", "")
        if prefix:
            return f"{prefix}：{goal}" if "：" not in prefix else f"{prefix} — {goal}"
        return goal

    @staticmethod
    def _derive_success_criteria(
        steps: list[TaskStep], template: dict
    ) -> list[str]:
        criteria = [f"✓ {s.description} → {s.expected_output}" for s in steps]
        return criteria
