import unittest
from unittest.mock import Mock, call

from autozombie.hunt_metrics import HuntMetrics


class HuntMetricsTests(unittest.TestCase):
    def setUp(self):
        self.log = Mock()
        self.clock = Mock(return_value=0.0)
        self.metrics = HuntMetrics(self.log, clock=self.clock)

    def test_first_returning_frame_and_same_squad_confirmed_march_define_sample(self):
        self.metrics.observe_returning([3])
        self.assertFalse(self.metrics.watching)
        self.metrics.confirm_march(3, confirmed_at=5.0)
        self.assertTrue(self.metrics.watching)
        self.metrics.observe_returning([1, 3], observed_at=10.0)
        self.metrics.observe_returning([3], observed_at=15.0)
        self.assertFalse(self.metrics.watching)
        self.metrics.confirm_march(1, confirmed_at=16.0)
        self.metrics.confirm_march(3, confirmed_at=19.75)
        self.assertEqual(self.log.call_args_list, [
            call("hunt_return_started", slot=3),
            call("hunt_return_to_march", slot=3, seconds=9.75),
        ])
        self.assertTrue(self.metrics.watching)

    def test_summary_distinguishes_incomplete_waits_from_completed_samples(self):
        self.metrics.confirm_march(4, confirmed_at=1.0)
        self.metrics.confirm_march(2, confirmed_at=1.0)
        self.metrics.confirm_march(3, confirmed_at=1.0)
        self.metrics.observe_returning([4, 2], observed_at=10.0)
        self.metrics.confirm_march(2, confirmed_at=15.0)
        self.metrics.observe_returning([2], observed_at=20.0)
        self.metrics.confirm_march(2, confirmed_at=29.0)
        self.clock.return_value = 31.0
        self.metrics.finish()
        self.log.assert_called_with(
            "hunt_return_summary", completed_count=2, median_seconds=7.0, mean_seconds=7.0,
            min_seconds=5.0, max_seconds=9.0, incomplete_returning=[{"slot": 4, "seconds": 21.0}],
            awaiting_return_slots=[2, 3], interrupted_by_rally_count=0, missed_return_observations=0,
        )

    def test_rally_reusing_a_slot_clears_its_hunt_sample(self):
        self.metrics.confirm_march(1)
        self.metrics.confirm_march(2)
        self.metrics.observe_returning([1], observed_at=2.0)
        self.clock.return_value = 5.0
        self.metrics.rally_march(1)
        self.metrics.rally_march(2)
        self.metrics.rally_march(3)
        self.assertFalse(self.metrics.watching)
        self.metrics.confirm_march(1)
        self.metrics.finish()
        self.assertIn(call("hunt_return_interrupted", slot=1, seconds=3.0, cause="rally"),
                      self.log.call_args_list)
        self.assertIn(call("hunt_return_interrupted", slot=2, seconds=None, cause="rally"),
                      self.log.call_args_list)
        summary = self.log.call_args.kwargs
        self.assertEqual(summary["completed_count"], 0)
        self.assertEqual(summary["interrupted_by_rally_count"], 2)
        self.assertIsNone(summary["median_seconds"])

    def test_missed_returning_observation_is_logged_without_guessing_elapsed_time(self):
        self.clock.return_value = 1.0
        self.metrics.confirm_march(3)
        self.clock.return_value = 8.0
        self.metrics.confirm_march(3)
        self.log.assert_called_once_with("hunt_return_unobserved", slot=3)
        self.metrics.finish()
        summary = self.log.call_args.kwargs
        self.assertEqual(summary["completed_count"], 0)
        self.assertEqual(summary["missed_return_observations"], 1)
        self.assertEqual(summary["awaiting_return_slots"], [3])
