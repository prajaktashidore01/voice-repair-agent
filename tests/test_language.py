"""Reading replies, the FAQ, and what happens when the model misbehaves."""
import json

import pytest
from langchain_core.runnables import RunnableLambda

from app.config import ROOT
from app.faq import Faq
from app.graph import Tools
from app.simulator import FULL_DAY
from app.models import CustomerReply, FaqAnswer
from app.understanding import Understanding


class FakeModel:
    """Stands in for the chat model: returns what we tell it, or raises it."""

    def __init__(self, reply=None, faq=None):
        self.answers = {CustomerReply: reply, FaqAnswer: faq}

    def with_structured_output(self, schema, method):
        def run(_prompt):
            answer = self.answers[schema]
            if isinstance(answer, Exception):
                raise answer
            return answer
        return RunnableLambda(run)


@pytest.mark.parametrize("question, source", [
    ("What is the visit charge?", "visit_charge"), ("विज़िट चार्ज कितना है?", "visit_charge"), ("visit charge kitna hai?", "visit_charge"),
    ("Can I pay by UPI?", "payment"), ("वारंटी मिलेगी क्या?", "warranty"), ("AC gas refill price?", "price: AC gas refill"),
    ("How long will it take?", "duration"), ("How much time does it take?", "duration"),
    ("How much will the repair cost?", None), ("repair ka kharcha kitna hoga", None), ("What is the price of a new compressor?", None),
    ("Will the technician wear shoe covers?", None), ("Is there a discount for senior citizens?", None), ("Do you repair laptops?", None)])
def test_faq_answers_only_what_it_knows(question, source):
    assert Faq(None).answer(question, "en")["source"] == source


def test_faq_refuses_a_number_the_model_made_up():
    invented = FakeModel(faq=FaqAnswer(found=True, source_id="visit_charge", answer="The visit charge is ₹199."))
    assert Faq(invented).answer("What is the visit charge?", "en")["answer"] is None
    honest = FakeModel(faq=FaqAnswer(found=True, source_id="visit_charge", answer="It is ₹299, inspection only."))
    assert Faq(honest).answer("What is the visit charge?", "en")["answer"] == "It is ₹299, inspection only."


def test_faq_refuses_a_source_that_was_not_found():
    wrong = FakeModel(faq=FaqAnswer(found=True, source_id="something_else", answer="Yes."))
    assert Faq(wrong).answer("Is there a warranty?", "en")["answer"] is None


def test_the_model_reads_the_details(tools, call):
    model = FakeModel(reply=CustomerReply(intent="give_details", problem="Not cooling", landmark="शिव मंदिर", preferred_slot="09:00-11:00", language="hi"))
    result = call("V001", "1", "ठंडा नहीं कर रहा, शिव मंदिर के पास, 9 से 11", with_tools=Tools(tools.db, tools.log, Understanding(model), tools.faq))
    assert result["outcome"] == "confirmed" and result["extracted"]["problem"] == "Not cooling"


def test_if_the_model_is_down_a_person_takes_over_and_danger_is_still_heard(tools, call):
    broken = Tools(tools.db, tools.log, Understanding(FakeModel(reply=TimeoutError("no reply"))), tools.faq)
    result = call("V001", "1", "It is not cooling", with_tools=broken)
    assert result["outcome"] == "unclear" and "language model failed" in result["human_reasons"][0]
    assert call("V006", "1", "There is a burning smell", with_tools=broken)["outcome"] == "urgent"


def test_a_vague_time_never_becomes_a_booking():
    model = FakeModel(reply=CustomerReply(intent="give_details", preferred_slot="14:00-16:00", slot_is_vague=True))
    assert Understanding(model).read("after lunch maybe", "slot", "geyser", "09:00-11:00").preferred_slot is None


def test_the_ten_training_samples_match_our_json():
    lines = (ROOT / "data" / "training_samples.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 10
    for line in lines:
        messages = json.loads(line)["messages"]
        assert [m["role"] for m in messages] == ["system", "user", "assistant"]
        answer = json.loads(messages[2]["content"])
        assert set(answer) == set(CustomerReply.model_fields)
        CustomerReply.model_validate(answer)


def test_the_samples_do_not_contain_the_test_cases():
    """The first samples are examples in the prompt, so a test sentence there would make the test meaningless."""
    lines = (ROOT / "data" / "training_samples.jsonl").read_text(encoding="utf-8").splitlines()
    samples = {json.loads(line)["messages"][1]["content"] for line in lines}
    spoken = {reply for customer in FULL_DAY.values() for reply in customer.script}
    assert not samples & spoken


@pytest.mark.parametrize("written, slot", [("9-11", "09:00-11:00"), ("9 AM to 11 AM", "09:00-11:00"), ("11 to 1", "11:00-13:00"), ("2 PM - 4 PM", "14:00-16:00"),
                                           ("16:00-18:00", "16:00-18:00"), ("null", None), ("after lunch", None), ("12 to 3", None), ("", None)])
def test_a_slot_written_differently_is_understood_but_never_guessed(written, slot):
    assert CustomerReply(intent="give_details", preferred_slot=written).preferred_slot == slot


def test_an_odd_answer_from_the_model_becomes_the_careful_choice():
    reply = CustomerReply.model_validate({"intent": "slot_change", "slot_is_vague": None, "safety_risk": None, "preferred_day": "", "language": "Hinglish", "problem": "null"})
    assert (reply.intent, reply.slot_is_vague, reply.safety_risk, reply.preferred_day, reply.language, reply.problem) == ("unclear", False, False, None, "hi", None)
