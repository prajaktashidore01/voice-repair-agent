"""Agent 1: makes the call and handles the keys 1, 2 and 3."""
import re

from ..config import MAX_CALL_ATTEMPTS, MAX_WRONG_KEYS
from ..messages import say
from ..postgres import BookingDB
from ..state import State


def make_calling_agent(db: BookingDB):
    def calling_agent(state: State) -> dict:
        visit, language = state["visit"], state["language"]
        greeting = [say("greeting", language, name=visit["name"], appliance=visit["appliance"], slot=visit["booked_slot"]), say("menu", language)]

        if not state["has_reply"]:  # Start of the call
            return {"attempts": 1, "outbox": greeting, "asking": "menu", "route": "listen"}

        reply = state["reply"]
        attempt = state["attempts"]

        def save(kind: str) -> None:
            db.save_response(state["run_id"], visit["id"], attempt, kind, reply)

        if reply is None:
            save("no_answer")
            if attempt < MAX_CALL_ATTEMPTS:
                return {"attempts": attempt + 1, "outbox": greeting, "has_reply": False, "route": "listen"}
            return {"outcome": "no_answer", "route": "finish",
                    "handoffs": [{"reason": f"No answer after {attempt} calls, so nobody knows if the customer will be home", "priority": "normal"}]}

        key = reply.strip()
        if key == "1":
            save("confirm")
            return {"plan": "keep", "stage": "details", "outbox": [say("confirmed_key", language)], "has_reply": False, "route": "detail_agent"}
        if key == "2":
            save("cancel")
            return {"outcome": "cancelled", "outbox": [say("cancelled", language)], "route": "finish"}
        if key == "3":
            save("reschedule")
            return {"plan": "move", "stage": "details", "outbox": [say("reschedule_key", language)], "has_reply": False, "route": "detail_agent"}

        if re.fullmatch(r"[\d*#]*", key):
            save("wrong_key")
            wrong = state["wrong_keys"] + 1
            if wrong < MAX_WRONG_KEYS:
                return {"wrong_keys": wrong, "outbox": [say("wrong_key", language), say("menu", language)], "has_reply": False, "route": "listen"}
            return {"wrong_keys": wrong, "outcome": "unclear", "outbox": [say("to_human", language)], "route": "finish",
                    "handoffs": [{"reason": f"Pressed a wrong key {wrong} times", "priority": "normal"}]}

        # They spoke instead of pressing a key. The detail agent understands speech, and saves it.
        return {"stage": "details", "route": "detail_agent"}

    return calling_agent
