# Agent Alignment Toolkit

[![Python](https://img.shields.io/badge/python-3.10+-blue)](https://python.org)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

**Keep AI agents on target.** Turn vague goals into structured plans, block random direction switches, and build feedback loops that make agents smarter over time.

## Install

```bash
pip install git+https://github.com/iZhangDM/agent-alignment.git
```

## Usage

```bash
# Interactive mode
aat run

# Compile a goal
aat compile "make money online"

# Demo
aat demo
```

## How It Works

```
Vague Goal → Compiler → Structured Plan
                              ↓
Agent Working → Switch Guard → ✅ Approved / ❌ Rejected
                              ↓
Human Feedback → Feedback Adapter → Smarter Agent
```

Free and open source. MIT license.
