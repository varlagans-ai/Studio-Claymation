import copy
import json
import unittest
from pathlib import Path

from studio.story import validate_story


ROOT = Path(__file__).resolve().parents[1]
SAMPLE = json.loads((ROOT / "stories" / "episode_001.json").read_text(encoding="utf-8"))


class StoryManifestTests(unittest.TestCase):
    def test_sample_episode_is_valid(self):
        self.assertEqual(validate_story(SAMPLE), [])

    def test_supports_multiple_characters_in_one_shot(self):
        story = copy.deepcopy(SAMPLE)
        story["characters"].append({
            "id": "bimo",
            "name": "Bimo",
            "visual_profile": "Karakter claymation berbaju hijau."
        })
        story["scenes"][0]["shots"][0]["characters"].append("bimo")
        story["scenes"][0]["shots"][0]["dialogue"].append({
            "speaker_id": "bimo",
            "text": "Aku ikut membantu."
        })
        self.assertEqual(validate_story(story), [])

    def test_rejects_unknown_speaker(self):
        story = copy.deepcopy(SAMPLE)
        story["scenes"][0]["shots"][0]["dialogue"][0]["speaker_id"] = "ghost"
        self.assertTrue(any("unknown character id 'ghost'" in e for e in validate_story(story)))

    def test_rejects_speaker_not_present_in_shot(self):
        story = copy.deepcopy(SAMPLE)
        story["scenes"][0]["shots"][1]["dialogue"] = [
            {"speaker_id": "raka", "text": "Aku di sini."}
        ]
        self.assertTrue(any("is not in this shot" in e for e in validate_story(story)))

    def test_rejects_duplicate_character_id(self):
        story = copy.deepcopy(SAMPLE)
        story["characters"].append(copy.deepcopy(story["characters"][0]))
        self.assertTrue(any("duplicate character id" in e for e in validate_story(story)))


if __name__ == "__main__":
    unittest.main()
