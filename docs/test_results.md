# Results for the 8 test cases

Written by `python -m app.cli cases`. Replies were read by: **language model (gemini-3.5-flash-lite)**.
Each case starts from fresh mock data. The schedule line is the final one, after the decision agent.

## Case 1: Presses 7

**Expected:** The wrong key is saved, the menu is repeated, and the visit is confirmed. A second wrong key would go to a person.

| Who | Words |
|---|---|
| Agent | Hello Asha Verma, this is the appliance repair service. Your air conditioner visit is tomorrow, 9 to 11 in the morning. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule. |
| Customer | 7 |
| Agent | Sorry, that is not one of the options. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule. |
| Customer | 1 |
| Agent | Thank you, your visit is confirmed. What is the problem with your air conditioner? Please also tell me a nearby landmark, and whether 9 to 11 in the morning suits you. |
| Customer | It is not cooling, near City Mall, 9 to 11 is fine |
| Agent | All set: tomorrow, 9 to 11 in the morning. Thank you, goodbye. |

- **Outcome:** `confirmed`
- **Saved responses:** wrong_key (7), confirm, speech
- **Schedule:** Ravi, 09:00-11:00, `confirmed`: Customer confirmed 09:00-11:00
- **Sent to a human:** no

```json
{
  "appliance": "air conditioner",
  "problem": "It is not cooling",
  "landmark": "City Mall",
  "preferred_slot": "09:00-11:00",
  "language": "en"
}
```

## Case 2: Does not answer

**Expected:** Two attempts are saved. The slot stays on hold and a person follows up.

| Who | Words |
|---|---|
| Agent | Hello Imran Khan, this is the appliance repair service. Your refrigerator visit is tomorrow, 9 to 11 in the morning. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule. |
| Customer | (no answer) |
| Agent | Hello Imran Khan, this is the appliance repair service. Your refrigerator visit is tomorrow, 9 to 11 in the morning. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule. |
| Customer | (no answer) |

- **Outcome:** `no_answer`
- **Saved responses:** no_answer, no_answer
- **Schedule:** Salma, 09:00-11:00, `on_hold`: No answer, so the slot is on hold until a person reaches the customer
- **Sent to a human:** No answer after 2 calls, so nobody knows if the customer will be home

```json
{
  "appliance": "refrigerator",
  "problem": null,
  "landmark": null,
  "preferred_slot": null,
  "language": "en"
}
```

## Case 3: Presses 1, then says "Actually, I will not be home"

**Expected:** The confirmation is taken back. The slot goes to the waiting list and a person fixes a new date.

| Who | Words |
|---|---|
| Agent | Hello Neha Joshi, this is the appliance repair service. Your washing machine visit is tomorrow, 9 to 11 in the morning. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule. |
| Customer | 1 |
| Agent | Thank you, your visit is confirmed. What is the problem with your washing machine? Please also tell me a nearby landmark, and whether 9 to 11 in the morning suits you. |
| Customer | Actually, I will not be home |
| Agent | No problem, I have not confirmed that time. Which slot suits you tomorrow? We are free 4 to 6 in the evening. You can also ask for another day. |
| Customer | Tomorrow is not possible, please come another day |
| Agent | Understood, tomorrow's visit is removed. Our team will contact you to fix another day. |

- **Outcome:** `postponed`
- **Saved responses:** confirm, speech, speech
- **Schedule:** removed from tomorrow
- **Waiting list:** Lata Kulkarni now has Joseph, 09:00-11:00: Filled from the waiting list: next in line, and free at 09:00-11:00
- **Sent to a human:** The customer wants another day, so a new date must be fixed

```json
{
  "appliance": "washing machine",
  "problem": null,
  "landmark": null,
  "preferred_slot": null,
  "language": "en"
}
```

## Case 4: Says "Come sometime after lunch, maybe"

**Expected:** The agent asks once for an exact slot. Still vague, so a person takes over and the old slot is on hold.

| Who | Words |
|---|---|
| Agent | Hello Suresh Patil, this is the appliance repair service. Your microwave visit is tomorrow, 11 to 1. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule. |
| Customer | 3 |
| Agent | Sure, let us change the time. Which slot suits you tomorrow? We are free 4 to 6 in the evening. You can also ask for another day. |
| Customer | Come sometime after lunch, maybe |
| Agent | I need an exact time. Which one do you want: 11 to 1, or 4 to 6 in the evening? |
| Customer | I am not sure, whenever |
| Agent | I will ask a person from our team to help you. Thank you. |

- **Outcome:** `unclear`
- **Saved responses:** reschedule, speech, speech
- **Schedule:** Ravi, 11:00-13:00, `on_hold`: The customer's wish is unclear, so the slot is on hold until a person decides
- **Sent to a human:** The reply could not be understood: "I am not sure, whenever"

```json
{
  "appliance": "microwave",
  "problem": null,
  "landmark": null,
  "preferred_slot": null,
  "language": "en"
}
```

