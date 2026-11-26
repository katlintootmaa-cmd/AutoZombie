from pathlib import Path
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

from autozombie.hunter import HuntVision, choose_attack_squad, map_golden_targets, map_march_line_toward, march_line_toward

FIXTURES = Path(__file__).parent / "fixtures" / "rally"


def fixture(name):
    return Image.open(FIXTURES / f"{name}.png").convert("RGB")


def queue_frame(name):
    image = fixture("map_golden_zoomed")
    image.paste(fixture(name), (0, 237))
    return image


def close_up_tile(source, x, badge_y):
    """Enlarge the map sprite while leaving the level badge at its actual size."""
    image = Image.new("RGB", (720, 1280), (64, 139, 122))
    tile = source.crop((x - 34, badge_y - 85, x + 34, badge_y))
    tile = tile.resize((156, 196), Image.Resampling.BILINEAR)
    image.paste(tile, (360 - tile.width // 2, 640 - tile.height))
    image.paste(source.crop((x - 40, badge_y, x + 40, badge_y + 18)), (320, 640))
    return image


class HuntVisionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.vision = HuntVision()

    def test_golden_with_march_line_is_skipped(self):
        image = fixture("overview_golden_with_line")
        icons = self.vision.golden_icons(image)
        self.assertEqual(len(icons), 1)
        self.assertTrue(march_line_toward(np.asarray(image), icons[0]))
        free, skipped = self.vision.free_golden_icons(image)
        self.assertEqual((free, skipped), ([], 1))

    def test_golden_without_line_is_a_target(self):
        free, skipped = self.vision.free_golden_icons(fixture("overview_golden_free"))
        self.assertEqual(len(free), 1)
        self.assertEqual(skipped, 0)

    def test_teleport_mode_is_detected(self):
        self.assertTrue(self.vision.teleport_mode(fixture("teleport_mode")))
        for safe in ("tile_menu", "list_empty", "squad_idle_1m28", "overview_golden_free"):
            self.assertFalse(self.vision.teleport_mode(fixture(safe)), safe)

    def test_tile_menu_is_detected(self):
        self.assertTrue(self.vision.tile_menu_open(fixture("tile_menu")))
        self.assertFalse(self.vision.tile_menu_open(fixture("overview_golden_free")))

    def test_returning_portraits_exclude_gathering_and_use_the_slot_identity(self):
        image = queue_frame("march_queue_returning")
        self.assertEqual(self.vision.returning_squads(image), {1: (45, 327), 4: (45, 485)})

    def test_march_queue_reads_all_four_slots_and_excludes_returning_rows(self):
        self.assertEqual(set(self.vision.outgoing_marches(queue_frame("march_queue_outgoing"))), {1, 2, 3, 4})
        mixed = queue_frame("march_queue_mixed")
        self.assertFalse(self.vision.confirms_new_march(mixed, 1, None))
        self.assertTrue(self.vision.confirms_new_march(mixed, 2, None))

    def test_clock_ticking_does_not_confirm_but_a_changed_destination_does(self):
        before = self.vision.outgoing_marches(queue_frame("march_queue_mixed"))[2]
        self.assertFalse(self.vision.confirms_new_march(queue_frame("march_queue_later"), 2, before))
        self.assertTrue(self.vision.confirms_new_march(queue_frame("march_queue_outgoing"), 2, before))


class MapTargetTests(unittest.TestCase):
    def test_golden_zombies_on_zoomed_map(self):
        targets = map_golden_targets(np.asarray(fixture("map_golden_zoomed")))
        self.assertEqual(len(targets), 2)

    def test_zombie_under_attack_is_skipped(self):
        rgb = np.asarray(fixture("map_zombie_with_march"))
        targets = map_golden_targets(rgb)
        self.assertEqual(len(targets), 1)
        self.assertTrue(map_march_line_toward(rgb, targets[0]))
        free = np.asarray(fixture("map_golden_zoomed"))
        self.assertFalse(any(map_march_line_toward(free, p) for p in map_golden_targets(free)))

    def test_sparse_grey_line_also_blocks(self):
        rgb = np.asarray(fixture("map_zombie_sparse_line"))
        targets = map_golden_targets(rgb)
        self.assertTrue(targets)
        self.assertTrue(map_march_line_toward(rgb, targets[0]))

    def test_player_bases_are_not_targets(self):
        self.assertEqual(map_golden_targets(np.asarray(fixture("map_bases_no_targets"))), [])

    def test_level_10_gold_mine_is_ignored_with_zombies_on_the_same_map(self):
        image = fixture("map_golden_zoomed")
        image.paste(fixture("map_gold_mine_crop"), (128, 680))
        self.assertEqual(map_golden_targets(np.asarray(image)), [(404, 545), (477, 806)])

    def test_close_camera_detects_larger_sprites_above_an_unchanged_level_badge(self):
        original = fixture("map_golden_zoomed")
        for x, badge_y in ((404, 575), (477, 837)):
            with self.subTest(x=x):
                image = close_up_tile(original, x, badge_y)
                [point] = map_golden_targets(np.asarray(image))
                self.assertEqual(point[0], 360)
                self.assertLess(point[1], 610)

    def test_close_camera_still_ignores_a_level_10_gold_mine(self):
        original = Image.new("RGB", (720, 1280), (64, 139, 122))
        original.paste(fixture("map_gold_mine_crop"), (128, 680))
        image = close_up_tile(original, 178, 752)
        self.assertEqual(map_golden_targets(np.asarray(image)), [])

    def test_larger_zombie_in_recorded_game_frame_is_a_target(self):
        image = Image.new("RGB", (720, 1280), (64, 139, 122))
        image.paste(fixture("map_large_zombie_crop"), (90, 665))
        self.assertEqual(map_golden_targets(np.asarray(image)), [(159, 756)])

    def test_local_search_cannot_be_assigned_to_a_different_squad(self):
        image = fixture("squad_returning_10s")
        action, squad = choose_attack_squad(image, preferred_slot=1)
        self.assertEqual((action, squad["slot"]), ("march", 1))
        self.assertEqual(choose_attack_squad(image, preferred_slot=2), ("wait", None))

    def test_dispatch_uses_only_slots_allowed_by_the_hunt_priority(self):
        image = fixture("squad_returning_10s")
        action, squad = choose_attack_squad(image, eligible_slots=frozenset({2, 3, 4}))
        self.assertEqual((action, squad["slot"]), ("select", 3))
        self.assertEqual(choose_attack_squad(image, eligible_slots=frozenset({2})), ("wait", None))


class TargetLevelTests(unittest.TestCase):
    def test_only_lv10_invading_zombies(self):
        vision = HuntVision()
        self.assertIsNotNone(vision.target_attack_point(fixture("target_lv10")))
        other = fixture("target_other_level")
        self.assertTrue(vision.target_open(other))
        self.assertIsNone(vision.target_attack_point(other))


class ChooserTests(unittest.TestCase):
    def test_picks_only_the_zombie_row(self):
        vision = HuntVision()
        image = fixture("choose_target")
        self.assertTrue(vision.chooser_open(image))
        point = vision.chooser_zombie_point(image)
        self.assertIsNotNone(point)
        self.assertGreater(point[1], 680)          # zombie row, below the player row (y ~ 640)
        self.assertIsNone(vision.chooser_zombie_point(fixture("target_lv10")))


class HelpTests(unittest.TestCase):
    def test_help_button(self):
        vision = HuntVision()
        self.assertIsNotNone(vision.help_point(fixture("help_button")))
        self.assertIsNone(vision.help_point(fixture("overview_golden_free")))


class StaminaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.vision = HuntVision()

    def test_free_claim_first(self):
        self.assertEqual(self.vision.stamina_action(fixture("stamina_claim"))[0], "claim_free_75")

    def test_ten_stamina_items_when_claim_on_cooldown(self):
        action, point = self.vision.stamina_action(fixture("stamina_use10"))
        self.assertEqual(action, "use_10_multi")          # the xN button, as the user plays
        self.assertGreater(point[1], 560)          # never the diamond Buy row (y ~ 510)

    def test_get_stamina_button(self):
        self.assertIsNotNone(self.vision.get_stamina_point(fixture("stamina_get_button")))
        self.assertIsNone(self.vision.stamina_action(fixture("squad_idle_1m28")))


class SquadChoiceTests(unittest.TestCase):
    def test_one_returning_squad_attacks_while_the_other_three_are_outgoing(self):
        for ready_slot in range(1, 5):
            squads = [{"slot": slot, "state": "returning" if slot == ready_slot else "outgoing",
                       "selected": slot == ready_slot} for slot in range(1, 5)]
            with self.subTest(ready_slot=ready_slot), patch("autozombie.hunter.squad_bar", return_value=squads):
                action, squad = choose_attack_squad(fixture("squad_idle_1m28"),
                    last_used=dict.fromkeys(range(1, 5), 0), fill_unused=True)
                self.assertEqual((action, squad["slot"]), ("march", ready_slot))

    def test_returning_squad_immediately_precedes_an_unused_idle_squad(self):
        action, squad = choose_attack_squad(fixture("squad_returning_36s"),
                                           last_used={1: 100}, fill_unused=True)
        self.assertEqual((action, squad["slot"]), ("march", 1))
    def test_all_four_idle_squads_are_launched_before_reusing_them(self):
        image = fixture("squad_idle_1m28")
        history = {}
        for slot in range(1, 5):
            with self.subTest(slot=slot):
                action, squad = choose_attack_squad(image, last_used=history, fill_unused=True)
                self.assertEqual(squad["slot"], slot)
                self.assertEqual(action, "march" if slot == 1 else "select")
                history[slot] = slot

    def test_each_squad_can_march_when_it_is_the_only_available_squad(self):
        image = fixture("squad_idle_1m28")
        for slot in range(1, 5):
            squads = [{"slot": i, "state": "idle" if i == slot else "outgoing",
                       "selected": i == slot, "point": (100 * i, 1150)} for i in range(1, 5)]
            with self.subTest(slot=slot), patch("autozombie.hunter.squad_bar", return_value=squads):
                action, squad = choose_attack_squad(image, last_used={})
                self.assertEqual((action, squad["slot"]), ("march", slot))

    def test_busy_and_unknown_squads_are_skipped_when_chaining(self):
        image = fixture("squad_idle_1m28")
        squads = [{"slot": i, "state": state, "selected": i == 1}
                  for i, state in enumerate(("outgoing", "unknown", "idle", "returning"), 1)]
        with patch("autozombie.hunter.squad_bar", return_value=squads):
            action, squad = choose_attack_squad(image, last_used={3: 10, 4: 20})
        self.assertEqual((action, squad["slot"]), ("select", 4))

    def test_returning_selected_squad_is_kept_even_if_others_were_used_less_recently(self):
        action, squad = choose_attack_squad(fixture("squad_returning_36s"),
            last_used={1: 100, 2: 1, 3: 2, 4: 3}, fill_unused=True)
        self.assertEqual((action, squad["slot"]), ("march", 1))

    def test_no_eligible_squad_waits_instead_of_redirecting_attack(self):
        squads = [{"slot": i, "state": "outgoing", "selected": i == 1} for i in range(1, 5)]
        with patch("autozombie.hunter.squad_bar", return_value=squads):
            self.assertEqual(choose_attack_squad(fixture("squad_idle_1m28"), last_used={}), ("wait", None))

    def test_prefers_returning_squad(self):
        action, squad = choose_attack_squad(fixture("squad_returning_36s"))
        self.assertEqual((action, squad["slot"], squad["state"]), ("march", 1, "returning"))

    def test_switches_to_returning_squad_when_idle_selected(self):
        action, squad = choose_attack_squad(fixture("squad_idle2_2m01"))
        self.assertEqual((action, squad["state"]), ("select", "returning"))

    def test_no_dispatch_popup_means_wait(self):
        self.assertEqual(choose_attack_squad(fixture("list_empty"))[0], "wait")


if __name__ == "__main__":
    unittest.main()
