import json
import tempfile
from pathlib import Path
import struct
import unittest


def valid_glb_bytes():
    payload = b'{"asset":{"version":"2.0"}}'
    payload += b" " * ((-len(payload)) % 4)
    chunk = struct.pack("<I", len(payload)) + b"JSON" + payload
    total_length = 12 + len(chunk)
    return b"glTF" + struct.pack("<II", 2, total_length) + chunk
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

    def test_rejects_unknown_camera_movement(self):
        self.story["shots"][0]["camera"] = {"movement": "orbit"}
        with self.assertRaisesRegex(StoryboardError, "camera.movement"):
            validate_storyboard(self.story)

    def test_rejects_non_string_camera_shot_without_type_error(self):
        self.story["shots"][0]["camera"] = {"shot": {"unsupported": "wide"}}
        with self.assertRaisesRegex(StoryboardError, "camera.shot"):
            validate_storyboard(self.story)

    def test_rejects_non_string_camera_movement_without_type_error(self):
        self.story["shots"][0]["camera"] = {"movement": ["pan"]}
        with self.assertRaisesRegex(StoryboardError, "camera.movement"):
            validate_storyboard(self.story)

    def test_rejects_non_string_aspect_ratio_without_type_error(self):
        self.story["aspect_ratio"] = ["9:16"]
        with self.assertRaisesRegex(StoryboardError, "aspect_ratio"):
            validate_storyboard(self.story)

    def test_rejects_non_string_resolution_aspect_ratio(self):
        with self.assertRaisesRegex(StoryboardError, "Unsupported aspect ratio"):
            blender_resolution({"ratio": "9:16"})

    def test_rejects_unknown_camera_shot(self):
        self.story["shots"][0]["camera"] = {"shot": "drone_flythrough"}
        with self.assertRaisesRegex(StoryboardError, "camera.shot"):
            validate_storyboard(self.story)

    def test_rejects_invalid_camera_target(self):
        self.story["shots"][0]["camera"] = {"target": [0, 1]}
        with self.assertRaisesRegex(StoryboardError, "camera.target"):
            validate_storyboard(self.story)

    def test_rejects_non_finite_duration(self):
        self.story["shots"][0]["duration_seconds"] = float("nan")
        with self.assertRaisesRegex(StoryboardError, "finite"):
            validate_storyboard(self.story)

    def test_rejects_boolean_duration(self):
        self.story["shots"][0]["duration_seconds"] = True
        with self.assertRaisesRegex(StoryboardError, "must be a number"):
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

    def test_preserves_builtin_prototype_and_animation_clip(self):
        story = {
            "title": "Prototype story",
            "shots": [{
                "name": "Hello",
                "location": "Studio",
                "characters": [{
                    "id": "hero", "description": "Young man", "prototype": "hero"
                }],
                "props": [],
                "actions": [{
                    "character_id": "hero",
                    "description": "Looks to the side",
                    "animation_clip": "look_to_cat",
                }],
            }],
        }
        manifest = build_asset_manifest(story)
        self.assertEqual(manifest["schema_version"], 2)
        self.assertEqual(manifest["characters"][0]["prototype"], "hero")
        self.assertEqual(
            manifest["shot_actions"][0]["actions"][0]["animation_clip"],
            "look_to_cat",
        )

    def test_rejects_prototype_and_model_path_together(self):
        story = {
            "title": "Invalid prototype",
            "shots": [{
                "name": "Hello",
                "location": "Studio",
                "characters": [{
                    "id": "hero", "description": "Young man",
                    "prototype": "hero", "model_path": "assets/hero.glb",
                }],
                "props": [],
                "actions": [],
            }],
        }
        with self.assertRaisesRegex(AssetManifestError, "both prototype and model_path"):
            build_asset_manifest(story)


import tempfile
from pathlib import Path
from tools.model_asset_pipeline import (
    ModelAssetError, collect_model_references, resolve_model_file,
    resolve_storyboard_models,
)


