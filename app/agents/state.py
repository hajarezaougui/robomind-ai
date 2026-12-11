import operator
from typing import Annotated, TypedDict


class AgentState(TypedDict, total=False):
    # inputs
    question: str
    history: list[dict]
    collection: str
    top_k: int
    doc_ids: list[str]
    language_pref: str  # auto | en | fr
    detail: str  # concise | balanced | detailed
    stream: bool
    # supervisor
    language: str
    intent: str  # smalltalk | lookup | analytical
    standalone_question: str
    search_queries: list[str]
    needs_analysis: bool
    overview: bool
    summary: bool
    no_documents: bool
    # rag
    sources: list[dict]
    best_relevance: float
    sufficient: bool
    missing_ids: list[str]
    # analysis / technical
    analysis: str
    answer: str
    partial: bool
    generation_mode: str  # llm | extractive | none
    revisions: int
    feedback: str
    # verification
    claims: list[dict]
    unsupported: list[str]
    support_ratio: float
    confidence: float
    confidence_label: str
    warnings: list[str]
    # tracing (appended to by every node)
    logs: Annotated[list[dict], operator.add]
