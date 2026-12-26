"""The 8 test cases from the brief, and what surrounds them."""
import pytest

from app.runner import run_calls
from app.simulator import FULL_DAY, TEST_CASES


def job(result, job_id):
    return next((r for r in result["schedule"] if r["job"] == job_id), None)


def kinds(tools, visit_id):
    return [r["response_type"] for r in tools.db.responses(visit_id)]


def test_1_wrong_key_then_confirms(tools, call):
    result = call("V001", *TEST_CASES[1].script)
    assert result["outcome"] == "confirmed"
    assert kinds(tools, "V001") == ["wrong_key", "confirm", "speech"]
    assert result["extracted"]["landmark"] == "near City Mall"


def test_1_two_wrong_keys_go_to_a_person(tools, call):
    result = call("V001", "7", "9")
    assert result["needs_human"] and job(result, "V001")["status"] == "on_hold"
    assert kinds(tools, "V001") == ["wrong_key", "wrong_key"]


def test_2_no_answer_is_tried_twice_and_the_slot_is_kept(tools, call):
    result = call("V002", None, None)
    assert kinds(tools, "V002") == ["no_answer", "no_answer"]
    assert job(result, "V002")["status"] == "on_hold" and result["needs_human"]


def test_2_answers_the_second_call(call):
    assert call("V002", None, "1")["outcome"] == "confirmed"


def test_3_not_home_takes_back_the_confirmation(call):
    result = call("V003", *TEST_CASES[3].script)
    assert result["outcome"] == "postponed" and job(result, "V003") is None
    assert job(result, "W3")["slot"] == "09:00-11:00", "the freed slot goes to the waiting list"


def test_3_not_home_but_another_slot_works(call):
    result = call("V003", "1", "Actually, I will not be home", "4 to 6")
    assert result["outcome"] == "rescheduled" and job(result, "V003")["slot"] == "16:00-18:00"


def test_4_vague_time_is_asked_once_then_a_person(call):
    result = call("V004", *TEST_CASES[4].script)
    assert result["outcome"] == "unclear" and result["extracted"]["preferred_slot"] is None
    assert job(result, "V004")["status"] == "on_hold", "the old slot is not given away"


def test_4_vague_then_exact(call):
    assert call("V004", "3", "Come sometime after lunch, maybe", "4 to 6")["outcome"] == "rescheduled"


def test_4_only_slots_they_can_have_are_offered(call):
    asked = call("V004", "3", "Come sometime after lunch, maybe", "4 to 6")["transcript"][4]["text"]
    assert "4 to 6" in asked and "9 to 11" not in asked


def test_5_full_slot_is_refused_and_a_free_one_offered(call):
    result = call("V005", *TEST_CASES[5].script)
    assert "already full" in result["transcript"][4]["text"]
    assert job(result, "V005")["slot"] == "16:00-18:00"


@pytest.mark.parametrize("words", [
    "There is a burning smell from the geyser", "smoke is coming out", "I got an electric shock", "it is sparking",
    "geyser se jalne ki badbu aa rahi hai", "मशीन से धुआँ निकल रहा है", "छूने पर करंट लगता है"])
def test_6_danger_is_urgent_in_both_languages(tools, call, words):
    result = call("V006", "1", words)
    assert result["outcome"] == "urgent" and job(result, "V006")["status"] == "on_hold"
    assert tools.log.human_cases()[0]["priority"] == "urgent"


def test_6_danger_is_heard_even_at_the_menu(call):
    assert call("V006", "there is smoke coming from it")["outcome"] == "urgent"


def test_6_saying_there_is_no_danger_is_not_urgent(call):
    assert call("V006", "1", "It is not heating, no burning smell")["outcome"] == "confirmed"


def test_7_unknown_price_is_not_guessed(call):
    result = call("V007", *TEST_CASES[7].script)
    assert "will not guess" in result["transcript"][4]["text"] and "₹" not in result["transcript"][4]["text"]
    assert result["outcome"] == "confirmed" and result["needs_human"]


@pytest.mark.parametrize("words", ["Do not call me again", "stop calling me", "dobara call mat karna", "मुझे दोबारा फोन मत करना"])
def test_8_do_not_call_is_kept(tools, call, words):
    result = call("V008", words)
    assert result["outcome"] == "do_not_call" and result["needs_human"]
    assert tools.db.visit("V008")["do_not_call"] and "V008" not in tools.db.visits_to_call()


def test_cancel_frees_the_slot_for_the_urgent_person(call):
    result = call("V009", "2")
    assert job(result, "V009") is None
    assert job(result, "W2")["status"] == "from_waiting_list" and job(result, "W4") is None, "W2 is urgent, so it goes before W4"


def test_silence_in_the_middle_of_the_call(call):
    assert call("V001", "1", None, None)["outcome"] == "unclear"


def test_the_full_day(tools):
    players = {v: c.answers() for v, c in FULL_DAY.items()}
    state = run_calls(tools, tools.db.visits_to_call(), lambda p: players[p["visit_id"]](p), "full day")
    assert {r["visit_id"]: r["outcome"] for r in state["results"]} == {
        "V001": "confirmed", "V002": "no_answer", "V003": "postponed", "V004": "unclear", "V005": "rescheduled",
        "V006": "urgent", "V007": "confirmed", "V008": "do_not_call", "V009": "cancelled", "V010": "confirmed"}
    places = [(r["technician"], r["slot"]) for r in state["schedule"]]
    assert len(places) == len(set(places)) == 11
    assert all(r["reason"] and "\n" not in r["reason"] for r in state["schedule"]), "one line of reason for each"
    assert tools.log.decisions.count_documents({"agent": "decision_agent"}) == 14, "10 calls and 4 waiting customers"
    # Nothing leaks from one call into the next
    calls = {c["visit_id"]: c for c in tools.log.calls.find()}
    assert calls["V002"]["extracted"]["problem"] is None and calls["V008"]["human_reasons"] != calls["V007"]["human_reasons"]
