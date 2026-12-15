import json
import struct
import tempfile
import unittest
from pathlib import Path

from tools.validate_production_readiness import validate


def valid_glb_bytes():
    payload = b'{"asset":{"version":"2.0"}}'
    payload += b" " * ((-len(payload)) % 4)
    chunk = struct.pack("<I", len(payload)) + b"JSON" + payload
    total_length = 12 + len(chunk)
    return b"glTF" + struct.pack("<II", 2, total_length) + chunk


class ProductionReadinessTests(unittest.TestCase):
    def test_empty_scene_is_not_production_ready(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = root / "storyboard.json"
            path.write_text(json.dumps({"shots": [{"characters": [], "props": [], "actions": []}]}), encoding="utf-8")
            errors = validate(str(path), root)
            self.assertTrue(any("No character or prop assets" in error for error in errors))

    def test_unbuilt_location_is_not_production_ready(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            storyboard = {
                "shots": [{
                    "location": "A snowy mountain village",
                    "characters": [
                        {"id": "hero", "description": "Young man", "prototype": "hero"}
                    ],
                    "props": [],
                    "actions": [{
                        "character_id": "hero",
                        "description": "Looks around",
                        "animation_clip": "head_nod",
                    }],
                }]
            }
            path = root / "storyboard.json"
            path.write_text(json.dumps(storyboard), encoding="utf-8")
            errors = validate(str(path), root)
            self.assertTrue(any("is not built by the current scene" in error for error in errors))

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
            model.write_bytes(valid_glb_bytes())
            storyboard = {
                "shots": [{
                    "location": "Sudut studio miniatur yang hangat dengan dinding plester dan lantai kayu",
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

    def test_builtin_hero_and_cat_prototypes_are_production_ready(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            storyboard = {
                "shots": [{
                    "location": "Sudut studio miniatur yang hangat dengan dinding plester dan lantai kayu",
                    "characters": [
                        {"id": "hero", "description": "Young man in black hoodie", "prototype": "hero"},
                        {"id": "cat", "description": "Chubby orange tabby", "prototype": "orange_tabby"},
                    ],
                    "props": [],
                    "actions": [
                        {"character_id": "hero", "description": "Looks at the cat", "animation_clip": "look_to_cat"},
                        {"character_id": "cat", "description": "Swishes its tail", "animation_clip": "cat_tail_sway"},
                    ],
                }]
            }
            path = root / "storyboard.json"
            path.write_text(json.dumps(storyboard), encoding="utf-8")
            self.assertEqual(validate(str(path), root), [])

    def test_one_builtin_prototype_cannot_represent_two_character_ids(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            storyboard = {
                "shots": [{
                    "characters": [
                        {"id": "hero_a", "description": "Person A", "prototype": "hero"},
                        {"id": "hero_b", "description": "Person B", "prototype": "hero"},
                    ],
                    "props": [],
                    "actions": [
                        {"character_id": "hero_a", "description": "Idle", "animation_clip": "idle_breathe"},
                        {"character_id": "hero_b", "description": "Looks around", "animation_clip": "look_to_cat"},
                    ],
                }]
            }
            path = root / "storyboard.json"
            path.write_text(json.dumps(storyboard), encoding="utf-8")
            errors = validate(str(path), root)
            self.assertTrue(any("multiple character IDs" in error for error in errors))

    def test_invalid_glb_container_is_not_production_ready(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            model = root / "assets" / "hero.glb"
            model.parent.mkdir(parents=True)
            model.write_bytes(b"this-is-not-a-valid-glb-container")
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
            errors = validate(str(path), root)
            self.assertTrue(any("invalid GLB header" in error for error in errors), errors)

    def test_empty_model_path_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            storyboard = {
                "shots": [{
                    "characters": [{"id": "hero", "description": "Person", "model_path": "  "}],
                    "props": [],
                    "actions": [],
                }]
            }
            path = root / "storyboard.json"
            path.write_text(json.dumps(storyboard), encoding="utf-8")
            errors = validate(str(path), root)
            self.assertTrue(any("model_path must be a non-empty string" in error for error in errors))

    def test_prototype_rejects_unknown_motion(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            storyboard = {
                "shots": [{
                    "characters": [{"id": "hero", "description": "Young man", "prototype": "hero"}],
                    "props": [],
                    "actions": [{"character_id": "hero", "description": "Flies", "animation_clip": "fly"}],
                }]
            }
            path = root / "storyboard.json"
            path.write_text(json.dumps(storyboard), encoding="utf-8")
            errors = validate(str(path), root)
            self.assertTrue(any("unsupported for prototype" in error for error in errors))

    def test_prototype_and_model_path_cannot_be_combined(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            model = root / "hero.glb"
            model.write_bytes(valid_glb_bytes())
            storyboard = {
                "shots": [{
                    "characters": [{
                        "id": "hero", "description": "Young man", "prototype": "hero",
                        "model_path": "hero.glb",
                    }],
                    "props": [],
                    "actions": [{"character_id": "hero", "description": "Idle", "animation_clip": "idle_breathe"}],
                }]
            }
            path = root / "storyboard.json"
            path.write_text(json.dumps(storyboard), encoding="utf-8")
            errors = validate(str(path), root)
            self.assertTrue(any("either a built-in prototype" in error for error in errors))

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
