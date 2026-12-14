import json
import tempfile
import unittest
from pathlib import Path

from tools.validate_production_readiness import validate


class ProductionReadinessTests(unittest.TestCase):
    def test_text_only_storyboard_is_not_production_ready(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            storyboard = {
                "shots": [{
                    "characters": [{"id": "hero", "description": "clay character"}],
                    "props": [],
                    "actions": [{"character_id": "hero", "description": "walks forward"}],
                }]
            }
            path = root / "storyboard.json"
            path.write_text(json.dumps(storyboard), encoding="utf-8")
            errors = validate(str(path), root)
            self.assertTrue(any("missing model_path" in error for error in errors))
            self.assertTrue(any("animation_clip" in error for error in errors))

    def test_valid_assets_and_clip_binding_pass_the_gate(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            model = root / "assets" / "hero.glb"
            model.parent.mkdir(parents=True)
            model.write_bytes(b"glTF" + b"0" * 32)
            storyboard = {
                "shots": [{
                    "characters": [{"id": "hero", "model_path": "assets/hero.glb"}],
                    "props": [],
                    "actions": [{
                        "character_id": "hero",
                        "description": "walks forward",
                        "animation_clip": "Walk",
                    }],
                }]
            }
            path = root / "storyboard.json"
            path.write_text(json.dumps(storyboard), encoding="utf-8")
            self.assertEqual(validate(str(path), root), [])

    def test_path_traversal_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            storyboard = {
                "shots": [{
                    "characters": [{"id": "hero", "model_path": "../outside.glb"}],
                    "props": [],
                    "actions": [],
                }]
            }
            path = root / "storyboard.json"
            path.write_text(json.dumps(storyboard), encoding="utf-8")
            errors = validate(str(path), root)
            self.assertTrue(any("stay inside" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