class ModelAssetPipelineTests(unittest.TestCase):
    def setUp(self):
        self.story = {"shots": [
            {"characters": [{"id": "hero", "description": "Hero", "model_path": "assets/models/hero.glb"}],
             "props": [{"id": "box", "description": "Box"}]},
            {"characters": [{"id": "hero", "description": "Hero", "model_path": "assets/models/hero.glb"}]}
        ]}

    def test_reuses_same_model_reference_across_shots(self):
        refs = collect_model_references(self.story)
        self.assertEqual(len(refs), 1)
        self.assertEqual(refs[0]["id"], "hero")
        self.assertEqual(refs[0]["used_in_shots"], [1, 2])

    def test_rejects_conflicting_model_paths_for_same_id(self):
        self.story["shots"][1]["characters"][0]["model_path"] = "assets/models/other.glb"
        with self.assertRaises(ModelAssetError):
            collect_model_references(self.story)

    def test_rejects_parent_directory_traversal(self):
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(ModelAssetError):
                resolve_model_file(root, "../outside.glb")

    def test_rejects_unsupported_model_format(self):
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(ModelAssetError):
                resolve_model_file(root, "assets/model.png")

    def test_resolves_existing_project_relative_model(self):
        with tempfile.TemporaryDirectory() as root:
            model = Path(root) / "assets" / "models" / "hero.glb"
            model.parent.mkdir(parents=True)
            model.write_bytes(valid_glb_bytes())
            self.assertEqual(resolve_model_file(root, "assets/models/hero.glb"), model.resolve())
            result = resolve_storyboard_models(self.story, root)
            self.assertEqual(result[0]["resolved_path"], str(model.resolve()))

    def test_missing_model_file_fails_clearly(self):
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaisesRegex(ModelAssetError, "does not exist"):
                resolve_storyboard_models(self.story, root)

    def test_rejects_invalid_glb_header(self):
        with tempfile.TemporaryDirectory() as root:
            model = Path(root) / "broken.glb"
            model.write_bytes(b"not-a-glb-file-with-enough-bytes")
            with self.assertRaisesRegex(ModelAssetError, "invalid GLB header"):
                resolve_model_file(root, "broken.glb")

    def test_rejects_gltf_with_missing_external_buffer(self):
        with tempfile.TemporaryDirectory() as root:
            model = Path(root) / "broken.gltf"
            model.write_text(json.dumps({
                "asset": {"version": "2.0"},
                "buffers": [{"uri": "missing.bin", "byteLength": 64}],
                "meshes": [],
            }), encoding="utf-8")
            with self.assertRaisesRegex(ModelAssetError, "missing or empty"):
                resolve_model_file(root, "broken.gltf")

    def test_accepts_gltf_with_valid_local_resources(self):
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root) / "assets"
            folder.mkdir()
            (folder / "mesh.bin").write_bytes(b"binary-mesh-data")
            (folder / "albedo.png").write_bytes(b"image-data")
            model = folder / "hero.gltf"
            model.write_text(json.dumps({
                "asset": {"version": "2.0"},
                "buffers": [{"uri": "mesh.bin", "byteLength": 16}],
                "images": [{"uri": "albedo.png"}],
            }), encoding="utf-8")
            self.assertEqual(
                resolve_model_file(root, "assets/hero.gltf"),
                model.resolve(),
            )

    def test_rejects_gltf_resource_path_traversal(self):
        with tempfile.TemporaryDirectory() as root:
            model = Path(root) / "broken.gltf"
            model.write_text(json.dumps({
                "asset": {"version": "2.0"},
                "buffers": [{"uri": "../outside.bin", "byteLength": 12}],
            }), encoding="utf-8")
            with self.assertRaisesRegex(ModelAssetError, "unsafe external resource path"):
                resolve_model_file(root, "broken.gltf")

    def test_rejects_glb_with_truncated_chunk_header(self):
        with tempfile.TemporaryDirectory() as root:
            model = Path(root) / "broken.glb"
            chunk = struct.pack("<I", 4)  # chunk type is missing
            total = 12 + len(chunk)
            model.write_bytes(b"glTF" + struct.pack("<II", 2, total) + chunk)
            with self.assertRaisesRegex(ModelAssetError, "truncated GLB chunk header"):
                resolve_model_file(root, "broken.glb")

    def test_accepts_obj_with_local_material_and_texture(self):
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root) / "assets"
            folder.mkdir()
            (folder / "albedo.png").write_bytes(b"texture")
            (folder / "hero.mtl").write_text(
                "newmtl clay\nKd 1 1 1\nmap_Kd -s 1 1 1 albedo.png\n",
                encoding="utf-8",
            )
            obj = folder / "hero.obj"
            obj.write_text(
                "mtllib hero.mtl\n"
                "v 0 0 0\nv 1 0 0\nv 0 1 0\n"
                "f 1 2 3\n",
                encoding="utf-8",
            )
            self.assertEqual(
                resolve_model_file(root, "assets/hero.obj"),
                obj.resolve(),
            )

    def test_rejects_obj_with_missing_material_library(self):
        with tempfile.TemporaryDirectory() as root:
            obj = Path(root) / "broken.obj"
            obj.write_text(
                "mtllib missing.mtl\n"
                "v 0 0 0\nv 1 0 0\nv 0 1 0\n"
                "f 1 2 3\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ModelAssetError, "missing or empty"):
                resolve_model_file(root, "broken.obj")

    def test_rejects_obj_without_faces(self):
        with tempfile.TemporaryDirectory() as root:
            obj = Path(root) / "broken.obj"
            obj.write_text("v 0 0 0\nv 1 0 0\nv 0 1 0\n", encoding="utf-8")
            with self.assertRaisesRegex(ModelAssetError, "vertices and faces"):
                resolve_model_file(root, "broken.obj")

    def test_rejects_obj_face_with_out_of_range_vertex_index(self):
        with tempfile.TemporaryDirectory() as root:
            obj = Path(root) / "broken.obj"
            obj.write_text(
                "v 0 0 0\\nv 1 0 0\\nv 0 1 0\\nf 1 2 4\\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ModelAssetError, "references outside"):
                resolve_model_file(root, "broken.obj")

    def test_rejects_obj_non_finite_vertex_coordinate(self):
        with tempfile.TemporaryDirectory() as root:
            obj = Path(root) / "broken.obj"
            obj.write_text(
                "v 0 0 0\\nv 1 0 0\\nv nan 1 0\\nf 1 2 3\\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ModelAssetError, "must be finite"):
                resolve_model_file(root, "broken.obj")

    def test_accepts_fbx_binary_header(self):
        with tempfile.TemporaryDirectory() as root:
            model = Path(root) / "hero.fbx"
            model.write_bytes(b"Kaydara FBX Binary  \x00\x1a\x00" + b"0" * 32)
            self.assertEqual(resolve_model_file(root, "hero.fbx"), model.resolve())

    def test_rejects_invalid_fbx_header(self):
        with tempfile.TemporaryDirectory() as root:
            model = Path(root) / "broken.fbx"
            model.write_bytes(b"This is not an FBX container" + b"0" * 8)
            with self.assertRaisesRegex(ModelAssetError, "invalid FBX header"):
                resolve_model_file(root, "broken.fbx")

    def test_normalizes_transform_defaults_and_custom_values(self):
        refs = collect_model_references(self.story)
        self.assertEqual(refs[0]["transform"]["location"], [0.0, 0.0, 0.0])
        custom_transform = {
            "location": [1, 2, 3], "rotation_degrees": [0, 90, 0], "scale": [2, 2, 2]
        }
        self.story["shots"][0]["characters"][0]["transform"] = custom_transform
        self.story["shots"][1]["characters"][0]["transform"] = custom_transform
        refs = collect_model_references(self.story)
        self.assertEqual(refs[0]["transform"]["rotation_degrees"], [0.0, 90.0, 0.0])

    def test_rejects_invalid_transform_dimensions(self):
        self.story["shots"][0]["characters"][0]["transform"] = {"location": [1, 2]}
        with self.assertRaisesRegex(ModelAssetError, "3 numbers"):
            collect_model_references(self.story)

    def test_rejects_non_finite_transform_values(self):
        self.story["shots"][0]["characters"][0]["transform"] = {
            "location": [1, float("nan"), 3]
        }
        with self.assertRaisesRegex(ModelAssetError, "must be finite"):
            collect_model_references(self.story)

    def test_rejects_boolean_transform_values(self):
        self.story["shots"][0]["characters"][0]["transform"] = {
            "location": [True, 0, 0]
        }
        with self.assertRaisesRegex(ModelAssetError, "must contain numbers"):
            collect_model_references(self.story)

    def test_rejects_non_positive_scale_values(self):
        self.story["shots"][0]["characters"][0]["transform"] = {
            "scale": [1, 0, 1]
        }
        with self.assertRaisesRegex(ModelAssetError, "scale values must be positive"):
            collect_model_references(self.story)

    def test_rejects_conflicting_transforms_for_reused_id(self):
        self.story["shots"][1]["characters"][0]["transform"] = {"location": [1, 0, 0]}
        with self.assertRaisesRegex(ModelAssetError, "conflicting transforms"):
            collect_model_references(self.story)


from unittest.mock import patch
from tools import threews_generator


class ThreeWSGeneratorTests(unittest.TestCase):
    def test_rejects_empty_prompt(self):
        with self.assertRaisesRegex(threews_generator.ThreeWSGenerationError, "tidak boleh kosong"):
            threews_generator.validate_prompt("  ")

    def test_rejects_prompt_over_limit(self):
        with self.assertRaisesRegex(threews_generator.ThreeWSGenerationError, "maksimal 1000"):
            threews_generator.validate_prompt("x" * 1001)

    def test_requires_free_account_key(self):
        with self.assertRaisesRegex(threews_generator.ThreeWSGenerationError, "THREE_WS_API_KEY"):
            threews_generator.generate_model("clay teapot", "unused.glb", "")

    def test_calls_forge_free_then_collects_job(self):
        with patch.object(threews_generator, "call_tool", return_value={"status": "pending", "jobId": "job-1"}) as call, \
             patch.object(threews_generator, "collect_job", return_value={"glbUrl": "https://three.ws/cdn/model.glb"}) as collect, \
             patch.object(threews_generator, "_download_glb", return_value=Path("model.glb")) as download:
            result = threews_generator.generate_model("a clay teapot", "model.glb", "test-key")
        self.assertEqual(result, Path("model.glb"))
        self.assertEqual(call.call_args.args[0], "forge_free")
        collect.assert_called_once()
        download.assert_called_once_with("https://three.ws/cdn/model.glb", "model.glb")


if __name__ == "__main__":
    unittest.main()
