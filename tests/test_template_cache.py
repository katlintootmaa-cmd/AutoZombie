from pathlib import Path
import unittest
from unittest.mock import patch

from PIL import Image

from autozombie import rally_join


class TemplateCacheTests(unittest.TestCase):
    def test_repeated_decisions_reuse_templates_and_preserve_results(self):
        fixtures = Path(__file__).parent / "fixtures" / "rally"
        with Image.open(fixtures / "squad_idle_1m28.png") as image:
            dispatch = image.copy()
        with Image.open(fixtures / "list_zombie_boss_free.png") as image:
            rallies = image.copy()
        rally_join._asset.cache_clear()
        rally_join._templates.cache_clear()

        def observe():
            return (rally_join.dispatch_open(dispatch), rally_join.squad_bar(dispatch),
                    rally_join.read_march_digits(dispatch), rally_join.read_rally_list(rallies))

        with patch.object(rally_join.Image, "open", wraps=Image.open) as opened:
            expected = observe()
            self.assertGreater(opened.call_count, 0)
            opened.reset_mock()
            self.assertEqual(observe(), expected)
            opened.assert_not_called()
        template = rally_join._load("alliance_wars_title.png")
        self.assertFalse(template.flags.writeable)


if __name__ == "__main__":
    unittest.main()
