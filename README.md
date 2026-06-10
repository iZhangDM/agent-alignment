# Agent Alignment Toolkit 🎯

**Keep AI Agents on target — stop them from wandering off.**

[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

---

## The Problem

AI agents are **easily distracted**. You tell one "make money online" and three minutes later it's researching llama farming in Peru. Without alignment, agents chase every shiny new idea, abandon tasks halfway, and never reach the goal.

**Agent Alignment Toolkit (AAT)** solves this with three simple but powerful components:

| Component | What it does | Real-world analogue |
|-----------|-------------|---------------------|
| **Goal Compiler** | Turns vague goals into structured, executable plans | A project manager writing a spec |
| **Switch Guard** | Forces agents to justify changing direction before it happens | A manager asking "are you done with task A?" |
| **Feedback Adapter** | Learns from every outcome to make future decisions better | A performance review that actually works |

## Why This Is Valuable 💰

- **Saves time**: No more wasted hours chasing tangents
- **Saves money**: Every distracted minute of an AI worker is compute you're paying for
- **Increases reliability**: Agents that finish what they start are worth 10x more
- **Builds trust**: Know exactly what your agent is doing and why

In a world where AI agents increasingly do real work, **alignment is the difference between a useful tool and an expensive toy**.

---

## Quick Start

### Installation

```bash
pip install -e /path/to/agent-alignment
```

Or just run directly:

```bash
cd /path/to/agent-alignment
python -m agent_alignment.cli demo
```

### 30-Second Demo

```bash
# Run the automated demo
aat demo
```

You'll see:
1. A vague goal ("make money online") gets compiled into 5 concrete steps
2. The agent tries to switch to "sell NFTs" — the guard **blocks it**
3. The agent tries to switch to "optimize pricing page" — the guard **approves it** (task is done, it's closer to goal)
4. Each completed step gets feedback, building a behaviour profile
5. Final accuracy score: rising with each correct action

### Interactive Session

```bash
# Start an interactive alignment session
aat run "learn Spanish"

# Compile a goal to JSON (no interaction)
aat compile "build a todo app"
```

---

## Architecture

```
┌─────────────────────────────────────────────────────┐
│                   Controller                         │
│                                                     │
│  assign(goal) ──► monitor() ──► feedback(rating)   │
│       │                │                  │          │
│       ▼                ▼                  ▼          │
│  ┌─────────┐    ┌───────────┐    ┌──────────────┐  │
│  │ Compiler │    │   Guard    │    │   Feedback    │  │
│  │          │    │           │    │   Adapter     │  │
│  │ 模糊目标  │    │ 切换前      │    │  对/不对/     │  │
│  │    ↓     │    │ 回答三问    │    │  部分对       │  │
│  │ 结构化任务 │    │ 获得批准    │    │  → 行为画像   │  │
│  └─────────┘    └───────────┘    └──────────────┘  │
└─────────────────────────────────────────────────────┘
```

### 1. Goal Compiler (`compiler.py`)

**Input**: Fuzzy natural language ("赚钱", "learn Python", "build a SaaS")

**Output**: Structured `CompiledGoal` with:
- Disambiguated goal description
- Concrete success criteria
- Ordered task steps with dependencies and time estimates
- Deadline and constraints

```python
from agent_alignment import Compiler

compiler = Compiler()
plan = compiler.compile("make money online", deadline_days=30)
print(plan.to_json())
# {
#   "goal": "make money online",
#   "refined_goal": "Increase personal/team income through legal means — make money online",
#   "steps": [
#     {"index": 0, "description": "Audit existing resources and skills", ...},
#     {"index": 1, "description": "Research high-value monetization paths", ...},
#     ...
#   ]
# }
```

### 2. Switch Guard (`guard.py`)

Before an agent can change direction, it must answer:

1. **Is the current task complete?** (当前任务完成了吗？)
2. **Is the new direction closer to the goal?** (新方向比当前任务更接近目标吗？)
3. **What is the cost of abandoning the current task?** (放弃当前任务的代价是什么？)

```python
from agent_alignment import Guard

guard = Guard(mode="auto")
result = guard.request_switch(
    current_task="Write API docs",
    new_direction="Refactor the database",
    goal="Ship the product",
    q1_answer="No, docs are not done",
    q2_answer="No, refactoring is unrelated to docs",
    q3_answer="High — would delay the release",
)
print(result.verdict)  # REJECTED
```

### 3. Feedback Adapter (`feedback.py`)

Three possible ratings after each step:

| Rating | Meaning | Effect |
|--------|---------|--------|
| ✓ **right / 对** | Nailed it | Reinforce pattern +1 |
| ✗ **wrong / 不对** | Missed | Log error, adjust -1 |
| ~ **partial / 部分对** | Close | Partial credit +0.25 |

Over time, builds a keyword-weighted behaviour profile that shows exactly what the agent is good at (and what it's not).

```python
from agent_alignment import FeedbackAdapter

fb = FeedbackAdapter()
fb.record("Write tests for auth module", "right")
fb.record("Add caching layer", "wrong", notes="Forgot cache invalidation")
fb.record("Refactor user service", "partial")

print(fb.summary())
# Accuracy: 50.0%
# Pattern: "tests" → 100% | "caching" → 0% | "refactor" → 50%
```

### 4. Controller (`controller.py`)

The main orchestrator. Provides the clean `assign → monitor → feedback` API:

```python
from agent_alignment import Controller

ctrl = Controller()
ctrl.assign("learn machine learning")

# Work through steps
ctrl.advance()           # Complete current step, move to next
ctrl.feedback("right")   # Rate the step

# Guard a switch attempt
result = ctrl.request_switch("scroll TikTok", q1="no", q2="no", q3="high")
# → REJECTED

# Get a full report
print(ctrl.summary())
```

---

## Programmatic API

```python
from agent_alignment import (
    Compiler,        # Goal → structured plan
    Guard,           # Switch gatekeeper
    FeedbackAdapter,  # Learning from outcomes
    Controller,      # Full orchestration
)
```

### Compiler

| Method | Description |
|--------|-------------|
| `compiler.compile(goal, deadline_days=7)` | Compile a goal with domain templates |
| `compiler.compile_custom(goal, steps_spec)` | Compile with fully custom steps |

### Guard

| Method | Description |
|--------|-------------|
| `guard.request_switch(current, new, goal, q1, q2, q3)` | Submit a switch request |
| `guard.get_questions()` | Get the three guard questions |
| `guard.get_history()` | List all switch decisions |
| `guard.stats()` | Approval/rejection statistics |

### FeedbackAdapter

| Method | Description |
|--------|-------------|
| `fb.record(task_desc, rating, notes="", context={})` | Record feedback |
| `fb.get_profile()` | Get the behaviour profile |
| `fb.summary()` | Human-readable summary with patterns |
| `fb.export(path)` | Export all data to JSON |
| `FeedbackAdapter.load(path)` | Load from JSON export |

### Controller

| Method | Description |
|--------|-------------|
| `ctrl.assign(goal)` | Compile and start a session |
| `ctrl.monitor()` | Get current state as dict |
| `ctrl.status()` | Human-readable status |
| `ctrl.advance()` | Complete current step, move to next |
| `ctrl.advance_step(index)` | Complete a specific step |
| `ctrl.request_switch(new_dir, q1, q2, q3)` | Guard a switch |
| `ctrl.feedback(rating, notes="")` | Rate last completed step |
| `ctrl.summary()` | Full session report |

---

## Use Cases

### 1. AI Coding Agents
An AI coding agent starts building feature X, gets distracted by refactoring Y, and never finishes X. AAT's guard blocks the switch unless it's justified.

### 2. Autonomous Research Agents
"Research competitor pricing" → agent finds 50 tangentially related articles. The guard keeps it focused on the original question.

### 3. Multi-Agent Systems
Each agent runs with its own Controller. A central FeedbackAdapter aggregates cross-agent patterns to optimize the whole system.

### 4. Human-in-the-Loop Workflows
Set `guard_mode="human"` and every switch attempt goes to a real person for approval. Perfect for high-stakes workflows.

---

## File Structure

```
agent-alignment/
├── agent_alignment/
│   ├── __init__.py      # Package root, exports all public API
│   ├── compiler.py      # Goal Compiler
│   ├── guard.py         # Switch Guard
│   ├── feedback.py      # Feedback Adapter
│   ├── controller.py    # Main Controller
│   └── cli.py           # CLI interface (aat command)
├── examples/
│   ├── example_basic.py     # Core workflow demo
│   └── example_advanced.py  # Custom compilation, persistence, inspection
├── tests/
├── setup.py
├── pyproject.toml
└── README.md
```

---

## Running the Examples

```bash
# Basic workflow
python examples/example_basic.py

# Advanced patterns (custom compilation, persistence, guard modes)
python examples/example_advanced.py

# Or via CLI
aat demo
```

---

## Philosophy

> "An aligned agent is a productive agent. An unaligned agent is just a random number generator that costs money."

The toolkit is based on three principles:

1. **Goals must be concrete** — Vague goals produce vague outcomes. The compiler eliminates ambiguity.
2. **Switching must be costly** — If switching is free, focus is impossible. The guard introduces the right amount of friction.
3. **Feedback must be continuous** — Agents that never learn from mistakes repeat them forever. The adapter closes the loop.

---

## Roadmap

- [ ] LLM-powered compiler that auto-decomposes arbitrary goals
- [ ] Web dashboard for monitoring multiple agents
- [ ] Integration with popular agent frameworks (LangChain, AutoGPT, CrewAI)
- [ ] Persistent storage backends (SQLite, Postgres)
- [ ] Real-time agent-to-controller heartbeat protocol

---

## License

MIT — Use it, modify it, ship it. Just keep your agents aligned. 😉
