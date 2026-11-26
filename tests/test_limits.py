import unittest

from autozombie.agent import Agent
from autozombie.limits import parse_attack_limit, parse_join_limit, parse_refill_limit
from autozombie.rally_runner import RallyRunner


class JoinLimitTests(unittest.TestCase):
    def test_unlimited_and_positive_limits(self):
        self.assertIsNone(parse_join_limit("unlimited"))
        self.assertIsNone(parse_join_limit("piiramatu"))
        self.assertEqual(parse_join_limit("41"), 41)
        for value in ("0", "-1", "1.5", "invalid"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_join_limit(value)

    def test_join_count_can_exceed_the_old_cap(self):
        runner = RallyRunner.__new__(RallyRunner)
        runner.joins = 41
        runner.max_joins = None
        self.assertTrue(runner.can_join())
        runner.max_joins = 41
        self.assertFalse(runner.can_join())

    def test_rally_duration_rejects_values_outside_the_range(self):
        for minutes in (30, 119, 361, float("nan")):
            with self.subTest(minutes=minutes), self.assertRaisesRegex(ValueError, "120–360"):
                RallyRunner("unused", minutes=minutes)


class AttackLimitTests(unittest.TestCase):
    def test_unlimited_refills_and_explicit_zero(self):
        self.assertIsNone(parse_refill_limit("unlimited"))
        self.assertEqual(parse_refill_limit("0"), 0)
        self.assertEqual(parse_refill_limit("500"), 500)
        for value in ("-1", "1.5", "invalid"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_refill_limit(value)

    def test_refill_count_does_not_stop_unlimited_mode(self):
        agent = Agent.__new__(Agent)
        agent.max_refills = None
        for count in (0, 5, 100, 10000):
            agent.refills = count
            self.assertTrue(agent.can_refill())
        agent.max_refills = 5
        self.assertFalse(agent.can_refill())
        agent.refills = 4
        self.assertTrue(agent.can_refill())
        agent.max_refills = 0
        agent.refills = 0
        self.assertFalse(agent.can_refill())

    def test_unlimited_is_an_explicit_value_separate_from_zero(self):
        self.assertIsNone(parse_attack_limit("unlimited"))
        self.assertIsNone(parse_attack_limit("piiramatu"))
        self.assertEqual(parse_attack_limit("0"), 0)
        self.assertEqual(parse_attack_limit("10"), 10)

    def test_invalid_limit_is_rejected(self):
        for value in ("-1", "101", "1.5", "invalid"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_attack_limit(value)

    def test_unlimited_does_not_stop_after_a_hundred_attacks(self):
        agent = Agent.__new__(Agent)
        agent.hunting = True
        agent.max_attacks = None
        for count in (0, 10, 100, 10000):
            agent.march_attempts = count
            self.assertTrue(agent.can_hunt())

    def test_finite_zero_and_stamina_stop_still_apply(self):
        agent = Agent.__new__(Agent)
        agent.hunting = True
        agent.max_attacks = 10
        agent.march_attempts = 9
        self.assertTrue(agent.can_hunt())
        agent.attacks = 9
        agent.march_attempts = 10
        self.assertFalse(agent.can_hunt())
        agent.march_attempts = agent.max_attacks = 0
        self.assertFalse(agent.can_hunt())
        agent.max_attacks = None
        agent.hunting = False
        self.assertFalse(agent.can_hunt())


if __name__ == "__main__":
    unittest.main()
