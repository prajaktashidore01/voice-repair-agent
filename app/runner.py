"""Starts the graph and passes each customer reply back into it."""
import uuid
from collections.abc import Callable

from langgraph.types import Command
from langsmith import traceable

from .config import LLM_MODEL
from .faq import Faq
from .graph import Tools, build_graph
from .mongo import CallLog
from .postgres import BookingDB
from .understanding import Understanding, make_llm


def make_tools(model: str = LLM_MODEL, db: BookingDB | None = None, log: CallLog | None = None) -> Tools:
    llm = make_llm(model)
    return Tools(db or BookingDB(), log or CallLog(), Understanding(llm), Faq(llm))


class Conversation:
    """One run of the graph that can stop and wait. `prompt` is what the agent just said, None when finished."""

    def __init__(self, tools: Tools, visit_ids: list[str]):
        self.graph = build_graph(tools)
        self.run_id = f"run-{uuid.uuid4().hex[:8]}"
        self.config = {"configurable": {"thread_id": self.run_id}, "recursion_limit": 500, "run_name": "repair_call_graph",
                       "metadata": {"run_id": self.run_id, "visits": ",".join(visit_ids)}}
        self._step({"run_id": self.run_id, "queue": visit_ids, "results": []})

    def _step(self, value) -> None:
        self.state = self.graph.invoke(value, self.config)
        waiting = self.state.get("__interrupt__")
        self.prompt = waiting[0].value if waiting else None

    def answer(self, reply: str | None) -> None:
        self._step(Command(resume={"reply": reply}))


# One LangSmith trace for the whole conversation, with every step of the graph inside it.
@traceable(name="phone_calls", run_type="chain", process_inputs=lambda i: {"visits": i["visit_ids"], "title": i["title"]},
           process_outputs=lambda s: {"results": s["results"]})
def run_calls(tools: Tools, visit_ids: list[str], reply_for: Callable[[dict], str | None], title: str = "") -> dict:
    """Runs all calls to the end. `reply_for` plays the customers."""
    talk = Conversation(tools, visit_ids)
    while talk.prompt:
        talk.answer(reply_for(talk.prompt))
    return talk.state