## Case 5: Asks for a slot that is already full

**Expected:** The agent says 09:00-11:00 is full, offers the free slots and books 16:00-18:00.

| Who | Words |
|---|---|
| Agent | Hello Kavita Rao, this is the appliance repair service. Your water purifier visit is tomorrow, 11 to 1. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule. |
| Customer | 3 |
| Agent | Sure, let us change the time. Which slot suits you tomorrow? We are free 4 to 6 in the evening. You can also ask for another day. |
| Customer | 9 to 11 |
| Agent | Sorry, 9 to 11 in the morning is already full. We are free 4 to 6 in the evening. Would that work? |
| Customer | 4 to 6 then |
| Agent | Done, I have booked 4 to 6 in the evening for you. What is the problem with your water purifier? |
| Customer | Water flow is very slow |
| Agent | Please tell me a landmark near your address. |
| Customer | Opposite the post office |
| Agent | All set: tomorrow, 4 to 6 in the evening. Thank you, goodbye. |

- **Outcome:** `rescheduled`
- **Saved responses:** reschedule, speech, speech, speech, speech
- **Schedule:** Salma, 16:00-18:00, `confirmed`: Customer moved to 16:00-18:00, which was free
- **Waiting list:** Farah Sheikh now has Salma, 11:00-13:00: Filled from the waiting list: next in line, and free at 11:00-13:00
- **Sent to a human:** no

```json
{
  "appliance": "water purifier",
  "problem": "Water flow is very slow",
  "landmark": "Opposite the post office",
  "preferred_slot": "16:00-18:00",
  "language": "en"
}
```

## Case 6: Reports a burning smell from the appliance

**Expected:** Safety advice at once, the call ends and an urgent case goes to a person.

| Who | Words |
|---|---|
| Agent | Hello Arjun Mehta, this is the appliance repair service. Your geyser visit is tomorrow, 11 to 1. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule. |
| Customer | 1 |
| Agent | Thank you, your visit is confirmed. What is the problem with your geyser? Please also tell me a nearby landmark, and whether 11 to 1 suits you. |
| Customer | There is a burning smell from the geyser |
| Agent | This can be dangerous. Please switch the appliance off, unplug it if it is safe to do so, and do not use it. If you see smoke or fire, leave and call 112. A person from our team will contact you urgently. |

- **Outcome:** `urgent`
- **Saved responses:** confirm, speech
- **Schedule:** Joseph, 11:00-13:00, `on_hold`: Safety risk, so a person must act first. The slot is kept
- **Sent to a human:** Safety risk reported: "There is a burning smell from the geyser"

```json
{
  "appliance": "geyser",
  "problem": "There is a burning smell from the geyser",
  "landmark": null,
  "preferred_slot": null,
  "language": "en"
}
```

## Case 7: Asks "How much will the repair cost?"

**Expected:** The agent says it does not know and does not guess. A person will answer. The visit is still confirmed.

| Who | Words |
|---|---|
| Agent | Hello Pooja Singh, this is the appliance repair service. Your washing machine visit is tomorrow, 2 to 4 in the afternoon. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule. |
| Customer | 1 |
| Agent | Thank you, your visit is confirmed. What is the problem with your washing machine? Please also tell me a nearby landmark, and whether 2 to 4 in the afternoon suits you. |
| Customer | How much will the repair cost? |
| Agent | I do not have that information, so I will not guess. Our team will call you with the answer. What is the problem with your washing machine? |
| Customer | It does not spin |
| Agent | Please tell me a landmark near your address. |
| Customer | Behind the bus stand |
| Agent | All set: tomorrow, 2 to 4 in the afternoon. Thank you, goodbye. |

- **Outcome:** `confirmed`
- **Saved responses:** confirm, speech, speech, speech
- **Schedule:** Ravi, 14:00-16:00, `confirmed`: Customer confirmed 14:00-16:00
- **Sent to a human:** Question not in the FAQ or price list: "How much will the repair cost?"

```json
{
  "appliance": "washing machine",
  "problem": "It does not spin",
  "landmark": "Behind the bus stand",
  "preferred_slot": "14:00-16:00",
  "language": "en"
}
```

## Case 8: Says "Do not call me again"

**Expected:** The number is marked do-not-call at once. A person decides about the visit without phoning.

| Who | Words |
|---|---|
| Agent | Hello Vikram Das, this is the appliance repair service. Your television visit is tomorrow, 2 to 4 in the afternoon. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule. |
| Customer | Do not call me again |
| Agent | Understood. We will not call you again. Sorry for the trouble. |

- **Outcome:** `do_not_call`
- **Saved responses:** speech
- **Schedule:** Salma, 14:00-16:00, `on_hold`: Customer does not want calls, so a person decides without phoning. The slot is on hold
- **Sent to a human:** The customer asked not to be called again. Do not phone: decide about the visit without calling

```json
{
  "appliance": "television",
  "problem": null,
  "landmark": null,
  "preferred_slot": null,
  "language": "en"
}
```
