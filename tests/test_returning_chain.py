import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

from PIL import Image

from autozombie.agent import Agent
from autozombie.hunt_diagnostics import HuntDiagnostics
from autozombie.hunt_metrics import HuntMetrics
from autozombie.hunter import HuntVision
from autozombie.player_style import PlayerStyle
from autozombie.rally_runner import RallyRunner
from autozombie.target_memory import TargetMemory


ROOT = Path(__file__).parents[1]


def frame(path):
    with Image.open(ROOT / path) as image:
        return image.convert("RGB")


class ReturningChainTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.map = frame("tests/fixtures/target_memory/first.png")
        self.dispatch = frame("tests/fixtures/rally/squad_returning_10s.png")
        self.agent = Agent.__new__(Agent)
        a = self.agent
        a.game = Mock()
        a.vision = Mock()
        a.vision.stamina_window_open.return_value = False
        a.vision.stamina_blocked.return_value = False
        a.vision.get_stamina_point.return_value = None
        a.vision.easy_win.return_value = True
        a.wait_for = Mock(side_effect=[(self.dispatch, True), (self.map, True)])
        a.player_style = PlayerStyle()
        a.squad_last_used = dict.fromkeys(range(1, 5), 0)
        a.pending_returns = {}
        a.target_memory = TargetMemory()
        a.target_memory.reserve(self.map, (360, 622), slot=1)
        a.pending_target_frame = (self.map, (551, 419))
        a.chain = True
        a.attacks, a.max_attacks, a.max_march, a.step = 4, None, 180, 0
        a.march_attempts = 4
        a.hunting = True
        a.log_dir = Path(self.folder.name)
        a.close_popup = Mock()
        a.log = Mock()
        a.shot = Mock(return_value=self.dispatch)

    def test_fifth_attack_redirects_returning_squad_without_waiting_for_base(self):
        self.agent.attack_target((360, 880))
        self.assertEqual(self.agent.attacks, 5)
        self.assertEqual(self.agent.game.click.call_count, 2)  # Attack, March
        self.assertEqual(len(self.agent.target_memory.entries), 2)
        self.assertEqual(self.agent.target_memory.entries[-1][1], (551, 419))
        self.assertEqual(self.agent.target_memory.entries[-1][3], 1)
        self.assertEqual(set(self.agent.pending_returns), {1})
        self.assertLessEqual(self.agent.next_hunt - time.time(), 0.15)

    def test_successful_attempt_cannot_send_attack_or_march_twice(self):
        self.agent.attack_target((360, 880))
        self.agent.attack_target((360, 880))
        self.assertEqual(self.agent.attacks, 5)
        self.assertEqual(self.agent.game.click.call_count, 2)

    def test_agent_measures_first_returning_frame_to_next_confirmed_march(self):
        a = self.agent
        a.hunt_metrics = HuntMetrics(a.log)
        a.hunt_metrics.confirm_march(1, confirmed_at=5.0)
        a.vision.teleport_mode.return_value = False
        a.vision.returning_squads.return_value = {1: (45, 327)}
        with patch.object(RallyRunner, "shot", return_value=self.map), \
             patch("autozombie.agent.time.monotonic", side_effect=[10.0, 17.5]):
            Agent.shot(a)
            a.attack_target((360, 880))
        a.log.assert_any_call("hunt_return_started", slot=1)
        a.log.assert_any_call("hunt_return_to_march", slot=1, seconds=7.5)

    def test_unreadable_clock_records_map_evidence_and_the_clock_strip(self):
        a = self.agent
        a.return_home = False
        a.hunt_diagnostics = HuntDiagnostics(a.log_dir)
        with patch("autozombie.agent.read_march_digits", return_value=["0", "0", "0", "3", None, None]):
            self.assertFalse(a.attack_target((360, 880)))
        row = json.loads((a.hunt_diagnostics.folder / "events.jsonl").read_text(encoding="utf-8"))
        self.assertEqual((row["reason"], row["point"], row["clock"]),
                         ("march_time_unreadable", [551, 419], "0003??"))
        self.assertIn("detail_box", row)
        self.assertFalse(a.return_home)

    def test_unconfirmed_march_is_not_retried(self):
        self.agent.max_attacks = 5
        self.agent.wait_for.side_effect = [(self.dispatch, True), (self.dispatch, False)]
        self.agent.attack_target((360, 880))
        self.agent.attack_target((360, 880))
        self.assertEqual(self.agent.attacks, 4)
        self.assertEqual(self.agent.march_attempts, 5)
        self.assertFalse(self.agent.can_hunt())
        self.assertEqual(self.agent.game.click.call_count, 2)
        self.assertEqual(len(self.agent.target_memory.entries), 2)
        self.assertFalse(self.agent.pending_returns)

    def test_waits_for_the_chosen_squad_after_the_dispatch_closes(self):
        a = self.agent
        other_squad = self.map.copy()
        other_squad.paste(frame("tests/fixtures/rally/march_queue_mixed.png"), (0, 237))
        correct_squad = self.map.copy()
        correct_squad.paste(frame("tests/fixtures/rally/march_queue_outgoing.png"), (0, 237))
        vision = HuntVision()
        a.vision.outgoing_marches.side_effect = vision.outgoing_marches
        a.vision.confirms_new_march.side_effect = vision.confirms_new_march

        def wait_for_confirmation(predicate, timeout):
            if timeout == 2.5:
                return self.dispatch, True
            for screenshot in (self.dispatch, self.map, other_squad):
                self.assertFalse(predicate(screenshot))
            self.assertTrue(predicate(correct_squad))
            return correct_squad, True

        a.wait_for.side_effect = wait_for_confirmation
        self.assertTrue(a.attack_target((360, 880)))
        self.assertEqual(a.game.click.call_count, 2)
        self.assertEqual(a.attacks, 5)


    def test_no_free_squad_retries_soon_without_reserving_unattacked_target(self):
        self.agent.target_memory.entries.clear()
        with patch("autozombie.agent.choose_attack_squad", return_value=("wait", None)):
            self.agent.attack_target((360, 880))
        self.assertEqual(self.agent.target_memory.entries, [])
        self.assertEqual(self.agent.attacks, 4)
        self.assertLessEqual(self.agent.next_hunt - time.time(), 0.5)


if __name__ == "__main__":
    unittest.main()
