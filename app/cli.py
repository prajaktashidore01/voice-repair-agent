"""Command line. Run `python -m app.cli --help`."""
import argparse
import json
import sys

from langchain_core.tracers.langchain import wait_for_all_tracers

from .config import LLM_MODEL, ROOT
from .report import print_human_cases, print_schedule, print_transcript, write_results
from .runner import make_tools, run_calls
from .simulator import FULL_DAY, TEST_CASES


def reset(tools) -> None:
    tools.db.reset()
    tools.log.reset()


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Hindi text on Windows
    parser = argparse.ArgumentParser(description="Voice AI agent for repair visits (text simulation)")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("setup", help="create the tables and load the mock data")
    case = commands.add_parser("case", help="run one test case, 1 to 8")
    case.add_argument("number", type=int, choices=TEST_CASES)
    case.add_argument("--break-model", action="store_true", help="use a model name that does not exist, to get a failed trace")
    commands.add_parser("cases", help="run all 8 test cases and write docs/test_results.md")
    commands.add_parser("day", help="call all 10 customers and build tomorrow's schedule")
    call = commands.add_parser("call", help="play the customer yourself")
    call.add_argument("visit_id", help="for example V001")
    commands.add_parser("show", help="show the schedule and the cases sent to a human")
    show_call = commands.add_parser("document", help="show the MongoDB document of one call")
    show_call.add_argument("visit_id")
    args = parser.parse_args()

    broken = getattr(args, "break_model", False)
    tools = make_tools("this-model-does-not-exist" if broken else LLM_MODEL)
    mode = f"language model ({LLM_MODEL})" if tools.understanding.llm else "offline rules (no LLM_API_KEY set)"
    if broken and tools.understanding.llm is None:
        parser.error("--break-model needs LLM_API_KEY in .env")

    if args.command == "setup":
        reset(tools)
        print("Tables created and mock data loaded.")
    elif args.command == "case":
        reset(tools)
        customer = TEST_CASES[args.number]
        print(f"Case {args.number}: {customer.title}\nReader: {mode}\n")
        run_calls(tools, [customer.visit_id], customer.answers(), f"case {args.number}: {customer.title}")
        print_transcript(tools.log.call(customer.visit_id))
        print_human_cases(tools.log.human_cases())
    elif args.command == "cases":
        write_results(tools, mode, reset, ROOT / "docs" / "test_results.md")
    elif args.command == "day":
        reset(tools)
        players = {visit: customer.answers() for visit, customer in FULL_DAY.items()}
        state = run_calls(tools, tools.db.visits_to_call(), lambda p: players[p["visit_id"]](p), "full day")
        for result in state["results"]:
            print(f"{result['visit_id']}  {result['customer']:<14} {result['outcome']}")
        print_schedule(state["schedule"])
        print_human_cases(tools.log.human_cases())
    elif args.command == "call":
        print("Type what the customer says. Press Enter with no text for silence.\n")

        def ask(prompt: dict) -> str | None:
            print("AGENT:   ", prompt["say"])
            return input("CUSTOMER: ").strip() or None

        run_calls(tools, [args.visit_id.upper()], ask, "typed by hand")
        print_transcript(tools.log.call(args.visit_id.upper()), only_result=True)
    elif args.command == "show":
        print_schedule(tools.db.schedule())
        print_human_cases(tools.log.human_cases())
    elif args.command == "document":
        print(json.dumps(tools.log.call(args.visit_id.upper()), ensure_ascii=False, indent=2, default=str))

    wait_for_all_tracers()  # send the last LangSmith data before the program ends
    tools.db.close()
    tools.log.close()


if __name__ == "__main__":
    main()
