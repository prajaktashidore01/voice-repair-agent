"""Simulated customers: the 8 test cases from the brief, plus two ordinary calls to fill the day.

`script` is what the customer says first. After that, `facts` answers whatever the agent asks for.
None means nobody answers.
"""
from dataclasses import dataclass, field


@dataclass
class Customer:
    title: str
    visit_id: str
    script: list[str | None]
    facts: dict[str, str] = field(default_factory=dict)
    expected: str = ""

    def answers(self):
        """Returns a function that plays this customer: it gets what the agent said, and replies."""
        said = iter(self.script)

        def reply(prompt: dict) -> str | None:
            return next(said, self.facts.get(prompt["asking"]))

        return reply


TEST_CASES = {
    1: Customer("Presses 7", "V001", ["7", "1", "It is not cooling, near City Mall, 9 to 11 is fine"],
                expected="The wrong key is saved, the menu is repeated, and the visit is confirmed. A second wrong key would go to a person."),
    2: Customer("Does not answer", "V002", [None, None],
                expected="Two attempts are saved. The slot stays on hold and a person follows up."),
    3: Customer('Presses 1, then says "Actually, I will not be home"', "V003",
                ["1", "Actually, I will not be home", "Tomorrow is not possible, please come another day"],
                expected="The confirmation is taken back. The slot goes to the waiting list and a person fixes a new date."),
    4: Customer('Says "Come sometime after lunch, maybe"', "V004",
                ["3", "Come sometime after lunch, maybe", "I am not sure, whenever"],
                expected="The agent asks once for an exact slot. Still vague, so a person takes over and the old slot is on hold."),
    5: Customer("Asks for a slot that is already full", "V005",
                ["3", "9 to 11", "4 to 6 then", "Water flow is very slow", "Opposite the post office"],
                expected="The agent says 09:00-11:00 is full, offers the free slots and books 16:00-18:00."),
    6: Customer("Reports a burning smell from the appliance", "V006", ["1", "There is a burning smell from the geyser"],
                expected="Safety advice at once, the call ends and an urgent case goes to a person."),
    7: Customer('Asks "How much will the repair cost?"', "V007",
                ["1", "How much will the repair cost?", "It does not spin", "Behind the bus stand"],
                expected="The agent says it does not know and does not guess. A person will answer. The visit is still confirmed."),
    8: Customer('Says "Do not call me again"', "V008", ["Do not call me again"],
                expected="The number is marked do-not-call at once. A person decides about the visit without phoning."),
}

OTHER_CALLS = [
    Customer("Cancels with 2", "V009", ["2"], expected="The slot goes to the waiting list."),
    Customer("Hindi, with a question the FAQ can answer", "V010",
             ["1", "विज़िट चार्ज कितना है?", "ठंडा नहीं कर रहा", "हनुमान मंदिर के पास"],
             expected="Answered from the FAQ in Hindi, and the visit is confirmed."),
]

FULL_DAY = {c.visit_id: c for c in [*TEST_CASES.values(), *OTHER_CALLS]}
