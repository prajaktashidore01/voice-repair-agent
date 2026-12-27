"""Demo screen. Start it with: streamlit run demo.py"""
import streamlit as st

from app.config import LLM_MODEL
from app.runner import Conversation, make_tools, run_calls
from app.simulator import FULL_DAY, TEST_CASES

st.set_page_config(page_title="Repair visit calls", layout="wide")


@st.cache_resource
def get_tools():
    tools = make_tools()
    if not tools.db._all("SELECT to_regclass('schedule') AS found")[0]["found"]:
        tools.db.reset()
    return tools


@st.cache_data
def customer_names() -> dict[str, str]:
    return {visit: get_tools().db.visit(visit)["name"] for visit in FULL_DAY}


tools = get_tools()
names = customer_names()
state = st.session_state


def reset() -> None:
    tools.db.reset()
    tools.log.reset()
    state.pop("talk", None)


def start_call(visit_id: str) -> None:
    state.talk, state.visit_id = Conversation(tools, [visit_id]), visit_id


def play_case(number: int) -> None:
    reset()
    customer = TEST_CASES[number]
    run_calls(tools, [customer.visit_id], customer.answers(), f"case {number}: {customer.title}")
    state.visit_id = customer.visit_id


def play_day() -> None:
    reset()
    players = {visit: customer.answers() for visit, customer in FULL_DAY.items()}
    run_calls(tools, tools.db.visits_to_call(), lambda p: players[p["visit_id"]](p), "full day")
    state.visit_id = "V001"


with st.sidebar:
    st.header("Repair visit calls")
    st.caption(f"Replies read by: {LLM_MODEL if tools.understanding.llm else 'offline rules (no API key)'}")
    st.subheader("Be the customer")
    chosen = st.selectbox("Visit", list(FULL_DAY), format_func=lambda v: f"{v}, {names[v]}")
    st.button("Call this customer", on_click=start_call, args=(chosen,), type="primary", width="stretch")
    st.subheader("Play a simulation")
    number = st.selectbox("Test case", list(TEST_CASES), format_func=lambda n: f"{n}. {TEST_CASES[n].title}")
    st.button("Play this case", on_click=play_case, args=(number,), width="stretch")
    st.button("Play the full day (10 calls)", on_click=play_day, width="stretch")
    st.divider()
    st.button("Load the mock data again", on_click=reset, width="stretch")

call_tab, schedule_tab, human_tab = st.tabs(["Call", "Tomorrow's schedule", "Sent to a human"])

with call_tab:
    talk: Conversation | None = state.get("talk")
    if talk and talk.prompt:  # A live call, waiting for the customer
        for line in talk.state["transcript"]:
            st.chat_message("assistant" if line["who"] == "agent" else "user").write(line["text"])
        st.chat_message("assistant").write(talk.prompt["say"])
        for column, (label, reply) in zip(st.columns(4), {"Press 1": "1", "Press 2": "2", "Press 3": "3", "No answer": None}.items()):
            column.button(label, on_click=talk.answer, args=(reply,), width="stretch")
        if words := st.chat_input("Say something, in English or Hindi"):
            talk.answer(words)
            st.rerun()
    elif state.get("visit_id") and (call := tools.log.call(state.visit_id)):
        words, facts = st.columns([3, 2])
        with words:
            for line in call["transcript"]:
                st.chat_message("assistant" if line["who"] == "agent" else "user").write(line["text"])
        with facts:
            st.metric("Outcome", call["outcome"].replace("_", " "))
            for reason in call["human_reasons"]:
                st.warning(f"Sent to a human: {reason}")
            st.caption("Structured JSON (MongoDB)")
            st.json(call["extracted"])
            st.caption("Saved responses (PostgreSQL)")
            st.dataframe(tools.db.responses(state.visit_id), hide_index=True)
    else:
        st.info("Choose a visit on the left and call the customer, or play a simulation.")

with schedule_tab:
    st.dataframe(tools.db.schedule(), hide_index=True, width="stretch", height=430,
                 column_order=["technician", "slot", "customer", "appliance", "status", "reason"])

with human_tab:
    cases = tools.log.human_cases()
    if cases:
        st.dataframe([{"priority": c["priority"], "visit": c["subject"], "reason": c["reason"]} for c in cases], hide_index=True, width="stretch")
    else:
        st.info("Nothing has been sent to a human yet.")
