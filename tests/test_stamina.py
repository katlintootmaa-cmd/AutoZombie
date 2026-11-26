from dataclasses import replace
from pathlib import Path
import unittest

from autozombie.stamina import StaminaObservation, StaminaPolicy, decide_refill


class StaminaTests(unittest.TestCase):
    def setUp(self):
        self.policy = StaminaPolicy.load(Path(__file__).resolve().parents[1] / "configs/stamina.json")
        self.observation = StaminaObservation(current=0, required=20, items_10=0, items_50=0,
            diamond_price=300, diamond_balance=2000, is_stamina_offer=True, verified=True)

    def decide(self, **changes):
        return decide_refill(replace(self.observation, **changes), self.policy)

    def test_only_exact_prices_can_be_purchased(self):
        for price in (300, 500):
            with self.subTest(price=price):
                decision = self.decide(diamond_price=price)
                self.assertEqual(decision.action, "buy_stamina")
                self.assertEqual(decision.diamond_price, price)
                self.assertEqual(decision.quantity, 1)
        for price in (None, True, 0, 100, 299, 301, 499, 501, 800, 1000, "300", 300.0):
            with self.subTest(price=price):
                self.assertEqual(self.decide(diamond_price=price).action, "pause")

    def test_items_are_used_before_diamonds_and_last_item_is_allowed(self):
        for changes, value in (({"items_10": 1}, 10), ({"items_50": 1}, 50)):
            with self.subTest(value=value):
                decision = self.decide(**changes)
                self.assertEqual(decision.action, "use_item")
                self.assertEqual(decision.item_value, value)
                self.assertIsNone(decision.diamond_price)

    def test_small_deficit_prefers_small_item(self):
        self.assertEqual(self.decide(items_10=4, items_50=4).item_value, 10)
        self.assertEqual(self.decide(items_10=4, items_50=4, required=60).item_value, 50)

    def test_all_ten_stamina_items_can_be_consumed_across_observations(self):
        current = 0
        count = 3
        for _ in range(3):
            decision = self.decide(current=current, required=30, items_10=count)
            self.assertEqual(decision.action, "use_item")
            current += decision.item_value
            count -= 1
        self.assertEqual(count, 0)
        self.assertEqual(self.decide(current=current, required=30).action, "continue")

    def test_sufficient_stamina_never_consumes_resources(self):
        self.assertEqual(self.decide(current=20).action, "continue")

    def test_pending_purchase_is_not_repeated_even_if_price_is_allowed(self):
        self.assertEqual(self.decide(pending_refill=True).action, "wait")

    def test_fresh_verified_observation_is_required(self):
        for changes in ({"verified": False}, {"age_seconds": 4}, {"age_seconds": float("nan")},
                        {"current": None}, {"current": True}, {"required": -1}):
            with self.subTest(changes=changes):
                self.assertEqual(self.decide(**changes).action, "pause")

    def test_unknown_inventory_cannot_trigger_purchase(self):
        self.assertEqual(self.decide(items_10=None).action, "inspect_inventory")

    def test_wrong_offer_or_insufficient_balance_cannot_trigger_purchase(self):
        for changes in ({"is_stamina_offer": False}, {"diamond_balance": None}, {"diamond_balance": 299}):
            with self.subTest(changes=changes):
                self.assertEqual(self.decide(**changes).action, "pause")

    def test_config_cannot_broaden_purchase_or_item_permission(self):
        for changes in ({"allowed_diamond_prices": (300, 500, 1000)}, {"allowed_item_values": (10, 50, 100)},
                        {"item_reserve": 1}, {"items_before_diamonds": False}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                StaminaPolicy(**changes)


if __name__ == "__main__":
    unittest.main()
