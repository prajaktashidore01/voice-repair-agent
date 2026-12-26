# Integration design

How the calling agent plugs into an existing booking platform. The platform stays the owner of bookings. The agent asks it for work and reports back.

```mermaid
flowchart LR
    BP[Booking platform] -- "1. visits.ready webhook, 6 PM" --> API[Agent API]
    API --> Q[(Job queue)]
    Q --> W[Worker: LangGraph agents]
    W -- "2. place call" --> T[Telephony<br/>Twilio or Exotel]
    T <--> C((Customer))
    T -- "3. key, speech, call status webhooks" --> API
    W <--> PG[(PostgreSQL)]
    W <--> M[(MongoDB)]
    W -- "4. update visit" --> BP
    W -- "5. handoff.created" --> H[Human team inbox]
```

| APIs | Purpose |
|---|---|
| `GET /visits?date=` (platform) | Read tomorrow's visits, technicians and waiting list |
| `PATCH /visits/{id}` (platform) | Write back status, slot, landmark, problem |
| `POST /calls` (agent) | Start calls for a list of visits |
| `GET /schedule?date=` (agent) | The final schedule with reasons |

| Webhooks | What happens |
|---|---|
| `visits.ready` from the platform | Jobs are added to the queue |
| `/telephony/input` (key or speech text) | Resumes the waiting graph: `thread_id` = call id |
| `/telephony/status` (busy, no answer, failed) | Counts as "no answer", second try after 30 minutes |
| `handoff.created` to the human team | Urgent cases also send an SMS or a page |

| Tables | Notes |
|---|---|
| `visits`, `customers`, `technicians`, `waiting_list` | Copies from the platform, with its id in `external_id` |
| `call_responses`, `schedule` | Owned by the agent. `UNIQUE (technician_id, visit_date, slot)` |
| `webhook_events` | Event id as primary key, so a repeated webhook is ignored |
| `outbox` | Updates waiting to be sent to the platform |
| MongoDB `calls`, `decisions` | Transcripts, JSON and the decision log |

| Failure | Handling |
|---|---|
| Webhook arrives twice | Same event id, so it is ignored |
| Webhook is fake | Signature is checked, otherwise 401 |
| Platform API is down | The update stays in `outbox` and is retried with growing waits. After 5 tries a person is told |
| Customer changed the visit on the platform during our call | `PATCH` sends the version we read. On 409 we read again, and a person decides |
| Language model is down | Danger and "do not call" are found by plain rules. Everything else goes to a person |
| Worker crashes during a call | The graph state is kept in PostgreSQL (LangGraph checkpointer), so the call can go on |
| Two calls want the last slot | The database lets one in. The other customer is offered what is left |

**Privacy:** call only 9 AM to 8 PM, respect `do_not_call` before every call, say at the start that it is an automated call, and delete transcripts after 90 days.
