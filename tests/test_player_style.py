from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from PIL import Image

from autozombie.agent import Agent
from autozombie.player_style import PlayerStyle
from autozombie.search import HuntConfig


class PlayerStyleTests(unittest.TestCase):
    def test_project_profile_and_invalid_values(self):
        config = PlayerStyle.load(Path(__file__).parents[1] / "configs/player_style.json")
        self.assertTrue(config.fill_unused_squads)
        for values in ({"fill_unused_squads": "true"}, {"fill_unused_squads": 1}):
            with self.subTest(values=values), self.assertRaises(ValueError):
                PlayerStyle(**values)

    def test_same_configured_march_limit_applies_to_every_available_squad(self):
        agent = self.agent()
        agent.max_march = 180
        self.assertEqual(agent.attack_march_limit("idle"), 180)
        self.assertEqual(agent.attack_march_limit("returning"), 180)
        agent.chain = True
        self.assertEqual(agent.attack_march_limit("idle"), 180)
        self.assertEqual(agent.attack_march_limit("returning"), 180)
        agent.max_march = 20
        self.assertEqual(agent.attack_march_limit("returning"), 20)

    def agent(self):
        agent = Agent.__new__(Agent)
        agent.pending_returns = {}
        agent.return_home = False
        agent.need_initial = False
        agent.zoom_ready = True
        agent.chain = False
        agent.search_direction = None
        agent.search_from_base = False
        agent.search_frame = 0
        agent.player_style = PlayerStyle()
        agent.hunt_config = HuntConfig(randomize_search_direction=False, randomize_search_turns=False)
        agent.shot = Mock(return_value=Image.new("RGB", (720, 1280)))
        agent.vision = Mock()
        agent.vision.is_map.return_value = True
        agent.vision.is_overview.return_value = False
        agent.popup_open = Mock(return_value=False)
        agent.game = Mock()
        agent.pan = Mock()
        agent.find_from_overview = Mock()
        agent.leave_overview = Mock()
        agent.hunt_on_map = Mock(return_value=True)
        agent.log = Mock()
        return agent


    def test_nearby_march_limit_rejects_distant_or_unknown_clock_without_going_home(self):
        for digits in (list("000301"), None):
            with self.subTest(digits=digits), tempfile.TemporaryDirectory() as folder:
                agent = self.agent()
                agent.squad_last_used = dict.fromkeys(range(1, 5), 0)
                image = Mock()
                agent.wait_for = Mock(return_value=(image, True))
                agent.vision.stamina_window_open.return_value = False
                agent.vision.stamina_blocked.return_value = False
                agent.vision.get_stamina_point.return_value = None
                agent.vision.easy_win.return_value = True
                agent.max_march = 180
                agent.log_dir, agent.step = Path(folder), 1
                agent.close_popup = Mock()
                agent.reject_current = Mock()
                agent.pending_target_frame = (Image.new("RGB", (720, 1280)), (360, 628))
                agent.target_memory = Mock()
                agent.chain = True
                with patch("autozombie.agent.choose_attack_squad", return_value=("march", {"slot": 1, "state": "returning"})), \
                     patch("autozombie.agent.march_point", return_value=(360, 980)), \
                     patch("autozombie.agent.read_march_digits", return_value=digits):
                    self.assertFalse(agent.attack_target((360, 880)))
                agent.game.click.assert_called_once_with(360, 880)
                agent.close_popup.assert_called_once_with(image)
                self.assertFalse(agent.need_initial)
                self.assertTrue(agent.chain)
                # A readable clock defers the return to base until the view is exhausted.
                self.assertEqual(agent.return_home, digits is not None)


if __name__ == "__main__":
    unittest.main()
