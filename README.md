# Voice AI agent for repair visits

An AI agent system that calls customers one day before a repair visit. It confirms the visit, collects the details, answers simple questions, and builds tomorrow's final schedule. Anything unclear or dangerous goes to a person.

Calls are simulated as text. All customers, phone numbers and prices are made up.

![A call in the demo screen](docs/images/call.png)

## What it does

| Agent | Job |
|---|---|
| **1. Calling agent** | Says "Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule." Saves every response, also no answer and wrong keys |
| **2. Detail agent** | Asks for the problem, a landmark and the preferred slot. Turns free text in Hindi, Hinglish or English into JSON. Answers questions from the FAQ, and moves the booking |
| **3. Decision agent** | Builds tomorrow's schedule, fills free slots from the waiting list, and writes a one-line reason for each choice |

## Where to find each part of the assignment

| Asked for | Where |
|---|---|
| Results for the 8 test cases | [docs/test_results.md](docs/test_results.md) |
| Flow diagram | [docs/flow_diagram.md](docs/flow_diagram.md) |
| Integration design, one page | [docs/integration_design.pdf](docs/integration_design.pdf) ([same page in Markdown](docs/integration_design.md)) |
| 10 fine-tuning samples | [data/training_samples.jsonl](data/training_samples.jsonl) |
| PostgreSQL schema and query | [sql/schema.sql](sql/schema.sql), [sql/tomorrows_schedule.sql](sql/tomorrows_schedule.sql) |
| MongoDB document and query | [below](#mongodb-one-saved-call) |
| FAQ and price list for RAG | [data/faq.md](data/faq.md), [data/price_list.csv](data/price_list.csv) |

## How it works

![Flow diagram](docs/images/flow_diagram.png)

It is one LangGraph graph with shared state.

- **Conditional routing.** Each agent writes the name of the next node into `route`, and a conditional edge follows it.
- **Waiting for the customer.** The `listen` node calls `interrupt()`. The graph stops there and continues when the reply arrives. In the simulation the reply comes from a script, the terminal or the demo screen. With real phones it would come from a webhook.
- **Human handoff.** The `human_handoff` node saves the reason and the priority.

**Where the language model is used, and where it isn't**

| Step | Done by | Why |
|---|---|---|
| Understanding free text | Language model, with a fixed JSON schema | People say things in many ways |
| Answering a question | Language model, only from the documents found | Same reason |
| Danger and "do not call me" | Plain rules, before the model | Must work even when the model is down |
| Keys 1, 2, 3 | Plain code | Nothing to interpret |
| Schedule and waiting list | Plain code | The same calls must always give the same schedule |

## Setup

You need Python 3.12 or newer (3.14 works too), PostgreSQL and MongoDB. The commands are for Windows PowerShell. On Mac or Linux, use `source .venv/bin/activate` and `cp`.

```powershell
git clone <this repository>
cd voice-repair-agent
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

**Databases, one of these:**

- **Docker Desktop:** run `docker compose up -d`. The addresses in `.env.example` already fit.
- **No Docker:** make a free PostgreSQL on [Neon](https://neon.tech) and a free cluster on [MongoDB Atlas](https://www.mongodb.com/atlas), then put both addresses into `.env`. On Neon, use the direct address (without `-pooler`), because the tests need it.

> Use an empty database. `setup` deletes and creates the tables again.

**Language model (optional):** put `LLM_API_KEY`, `LLM_BASE_URL` and `LLM_MODEL` into `.env`. Any provider with an OpenAI-compatible API and tool calling works. Without a key, simple offline rules read the replies, so everything still runs.

```powershell
python -m app.cli setup
python -m app.cli day
```

## Commands

| Command | What it does |
|---|---|
| `python -m app.cli day` | Calls all 10 customers, then prints the schedule and the cases for a person |
| `python -m app.cli case 5` | Plays one test case |
| `python -m app.cli cases` | Plays all 8 and writes `docs/test_results.md` |
| `python -m app.cli call V001` | You are the customer |
| `python -m app.cli document V006` | Shows the saved MongoDB document |
| `python -m app.cli setup` | Loads the mock data again |
| `streamlit run demo.py` | Opens the demo screen |
| `python -m pytest -q` | Runs the tests, in their own schema and database |

## The 8 test cases

| # | Customer | What the agent does | Final result |
|---|---|---|---|
| 1 | Presses 7 | Saves the wrong key, repeats the menu | Confirmed. A second wrong key would go to a person |
| 2 | Doesn't answer | Tries twice, saves both | Slot on hold, sent to a person |
| 3 | Presses 1, then "Actually, I will not be home" | Takes the confirmation back, offers other times | Slot given to the waiting list, a person fixes a new date |
| 4 | "Come sometime after lunch, maybe" | Asks once for an exact slot, never guesses | Still vague, so on hold and sent to a person |
| 5 | Asks for a full slot | Says it is full, offers the free ones | Rescheduled to 16:00-18:00 |
| 6 | Reports a burning smell | Gives safety advice at once, ends the call | Urgent, first on the human list |
| 7 | "How much will the repair cost?" | Says it doesn't know, doesn't guess | Visit confirmed, question sent to a person |
| 8 | "Do not call me again" | Marks the number at once | No more calls, a person decides about the visit |

The full conversations, with the saved JSON, are in [docs/test_results.md](docs/test_results.md).

## Databases

### Why each kind of data is where it is

| Data | Database | Reason |
|---|---|---|
| Customers, visits, technicians, waiting list | PostgreSQL | Fixed columns, and they point to each other. Foreign keys keep them correct |
| Final schedule | PostgreSQL | Needs one hard rule: no double booking. A `UNIQUE` constraint gives that, even with two calls at the same moment |
| Call responses | PostgreSQL | Short rows with a fixed set of values, easy to count ("how many did not answer?") |
| Transcripts | MongoDB | A list of any length that is always read as a whole. One call is one document |
| Extracted JSON | MongoDB | Its fields will change as we collect more details. No migration is needed |
| Decision logs | MongoDB | Only added, never changed, and each agent can log different things |

In short: what must be **correct** is in PostgreSQL, and what tells **the story** is in MongoDB. The problem and landmark are also copied to `visits`, because the technician needs them.

### No double booking

```sql
CONSTRAINT one_job_per_technician_slot UNIQUE (technician_id, visit_date, slot)
```

Moving a visit is a single `UPDATE`. It takes the new place and gives up the old one together. If another call was faster, PostgreSQL refuses, and the code tries the next free technician. A test lets four customers ask for the last place at the same moment, and exactly one gets it.

### SQL: tomorrow's schedule by technician

```sql
SELECT t.name AS technician, s.slot, COALESCE(s.visit_id, s.waiting_id) AS job, c.name AS customer,
       COALESCE(v.appliance, w.appliance) AS appliance, s.status, s.reason
FROM schedule s
JOIN technicians t       ON t.id = s.technician_id
LEFT JOIN visits v       ON v.id = s.visit_id
LEFT JOIN waiting_list w ON w.id = s.waiting_id
JOIN customers c         ON c.id = COALESCE(v.customer_id, w.customer_id)
WHERE s.visit_date = (now() AT TIME ZONE 'Asia/Kolkata')::date + 1
ORDER BY t.name, s.slot;
```

Result after `python -m app.cli day`:

| Technician | Slot | Job | Customer | Status | Reason |
|---|---|---|---|---|---|
| Joseph | 09:00-11:00 | W3 | Lata Kulkarni | from_waiting_list | Filled from the waiting list: next in line, and free at 09:00-11:00 |
| Joseph | 11:00-13:00 | V006 | Arjun Mehta | on_hold | Safety risk, so a person must act first. The slot is kept |
| Joseph | 14:00-16:00 | W2 | Deepak Nair | from_waiting_list | Filled from the waiting list: urgent case, and free at 14:00-16:00 |
| Ravi | 09:00-11:00 | V001 | Asha Verma | confirmed | Customer confirmed 09:00-11:00 |
| Ravi | 11:00-13:00 | V004 | Suresh Patil | on_hold | The customer's wish is unclear, so the slot is on hold until a person decides |
| Ravi | 14:00-16:00 | V007 | Pooja Singh | confirmed | Customer confirmed 14:00-16:00 |
| Ravi | 16:00-18:00 | V010 | रमेश यादव | confirmed | Customer confirmed 16:00-18:00 |
| Salma | 09:00-11:00 | V002 | Imran Khan | on_hold | No answer, so the slot is on hold until a person reaches the customer |
| Salma | 11:00-13:00 | W1 | Farah Sheikh | from_waiting_list | Filled from the waiting list: next in line, and free at 11:00-13:00 |
| Salma | 14:00-16:00 | V008 | Vikram Das | on_hold | Customer does not want calls, so a person decides without phoning. The slot is on hold |
| Salma | 16:00-18:00 | V005 | Kavita Rao | confirmed | Customer moved to 16:00-18:00, which was free |

### MongoDB: one saved call

From the `calls` collection, shortened to the last two lines of the transcript:

```json
{
  "visit_id": "V006",
  "customer": "Arjun Mehta",
  "outcome": "urgent",
  "slot": "11:00-13:00",
  "extracted": {
    "appliance": "geyser",
    "problem": "There is a burning smell from the geyser",
    "landmark": null,
    "preferred_slot": null,
    "language": "en"
  },
  "needs_human": true,
  "human_reasons": ["Safety risk reported: \"There is a burning smell from the geyser\""],
  "run_id": "run-223b6ccd",
  "transcript": [
    {"who": "customer", "text": "There is a burning smell from the geyser"},
    {"who": "agent", "text": "This can be dangerous. Please switch the appliance off, unplug it if it is safe to do so, and do not use it. If you see smoke or fire, leave and call 112. A person from our team will contact you urgently."}
  ],
  "saved_at": "2026-12-26T16:06:47Z"
}
```

### MongoDB: cases sent to a person

```js
db.decisions.find({ sent_to_human: true }, { _id: 0, subject: 1, priority: 1, reason: 1 }).sort({ saved_at: 1 })
```

| Visit | Priority | Reason |
|---|---|---|
| V006 | urgent | Safety risk reported: "There is a burning smell from the geyser" |
| V002 | normal | No answer after 2 calls, so nobody knows if the customer will be home |
| V003 | normal | The customer wants another day, so a new date must be fixed |
| V004 | normal | The preferred time is still unclear: "I am not sure, whenever" |
| V007 | normal | Question not in the FAQ or price list: "How much will the repair cost?" |
| V008 | normal | The customer asked not to be called again. Do not phone: decide about the visit without calling |

The app shows urgent cases first.

## Answering questions (RAG)

1. **Search.** The FAQ and price list are stored as vectors. The 3 closest entries are taken, if they are close enough.
2. **Check the topic.** A price question must name the thing in the price list. That is why "How much will the repair cost?" never gets the price of a gas refill.
3. **Answer.** The model may use only the documents found, and must name the one it used.
4. **Check the numbers.** Every number in the answer must be in that document.

If any step fails, the agent says it doesn't have the information, and the question goes to a person.

The vectors are made locally from groups of letters (TF-IDF). For 12 short entries this is enough. It needs no download, and it copes with spelling mistakes and Hindi. A bigger FAQ would need a real embedding model, which is one class to replace in `app/faq.py`.

## LangSmith traces

Put `LANGSMITH_TRACING=true` and `LANGSMITH_API_KEY` into `.env`. Accounts outside the default region also need `LANGSMITH_ENDPOINT`. Each run is one trace with every step inside it.

| Trace | Command | Link |
|---|---|---|
| Successful: the full slot is refused and a free one is booked | `python -m app.cli case 5` | [Open trace](https://aws.smith.langchain.com/public/04faa6a6-4b1f-40be-b2a4-4cbaa748a577/r/01a2b368-24c2-74a2-81ab-7733700db959?start_time=2026-12-26T17%3A31%3A16.546616Z) |
| Failed: the model is not available | `python -m app.cli case 1 --break-model` | [Open trace](https://aws.smith.langchain.com/public/046e747a-095d-4faf-a506-31bc6b87dd5e/r/01a2b364-4b0f-7e5b-a82f-840efca2f020?start_time=2026-12-26T17%3A27%3A04.207369Z) |

The failed run uses a model name that doesn't exist. The error is in `understand_reply`, and then the graph goes to `human_handoff`. The customer hears that a person will help, and nothing is guessed. The run itself ends normally, because the agent handled the error.

![Successful trace](docs/images/trace_success.png)

![Failed trace](docs/images/trace_failed.png)

## Tests

`python -m pytest -q` runs the tests on real databases, with the offline rules, so no key is needed. They check the 8 cases, Hindi and Hinglish replies, FAQ limits, a failing model, double booking and the waiting list. GitHub Actions runs them on every push with PostgreSQL 16 and MongoDB 7.

## Assumptions

- Every technician can repair every appliance.
- People on the waiting list said which slots suit them when they joined, so they are not called again.
- A slot is given away only after a clear "cancel" or "another day". Everything unclear keeps its slot on hold.
- The waiting list order is: urgent first, then the person with the fewest possible slots, then the oldest.
- Two calls without an answer, two wrong keys, or two unclear replies go to a person.

## Limits

- Text only. Real calls need a phone provider and speech recognition, see the [integration design](docs/integration_design.md).
- The graph's state is kept in memory, so a restart ends a call in progress. LangGraph's PostgreSQL checkpointer solves this.
- The danger rule prefers false alarms. "The spark plug is new" would also go to a person.
- The offline rules know common sentences only. They are for tests and demos, not a replacement for the model.
- The 10 JSONL lines show the format. Real fine-tuning needs hundreds. The first 4 are used as examples in the prompt.

## Project structure

```text
app/
  graph.py           the LangGraph graph
  state.py           the shared state
  agents/            calling.py, detail.py, decision.py
  understanding.py   free text to JSON: safety rules, then the model
  offline.py         simple rules, used without a key
  faq.py             RAG over the FAQ and price list
  postgres.py        bookings and schedule
  mongo.py           transcripts and decision log
  messages.py        everything the agent says, in English and Hindi
  simulator.py       the simulated customers
  runner.py, cli.py, report.py
data/  sql/  docs/  tests/  demo.py
```

AI coding tools were used to build this project.
