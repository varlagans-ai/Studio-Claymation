import json
import os
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from tools import prepare_storyboard_models


@contextmanager
def working_directory(path):
    previous = Path.cwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(previous)


class PrepareStoryboardModelsTests(unittest.TestCase):
    def _write_story(self, root, storyboard):
        path = root / "storyboard.json"
        path.write_text(json.dumps(storyboard), encoding="utf-8")
        return path

    def test_builtin_prototypes_are_skipped_without_api_generation(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = self._write_story(root, {
                "shots": [{
                    "characters": [
                        {"id": "hero", "description": "Young man", "prototype": "hero"},
                        {"id": "cat", "description": "Orange cat", "prototype": "orange_tabby"},
                    ]
                }]
            })
            with working_directory(root), \
                 patch.object(prepare_storyboard_models, "generate_model") as generate:
                count = prepare_storyboard_models.prepare_storyboard(
                    str(path), "assets/generated", "test-key"
                )
            self.assertEqual(count, 0)
            generate.assert_not_called()
            saved = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(saved["shots"][0]["characters"][0]["prototype"], "hero")
            self.assertNotIn("model_path", saved["shots"][0]["characters"][0])

    def test_external_character_model_is_generated_and_referenced(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = self._write_story(root, {
                "shots": [
                    {"characters": [{"id": "visitor", "description": "Visitor wearing a green coat"}]},
                    {"characters": [{"id": "visitor", "description": "Visitor wearing a green coat"}]},
                ]
            })

            def fake_generate(prompt, output_path, api_key):
                output_path = Path(output_path)
                output_path.parent.mkdir(parents=True, exist_ok=True)
                output_path.write_bytes(b"glTF" + b"0" * 32)
                return output_path

            with working_directory(root), \
                 patch.object(prepare_storyboard_models, "generate_model", side_effect=fake_generate) as generate:
                count = prepare_storyboard_models.prepare_storyboard(
                    str(path), "assets/generated", "test-key"
                )
            self.assertEqual(count, 1)
            generate.assert_called_once()
            saved = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(
                saved["shots"][0]["characters"][0]["model_path"],
                "assets/generated/visitor.glb",
            )
            self.assertEqual(
                saved["shots"][1]["characters"][0]["model_path"],
                "assets/generated/visitor.glb",
            )

    def test_rejects_conflicting_prototype_across_shots(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = self._write_story(root, {
                "shots": [
                    {"characters": [{"id": "hero", "description": "Young man", "prototype": "hero"}]},
                    {"characters": [{"id": "hero", "description": "Young man", "prototype": "orange_tabby"}]},
                ]
            })
            with working_directory(root):
                with self.assertRaisesRegex(ValueError, "conflicting prototype"):
                    prepare_storyboard_models.prepare_storyboard(
                        str(path), "assets/generated", "test-key"
                    )

    def test_rejects_output_directory_outside_repository(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = self._write_story(root, {"shots": []})
            outside = root.parent / (root.name + "-outside")
            with patch.object(prepare_storyboard_models.Path, "cwd", return_value=root):
                with self.assertRaisesRegex(ValueError, "inside the repository"):
                    prepare_storyboard_models.prepare_storyboard(
                        str(path), str(outside), "test-key"
                    )

    def test_rejects_missing_api_key_before_touching_storyboard(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = self._write_story(root, {"shots": []})
            with self.assertRaisesRegex(RuntimeError, "THREE_WS_API_KEY"):
                prepare_storyboard_models.prepare_storyboard(str(path), "assets/generated", "")


if __name__ == "__main__":
    unittest.main()
