"""Agent 2: collects the problem, landmark and slot from free text, and handles whatever else is said.

Three nodes: detail_agent (understand and ask), faq_rag (answer a question), slot_check (move the booking).
"""
from ..config import MAX_DETAIL_TURNS, MAX_UNCLEAR, SLOTS
from ..faq import Faq
from ..messages import say
from ..postgres import BookingDB
from ..state import State
from ..understanding import ModelError, Understanding


def _technical_problem(state: State, error: Exception) -> dict:
    """The model is down or its answer is unusable: never guess, give the call to a person."""
    return {"outcome": "unclear", "outbox": [say("to_human", state["language"])], "route": "finish",
            "handoffs": state["handoffs"] + [{"reason": f"The language model failed ({" ".join(str(error).split())[:200]})", "priority": "normal"}]}


def make_detail_agent(db: BookingDB, understanding: Understanding):
    def ask_next(state: State, details: dict, plan: str | None, language: str, said: list[str]) -> dict:
        """Asks for the next missing thing, or finishes the call when nothing is missing."""
        visit = state["visit"]
        common = {"details": details, "plan": plan, "language": language, "has_reply": False}

        def ask(what: str, text: str) -> dict:
            return {**common, "asking": what, "outbox": said + [text], "route": "listen"}

        if plan is None:  # They spoke at the menu but haven't chosen yet
            return {**ask("menu", say("menu", language)), "stage": "menu"}
        if not details["slot"] and plan == "move":
            free = list(db.free_slots())
            return ask("slot", say("ask_slot", language, slots=free) if free else say("ask_other_day", language))
        if not details["problem"] and not details["landmark"] and state["asking"] == "menu":
            return ask("details", say("ask_details", language, appliance=visit["appliance"], slot=details["slot"] or visit["current_slot"]))
        if not details["problem"]:
            return ask("problem", say("ask_problem", language, appliance=visit["appliance"]))
        if not details["landmark"]:
            return ask("landmark", say("ask_landmark", language))
        slot = details["slot"] or visit["current_slot"]
        details = {**details, "slot": slot}
        return {**common, "details": details, "outcome": "confirmed" if slot == visit["booked_slot"] else "rescheduled",
                "outbox": said + [say("goodbye", language, slot=slot)], "route": "finish"}

    def detail_agent(state: State) -> dict:
        visit, language, plan = state["visit"], state["language"], state["plan"]
        details, handoffs = dict(state["details"]), state["handoffs"]
        if not state["has_reply"]:  # Coming from the menu, the FAQ or the slot check
            return ask_next(state, details, plan, language, state["outbox"])

        reply, turns = state["reply"], state["turns"] + 1

        def to_human(reason: str, priority: str = "normal", outcome: str = "unclear", text: str = "to_human", lang: str = language) -> dict:
            return {"turns": turns, "details": details, "language": lang, "outcome": outcome, "outbox": [say(text, lang)], "route": "finish",
                    "handoffs": handoffs + [{"reason": reason, "priority": priority}]}

        def ask_again(message: str, reason: str) -> dict:
            unclear = state["unclear"] + 1
            if unclear >= MAX_UNCLEAR:
                return to_human(reason)
            return {"turns": turns, "unclear": unclear, "details": details, "plan": plan, "language": language,
                    "outbox": [message], "has_reply": False, "route": "listen"}

        db.save_response(state["run_id"], visit["id"], state["attempts"], "no_answer" if reply is None else "speech", reply)
        if reply is None:
            return ask_again(say("not_understood", language), "The customer went silent during the call")
        if turns > MAX_DETAIL_TURNS:
            return to_human(f"Still incomplete after {MAX_DETAIL_TURNS} replies")

        try:
            heard = understanding.read(reply, state["asking"], visit["appliance"], visit["current_slot"])
        except ModelError as error:
            return {**_technical_problem(state, error), "turns": turns}
        language = heard.language

        # The most serious thing first.
        details["problem"] = heard.problem or details["problem"]
        details["landmark"] = heard.landmark or details["landmark"]
        if heard.safety_risk:
            return to_human(f'Safety risk reported: "{reply}"', "urgent", "urgent", "safety", language)
        if heard.intent == "do_not_call":
            db.stop_calling(visit["customer_id"])
            return to_human("The customer asked not to be called again. Do not phone: decide about the visit without calling", "normal", "do_not_call", "do_not_call", language)
        if heard.intent == "cancel":
            return {"turns": turns, "details": details, "language": language, "outcome": "cancelled", "outbox": [say("cancelled", language)], "route": "finish"}
        if heard.preferred_day == "another_day":
            return to_human("The customer wants another day, so a new date must be fixed", "normal", "postponed", "another_day", language)

        said: list[str] = []
        if heard.intent == "not_home":  # Takes back an earlier "1"
            plan, details["slot"] = "move", None
            said = [say("not_home", language)]
        elif heard.intent == "reschedule":
            plan = "move"
        elif heard.intent == "confirm" and plan is None:
            plan = "keep"

        if heard.slot_is_vague:  # Offer only what they can really have: free slots, and the one they hold unless they can't be home
            free = db.free_slots()
            possible = [s for s in SLOTS if s in free or (s == visit["current_slot"] and heard.intent != "not_home")]
            return ask_again(say("vague_slot", language, slots=possible), f'The preferred time is still unclear: "{reply}"')
        base = {"turns": turns, "details": details, "plan": plan, "language": language, "has_reply": False, "outbox": said}
        if heard.question:
            return {**base, "question": heard.question, "route": "faq_rag",
                    "want_slot": heard.preferred_slot}
        if heard.preferred_slot:
            return {**base, "want_slot": heard.preferred_slot, "route": "slot_check"}
        if heard.intent == "unclear":
            return ask_again(say("not_understood", language), f'The reply could not be understood: "{reply}"')
        return {**ask_next(state, details, plan, language, said), "turns": turns}

    return detail_agent


