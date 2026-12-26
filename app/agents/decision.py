"""Agent 3: turns the call results into tomorrow's final schedule, with a one-line reason for each choice.

Plain rules, not a language model: the same calls must always give the same schedule.
The one safety rule: a slot is given away only after a clear "cancel" or "another day".
Everything unclear keeps its slot, on hold, until a person decides.
"""
from ..mongo import CallLog
from ..postgres import BookingDB
from ..state import State

REASONS = {
    "confirmed": "Customer confirmed {slot}",
    "rescheduled": "Customer moved to {slot}, which was free",
    "cancelled": "Customer cancelled, so the slot is free for the waiting list",
    "postponed": "Customer wants another day, so the slot is free for the waiting list",
    "no_answer": "No answer, so the slot is on hold until a person reaches the customer",
    "unclear": "The customer's wish is unclear, so the slot is on hold until a person decides",
    "urgent": "Safety risk, so a person must act first. The slot is kept",
    "do_not_call": "Customer does not want calls, so a person decides without phoning. The slot is on hold",
}


def make_decision_agent(db: BookingDB, log: CallLog):
    def decision_agent(state: State) -> dict:
        run_id = state["run_id"]

        # 1. One decision for each call
        for result in state["results"]:
            visit_id, outcome = result["visit_id"], result["outcome"]
            reason = REASONS[outcome].format(slot=result["slot"])
            if outcome in ("cancelled", "postponed"):
                db.release_visit(visit_id)
                decision = "slot_released"
            elif outcome in ("confirmed", "rescheduled"):
                db.mark_schedule(visit_id, "confirmed", reason)
                decision = "scheduled"
            else:
                db.mark_schedule(visit_id, "on_hold", reason)
                decision = "on_hold"
            log.save_decision(run_id, "decision_agent", visit_id, decision, reason)

        # 2. Free places go to the waiting list: urgent first, then the least flexible, then the oldest
        for person in db.waiting():
            free = db.free_slots()
            slot = next((s for s in person["available_slots"] if s in free), None)
            if slot is None:
                log.save_decision(run_id, "decision_agent", person["id"], "still_waiting",
                                  f"No free technician in {' or '.join(person['available_slots'])}")
                continue
            why = "urgent case" if person["priority"] == 1 else "next in line"
            reason = f"Filled from the waiting list: {why}, and free at {slot}"
            if db.book_waiting(person["id"], free[slot][0], slot, reason):
                log.save_decision(run_id, "decision_agent", person["id"], "scheduled", reason)
        return {"schedule": db.schedule()}

    return decision_agent
