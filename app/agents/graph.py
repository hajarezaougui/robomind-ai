"""LangGraph wiring. The supervisor decides the path; agents run only when needed:

  smalltalk  : supervisor → smalltalk
  no documents: supervisor → general (LLM, general knowledge)
  lookup     : supervisor → rag → technical → verification
  analytical : supervisor → rag → analysis → technical → verification  (verification may loop back to technical once)
  no evidence: supervisor → rag → insufficient
"""
import time

from langgraph.graph import END, START, StateGraph

from .nodes import Agents
from .state import AgentState

NODES = ["supervisor", "smalltalk", "general", "rag", "insufficient", "analysis", "technical", "verification"]


def build_graph(agents: Agents):
    def traced(name):
        fn = getattr(agents, name)

        def run(state: AgentState):
            t0 = time.perf_counter()
            try:
                update, summary = fn(state)
                status = "ok"
            except Exception as e:  # recorded then re-raised so the API can surface a clean error
                state.setdefault("logs", []).append({"agent": name, "status": "error", "summary": str(e)})
                raise
            ms = round((time.perf_counter() - t0) * 1000, 1)
            return {**update, "logs": [{"agent": name, "status": status, "ms": ms, "summary": summary}]}

        return run

    g = StateGraph(AgentState)
    for n in NODES:
        g.add_node(n, traced(n))
    g.add_edge(START, "supervisor")
    g.add_conditional_edges("supervisor", Agents.route_supervisor, {"smalltalk": "smalltalk", "general": "general", "rag": "rag"})
    g.add_conditional_edges("rag", Agents.route_rag, {"insufficient": "insufficient", "analysis": "analysis", "technical": "technical"})
    g.add_edge("analysis", "technical")
    g.add_edge("technical", "verification")
    g.add_conditional_edges("verification", Agents.route_verification, {"technical": "technical", "end": END})
    g.add_edge("smalltalk", END)
    g.add_edge("general", END)
    g.add_edge("insufficient", END)
    return g.compile()


def graph_structure(compiled) -> dict:
    gr = compiled.get_graph()
    return {"nodes": [n for n in gr.nodes if not n.startswith("__")],
            "edges": [{"source": e.source, "target": e.target, "conditional": bool(e.conditional)} for e in gr.edges]}
