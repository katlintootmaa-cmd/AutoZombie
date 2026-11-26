import time
import unittest
from unittest.mock import Mock, call, patch

from PIL import Image

from autozombie.agent import Agent, SafetyStop
from autozombie.search import HuntConfig
from autozombie.target_memory import TargetMemory


class MapOnlyHuntTests(unittest.TestCase):
    def setUp(self):
        a = self.agent = Agent.__new__(Agent)
        a.pending_returns = {}
        a.searched_on_return = set()
        a.squad_last_used = {}
        a.attacks, a.max_attacks, a.hunting = 0, None, True
        a.return_home = False
        a.march_attempts = 0
        a.next_hunt = 0
        a.search_direction = None
        a.hunt_config = HuntConfig(randomize_search_direction=False, randomize_search_turns=False)
        a.shot = Mock(return_value=Image.new("RGB", (720, 1280)))
        a.vision = Mock()
        a.vision.is_overview.return_value = False
        a.popup_open = Mock(return_value=False)
        a.close_popup = Mock()
        a.game = Mock()
        a.pan = Mock()
        a.hunt_on_map = Mock(return_value=True)
        a.log = Mock()

    def test_visible_target_is_used_without_pan_or_zoom(self):
        self.agent.hunt_once()
        self.agent.hunt_on_map.assert_called_once()
        self.agent.pan.assert_not_called()
        self.agent.game.zoom.assert_not_called()

    def test_returning_hunt_squad_moves_camera_before_search_and_only_once(self):
        a = self.agent
        a.squad_last_used = {2: 0}
        a.pending_returns = {2: time.monotonic() + 60}
        a.vision.returning_squads.return_value = {1: (45, 327), 2: (45, 406)}
        def dispatch(**kwargs):
            if kwargs.get("preferred_slot") == 2:
                a.attacks += 1
            return True
        a.hunt_on_map.side_effect = dispatch
        actions = Mock()
        actions.attach_mock(a.game.click, "click")
        actions.attach_mock(a.hunt_on_map, "hunt")
        a.settle = Mock()
        a.hunt_once()
        a.hunt_once()
        self.assertEqual(actions.mock_calls, [call.click(45, 406), call.hunt(preferred_slot=2),
                                              call.hunt(eligible_slots=frozenset({1, 3, 4}))])
        a.settle.assert_called_once_with(2.0)
        self.assertFalse(a.pending_returns)

    def test_returning_search_stops_when_a_nearby_view_yields_a_target(self):
        a = self.agent
        a.squad_last_used = {2: 0}
        a.pending_returns = {2: time.monotonic() + 60}
        a.vision.returning_squads.return_value = {2: (45, 406)}
        a.hunt_on_map.side_effect = [False, True]
        a.settle = Mock()
        a.hunt_once()
        a.pan.assert_called_once_with(1, 0, scale=0.5)
        self.assertEqual(a.hunt_on_map.call_args_list, [call(preferred_slot=2), call(preferred_slot=2)])

    def test_returning_search_checks_each_overlapping_view_once(self):
        a = self.agent
        a.squad_last_used = {2: 0}
        a.pending_returns = {2: time.monotonic() + 60}
        a.vision.returning_squads.return_value = {2: (45, 406)}
        a.hunt_on_map.return_value = False
        a.settle = Mock()
        a.hunt_once()
        offsets = [(0, 0), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]
        recorded = [entry.kwargs["offset"] for entry in a.log.call_args_list if entry.args == ("hunt_local_view",)]
        self.assertEqual(recorded, offsets)
        self.assertEqual(a.pan.call_args_list, [
            call(x - previous_x, y - previous_y, scale=0.5)
            for (previous_x, previous_y), (x, y) in zip(offsets, offsets[1:])
        ])
        self.assertEqual(a.hunt_on_map.call_args_list, [call(preferred_slot=2)] * len(offsets))

    def test_returning_search_stops_if_the_squad_leaves_the_queue(self):
        a = self.agent
        a.squad_last_used = {2: 0}
        a.pending_returns = {2: time.monotonic() + 60}
        a.vision.returning_squads.side_effect = [{2: (45, 406)}] * 3 + [{}]
        a.hunt_on_map.return_value = False
        a.settle = Mock()
        a.hunt_once()
        a.pan.assert_called_once_with(1, 0, scale=0.5)
        self.assertEqual(a.hunt_on_map.call_args_list, [call(preferred_slot=2)] * 2)

    def test_two_outgoing_squads_hold_camera_until_their_return_searches(self):
        a = self.agent
        a.squad_last_used = {3: 0, 1: 1}
        a.pending_returns = dict.fromkeys((3, 1), time.monotonic() + 60)
        a.searched_on_return = {3}
        a.vision.returning_squads.return_value = {}
        a.return_home = True
        a.hunt_once()
        a.hunt_on_map.assert_not_called()
        a.game.click.assert_not_called()
        a.pan.assert_not_called()

    def test_spares_can_try_visible_target_after_both_return_searches_without_panning(self):
        a = self.agent
        a.squad_last_used = {3: 0, 1: 1}
        a.pending_returns = dict.fromkeys((3, 1), time.monotonic() + 60)
        a.searched_on_return = {3, 1}
        a.vision.returning_squads.return_value = {}
        a.hunt_on_map.return_value = False
        a.hunt_once()
        a.hunt_on_map.assert_called_once_with(eligible_slots=frozenset({2, 4}))
        a.pan.assert_not_called()

    def test_priority_return_preempts_an_available_spare(self):
        a = self.agent
        a.squad_last_used = {3: 0, 1: 1, 2: 2}
        a.pending_returns = dict.fromkeys((3, 1, 2), time.monotonic() + 60)
        a.searched_on_return = {3, 1}
        a.vision.returning_squads.return_value = {2: (45, 327), 3: (45, 406)}
        a.settle = Mock()
        a.can_hunt = Mock(return_value=False)
        a.hunt_once()
        a.game.click.assert_called_once_with(45, 406)
        a.hunt_on_map.assert_called_once_with(preferred_slot=3)

    def test_missed_return_lets_the_priority_slot_hunt_again(self):
        a = self.agent
        a.squad_last_used = {3: 0, 1: 1}
        a.pending_returns = {3: time.monotonic() - 1, 1: time.monotonic() + 60}
        a.vision.returning_squads.return_value = {}
        a.hunt_once()
        a.hunt_on_map.assert_called_once_with(eligible_slots=frozenset({3}))

    def test_no_target_moves_forward_one_step_and_keeps_zoom(self):
        self.agent.hunt_on_map.return_value = False
        self.agent.hunt_once()
        self.agent.hunt_once()
        self.assertEqual([call.args for call in self.agent.pan.call_args_list], [(1, 0), (1, 0)])
        self.agent.game.zoom.assert_not_called()

    def test_overview_is_zoomed_in_until_normal_map(self):
        self.agent.vision.is_overview.side_effect = [True, True, True, False]
        self.agent.settle = Mock(return_value=Image.new("RGB", (720, 1280)))
        self.agent.hunt_once()
        self.assertEqual(self.agent.game.zoom.call_count, 3)
        self.assertTrue(all(c.args == (1,) for c in self.agent.game.zoom.call_args_list))
        self.agent.hunt_on_map.assert_not_called()
        self.agent.pan.assert_not_called()

    def test_overview_that_never_leaves_stops_after_limit(self):
        from autozombie.agent import ZOOM_IN_MAX_NOTCHES
        self.agent.vision.is_overview.return_value = True
        self.agent.settle = Mock(return_value=Image.new("RGB", (720, 1280)))
        with self.assertRaises(SafetyStop):
            self.agent.hunt_once()
        self.assertEqual(self.agent.game.zoom.call_count, ZOOM_IN_MAX_NOTCHES)
        self.agent.hunt_on_map.assert_not_called()

    def test_too_far_target_returns_home_and_turns(self):
        a = self.agent
        a.settle = Mock()
        a.search_direction = (1, 0)
        a.return_home = True
        a.hunt_on_map.return_value = False
        a.vision.home_point.return_value = (80, 900)
        a.hunt_once()
        a.game.click.assert_called_once_with(80, 900)
        self.assertEqual(a.search_direction, (0, 1))
        self.assertFalse(a.return_home)
        a.hunt_on_map.assert_called_once()
        a.hunt_on_map.reset_mock()
        a.hunt_once()   # the next cycle searches from the base in the new direction
        a.hunt_on_map.assert_called_once()

    def test_home_on_screen_only_turns(self):
        a = self.agent
        a.settle = Mock()
        a.search_direction = (0, -1)
        a.return_home = True
        a.hunt_on_map.return_value = False
        a.vision.home_point.return_value = None
        a.hunt_once()
        a.game.click.assert_not_called()
        self.assertEqual(a.search_direction, (1, 0))

    def test_after_march_checks_the_current_map_for_the_next_squad(self):
        a = self.agent
        a.march_attempts = 1
        a.squad_last_used = {3: 0}
        a.hunt_once()
        a.hunt_on_map.assert_called_once_with(eligible_slots=frozenset({1, 2, 4}))
        a.pan.assert_not_called()
        a.vision.home_point.assert_not_called()
        a.game.click.assert_not_called()

    def test_after_march_a_far_target_turns_on_the_current_map_without_base_click(self):
        a = self.agent
        a.march_attempts = 1
        a.squad_last_used = {3: 0}
        a.search_direction = (1, 0)
        a.return_home = True
        a.hunt_on_map.return_value = False
        a.vision.home_point.return_value = (80, 900)
        a.hunt_once()
        a.hunt_on_map.assert_called_once_with(eligible_slots=frozenset({1, 2, 4}))
        a.vision.home_point.assert_not_called()
        a.game.click.assert_not_called()
        a.pan.assert_called_once_with(0, 1)
        self.assertFalse(a.return_home)

    def test_popup_is_closed_before_searching_on_map(self):
        self.agent.popup_open.return_value = True
        self.agent.hunt_once()
        self.agent.close_popup.assert_called_once()
        self.agent.pan.assert_not_called()

    def test_occupied_zombie_is_never_reopened_for_squad_inspection(self):
        a = self.agent
        del a.hunt_on_map  # exercise the real method
        a.target_memory = Mock()
        a.target_memory.available.return_value = []
        with patch("autozombie.agent.map_golden_targets", return_value=[(360, 628)]), \
             patch("autozombie.agent.map_march_line_toward", return_value=False):
            self.assertFalse(a.hunt_on_map())
        a.game.click.assert_not_called()

    def test_first_unconfirmed_candidate_does_not_pan_past_second_candidate(self):
        a = self.agent
        del a.hunt_on_map
        a.target_memory = TargetMemory()
        first, second = (360, 628), (555, 760)
        image = a.shot.return_value

        def reserve(frame, point):
            if point == first:
                return False
            a.pending_target_frame = (frame, point)
            return True

        a.reserve_target = Mock(side_effect=reserve)
        a.open_target = Mock(return_value=(image, (360, 960)))
        a.attack_target = Mock(return_value=True)
        with patch("autozombie.agent.map_golden_targets", return_value=[first, second]), \
             patch("autozombie.agent.map_march_line_toward", return_value=False):
            a.hunt_once()
        self.assertEqual(a.reserve_target.call_args_list, [call(image, first), call(image, second)])
        a.game.click.assert_called_once_with(*second)
        a.pan.assert_not_called()

    def test_distant_candidate_checks_every_remaining_target_before_home(self):
        a = self.agent
        del a.hunt_on_map
        a.target_memory = TargetMemory()
        points = [(360, 628), (555, 760), (173, 850)]
        image = a.shot.return_value
        a.settle = Mock(return_value=image)

        def reserve(frame, point):
            a.pending_target_frame = (frame, point)
            return True

        def reject(*args, **kwargs):
            a.pending_target_frame = None
            a.return_home = True
            return False

        a.reserve_target = Mock(side_effect=reserve)
        a.open_target = Mock(return_value=(image, (360, 960)))
        a.attack_target = Mock(side_effect=reject)
        a.vision.home_point.return_value = (80, 900)
        with patch("autozombie.agent.map_golden_targets", return_value=points), \
             patch("autozombie.agent.map_march_line_toward", return_value=False):
            a.hunt_once()
        self.assertEqual(a.game.click.call_args_list, [call(*p) for p in points] + [call(80, 900)])
        a.pan.assert_not_called()

    def test_interrupted_view_is_not_treated_as_exhausted(self):
        a = self.agent
        del a.hunt_on_map
        a.vision.is_map.side_effect = [True, False]
        a.hunt_once()
        a.pan.assert_not_called()


if __name__ == "__main__":
    unittest.main()
