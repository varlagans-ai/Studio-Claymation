import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import validate_storyboard


class LegacyStoryboardValidatorTests(unittest.TestCase):
    def setUp(self):
        self.story = {
            "format": "vertical_9_16",
            "fps": 24,
            "characters": [{"id": "hero", "description": "Clay hero"}],
            "shots": [{
                "id": "shot_01",
                "duration_seconds": 2,
                "location": "Miniature studio",
                "camera": {"shot": "medium", "movement": "slow_push_in"},
                "action": [{"character": "hero", "animation": "idle"}],
            }],
        }

    def _run(self, data):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "storyboard.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            with patch("sys.argv", ["validate_storyboard.py", str(path)]):
                validate_storyboard.main()

    def test_accepts_valid_legacy_storyboard(self):
        self._run(self.story)

    def test_rejects_non_string_format_without_type_error(self):
        self.story["format"] = {"format": "vertical_9_16"}
        with self.assertRaisesRegex(SystemExit, "Unsupported or missing"):
            self._run(self.story)

    def test_rejects_non_string_camera_shot_without_type_error(self):
        self.story["shots"][0]["camera"]["shot"] = ["wide"]
        with self.assertRaisesRegex(SystemExit, "unsupported camera shot"):
            self._run(self.story)

    def test_rejects_non_string_camera_movement_without_type_error(self):
        self.story["shots"][0]["camera"]["movement"] = {"movement": "static"}
        with self.assertRaisesRegex(SystemExit, "unsupported camera movement"):
            self._run(self.story)

    def test_rejects_boolean_fps(self):
        self.story["fps"] = True
        with self.assertRaisesRegex(SystemExit, "fps must be an integer"):
            self._run(self.story)

    def test_rejects_boolean_duration(self):
        self.story["shots"][0]["duration_seconds"] = True
        with self.assertRaisesRegex(SystemExit, "duration_seconds must be numeric"):
            self._run(self.story)

    def test_rejects_non_string_shot_id(self):
        self.story["shots"][0]["id"] = ["shot_01"]
        with self.assertRaisesRegex(SystemExit, "Shot IDs must be present"):
            self._run(self.story)

    def test_rejects_missing_location(self):
        self.story["shots"][0]["location"] = ""
        with self.assertRaisesRegex(SystemExit, "location must be a non-empty"):
            self._run(self.story)


if __name__ == "__main__":
    unittest.main()
