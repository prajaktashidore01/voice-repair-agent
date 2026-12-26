"""The shared state that travels through the graph."""
import operator
from typing import Annotated, Any, TypedDict


class State(TypedDict, total=False):
    # The whole run
    run_id: str
    queue: list[str]                                  # visits still to call
    results: Annotated[list[dict], operator.add]      # one result per finished call
    schedule: list[dict]                              # the final schedule

    # The current call. next_visit clears all of these.
    visit: dict[str, Any]
    language: str
    stage: str                # "menu" (keys) or "details" (free text): who gets the next reply
    outbox: list[str]         # what the agent says next
    asking: str               # what the agent is waiting for: menu, details, problem, landmark, slot
    reply: str | None         # the customer's last reply, None for silence
    has_reply: bool           # True when `reply` has not been handled yet
    transcript: list[dict]
    attempts: int
    wrong_keys: int
    turns: int
    unclear: int
    plan: str | None          # "keep" the booked slot or "move" to another
    details: dict[str, Any]   # problem, landmark, slot
    question: str | None
    want_slot: str | None
    handoffs: list[dict]      # reasons why a person must look at this call
    outcome: str | None       # set once, when the call is over
    route: str                # the node to go to next
