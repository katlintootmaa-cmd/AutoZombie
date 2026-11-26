from pathlib import Path
import random
import unittest
from unittest.mock import Mock, patch

from PIL import Image

from autozombie.agent import Agent
from autozombie.pacing import PacingDeadline
from autozombie.search import HuntConfig, OVERVIEW_SPIRAL, SearchPlan, make_search_plan, make_directional_plan


class SearchTests(unittest.TestCase):

    def test_directional_batches_continue_straight_without_returning(self):
        headings = set()
        for seed in range(32):
            first = make_directional_plan(HuntConfig(), rng=random.Random(seed))
            heading = first.steps[0]
            headings.add(heading)
            self.assertEqual(first.steps, (heading,) * 12)
            second = make_directional_plan(HuntConfig(), direction=heading, rng=random.Random(seed + 1))
            self.assertEqual(second.steps, first.steps)
            self.assertEqual(tuple(sum(step[i] for step in first.steps + second.steps) for i in (0, 1)),
                             (heading[0] * 24, heading[1] * 24))
        self.assertEqual(headings, {(1, 0), (-1, 0), (0, 1), (0, -1)})

    def test_project_config_enables_direction_and_turn_variation(self):
        config = HuntConfig.load(Path(__file__).resolve().parents[1] / "configs/hunt.json")
        self.assertTrue(config.randomize_search_direction)
        self.assertTrue(config.randomize_search_turns)
        self.assertEqual(config.max_march_seconds, 240)

    def test_rotated_paths_are_cardinal_bounded_and_do_not_revisit(self):
        directions = set()
        variants = set()
        for seed in range(32):
            plan = make_search_plan(HuntConfig(), random.Random(seed))
            directions.add(plan.steps[0])
            variants.add(plan.steps)
            positions = {(0, 0)}
            x = y = 0
            self.assertEqual(len(plan.steps), 12)
            for dx, dy in plan.steps:
                self.assertEqual(abs(dx) + abs(dy), 1)
                x, y = x + dx, y + dy
                self.assertNotIn((x, y), positions)
                self.assertLessEqual(max(abs(x), abs(y)), 2)
                positions.add((x, y))
        self.assertEqual(directions, {(1, 0), (-1, 0), (0, 1), (0, -1)})
        self.assertGreater(len(variants), 1)

    def test_switching_off_variation_restores_original_search(self):
        config = HuntConfig(randomize_search_direction=False, randomize_search_turns=False)
        plan = make_search_plan(config)
        self.assertEqual(plan.steps, OVERVIEW_SPIRAL)
        self.assertEqual(plan.rotation_degrees, 0)
        self.assertFalse(plan.mirrored)

    def test_steps_can_be_limited_to_current_view(self):
        self.assertEqual(make_search_plan(HuntConfig(search_max_steps=0)).steps, ())
        self.assertEqual(len(make_search_plan(HuntConfig(search_max_steps=3)).steps), 3)

    def test_bad_config_is_rejected(self):
        for changes in ({"max_march_seconds": True}, {"max_march_seconds": 3600},
                        {"randomize_search_direction": "true"}, {"randomize_search_turns": 1},
                        {"search_max_steps": 13}, {"search_max_steps": -1}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                HuntConfig(**changes)




if __name__ == "__main__":
    unittest.main()
