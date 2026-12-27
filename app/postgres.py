"""PostgreSQL: customers, visits, technicians, waiting list, call responses and the schedule."""
import json
import time

from psycopg import OperationalError
from psycopg.errors import UniqueViolation
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from .config import DATABASE_URL, ROOT, SLOTS, tomorrow


class BookingDB:
    def __init__(self, url: str = DATABASE_URL):
        self.pool = ConnectionPool(url, min_size=1, max_size=4, timeout=15, kwargs={"row_factory": dict_row, "prepare_threshold": None, "connect_timeout": 10,
                                           "keepalives_idle": 10, "keepalives_interval": 5, "keepalives_count": 3},
                                   check=ConnectionPool.check_connection, open=True)
        self.day = tomorrow()

    def close(self) -> None:
        self.pool.close()

    @staticmethod
    def _retry(work, attempts: int = 3):
        """Tries again when the connection drops. Only for work that is safe to repeat: reads and reset, never bookings."""
        for attempt in range(1, attempts + 1):
            try:
                return work()
            except OperationalError:
                if attempt == attempts:
                    raise
                time.sleep(attempt)

    def _all(self, sql: str, params=()) -> list[dict]:
        def read():
            with self.pool.connection() as conn:
                return conn.execute(sql, params).fetchall()
        return self._retry(read)

    def _run(self, sql: str, params=()) -> None:
        with self.pool.connection() as conn:
            conn.execute(sql, params)

    # ---- setup ----
    def reset(self) -> None:
        """Creates the tables again and loads the mock data, with visits dated tomorrow."""
        self._retry(self._load)  # one transaction, so a failed try leaves nothing behind

    def _load(self) -> None:
        data = json.loads((ROOT / "data" / "mock_data.json").read_text(encoding="utf-8"))
        with self.pool.connection() as conn, conn.cursor() as cur:  # executemany sends all rows in one go
            cur.execute((ROOT / "sql" / "schema.sql").read_text(encoding="utf-8"))
            cur.executemany("INSERT INTO technicians VALUES (%s, %s)", data["technicians"])
            cur.executemany("INSERT INTO customers (id, name, phone, address, language) VALUES (%s, %s, %s, %s, %s)", data["customers"])
            cur.executemany("INSERT INTO visits (id, customer_id, appliance, visit_date, booked_slot) VALUES (%s, %s, %s, %s, %s)",
                            [(visit, customer, appliance, self.day, slot) for visit, customer, appliance, slot, _ in data["visits"]])
            cur.executemany("INSERT INTO schedule (technician_id, visit_date, slot, visit_id) VALUES (%s, %s, %s, %s)",
                            [(technician, self.day, slot, visit) for visit, _, _, slot, technician in data["visits"]])
            cur.executemany("INSERT INTO waiting_list VALUES (%s, %s, %s, %s, %s, %s)", data["waiting_list"])

    # ---- calls ----
    def visit(self, visit_id: str) -> dict:
        rows = self._all(
            """SELECT v.id, v.appliance, v.booked_slot, v.status, c.id AS customer_id, c.name, c.language, c.do_not_call,
                      s.slot AS current_slot
               FROM visits v JOIN customers c ON c.id = v.customer_id LEFT JOIN schedule s ON s.visit_id = v.id
               WHERE v.id = %s""", (visit_id,))
        if not rows:
            raise ValueError(f"No visit called {visit_id}")
        return rows[0]

    def visits_to_call(self) -> list[str]:
        """Visits not handled yet, leaving out anyone who asked not to be called."""
        rows = self._all("""SELECT v.id FROM visits v JOIN customers c ON c.id = v.customer_id
                            WHERE v.visit_date = %s AND v.status = 'booked' AND NOT c.do_not_call ORDER BY v.id""", (self.day,))
        return [r["id"] for r in rows]

    def save_response(self, run_id: str, visit_id: str, attempt: int, kind: str, raw: str | None) -> None:
        self._run("INSERT INTO call_responses (run_id, visit_id, attempt, response_type, raw_response) VALUES (%s, %s, %s, %s, %s)",
                  (run_id, visit_id, attempt, kind, raw))

    def responses(self, visit_id: str) -> list[dict]:
        return self._all("SELECT attempt, response_type, raw_response FROM call_responses WHERE visit_id = %s ORDER BY id", (visit_id,))

    def stop_calling(self, customer_id: str) -> None:
        self._run("UPDATE customers SET do_not_call = true WHERE id = %s", (customer_id,))

    def update_visit(self, visit_id: str, status: str, problem: str | None, landmark: str | None) -> None:
        self._run("UPDATE visits SET status = %s, problem = COALESCE(%s, problem), landmark = COALESCE(%s, landmark) WHERE id = %s",
                  (status, problem, landmark, visit_id))

    # ---- schedule ----
    def free_slots(self) -> dict[str, list[str]]:
        """Slots with at least one free technician tomorrow, as {slot: [technician ids]}."""
        taken = {(r["technician_id"], r["slot"]) for r in self._all("SELECT technician_id, slot FROM schedule WHERE visit_date = %s", (self.day,))}
        technicians = [r["id"] for r in self._all("SELECT id FROM technicians ORDER BY id")]
        free = {slot: [t for t in technicians if (t, slot) not in taken] for slot in SLOTS}
        return {slot: techs for slot, techs in free.items() if techs}

    def move_visit(self, visit_id: str, slot: str) -> str | None:
        """Moves a visit to `slot`. Returns the technician, or None when the slot is full.

        One UPDATE takes the new place and gives up the old one together. If another call takes the
        same place first, the UNIQUE rule refuses ours, and we try the next free technician.
        """
        for technician in self.free_slots().get(slot, []):
            try:
                self._run("UPDATE schedule SET technician_id = %s, slot = %s WHERE visit_id = %s", (technician, slot, visit_id))
                return technician
            except UniqueViolation:
                continue
        return None

    def release_visit(self, visit_id: str) -> None:
        self._run("DELETE FROM schedule WHERE visit_id = %s", (visit_id,))

    def mark_schedule(self, visit_id: str, status: str, reason: str) -> None:
        self._run("UPDATE schedule SET status = %s, reason = %s WHERE visit_id = %s", (status, reason, visit_id))

    def waiting(self) -> list[dict]:
        """People still waiting: urgent first, then those with the fewest possible slots, then the oldest."""
        return self._all("""SELECT w.id, w.appliance, w.available_slots, w.priority, c.name FROM waiting_list w
                            JOIN customers c ON c.id = w.customer_id
                            WHERE NOT c.do_not_call AND NOT EXISTS (SELECT 1 FROM schedule s WHERE s.waiting_id = w.id)
                            ORDER BY w.priority, cardinality(w.available_slots), w.joined_at""")

    def book_waiting(self, waiting_id: str, technician: str, slot: str, reason: str) -> bool:
        try:
            self._run("INSERT INTO schedule (technician_id, visit_date, slot, waiting_id, status, reason) VALUES (%s, %s, %s, %s, 'from_waiting_list', %s)",
                      (technician, self.day, slot, waiting_id, reason))
            return True
        except UniqueViolation:
            return False

    def schedule(self) -> list[dict]:
        return self._all((ROOT / "sql" / "tomorrows_schedule.sql").read_text(encoding="utf-8"))
