"""Printing, and the test results page."""
import json
from pathlib import Path

from .runner import run_calls
from .simulator import TEST_CASES


def print_transcript(call: dict, only_result: bool = False) -> None:
    if not only_result:
        for line in call["transcript"]:
            print(f"{line['who'].upper():>9}: {line['text']}")
    print(f"\nOutcome: {call['outcome']}\nJSON:    {json.dumps(call['extracted'], ensure_ascii=False)}")


def print_schedule(rows: list[dict]) -> None:
    print("\nTOMORROW'S SCHEDULE")
    for r in rows:
        print(f"{r['technician']:<8} {r['slot']}  {r['job']:<5} {r['customer']:<14} {r['appliance']:<16} {r['status']:<18} {r['reason']}")


def print_human_cases(cases: list[dict]) -> None:
    print("\nSENT TO A HUMAN" if cases else "\nNothing was sent to a human.")
    for c in cases:
        print(f"[{c['priority']}] {c['subject']}: {c['reason']}")


def write_results(tools, mode: str, reset, path: Path) -> None:
    """Runs every test case on fresh data and writes what really happened."""
    page = ["# Results for the 8 test cases", "", f"Written by `python -m app.cli cases`. Replies were read by: **{mode}**.",
            "Each case starts from fresh mock data. The schedule line is the final one, after the decision agent.", ""]
    for number, customer in TEST_CASES.items():
        reset(tools)
        state = run_calls(tools, [customer.visit_id], customer.answers(), f"case {number}: {customer.title}")
        result, call = state["results"][0], tools.log.call(customer.visit_id)
        line = next((r for r in state["schedule"] if r["job"] == customer.visit_id), None)
        saved = ", ".join(f"{r['response_type']}" + (f" ({r['raw_response']})" if r["response_type"] == "wrong_key" else "")
                          for r in tools.db.responses(customer.visit_id))
        filled = [r for r in state["schedule"] if r["status"] == "from_waiting_list"]
        page += [f"## Case {number}: {customer.title}", "", f"**Expected:** {customer.expected}", "", "| Who | Words |", "|---|---|"]
        page += [f"| {t['who'].capitalize()} | {t['text']} |" for t in call["transcript"]]
        page += ["", f"- **Outcome:** `{result['outcome']}`", f"- **Saved responses:** {saved}",
                 f"- **Schedule:** {line['technician']}, {line['slot']}, `{line['status']}`: {line['reason']}" if line
                 else "- **Schedule:** removed from tomorrow"]
        page += [f"- **Waiting list:** {r['customer']} now has {r['technician']}, {r['slot']}: {r['reason']}" for r in filled]
        page += [f"- **Sent to a human:** {reason}" for reason in result["human_reasons"]] or ["- **Sent to a human:** no"]
        page += ["", "```json", json.dumps(result["extracted"], ensure_ascii=False, indent=2), "```", ""]
        print(f"Case {number}: {result['outcome']:<12} {customer.title}")
    path.write_text("\n".join(page), encoding="utf-8")
    print(f"\nWrote {path}")
