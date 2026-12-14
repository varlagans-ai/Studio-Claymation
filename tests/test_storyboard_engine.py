import unittest
from tools.storyboard_engine import StoryboardError, compile_timeline, validate_storyboard, blender_resolution

class StoryboardEngineTests(unittest.TestCase):
    def setUp(self):
        self.story = {"title":"Test story","fps":24,"aspect_ratio":"9:16","shots":[
            {"duration_seconds":2,"location":"Street","characters":[{"id":"a","description":"A person"}]},
            {"duration_seconds":1.5,"location":"Shop","characters":[{"id":"b","description":"Another person"}]}
        ]}

    def test_compiles_sequential_frame_ranges(self):
        result = compile_timeline(self.story)
        self.assertEqual(result["frame_end"], 84)
        self.assertEqual((result["shots"][0]["start_frame"], result["shots"][0]["end_frame"]), (1,48))
        self.assertEqual((result["shots"][1]["start_frame"], result["shots"][1]["end_frame"]), (49,84))

    def test_supports_multiple_aspect_ratios(self):
        self.assertEqual(blender_resolution("9:16"), (540,960))
        self.assertEqual(blender_resolution("16:9"), (960,540))

    def test_rejects_missing_character_description(self):
        self.story["shots"][0]["characters"][0]["description"] = ""
        with self.assertRaises(StoryboardError):
            validate_storyboard(self.story)

    def test_rejects_empty_shots(self):
        self.story["shots"] = []
        with self.assertRaises(StoryboardError):
            validate_storyboard(self.story)

if __name__ == "__main__":
    unittest.main()
