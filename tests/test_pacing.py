from dataclasses import replace
from pathlib import Path
import random
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

from PIL import Image

from autozombie.pacing import ActivityPacer, PacingConfig, PacingDeadline, PacingInterrupted
from autozombie.agent import Agent
from autozombie.rally_runner import RallyRunner


class Clock:
    def __init__(self):
        self.now = 1000.0
        self.waits = []

    def read(self):
        return self.now

    def sleep(self, duration):
        self.waits.append(duration)
        self.now += duration


class PacingTests(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.breaks = []

    def pacer(self, config=None, interrupted=lambda: False, remaining=1000):
        return ActivityPacer(config or PacingConfig(), self.clock.now + remaining,
            interrupted=interrupted, on_break=self.breaks.append, rng=random.Random(42),
            monotonic=self.clock.read, wall_clock=self.clock.read, sleep=self.clock.sleep)

    def test_project_config_is_valid(self):
        config = PacingConfig.load(Path(__file__).resolve().parents[1] / "configs/pacing.json")
        self.assertTrue(config.enabled)
        self.assertEqual(config, PacingConfig())
        self.assertLessEqual(config.reaction_delay_max_seconds, 0.35)

    def test_invalid_ranges_and_types_fail_before_running(self):
        for changes in ({"enabled": "true"}, {"reaction_delay_min_seconds": float("nan")},
                        {"cycle_delay_min_seconds": -1}, {"click_hold_max_seconds": 2},
                        {"break_interval_min_seconds": 700, "break_interval_max_seconds": 600}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                PacingConfig(**changes)

    def test_disabled_timing_adds_no_wait(self):
        pacer = self.pacer(PacingConfig(enabled=False))
        pacer.mark_action()
        pacer.before_cycle()
        pacer.before_observation()
        pacer.before_rally_join()
        self.assertEqual(self.clock.waits, [])
        self.assertEqual(pacer.click_hold(), 0.07)

    def test_rally_join_samples_a_new_delay_up_to_one_and_a_half_seconds(self):
        pacer = self.pacer()
        with patch.object(pacer.rng, "uniform", side_effect=[1.5, 0]) as sample:
            pacer.before_rally_join()
            self.assertAlmostEqual(self.clock.now, 1001.5)
            pacer.before_rally_join()
            self.assertAlmostEqual(self.clock.now, 1001.5)
        self.assertEqual([call.args for call in sample.call_args_list], [(0, 1.5), (0, 1.5)])

    def test_reaction_is_consumed_once_before_observation(self):
        pacer = self.pacer()
        pacer.mark_action()
        pacer.before_observation()
        elapsed = self.clock.now - 1000
        self.assertTrue(0 <= elapsed <= 3)
        pacer.before_observation()
        self.assertAlmostEqual(self.clock.now - 1000, elapsed)

    def test_observation_does_not_take_a_long_break(self):
        pacer = self.pacer(remaining=20000)
        self.clock.now = pacer.next_break + 1
        started = self.clock.now
        pacer.mark_action()
        pacer.before_observation()
        self.assertLessEqual(self.clock.now - started, 3 + 1e-6)
        self.assertEqual(self.breaks, [])

    def test_break_only_happens_between_cycles(self):
        config = replace(PacingConfig(), break_interval_min_seconds=30, break_interval_max_seconds=30,
                         break_duration_min_seconds=2, break_duration_max_seconds=2)
        pacer = self.pacer(config)
        self.clock.now += 30
        pacer.before_cycle()
        self.assertEqual(self.breaks, [2])
        self.assertTrue(1032.03 <= self.clock.now <= 1032.08)
        self.assertAlmostEqual(pacer.next_break, 1062.0)

    def test_session_deadline_interrupts_a_long_break(self):
        pacer = self.pacer(remaining=0.2)
        pacer.next_break = self.clock.now
        with self.assertRaises(PacingDeadline):
            pacer.before_cycle()
        self.assertLessEqual(self.clock.now, 1000.2 + 1e-6)

    def test_user_input_interrupts_wait_in_small_steps(self):
        pacer = self.pacer(interrupted=lambda: self.clock.now >= 1000.1)
        pacer.next_break = self.clock.now
        with self.assertRaises(PacingInterrupted):
            pacer.before_cycle()
        self.assertLessEqual(self.clock.now, 1000.15 + 1e-6)
        self.assertTrue(all(duration <= 0.05 for duration in self.clock.waits))

    def test_runner_reads_fresh_frame_after_waiting(self):
        events = []
        runner = RallyRunner.__new__(RallyRunner)
        runner.pacing = Mock()
        runner.pacing.before_observation.side_effect = lambda: events.append("wait")
        runner.adb = Mock()
        runner.serial = "chosen"
        runner.step = 0
        runner.adb.screenshot_raw.side_effect = lambda serial: events.append("capture") or Image.new("RGB", (720, 1280))
        runner.shot()
        self.assertEqual(events, ["wait", "capture"])

    def test_three_second_and_zero_second_endpoints(self):
        for duration in (0, 3):
            with self.subTest(duration=duration):
                config = replace(PacingConfig(), reaction_delay_min_seconds=duration,
                                 reaction_delay_max_seconds=duration)
                pacer = self.pacer(config)
                started = self.clock.now
                pacer.mark_action()
                pacer.before_observation()
                self.assertAlmostEqual(self.clock.now - started, duration)
        with self.assertRaises(ValueError):
            PacingConfig(reaction_delay_max_seconds=3.01)

    def test_two_to_three_hours_only_need_one_or_two_short_breaks(self):
        for hours in (2, 3):
            for seed in range(10):
                with self.subTest(hours=hours, seed=seed):
                    clock = Clock()
                    breaks = []
                    deadline = clock.now + hours * 3600
                    pacer = ActivityPacer(PacingConfig(), deadline, on_break=breaks.append,
                        rng=random.Random(seed), monotonic=clock.read, wall_clock=clock.read, sleep=clock.sleep)
                    while pacer.next_break < deadline:
                        clock.now = pacer.next_break
                        try:
                            pacer.before_cycle()
                        except PacingDeadline:
                            break
                    self.assertTrue(1 <= len(breaks) <= 2)
                    self.assertTrue(all(5 <= seconds <= 15 for seconds in breaks))

    def test_three_hour_session_is_accepted_without_real_device_or_input(self):
        with tempfile.TemporaryDirectory() as folder, patch("autozombie.rally_runner.Adb"), patch("autozombie.rally_runner.GameWindow"):
            runner = RallyRunner("chosen", minutes=180, log_dir=Path(folder))
            self.assertTrue(10790 < runner.deadline - time.time() <= 10800)
        with patch("autozombie.rally_runner.Adb") as adb:
            with self.assertRaises(ValueError):
                RallyRunner("chosen", minutes=361)
            adb.assert_not_called()

    def test_completed_agent_does_not_take_another_break(self):
        agent = Agent.__new__(Agent)
        agent.deadline = 99999999999
        agent.mode = "goldies"
        agent.rallies = agent.hunting = False
        agent.joins = agent.max_joins = agent.attacks = agent.max_attacks = agent.helps = 0
        agent.pacing = Mock()
        agent.log = Mock()
        agent.run()
        agent.pacing.before_cycle.assert_not_called()


if __name__ == "__main__":
    unittest.main()
