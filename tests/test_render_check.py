import json
import struct
import tempfile
import unittest
from pathlib import Path

from studio.render_check import (
    PNG_SIGNATURE,
    png_dimensions,
    validate_frame_sequence,
    validate_previews,
)
from studio.timeline import compile_timeline


ROOT = Path(__file__).resolve().parents[1]
SAMPLE = json.loads((ROOT / "stories" / "episode_001.json").read_text(encoding="utf-8"))
TIMELINE = compile_timeline(SAMPLE)


def write_minimal_png(path: Path, width: int = 540, height: int = 960) -> None:
    header = PNG_SIGNATURE + struct.pack(">I", 13) + b"IHDR"
    header += struct.pack(">II", width, height)
    path.write_bytes(header)


class RenderOutputTests(unittest.TestCase):
    def test_png_dimensions_reads_ihdr(self):
        with tempfile.TemporaryDirectory() as temp:
            image = Path(temp) / "sample.png"
            write_minimal_png(image, 360, 640)
            self.assertEqual(png_dimensions(image), (360, 640))

    def test_rejects_truncated_png(self):
        with tempfile.TemporaryDirectory() as temp:
            image = Path(temp) / "broken.png"
            image.write_bytes(PNG_SIGNATURE)
            with self.assertRaises(ValueError):
                png_dimensions(image)

    def test_frame_sequence_must_be_contiguous_and_complete(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            for number in range(1, 4):
                write_minimal_png(folder / f"frame_{number:04d}.png")
            result = validate_frame_sequence(folder, 3)
            self.assertEqual(len(result), 3)
            (folder / "frame_0002.png").unlink()
            with self.assertRaisesRegex(ValueError, "missing frames: 2"):
                validate_frame_sequence(folder, 3)

    def test_frame_dimensions_must_match(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            write_minimal_png(folder / "frame_0001.png", 540, 960)
            write_minimal_png(folder / "frame_0002.png", 360, 640)
            with self.assertRaisesRegex(ValueError, "dimensions are inconsistent"):
                validate_frame_sequence(folder, 2)

    def test_preview_requires_every_story_shot(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            write_minimal_png(folder / "preview.png", 360, 640)
            for scene in TIMELINE["scenes"]:
                for shot in scene["shots"]:
                    write_minimal_png(folder / f"preview_{shot['id']}.png", 360, 640)
            result = validate_previews(folder, TIMELINE)
            self.assertEqual(len(result), 1 + sum(len(s["shots"]) for s in TIMELINE["scenes"]))
            (folder / "preview_shot-002.png").unlink()
            with self.assertRaisesRegex(ValueError, "preview_shot-002.png"):
                validate_previews(folder, TIMELINE)


if __name__ == "__main__":
    unittest.main()
