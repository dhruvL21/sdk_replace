"""Deterministic primitives for retrieval and agent workflows."""

from .retrieval import BM25Index, Document, Hit, fuse_rankings
from .workflow import Context, Rule, pack_context, route
from .decision import Decision, DecisionRule, Policy, ReplayCase, ReplayResult, replay
from .planning import Action, Plan, Step, find_plan, plan
from .records import RecordMatch, match_records
from .agent import Agent, Field, Form, Result, Tool, extract_fields, validate
from .knowledge import Evidence, KnowledgeBase, Passage, RetrievalReport, chunk, evaluate_search, keywords, summarize
from .intents import IntentClassifier, IntentPrediction
from .memory import SessionMemory
from .qa import Answer, QuestionAnswerer
from .tables import Difference, Group, aggregate, outlier_indices, read_csv, reconcile
from .text import Classification, Entity, classify, extract, parse_date, redact, render

__all__ = [
    "BM25Index", "Document", "Hit", "fuse_rankings", "Context", "Rule", "pack_context", "route",
    "Decision", "DecisionRule", "Policy", "ReplayCase", "ReplayResult", "replay",
    "Step", "plan", "RecordMatch", "match_records",
    "Action", "Plan", "find_plan", "Agent", "Field", "Form", "Result", "Tool", "extract_fields", "validate",
    "Evidence", "KnowledgeBase", "Passage", "RetrievalReport", "chunk", "evaluate_search", "keywords", "summarize",
    "SessionMemory", "Difference", "Group", "aggregate", "outlier_indices", "read_csv", "reconcile",
    "Classification", "Entity", "classify", "extract", "parse_date", "redact", "render",
    "Answer", "QuestionAnswerer",
    "IntentClassifier", "IntentPrediction",
]
