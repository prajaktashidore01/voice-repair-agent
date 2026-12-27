"""Double booking, and the two databases."""
from concurrent.futures import ThreadPoolExecutor

import pytest
from psycopg import OperationalError
from psycopg.errors import UniqueViolation


def test_the_database_refuses_the_same_technician_slot_twice(tools):
    with pytest.raises(UniqueViolation):
        tools.db._run("INSERT INTO schedule (technician_id, visit_date, slot, waiting_id) VALUES ('T1', %s, '09:00-11:00', 'W1')", (tools.db.day,))


def test_two_calls_wanting_the_last_place_at_the_same_moment(tools):
    """16:00-18:00 has one place left. Four customers ask together: exactly one gets it."""
    for _ in range(15):
        tools.db.reset()
        assert tools.db.move_visit("V001", "16:00-18:00")
        with ThreadPoolExecutor(4) as pool:
            got = list(pool.map(lambda v: tools.db.move_visit(v, "16:00-18:00"), ["V002", "V003", "V004", "V005"]))
        assert len([t for t in got if t]) == 1
        places = [(r["technician"], r["slot"]) for r in tools.db.schedule()]
        assert len(places) == len(set(places)) == 10, "nobody lost their old place either"


def test_mongo_document_and_human_query(tools, call):
    call("V006", "1", "burning smell")
    call("V007", "1", "How much will the repair cost?")
    saved = tools.log.call("V007")
    assert saved["transcript"][0]["who"] == "agent" and saved["extracted"]["problem"] == "It makes a loud noise"
    assert [c["subject"] for c in tools.log.human_cases()] == ["V006", "V007"], "urgent first"


def test_a_dropped_connection_is_tried_again(tools):
    tries = []

    def work():
        tries.append(1)
        if len(tries) < 2:
            raise OperationalError("server closed the connection unexpectedly")
        return "done"
    assert tools.db._retry(work) == "done" and len(tries) == 2
