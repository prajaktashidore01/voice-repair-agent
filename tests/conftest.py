"""Tests use their own PostgreSQL schema and their own MongoDB database, so demo data is never touched."""
import os

import psycopg
import pytest

from app.config import DATABASE_URL, MONGO_DB
from app.faq import Faq
from app.graph import Tools
from app.mongo import CallLog
from app.postgres import BookingDB
from app.runner import run_calls
from app.understanding import Understanding

URL = os.getenv("TEST_DATABASE_URL", DATABASE_URL)


@pytest.fixture(scope="session")
def connections():
    with psycopg.connect(URL, autocommit=True) as conn:
        conn.execute("CREATE SCHEMA IF NOT EXISTS voice_test")
    db = BookingDB(URL + ("&" if "?" in URL else "?") + "options=-csearch_path%3Dvoice_test")
    log = CallLog(name=MONGO_DB + "_test")
    yield db, log
    db.close()
    log.close()


@pytest.fixture
def tools(connections):
    db, log = connections
    db.reset()
    log.reset()
    return Tools(db, log, Understanding(None), Faq(None))  # None: offline rules, so tests need no key


@pytest.fixture
def call(tools):
    """call("V001", "1", "...") plays one customer and returns the result. Extra questions get plain answers."""
    def play(visit_id: str, *replies: str | None, with_tools: Tools = tools, **facts) -> dict:
        answers = {"problem": "It makes a loud noise", "landmark": "near the school", "details": "It makes a loud noise, near the school", **facts}
        said = iter(replies)
        state = run_calls(with_tools, [visit_id], lambda p: next(said, answers.get(p["asking"])), "test")
        return {**state["results"][-1], "schedule": state["schedule"], "transcript": state["transcript"]}
    return play
