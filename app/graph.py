"""Connects the three agents as one LangGraph graph.

Each agent writes `route`, and a conditional edge follows it. The graph stops in `listen` with interrupt()
and waits for the customer: a script in the tests, a chat box in the demo, or a phone webhook in production.
"""
from dataclasses import dataclass

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from .agents.calling import make_calling_agent
from .agents.decision import make_decision_agent
from .agents.detail import make_detail_agent, make_faq_node, make_slot_check
from .faq import Faq
from .mongo import CallLog
from .postgres import BookingDB
from .state import State
from .understanding import Understanding

VISIT_STATUS = {"confirmed": "confirmed", "rescheduled": "rescheduled", "cancelled": "cancelled", "postponed": "postponed"}


@dataclass
class Tools:
    db: BookingDB
    log: CallLog
    understanding: Understanding
    faq: Faq


def build_graph(tools: Tools):
    db, log = tools.db, tools.log

    def next_visit(state: State) -> dict:
        """Takes the next visit and clears everything about the last call."""
        visit_id, *rest = state["queue"]
        visit = db.visit(visit_id)
        return {"queue": rest, "visit": visit, "language": visit["language"], "stage": "menu", "outbox": [], "asking": "menu", "reply": None,
                "has_reply": False, "transcript": [], "attempts": 0, "wrong_keys": 0, "turns": 0, "unclear": 0, "plan": None,
                "details": {"problem": None, "landmark": None, "slot": None}, "question": None, "want_slot": None, "handoffs": [], "outcome": None}

    def listen(state: State) -> dict:
        """Says what is in the outbox and waits. It changes nothing before interrupt(), because LangGraph
        runs a node again from its first line when the reply arrives."""
        text = " ".join(state["outbox"])
        reply = interrupt({"visit_id": state["visit"]["id"], "say": text, "asking": state["asking"]})["reply"]
        spoken = [{"who": "agent", "text": text}, {"who": "customer", "text": reply if reply is not None else "(no answer)"}]
        return {"transcript": state["transcript"] + spoken, "outbox": [], "reply": reply, "has_reply": True,
                "route": "calling_agent" if state["stage"] == "menu" else "detail_agent"}

    def human_handoff(state: State) -> dict:
        """Puts each open point on the human team's list."""
        for case in state["handoffs"]:
            log.save_decision(state["run_id"], "human_handoff", state["visit"]["id"], "sent_to_human", case["reason"], True, case["priority"])
        return {}

    def close_call(state: State) -> dict:
        """Says goodbye and saves the call: facts in PostgreSQL, the full story in MongoDB."""
        visit, details, outcome = state["visit"], state["details"], state["outcome"]
        slot = details["slot"] or visit["current_slot"]
        transcript = state["transcript"] + ([{"who": "agent", "text": " ".join(state["outbox"])}] if state["outbox"] else [])
        extracted = {"appliance": visit["appliance"], "problem": details["problem"], "landmark": details["landmark"],
                     "preferred_slot": slot if outcome in ("confirmed", "rescheduled") else None, "language": state["language"]}
        db.update_visit(visit["id"], VISIT_STATUS.get(outcome, "needs_human"), details["problem"], details["landmark"])
        result = {"visit_id": visit["id"], "customer": visit["name"], "outcome": outcome, "slot": slot, "extracted": extracted,
                  "needs_human": bool(state["handoffs"]), "human_reasons": [h["reason"] for h in state["handoffs"]]}
        log.save_call({**result, "run_id": state["run_id"], "transcript": transcript})
        return {"results": [result], "transcript": transcript, "outbox": []}

    graph = StateGraph(State)
    graph.add_node("next_visit", next_visit)
    graph.add_node("calling_agent", make_calling_agent(db))
    graph.add_node("listen", listen)
    graph.add_node("detail_agent", make_detail_agent(db, tools.understanding))
    graph.add_node("faq_rag", make_faq_node(tools.faq))
    graph.add_node("slot_check", make_slot_check(db))
    graph.add_node("human_handoff", human_handoff)
    graph.add_node("close_call", close_call)
    graph.add_node("decision_agent", make_decision_agent(db, log))

    def follow_route(state: State) -> str:
        if state["route"] == "finish":  # The call is over: does a person have to look at it?
            return "human_handoff" if state["handoffs"] else "close_call"
        return state["route"]

    after_call = ["human_handoff", "close_call"]
    graph.add_edge(START, "next_visit")
    graph.add_edge("next_visit", "calling_agent")
    graph.add_conditional_edges("calling_agent", follow_route, ["listen", "detail_agent", *after_call])
    graph.add_conditional_edges("listen", follow_route, ["calling_agent", "detail_agent"])
    graph.add_conditional_edges("detail_agent", follow_route, ["listen", "faq_rag", "slot_check", *after_call])
    graph.add_conditional_edges("faq_rag", follow_route, ["detail_agent", "slot_check", *after_call])
    graph.add_conditional_edges("slot_check", follow_route, ["detail_agent", "listen", *after_call])
    graph.add_edge("human_handoff", "close_call")
    graph.add_conditional_edges("close_call", lambda s: "next_visit" if s["queue"] else "decision_agent", ["next_visit", "decision_agent"])
    graph.add_edge("decision_agent", END)
    return graph.compile(checkpointer=InMemorySaver())