def make_faq_node(faq: Faq):
    def faq_rag(state: State) -> dict:
        language, question = state["language"], state["question"]
        try:
            found = faq.answer(question, language)
        except ModelError as error:
            return _technical_problem(state, error)
        update = {"question": None, "route": "slot_check" if state["want_slot"] else "detail_agent"}
        if found["answer"]:
            return {**update, "outbox": state["outbox"] + [found["answer"]]}
        return {**update, "outbox": state["outbox"] + [say("faq_unknown", language)],
                "handoffs": state["handoffs"] + [{"reason": f'Question not in the FAQ or price list: "{question}"', "priority": "normal"}]}

    return faq_rag


def make_slot_check(db: BookingDB):
    def slot_check(state: State) -> dict:
        """Moves the booking now, during the call, so nobody else can be promised the same place."""
        visit, language, slot = state["visit"], state["language"], state["want_slot"]
        done = {"want_slot": None, "has_reply": False}
        if slot == visit["current_slot"]:
            return {**done, "details": {**state["details"], "slot": slot}, "route": "detail_agent"}
        if db.move_visit(visit["id"], slot):
            return {**done, "visit": {**visit, "current_slot": slot}, "details": {**state["details"], "slot": slot},
                    "outbox": state["outbox"] + [say("slot_booked", language, slot=slot)], "route": "detail_agent"}
        free = db.free_slots()
        if not free:
            return {**done, "outcome": "unclear", "outbox": [say("to_human", language)], "route": "finish",
                    "handoffs": state["handoffs"] + [{"reason": f"Asked for {slot}, and no slot is free tomorrow", "priority": "normal"}]}
        return {**done, "asking": "slot", "route": "listen",
                "outbox": state["outbox"] + [say("slot_full", language, slot=slot, slots=list(free))]}

    return slot_check
