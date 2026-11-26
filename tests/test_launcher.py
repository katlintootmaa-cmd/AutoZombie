from threading import Event
import unittest
from unittest.mock import MagicMock

from autozombie.game_input import UserInterrupt
from autozombie.launcher import session_options
from autozombie.rally_runner import RallyRunner


def options(**overrides):
    values = {"serial": "emulator-5554", "mode": "both", "minutes": "120", "attacks": "unlimited",
              "joins": "unlimited", "refills": "5", "background": False}
    values.update(overrides)
    return session_options(**values)


class SessionOptionsTests(unittest.TestCase):
    def test_defaults_map_to_agent_arguments(self):
        self.assertEqual(options(attacks="10", background=True).agent_kwargs(), {
            "serial": "emulator-5554", "mode": "both", "minutes": 120.0, "max_attacks": 10,
            "max_joins": None, "max_refills": 5, "background": True})

    def test_unused_limits_are_ignored_per_mode(self):
        rallies = options(mode="rallies", attacks="not a number")
        self.assertIsNone(rallies.max_attacks)
        goldies = options(mode="goldies", minutes="30", joins="not a number")
        self.assertIsNone(goldies.max_joins)

    def test_blank_limit_means_unlimited_and_comma_minutes_work(self):
        result = options(mode="goldies", minutes="45,5", attacks=" ")
        self.assertEqual(result.minutes, 45.5)
        self.assertIsNone(result.max_attacks)

    def test_invalid_values_give_readable_messages(self):
        cases = [({"serial": "  "}, "device"), ({"minutes": "abc"}, "number of minutes"),
                 ({"minutes": "60"}, "120–360"), ({"mode": "goldies", "minutes": "400"}, "360"),
                 ({"attacks": "101"}, "Attacks: Enter a number from 0 to 100"),
                 ({"refills": "x"}, "Stamina refills: Enter a whole number")]
        for overrides, message in cases:
            with self.subTest(overrides=overrides), self.assertRaisesRegex(ValueError, message):
                options(**overrides)


class WindowControlTests(unittest.TestCase):
    def runner(self):
        runner = RallyRunner.__new__(RallyRunner)
        runner.game = MagicMock()
        runner.game.user_active.return_value = False
        return runner

    def test_stop_event_interrupts_the_session(self):
        runner = self.runner()
        runner.stop_event = Event()
        self.assertFalse(runner.interrupted())
        runner.stop_event.set()
        with self.assertRaisesRegex(UserInterrupt, "AutoZombie window"):
            runner.interrupted()

    def test_user_input_check_still_applies(self):
        runner = self.runner()
        runner.game.user_active.return_value = True
        self.assertTrue(runner.interrupted())

    def test_log_lines_reach_the_window(self):
        import tempfile
        from pathlib import Path
        runner = self.runner()
        lines = []
        runner.on_log = lines.append
        with tempfile.TemporaryDirectory() as folder:
            runner.log_dir = Path(folder)
            runner.log("stop", reason="Done.")
            self.assertTrue((Path(folder) / "log.jsonl").exists())
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].endswith("stop Done."))


if __name__ == "__main__":
    unittest.main()
