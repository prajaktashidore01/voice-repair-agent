"""MongoDB: call transcripts with the extracted JSON, and the agents' decision log."""
from datetime import datetime, timezone

from pymongo import MongoClient

from .config import MONGO_DB, MONGO_URL


class CallLog:
    def __init__(self, url: str = MONGO_URL, name: str = MONGO_DB):
        self.client = MongoClient(url, serverSelectionTimeoutMS=8000)
        self.calls = self.client[name]["calls"]
        self.decisions = self.client[name]["decisions"]

    def close(self) -> None:
        self.client.close()

    def reset(self) -> None:
        self.calls.drop()
        self.decisions.drop()

    def save_call(self, document: dict) -> None:
        """One document per call. Its shape can differ: a 'no answer' has no extracted details."""
        self.calls.insert_one({**document, "saved_at": datetime.now(timezone.utc)})

    def save_decision(self, run_id: str, agent: str, subject: str, decision: str, reason: str,
                      sent_to_human: bool = False, priority: str = "normal") -> None:
        self.decisions.insert_one({
            "run_id": run_id, "agent": agent, "subject": subject, "decision": decision, "reason": reason,
            "sent_to_human": sent_to_human, "priority": priority, "saved_at": datetime.now(timezone.utc),
        })

    def human_cases(self) -> list[dict]:
        """The query from the brief: cases sent to a human, urgent ones first."""
        cases = list(self.decisions.find({"sent_to_human": True}, {"_id": 0}).sort("saved_at", 1))
        return sorted(cases, key=lambda c: c["priority"] != "urgent")

    def call(self, visit_id: str) -> dict | None:
        found = list(self.calls.find({"visit_id": visit_id}, {"_id": 0}).sort("saved_at", -1).limit(1))
        return found[0] if found else None
