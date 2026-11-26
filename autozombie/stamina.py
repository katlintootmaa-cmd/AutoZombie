"""Stamina refill decisions. Execution and screen-reading are separate future work."""

from dataclasses import dataclass
import json
import math
from pathlib import Path


@dataclass(frozen=True)
class StaminaPolicy:
    allowed_diamond_prices: tuple[int, ...] = (300, 500)
    allowed_item_values: tuple[int, ...] = (10, 50)
    item_reserve: int = 0
    items_before_diamonds: bool = True

    def __post_init__(self):
        if (any(type(value) is not int for value in self.allowed_diamond_prices)
                or set(self.allowed_diamond_prices) != {300, 500}
                or any(type(value) is not int for value in self.allowed_item_values)
                or set(self.allowed_item_values) != {10, 50}
                or type(self.item_reserve) is not int or self.item_reserve != 0
                or self.items_before_diamonds is not True):
            raise ValueError("Stamina reeglid peavad lubama ainult hinnad 300/500 ja esemed 10/50 ilma esemereservita.")

    @classmethod
    def load(cls, path: Path):
        data = json.loads(path.read_text(encoding="utf-8"))
        return cls(tuple(data["allowed_diamond_prices"]), tuple(data["allowed_item_values"]),
                   data["item_reserve"], data["items_before_diamonds"])


@dataclass(frozen=True)
class StaminaObservation:
    current: int | None
    required: int | None
    items_10: int | None = None
    items_50: int | None = None
    diamond_price: int | None = None
    diamond_balance: int | None = None
    is_stamina_offer: bool = False
    verified: bool = False
    age_seconds: float = 0
    pending_refill: bool = False


@dataclass(frozen=True)
class RefillDecision:
    action: str
    reason: str
    item_value: int | None = None
    diamond_price: int | None = None
    quantity: int = 0


def valid_amount(value) -> bool:
    return type(value) is int and value >= 0


def decide_refill(observation: StaminaObservation, policy: StaminaPolicy) -> RefillDecision:
    """Return at most one refill. Every subsequent step requires a fresh observation."""
    if observation.pending_refill is not False:
        return RefillDecision("wait", "Eelmise lisamise tulemus vajab kinnitamist; korduskäsku ei saadeta.")
    if (observation.verified is not True or type(observation.age_seconds) not in (int, float)
            or not math.isfinite(observation.age_seconds) or not 0 <= observation.age_seconds <= 3):
        return RefillDecision("pause", "Vaja on värsket ja kontrollitud stamina vaatlust.")
    if not valid_amount(observation.current) or not valid_amount(observation.required):
        return RefillDecision("pause", "Stamina kogus või järgmise tegevuse vajadus pole teada.")
    missing = observation.required - observation.current
    if missing <= 0:
        return RefillDecision("continue", "Staminat on järgmise tegevuse jaoks piisavalt.")
    if not valid_amount(observation.items_10) or not valid_amount(observation.items_50):
        return RefillDecision("inspect_inventory", "Kontrolli enne ostu 10- ja 50-stamina esemete varu.")
    if observation.items_50 and (missing >= 50 or not observation.items_10):
        return RefillDecision("use_item", "Kasuta üks 50-stamina ese; viimase eseme võib ära kasutada.", item_value=50, quantity=1)
    if observation.items_10:
        return RefillDecision("use_item", "Kasuta üks 10-stamina ese; viimase eseme võib ära kasutada.", item_value=10, quantity=1)
    if observation.is_stamina_offer is not True:
        return RefillDecision("pause", "Pakkumine pole kontrollitult stamina ost.")
    if (not valid_amount(observation.diamond_price)
            or observation.diamond_price not in policy.allowed_diamond_prices):
        return RefillDecision("pause", "Osta võib ainult täpselt 300 või 500 diamondi eest.")
    if (not valid_amount(observation.diamond_balance)
            or observation.diamond_balance < observation.diamond_price):
        return RefillDecision("pause", "Diamondide saldo pole teada või ostuks piisav.")
    return RefillDecision("buy_stamina", "Hind on lubatud; enne järgmise sammu otsustamist kinnita ostu tulemus.",
                          diamond_price=observation.diamond_price, quantity=1)
