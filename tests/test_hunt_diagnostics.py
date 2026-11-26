import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from PIL import Image

from autozombie.agent import Agent
from autozombie.hunt_diagnostics import HuntDiagnostics
from autozombie.target_memory import TargetMemory


class HuntDiagnosticsTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.image = Image.new("RGB", (720, 1280), "green")

    def events(self):
        with (self.root / "hunt-diagnostics" / "events.jsonl").open(encoding="utf-8") as file:
            return [json.loads(line) for line in file]

    def test_saved_line_crop_preserves_the_original_pixels_and_target_location(self):
        point = (14, 600)
        self.image.putpixel(point, (10, 20, 30))
        logger = HuntDiagnostics(self.root)
        logger.record("march_line", self.image, point, frame=11, stage="scan")
        [event] = self.events()
        self.assertEqual(event["reason"], "march_line")
        self.assertEqual(event["stage"], "scan")
        self.assertEqual(event["point"], [14, 600])
        self.assertEqual(event["crop_box"], [0, 420, 194, 780])
        self.assertEqual(event["crop_point"], [14, 180])
        with Image.open(logger.folder / event["crop"]) as crop:
            self.assertEqual(crop.size, (194, 360))
            self.assertEqual(crop.getpixel(tuple(event["crop_point"])), (10, 20, 30))

    def test_clock_evidence_is_bounded_and_indexed_in_the_crop(self):
        logger = HuntDiagnostics(self.root)
        detail = Image.new("RGB", (600, 120), "white")
        logger.record("unreadable_march_time", self.image, (360, 640), frame=8,
                      detail_image=detail, clock="00:00:??", limit_seconds=240)
        [event] = self.events()
        self.assertEqual(event["detail_box"], [0, 360, 360, 432])
        self.assertEqual(event["clock"], "00:00:??")
        self.assertEqual(event["limit_seconds"], 240)
        with Image.open(logger.folder / event["crop"]) as crop:
            self.assertEqual(crop.size, (360, 432))
            self.assertEqual(crop.getpixel((0, 360)), (255, 255, 255))

    def test_duplicate_and_over_budget_frames_do_not_save_more_crops(self):
        logger = HuntDiagnostics(self.root, limit=2)
        logger.record("march_line", self.image, (360, 640), frame=1)
        logger.record("march_line", self.image, (360, 640), frame=1)
        logger.record("unconfirmed_target", self.image, (360, 640), frame=1)
        logger.record("march_line", self.image, (360, 640), frame=2)
        self.assertEqual(len(self.events()), 2)
        self.assertEqual(len(list(logger.folder.glob("*.png"))), 2)

    def test_unavailable_diagnostic_directory_does_not_raise(self):
        path = self.root / "unavailable"
        path.write_text("", encoding="utf-8")
        HuntDiagnostics(path).record("march_line", self.image, (360, 640), frame=1)

    def test_repeated_scan_samples_leave_room_for_dispatch_evidence(self):
        logger = HuntDiagnostics(self.root, limit=4)
        logger.record("march_line", self.image, (360, 640), frame=1, stage="scan")
        logger.record("march_line", self.image, (361, 642), frame=2, stage="scan")
        logger.record("march_line", self.image, (400, 640), frame=3, stage="scan")
        logger.record("march_line", self.image, (440, 640), frame=4, stage="scan")
        logger.record("march_time_unreadable", self.image, (440, 640), frame=5, stage="dispatch")
        self.assertEqual([event["frame"] for event in self.events()], [1, 3, 5])

    def test_agent_records_the_march_line_when_it_skips_a_recorded_target(self):
        fixture = Path(__file__).parent / "fixtures" / "rally" / "map_zombie_with_march.png"
        with Image.open(fixture) as screenshot:
            image = screenshot.convert("RGB")
        agent = Agent.__new__(Agent)
        agent.step = 1
        agent.shot = Mock(return_value=image)
        agent.vision = Mock()
        agent.vision.is_map.return_value = True
        agent.vision.is_overview.return_value = False
        agent.popup_open = Mock(return_value=False)
        agent.pending_returns = {}
        agent.target_memory = TargetMemory()
        agent.log = Mock()
        agent.game = Mock()
        agent.hunt_diagnostics = HuntDiagnostics(self.root)
        self.assertFalse(agent.hunt_on_map())
        [event] = self.events()
        self.assertEqual((event["reason"], event["point"]), ("march_line", [359, 621]))
        agent.game.click.assert_not_called()
