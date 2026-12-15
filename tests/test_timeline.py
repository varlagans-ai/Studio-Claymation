import copy
import json
import unittest
from pathlib import Path

from studio.timeline import compile_timeline


ROOT = Path(__file__).resolve().parents[1]
SAMPLE = json.loads((ROOT / "stories" / "episode_001.json").read_text(encoding="utf-8"))


class TimelineTests(unittest.TestCase):
    def test_compiles_contiguous_inclusive_frame_ranges(self):
        timeline = compile_timeline(SAMPLE)
        shots = [shot for scene in timeline["scenes"] for shot in scene["shots"]]
        self.assertEqual([(s["frame_start"], s["frame_end"]) for s in shots],
                         [(1, 96), (97, 168), (169, 288)])
        self.assertEqual(timeline["total_frames"], 288)
        self.assertEqual(timeline["duration_seconds"], 12.0)

    def test_keeps_character_identity_and_dialogue_references(self):
        timeline = compile_timeline(SAMPLE)
        first = timeline["scenes"][0]["shots"][0]
        self.assertEqual([c["id"] for c in first["characters"]], ["raka", "sari", "mimi"])
        self.assertEqual(first["dialogue"][0]["speaker_id"], "raka")

    def test_reveal_shot_adds_the_found_kitten(self):
        timeline = compile_timeline(SAMPLE)
        reveal = timeline["scenes"][1]["shots"][0]
        self.assertEqual(
            [character["id"] for character in reveal["characters"]],
            ["raka", "sari", "mimi", "kiko"],
        )
        self.assertEqual(reveal["dialogue"][0]["speaker_id"], "kiko")

    def test_invalid_manifest_cannot_be_compiled(self):
        story = copy.deepcopy(SAMPLE)
        story["scenes"][0]["shots"][0]["duration_frames"] = 0
        with self.assertRaises(ValueError):
            compile_timeline(story)


if __name__ == "__main__":
    unittest.main()
