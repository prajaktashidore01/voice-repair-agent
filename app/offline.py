"""Rule-based reader for when there is no API key (tests, demos without internet).

It covers common English, Hindi and Hinglish replies, not everything a person can say. That is the
language model's job. It returns the same CustomerReply, so the rest of the code can't tell the difference.
"""
import re

from .models import CustomerReply

HINDI_WORDS = re.compile(r"\b(hai|hain|nahi|nahin|haan|kya|kab|kitna|kitne|mera|meri|mujhe|kal|parso|paas|baje|thik|theek|karo|kar|aap|ke|ki|ka|subah|shaam|dopahar)\b", re.I)
VAGUE = re.compile(r"after lunch|sometime|some time|any ?time|maybe|perhaps|not sure|whenever|evening|morning|afternoon|shayad|kabhi bhi|dopahar|subah|shaam|शायद|कभी भी|दोपहर|शाम|सुबह", re.I)
HOUR = re.compile(r"\b(\d{1,2})(?::00)?\s*(am|pm|baje|बजे|o'?clock|to|-|se|से)", re.I)
LANDMARK = re.compile(r"\b(near|opposite|behind|next to|beside|in front of|ke paas|ke saamne|ke peeche)\b|के पास|के सामने|के पीछे", re.I)
QUESTION = re.compile(r"\?|^(how|what|when|who|which|why|is there|do you|can i)\b|\b(kitna|kitne|kya|kab|kaise)\b|कितना|कितने|कैसे", re.I)
SLOT_BY_HOUR = {9: "09:00-11:00", 10: "09:00-11:00", 11: "11:00-13:00", 12: "11:00-13:00", 2: "14:00-16:00", 14: "14:00-16:00",
                3: "14:00-16:00", 15: "14:00-16:00", 4: "16:00-18:00", 16: "16:00-18:00", 5: "16:00-18:00", 17: "16:00-18:00"}


def language(text: str) -> str:
    return "hi" if re.search(r"[\u0900-\u097F]", text) or len(HINDI_WORDS.findall(text)) >= 2 else "en"


def _slot(text: str) -> str | None:
    match = HOUR.search(text)
    return SLOT_BY_HOUR.get(int(match.group(1))) if match else None


def read(reply: str, asking: str, booked_slot: str) -> CustomerReply:
    text = reply.strip()
    low = text.lower()
    out = CustomerReply(intent="unclear", language=language(text))

    if re.search(r"another day|other day|next week|day after|some other|kisi aur din|parso|agle hafte|किसी और दिन|परसों|अगले हफ़्ते", low):
        out.preferred_day, out.intent = "another_day", "reschedule"
        return out
    if re.search(r"(not|won'?t|wont) be (at )?home|not at home|going out|ghar (par|pe) nahi|घर (पर|पे) नहीं", low):
        out.intent = "not_home"
        out.preferred_slot = _slot(text)
        return out
    if re.search(r"\bcancel\b|रद्द|कैंसिल", low):
        out.intent = "cancel"
        return out
    out.preferred_slot = _slot(text)
    if out.preferred_slot is None and VAGUE.search(low):
        out.slot_is_vague = True
    # A reply can hold several facts: "It leaks water, near City Mall, 9 to 11 is fine".
    for part in [p.strip() for p in re.split(r"[,;।]|\.\s|\.$|\band\b|\baur\b|और", text) if p.strip()]:
        if QUESTION.search(part):
            out.question = part
        elif LANDMARK.search(part):
            out.landmark = part
        elif _slot(part) or VAGUE.search(part) or re.fullmatch(r"(yes|ok|okay|sure|haan|ji|हाँ|हां|जी|ठीक है|thank(s| you)|that(?:'s| is) fine|same time|theek hai|thik hai)", part.lower()):
            continue
        elif asking in ("problem", "details") and out.problem is None:
            out.problem = part
        elif asking == "landmark" and out.landmark is None:
            out.landmark = part
    if re.search(r"^(yes|ok|okay|sure|haan|ji|हाँ|हां|जी|ठीक)\b|that is fine|that's fine|same time|theek hai|thik hai|ठीक है", low):
        out.intent = "confirm"
        if out.preferred_slot is None and not out.slot_is_vague:
            out.preferred_slot = booked_slot
    if out.question:
        out.intent = "question"
    elif out.problem or out.landmark or out.preferred_slot:
        out.intent = "confirm" if out.intent == "confirm" else "give_details"
    return out
