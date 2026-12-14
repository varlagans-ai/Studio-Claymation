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

from tools.asset_manifest import AssetManifestError, build_asset_manifest


class AssetManifestTests(unittest.TestCase):
    def setUp(self):
        self.story = {
            "title": "Delivery story",
            "shots": [
                {
                    "name": "Arrival",
                    "location": "Front street",
                    "characters": [{"id": "courier", "description": "Courier in orange jacket"}],
                    "props": [{"id": "bike", "description": "Small delivery motorcycle"}],
                    "actions": [{"character_id": "courier", "description": "Stops the motorcycle"}],
                },
                {
                    "name": "Handover",
                    "location": "Front street",
                    "characters": [{"id": "courier", "description": "Courier in orange jacket"},
                                   {"id": "customer", "description": "Customer in blue shirt"}],
                    "props": [{"id": "parcel", "description": "Small cardboard parcel"}],
                    "actions": [{"character_id": "customer", "description": "Accepts the parcel"}],
                },
            ],
        }

    def test_reuses_character_and_location_across_shots(self):
        manifest = build_asset_manifest(self.story)
        self.assertEqual([x["id"] for x in manifest["characters"]], ["courier", "customer"])
        self.assertEqual(manifest["characters"][0]["used_in_shots"], [1, 2])
        self.assertEqual(manifest["locations"][0]["used_in_shots"], [1, 2])

    def test_preserves_props_and_shot_actions(self):
        manifest = build_asset_manifest(self.story)
        self.assertEqual([x["id"] for x in manifest["props"]], ["bike", "parcel"])
        self.assertEqual(manifest["shot_actions"][1]["actions"][0]["character_id"], "customer")

    def test_rejects_conflicting_description_for_same_id(self):
        self.story["shots"][1]["characters"][0]["description"] = "Different courier"
        with self.assertRaises(AssetManifestError):
            build_asset_manifest(self.story)

    def test_rejects_action_for_character_not_in_shot(self):
        self.story["shots"][0]["actions"][0]["character_id"] = "missing"
        with self.assertRaises(AssetManifestError):
            build_asset_manifest(self.story)

    def test_rejects_missing_prop_description(self):
        self.story["shots"][0]["props"][0]["description"] = ""
        with self.assertRaises(AssetManifestError):
            build_asset_manifest(self.story)

if __name__ == "__main__":
    unittest.main()
