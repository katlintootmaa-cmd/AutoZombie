from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from PIL import Image
import numpy as np

from autozombie.agent import Agent
from autozombie.target_memory import TargetMemory


FIXTURES = Path(__file__).parent / "fixtures" / "target_memory"


def fixture(name):
    with Image.open(FIXTURES / f"{name}.png") as image:
        return image.convert("RGB")


class TargetMemoryTests(unittest.TestCase):
    def test_different_map_area_with_identical_hud_is_not_the_reserved_zombie(self):
        path = FIXTURES / "stale_hud_memory.npz"
        with np.load(path, allow_pickle=False) as saved:
            created = float(saved["entries"][0][2])
        memory = TargetMemory(state_path=path, clock=lambda: created + 1)
        image = fixture("different_area_same_hud")
        self.assertEqual(memory.available(image, [(361, 637)]), [(361, 637)])
        self.assertEqual(len(memory.entries), 1)  # retain protection for revisiting the old area

    def test_returning_squad_releases_only_its_own_target_before_expiry(self):
        memory = TargetMemory()
        image = fixture("first")
        memory.reserve(image, (360, 622), slot=1)
        memory.reserve(image, (551, 419), slot=2)
        memory.observe_squads([{"slot": 1, "state": "returning"}, {"slot": 2, "state": "outgoing"}])
        self.assertEqual(memory.available(image, [(360, 622), (551, 419)]), [(360, 622)])

    def test_unknown_squad_does_not_release_target(self):
        memory = TargetMemory()
        image = fixture("first")
        memory.reserve(image, (360, 622), slot=1)
        memory.observe_squads([{"slot": 1, "state": "unknown"}])
        self.assertEqual(memory.available(image, [(360, 622)]), [])

    def test_recorded_duplicate_attacks_stay_blocked_after_zoom_and_recentering(self):
        memory = TargetMemory()
        memory.reserve(fixture("first"), (360, 622))
        zoomed = fixture("zoomed")
        self.assertEqual(memory.available(zoomed, [(360, 610), (265, 714), (546, 644)]),
                         [(360, 610), (546, 644)])
        memory.reserve(zoomed, (360, 610))
        self.assertEqual(memory.available(fixture("recentered"), [(360, 611), (452, 509)]), [])
        self.assertEqual(memory.available(fixture("revisited"), [(360, 622), (157, 836)]), [])

    def test_unknown_camera_position_blocks_until_reservation_expires(self):
        clock = Mock(return_value=1000)
        memory = TargetMemory(lifetime=300, clock=clock)
        memory.reserve(fixture("first"), (360, 622))
        unknown = Image.new("RGB", (720, 1280))
        self.assertEqual(memory.available(unknown, [(400, 500)]), [])
        clock.return_value = 1300
        self.assertEqual(memory.available(unknown, [(400, 500)]), [(400, 500)])

    def test_reservations_survive_process_restart_and_expire(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "memory.npz"
            clock = Mock(return_value=1000)
            memory = TargetMemory(clock=clock, state_path=path)
            memory.reserve(fixture("first"), (360, 622))
            restored = TargetMemory(clock=clock, state_path=path)
            self.assertEqual(restored.available(fixture("zoomed"), [(265, 714)]), [])
            clock.return_value = 1300
            expired = TargetMemory(clock=clock, state_path=path)
            self.assertEqual(expired.available(fixture("zoomed"), [(265, 714)]), [(265, 714)])


class FreshTargetGuardTests(unittest.TestCase):
    def setUp(self):
        self.agent = Agent.__new__(Agent)
        self.before = Image.new("RGB", (720, 1280), "green")
        self.fresh = self.before.copy()
        self.agent.shot = Mock(return_value=self.fresh)
        self.agent.vision = Mock()
        self.agent.vision.is_overview.return_value = False
        self.agent.popup_open = Mock(return_value=False)
        self.agent.target_memory = Mock()
        self.agent.target_memory.available.return_value = [(360, 628)]
        self.agent.game = Mock()
        self.agent.log = Mock()

    def test_march_appearing_in_second_frame_blocks_reservation(self):
        with patch("autozombie.agent.map_golden_targets", return_value=[(360, 628)]), \
                patch("autozombie.agent.map_march_line_toward", side_effect=[False, True]):
            self.assertFalse(self.agent.reserve_target(self.before, (360, 628)))
        self.agent.target_memory.reserve.assert_not_called()
        self.agent.game.click.assert_not_called()

    def test_free_target_is_reserved_using_fresh_camera_frame(self):
        with patch("autozombie.agent.map_golden_targets", return_value=[(360, 628)]), \
                patch("autozombie.agent.map_march_line_toward", return_value=False):
            self.assertTrue(self.agent.reserve_target(self.before, (360, 628)))
        self.agent.target_memory.reserve.assert_not_called()
        self.assertIs(self.agent.pending_target_frame[0], self.fresh)
        self.assertEqual(self.agent.pending_target_frame[1], (360, 628))

    def test_camera_movement_invalidates_old_click_point(self):
        with patch("autozombie.agent.map_golden_targets", return_value=[(460, 728)]):
            self.assertFalse(self.agent.reserve_target(self.before, (360, 628)))
        self.agent.target_memory.reserve.assert_not_called()


if __name__ == "__main__":
    unittest.main()
