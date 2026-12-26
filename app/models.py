"""The structured JSON that a customer's free text becomes."""
import re
from typing import Literal, get_args

from pydantic import BaseModel, Field, model_validator

Slot = Literal["09:00-11:00", "11:00-13:00", "14:00-16:00", "16:00-18:00"]
SLOT_BY_HOURS = {(9, 11): "09:00-11:00", (11, 13): "11:00-13:00", (14, 16): "14:00-16:00", (16, 18): "16:00-18:00"}


def tidy_slot(value) -> str | None:
    """Accepts the same slot written differently, such as "9-11" or "2 PM to 4 PM". Anything else is None, never a guess."""
    hours = [int(h) for h in re.findall(r"(\d{1,2})(?::00)?", str(value))]
    return SLOT_BY_HOURS.get(tuple(h + 12 if h < 9 else h for h in hours)) or (SLOT_BY_HOURS[(11, 13)] if hours == [11, 1] else None)


class CustomerReply(BaseModel):
    """What one reply from the customer means."""

    intent: Literal["give_details", "confirm", "cancel", "reschedule", "not_home", "question", "do_not_call", "unclear"] = Field(
        description="Main purpose. 'not_home': they won't be home for the booked visit. 'unclear': no usable meaning.")
    problem: str | None = Field(None, description="What is wrong with the appliance, short, in English. Null if not said.")
    landmark: str | None = Field(None, description="Place near the address, as said. Null if not said.")
    preferred_slot: Slot | None = Field(None, description="Only when one slot is clearly meant. Never guess.")
    slot_is_vague: bool = Field(False, description="True when they mention a time that fits no single slot, such as 'after lunch, maybe'.")
    preferred_day: Literal["tomorrow", "another_day"] | None = Field(None, description="'another_day' only if they ask for a day other than tomorrow.")
    safety_risk: bool = Field(False, description="True for burning smell, smoke, sparks, fire, electric shock or gas leak.")
    question: str | None = Field(None, description="The customer's question to us, if any, in their words.")
    language: Literal["en", "hi"] = Field("en", description="'hi' for Hindi in any script, including Hinglish.")


    @model_validator(mode="before")
    @classmethod
    def tidy(cls, data):
        """Small models write "null", "9-11" or an unknown word. Fix the form, and make anything unknown the careful choice."""
        if not isinstance(data, dict):
            return data
        data = {k: None if isinstance(v, str) and v.strip().lower() in ("", "null", "none", "n/a") else v for k, v in data.items()}
        if data.get("intent") not in get_args(cls.model_fields["intent"].annotation):
            data["intent"] = "unclear"
        if data.get("preferred_slot") is not None:
            data["preferred_slot"] = tidy_slot(data["preferred_slot"])
        if data.get("preferred_day") not in ("tomorrow", "another_day"):
            data["preferred_day"] = None
        if data.get("language") not in ("en", "hi"):
            data["language"] = "hi" if str(data.get("language")).lower().startswith("hi") else "en"
        for flag in ("slot_is_vague", "safety_risk"):
            if data.get(flag) is None:
                data[flag] = False
        return data


class FaqAnswer(BaseModel):
    """An answer taken only from the FAQ and price list."""

    found: bool = Field(description="True only if a document directly answers this exact question.")
    source_id: str | None = Field(None, description="Id of the document used.")
    answer: str = Field("", description="One or two short sentences in the customer's language, using only the document.")
