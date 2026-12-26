# Flow diagram

```mermaid
flowchart TD
    S([Start: tomorrow's visits]) --> NV[next_visit<br/>clears the last call's state]
    NV --> CA

    subgraph A1[Agent 1: Calling]
        CA[calling_agent<br/>greeting, menu, keys 1 2 3]
    end

    CA -- "says the menu" --> L{{listen<br/>waits for the customer}}
    L -- "key or no answer" --> CA
    CA -- "1, 3, or speech" --> DA

    subgraph A2[Agent 2: Details]
        DA[detail_agent<br/>free text to JSON]
        FAQ[faq_rag<br/>FAQ and price list]
        SC[slot_check<br/>moves the booking]
    end

    DA -- "asks for what is missing" --> L
    L -- "free text" --> DA
    DA -- "customer asks something" --> FAQ
    FAQ --> DA
    DA -- "wants another slot" --> SC
    SC -- "booked" --> DA
    SC -- "full: offers free slots" --> L

    CA -- "2 = cancel" --> CC
    CA -- "no answer twice,<br/>wrong key twice" --> H
    DA -- "danger, unclear,<br/>do not call, other day" --> H
    DA -- "all details collected" --> CC
    H[human_handoff<br/>reason and priority] --> CC
    CC[close_call<br/>saves to both databases]
    CC -- "more visits" --> NV
    CC -- "all calls done" --> D

    subgraph A3[Agent 3: Decision]
        D[decision_agent<br/>final schedule, waiting list,<br/>one-line reasons]
    end
    D --> E([Tomorrow's schedule])
```

An unanswered FAQ question also goes to `human_handoff`, but only when the call ends, so the customer can still finish the booking.
