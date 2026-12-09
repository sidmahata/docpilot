from dataclasses import dataclass, field
from decimal import Decimal

from docpilot import costs


@dataclass(frozen=True)
class Turn:
    provider: str
    model: str
    usage: costs.Usage

    @property
    def cost(self) -> Decimal | None:
        price = costs.price_for(self.provider, self.model)
        if price is None:
            return None
        return price.cost(self.usage)


@dataclass
class CostTracker:
    turns: list[Turn] = field(default_factory=list)

    def add(self, provider: str, model: str, usage: costs.Usage) -> Turn:
        current_turn = Turn(provider, model, usage)
        self.turns.append(current_turn)
        return current_turn

    @property
    def total_input_tokens(self) -> int:
        return sum(turn.usage.total_input_tokens for turn in self.turns)

    @property
    def total_output_tokens(self) -> int:
        return sum(turn.usage.total_output_tokens for turn in self.turns)

    @property
    def total_cost(self) -> Decimal | None:
        costs_data = [turn.cost for turn in self.turns]
        if any(c is None for c in costs_data):
            return None
        return sum([cost for cost in costs_data if cost is not None], Decimal(0))

    def estimate_on(self, model: str) -> Decimal | None:
        price = costs.PRICES.get(model)
        if price is None:
            return None
        return sum((price.cost(turn.usage) for turn in self.turns), Decimal(0))

    def summary(self) -> str:
        total = self.total_cost
        cost = "Cost Unknown" if total is None else f"${total:.6f}"
        return f"{len(self.turns)} turns · {self.total_input_tokens:,} in / {self.total_output_tokens:,} out · {cost}"
