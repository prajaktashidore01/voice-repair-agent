"""Everything the agent says, in English and Hindi. Fixed texts, so the agent can't promise something by accident."""

SAY = {
    "greeting": {
        "en": "Hello {name}, this is the appliance repair service. Your {appliance} visit is tomorrow, {slot}.",
        "hi": "नमस्ते {name}, यह उपकरण मरम्मत सेवा है। आपकी {appliance} की विज़िट कल {slot} है।"},
    "menu": {
        "en": "Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.",
        "hi": "कल की विज़िट पक्की करने के लिए 1, रद्द करने के लिए 2, समय बदलने के लिए 3 दबाएँ।"},
    "wrong_key": {"en": "Sorry, that is not one of the options.", "hi": "माफ़ कीजिए, यह विकल्प नहीं है।"},
    "confirmed_key": {"en": "Thank you, your visit is confirmed.", "hi": "धन्यवाद, आपकी विज़िट पक्की हो गई है।"},
    "reschedule_key": {"en": "Sure, let us change the time.", "hi": "ज़रूर, समय बदल देते हैं।"},
    "cancelled": {"en": "Your visit is cancelled. Thank you for telling us.", "hi": "आपकी विज़िट रद्द कर दी गई है। बताने के लिए धन्यवाद।"},
    "ask_details": {
        "en": "What is the problem with your {appliance}? Please also tell me a nearby landmark, and whether {slot} suits you.",
        "hi": "आपके {appliance} में क्या दिक्कत है? पास की कोई पहचान की जगह भी बताइए, और क्या {slot} का समय ठीक है?"},
    "ask_problem": {"en": "What is the problem with your {appliance}?", "hi": "आपके {appliance} में क्या दिक्कत है?"},
    "ask_landmark": {"en": "Please tell me a landmark near your address.", "hi": "अपने पते के पास की कोई पहचान की जगह बताइए।"},
    "ask_other_day": {"en": "Tomorrow is fully booked. Shall we fix another day?", "hi": "कल का सारा समय भर चुका है। क्या किसी और दिन आएँ?"},
    "ask_slot": {"en": "Which slot suits you tomorrow? We are free {slots}. You can also ask for another day.",
                 "hi": "कल कौन सा समय ठीक रहेगा? हम {slots} आ सकते हैं। आप किसी और दिन के लिए भी कह सकते हैं।"},
    "not_home": {"en": "No problem, I have not confirmed that time.", "hi": "कोई बात नहीं, मैंने वह समय पक्का नहीं किया है।"},
    "vague_slot": {"en": "I need an exact time. Which one do you want: {slots}?", "hi": "मुझे सही समय चाहिए। इनमें से कौन सा: {slots}?"},
    "not_understood": {"en": "Sorry, I did not understand that.", "hi": "माफ़ कीजिए, मैं समझ नहीं पाया।"},
    "slot_full": {"en": "Sorry, {slot} is already full. We are free {slots}. Would that work?",
                  "hi": "माफ़ कीजिए, {slot} का समय भर चुका है। हम {slots} आ सकते हैं। क्या यह ठीक है?"},
    "slot_booked": {"en": "Done, I have booked {slot} for you.", "hi": "ठीक है, आपके लिए {slot} बुक कर दिया है।"},
    "faq_unknown": {"en": "I do not have that information, so I will not guess. Our team will call you with the answer.",
                    "hi": "यह जानकारी मेरे पास नहीं है, इसलिए मैं अंदाज़ा नहीं लगाऊँगा। हमारी टीम आपको फ़ोन करके बताएगी।"},
    "safety": {
        "en": "This can be dangerous. Please switch the appliance off, unplug it if it is safe to do so, and do not use it. If you see smoke or fire, leave and call 112. A person from our team will contact you urgently.",
        "hi": "यह ख़तरनाक हो सकता है। कृपया उपकरण बंद करें, सुरक्षित हो तो प्लग निकालें और इसे इस्तेमाल न करें। धुआँ या आग दिखे तो बाहर निकलें और 112 पर फ़ोन करें। हमारी टीम आपसे तुरंत संपर्क करेगी।"},
    "do_not_call": {"en": "Understood. We will not call you again. Sorry for the trouble.", "hi": "समझ गया। हम आपको दोबारा फ़ोन नहीं करेंगे। परेशानी के लिए माफ़ी।"},
    "another_day": {"en": "Understood, tomorrow's visit is removed. Our team will contact you to fix another day.",
                    "hi": "ठीक है, कल की विज़िट हटा दी है। हमारी टीम दूसरा दिन तय करने के लिए संपर्क करेगी।"},
    "to_human": {"en": "I will ask a person from our team to help you. Thank you.", "hi": "मैं हमारी टीम के किसी व्यक्ति से मदद करने को कहूँगा। धन्यवाद।"},
    "goodbye": {"en": "All set: tomorrow, {slot}. Thank you, goodbye.", "hi": "सब तय है: कल, {slot}। धन्यवाद।"},
}


SPOKEN_SLOTS = {
    "09:00-11:00": {"en": "9 to 11 in the morning", "hi": "सुबह 9 से 11 बजे"},
    "11:00-13:00": {"en": "11 to 1", "hi": "दिन में 11 से 1 बजे"},
    "14:00-16:00": {"en": "2 to 4 in the afternoon", "hi": "दोपहर 2 से 4 बजे"},
    "16:00-18:00": {"en": "4 to 6 in the evening", "hi": "शाम 4 से 6 बजे"},
}
APPLIANCES_HI = {"air conditioner": "एसी", "refrigerator": "फ्रिज", "washing machine": "वॉशिंग मशीन", "microwave": "माइक्रोवेव",
                 "water purifier": "वॉटर प्यूरीफ़ायर", "geyser": "गीज़र", "television": "टीवी"}


def say(key: str, language: str, *, slots: list[str] | None = None, slot: str = "", appliance: str = "", name: str = "") -> str:
    """Fills in a message. Slots are written the way a person would say them on the phone."""
    joiner = {"en": ", or ", "hi": ", या "}[language]
    return SAY[key][language].format(
        name=name, slot=SPOKEN_SLOTS[slot][language] if slot else "",
        slots=joiner.join(SPOKEN_SLOTS[s][language] for s in slots or []),
        appliance=APPLIANCES_HI.get(appliance, appliance) if language == "hi" else appliance)
