import copy
import json
import unittest
from pathlib import Path

from studio.story import validate_character_library, validate_story


ROOT = Path(__file__).resolve().parents[1]
SAMPLE = json.loads((ROOT / "stories" / "episode_001.json").read_text(encoding="utf-8"))
LIBRARY = json.loads((ROOT / "characters" / "registry.json").read_text(encoding="utf-8"))


class StoryManifestTests(unittest.TestCase):
    def test_sample_episode_is_valid(self):
        self.assertEqual(validate_story(SAMPLE), [])

    def test_sample_characters_match_reusable_registry(self):
        self.assertEqual(validate_character_library(SAMPLE, LIBRARY), [])

    def test_supports_additional_characters(self):
        story = copy.deepcopy(SAMPLE)
        new_character = {
            "id": "bimo",
            "name": "Bimo",
            "visual_profile": "Karakter claymation manusia berbaju hijau.",
            "personality": ["ramah"],
            "voice_profile": "suara pria muda",
        }
        story["characters"].append(new_character)
        story["scenes"][0]["shots"][0]["characters"].append("bimo")
        story["scenes"][0]["shots"][0]["dialogue"].append({
            "speaker_id": "bimo",
            "text": "Aku ikut membantu.",
        })
        self.assertEqual(validate_story(story), [])

    def test_story_registers_the_kitten_that_is_found(self):
        third_shot = SAMPLE["scenes"][1]["shots"][0]
        self.assertIn("kiko", third_shot["characters"])
        self.assertTrue(any(line["speaker_id"] == "kiko" for line in third_shot["dialogue"]))

    def test_sample_story_has_a_clear_reunion_resolution(self):
        reunion = SAMPLE["scenes"][1]["shots"][1]
        self.assertIn("induk", reunion["characters"])
        self.assertEqual(
            [line["speaker_id"] for line in reunion["dialogue"]],
            ["kiko", "induk", "mimi"],
        )
        self.assertIn("bertemu kembali", SAMPLE["episode"]["logline"])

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

    def test_malformed_participant_is_reported_without_crashing(self):
        story = copy.deepcopy(SAMPLE)
        story["scenes"][0]["shots"][0]["characters"].append({"not": "hashable"})
        errors = validate_story(story)
        self.assertTrue(any("ids must be non-empty strings" in error for error in errors))

    def test_rejects_character_visual_profile_drift(self):
        story = copy.deepcopy(SAMPLE)
        story["characters"][0]["visual_profile"] = "Raka now has blue hair."
        errors = validate_character_library(story, LIBRARY)
        self.assertTrue(any("does not match canonical character 'raka'" in error for error in errors))

    def test_rejects_character_missing_from_library(self):
        story = copy.deepcopy(SAMPLE)
        story["characters"].append({
            "id": "bimo",
            "name": "Bimo",
            "visual_profile": "Karakter tambahan.",
        })
        errors = validate_character_library(story, LIBRARY)
        self.assertTrue(any("missing from the reusable character library" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
