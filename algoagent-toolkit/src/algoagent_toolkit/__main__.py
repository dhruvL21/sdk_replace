"""Run a self-contained support desk example with entirely fictional data."""

from .agent import Agent, Field, Tool
from .decision import DecisionRule, Policy
from .knowledge import KnowledgeBase
from .retrieval import Document


def support_agent() -> Agent:
    articles = [
        Document("returns/v1", "Unopened products qualify for returns within 30 days of delivery."),
        Document("delivery/v1", "Standard delivery takes three to five business days."),
    ]
    library = KnowledgeBase(articles, aliases={"refund": "returns", "shipping": "delivery"})
    policy = Policy([
        DecisionRule("opened", "ineligible", lambda data: data["opened"], "returns/v1", priority=10),
        DecisionRule("within_window", "eligible", lambda data: data["days"] <= 30, "returns/v1"),
        DecisionRule("late", "ineligible", lambda data: data["days"] > 30, "returns/v1"),
    ], required_fields=("days", "opened"))

    def lookup(topic: str) -> str:
        evidence = library.evidence(topic, limit=1)
        return evidence.text or "No matching article. Ask a support specialist."

    def eligibility(days: int, opened: bool) -> str:
        decision = policy.evaluate({"days": days, "opened": opened})
        if decision.outcome is None:
            return f"Review required ({decision.reason})."
        evidence = library.evidence("returns", source_ids=decision.evidence)
        return f"{decision.outcome} ({decision.rule_ids[0]}, {decision.evidence[0]})\n{evidence.text}"

    return Agent([
        Tool("lookup", lookup, {"topic": Field(max_length=100)}, (r"find (?P<topic>.+)",)),
        Tool("eligibility", eligibility, {"days": Field(int, minimum=0), "opened": Field(bool)},
             (r"return (?P<days>\d+) days opened=(?P<opened>true|false)",)),
    ])


def main():
    agent = support_agent()
    for command in ("find shipping", "return 18 days opened=false", "return 18 days opened=true"):
        print(f"> {command}")
        result = agent.run(command)
        print(result.output if result.status == "ok" else result.status)


if __name__ == "__main__":
    main()
