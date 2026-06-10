"""
Agent Alignment Toolkit — Keep AI Agents on target.

A system that translates vague goals into structured tasks, guards against
distraction, and learns from feedback to keep agents aligned.
"""

__version__ = "0.1.0"
__all__ = ["Compiler", "Guard", "FeedbackAdapter", "Controller"]

from .compiler import Compiler
from .feedback import FeedbackAdapter
from .guard import Guard
from .controller import Controller
