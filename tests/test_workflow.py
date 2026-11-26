from pathlib import Path
import unittest

import numpy as np
from PIL import Image

from autozombie.perception import Match
from autozombie.workflow import DryRunSession, Observation, WorkflowDetector, color_matches, orange_pixels, propose


ROOT = Path(__file__).resolve().parents[1]


class PlannerTests(unittest.TestCase):
    def test_busy_preferred_squad_does_not_request_stamina_or_select_another(self):
        observation = Observation("squad", "frame", {"get_stamina_button": [Match(250, 950, 180, 30, 1)]},
                                  {1: "returning", 2: "idle"})
        self.assertEqual(propose(observation, 1).action, "wait_squad")
        self.assertEqual(propose(observation, 2).action, "open_stamina")

    def test_dispatch_remains_blocked_until_numeric_and_selection_checks_exist(self):
        observation = Observation("squad", "frame", {"march_button": [Match(250, 950, 180, 30, 1)]}, {1: "idle"})
        result = propose(observation)
        self.assertEqual(result.action, "review_dispatch")
        self.assertFalse(result.execution_allowed)
        self.assertFalse(result.executed)
        self.assertGreaterEqual(len(result.missing_checks), 3)

    def test_returning_is_not_ready_or_victory(self):
        result = propose(Observation("returning", "frame"))
        self.assertEqual(result.action, "wait_return")
        self.assertIsNone(result.point)

    def test_unknown_or_missing_button_never_proposes_dispatch(self):
        for observation in (Observation("unknown", "x"), Observation("squad", "x", squads={1: "idle"}),
                            Observation("squad", "x", squads={1: "unknown"})):
            with self.subTest(observation=observation):
                self.assertEqual(propose(observation).action, "pause")

    def test_repeated_frame_does_not_advance_step_or_assume_execution(self):
        session = DryRunSession()
        first = session.inspect(Observation("map", "same"))
        second = session.inspect(Observation("map", "same"))
        self.assertEqual(first["step"], second["step"])
        self.assertTrue(second["repeated_frame"])
        self.assertFalse(second["proposal"]["executed"])

    def test_unexpected_transition_stays_paused_until_new_session(self):
        session = DryRunSession()
        session.inspect(Observation("map", "one"))
        result = session.inspect(Observation("squad", "two", squads={1: "idle"}))
        self.assertTrue(result["unexpected_transition"])
        self.assertEqual(result["proposal"]["action"], "pause")
        self.assertEqual(session.inspect(Observation("target", "three"))["proposal"]["action"], "pause")
        self.assertEqual(DryRunSession().inspect(Observation("map", "one"))["proposal"]["action"], "search_target")


class DetectorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.detector = WorkflowDetector(ROOT / "assets/workflow")

    def test_wrong_resolution_and_blank_screen_are_unknown(self):
        for size in ((720, 1280), (1280, 720)):
            with self.subTest(size=size):
                observation = self.detector.observe(Image.new("RGB", size))
                self.assertEqual(observation.screen, "unknown")

    def test_existing_labeled_game_screens(self):
        examples = {
            "20261113T123834_864183Z.png": "map",
            "20261113T124043_557470Z.png": "target",
            "20261113T124109_506255Z.png": "squad",
            "20261113T124459_436597Z.png": "squad",
            "20261113T124520_179688Z.png": "stamina",
            "20261113T124424_769925Z.png": "marching",
            "20261113T125240_908878Z.png": "returning",
        }
        if not all((ROOT / "data/captures" / name).exists() for name in examples):
            self.skipTest("Local screenshots are not distributed with the source")
        for name, screen in examples.items():
            with self.subTest(name=name), Image.open(ROOT / "data/captures" / name) as image:
                observation = self.detector.observe(image)
                self.assertEqual(observation.screen, screen)

    def test_status_icons_separate_idle_outgoing_and_returning(self):
        examples = {
            "20261113T124109_506255Z.png": "idle",
            "20261113T125037_880217Z.png": "outgoing",
            "20261113T125148_603757Z.png": "returning",
        }
        if not all((ROOT / "data/captures" / name).exists() for name in examples):
            self.skipTest("Local screenshots are not distributed with the source")
        for name, state in examples.items():
            with self.subTest(name=name), Image.open(ROOT / "data/captures" / name) as image:
                observation = self.detector.observe(image)
                self.assertEqual(observation.squads[1], state)
                for number in (2, 3, 4):
                    self.assertEqual(observation.squads[number], "idle")

    def test_zoomed_out_map_recognizes_yellow_skulls_without_red_ones(self):
        path = ROOT / "data/captures/20261113T131547_380832Z.png"
        if not path.exists():
            self.skipTest("Local screenshots are not distributed with the source")
        with Image.open(path) as image:
            observation = self.detector.observe(image)
        self.assertEqual(observation.screen, "map_overview")
        candidates = observation.markers.get("overview_goldie", [])
        self.assertEqual(len(candidates), 4)
        for expected in ((352, 501), (277, 639), (86, 667), (2, 870)):
            self.assertTrue(any(abs(m.x - expected[0]) <= 2 and abs(m.y - expected[1]) <= 2 for m in candidates))
        result = propose(observation)
        self.assertEqual(result.action, "inspect_target")
        self.assertFalse(result.execution_allowed)
        self.assertIn("sihtmärgi tüüp ja tase", result.missing_checks)

    def test_color_gate_rejects_red_even_when_shape_is_not_considered(self):
        orange = np.full((20, 20, 3), (255, 160, 40), dtype=np.uint8)
        red = np.full((20, 20, 3), (240, 40, 30), dtype=np.uint8)
        mask = orange_pixels(orange)
        self.assertTrue(color_matches(orange, mask))
        self.assertFalse(color_matches(red, mask))


if __name__ == "__main__":
    unittest.main()
