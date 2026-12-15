import json
import struct
import tempfile
import unittest
import zlib
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from studio.render_check import (
    PNG_SIGNATURE,
    png_dimensions,
    validate_frame_sequence,
    validate_previews,
    validate_video,
)
from studio.timeline import compile_timeline


ROOT = Path(__file__).resolve().parents[1]
SAMPLE = json.loads((ROOT / "stories" / "episode_001.json").read_text(encoding="utf-8"))
TIMELINE = compile_timeline(SAMPLE)


def png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    checksum = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", checksum)


def write_minimal_png(path: Path, width: int = 540, height: int = 960) -> None:
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    row = b"\x00" + (b"\x00" * width * 3)
    pixels = row * height
    payload = (
        PNG_SIGNATURE
        + png_chunk(b"IHDR", ihdr)
        + png_chunk(b"IDAT", zlib.compress(pixels))
        + png_chunk(b"IEND", b"")
    )
    path.write_bytes(payload)


class RenderOutputTests(unittest.TestCase):
    def test_png_dimensions_validates_real_png_payload(self):
        with tempfile.TemporaryDirectory() as temp:
            image = Path(temp) / "sample.png"
            write_minimal_png(image, 360, 640)
            self.assertEqual(png_dimensions(image), (360, 640))

    def test_rejects_truncated_png(self):
        with tempfile.TemporaryDirectory() as temp:
            image = Path(temp) / "broken.png"
            image.write_bytes(PNG_SIGNATURE + b"\x00\x00")
            with self.assertRaises(ValueError):
                png_dimensions(image)

    def test_rejects_png_with_bad_chunk_crc(self):
        with tempfile.TemporaryDirectory() as temp:
            image = Path(temp) / "bad_crc.png"
            write_minimal_png(image, 4, 4)
            data = bytearray(image.read_bytes())
            data[29] ^= 0xFF
            image.write_bytes(data)
            with self.assertRaisesRegex(ValueError, "CRC mismatch"):
                png_dimensions(image)

    def test_rejects_incomplete_compressed_pixel_payload(self):
        with tempfile.TemporaryDirectory() as temp:
            image = Path(temp) / "short_pixels.png"
            ihdr = struct.pack(">IIBBBBB", 4, 4, 8, 2, 0, 0, 0)
            short_data = zlib.compress(b"\x00" * 3)
            image.write_bytes(
                PNG_SIGNATURE
                + png_chunk(b"IHDR", ihdr)
                + png_chunk(b"IDAT", short_data)
                + png_chunk(b"IEND", b"")
            )
            with self.assertRaisesRegex(ValueError, "pixel payload"):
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

    def test_frame_dimensions_must_match_expected_output(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            write_minimal_png(folder / "frame_0001.png", 360, 640)
            with self.assertRaisesRegex(ValueError, "expected 540x960"):
                validate_frame_sequence(folder, 1)

    def test_frame_sequence_accepts_configured_working_resolution(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            write_minimal_png(folder / "frame_0001.png", 450, 800)
            result = validate_frame_sequence(folder, 1, (450, 800))
            self.assertEqual(len(result), 1)

    def test_preview_requires_every_story_shot_and_correct_dimensions(self):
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

    def test_video_metadata_must_match_episode_timeline(self):
        with tempfile.TemporaryDirectory() as temp:
            video = Path(temp) / "episode.mp4"
            video.write_bytes(b"not-empty")
            metadata = {
                "streams": [{
                    "codec_name": "h264",
                    "width": 540,
                    "height": 960,
                    "r_frame_rate": "24/1",
                    "nb_read_frames": str(TIMELINE["total_frames"]),
                    "duration": str(TIMELINE["duration_seconds"]),
                }]
            }
            completed = SimpleNamespace(stdout=json.dumps(metadata), stderr="")
            with patch("studio.render_check.subprocess.run", return_value=completed):
                result = validate_video(video, TIMELINE)
            self.assertEqual(result["codec"], "h264")
            self.assertEqual(result["frames"], TIMELINE["total_frames"])
            self.assertEqual(result["fps"], TIMELINE["fps"])

    def test_video_metadata_rejects_missing_frames(self):
        with tempfile.TemporaryDirectory() as temp:
            video = Path(temp) / "episode.mp4"
            video.write_bytes(b"not-empty")
            metadata = {
                "streams": [{
                    "codec_name": "h264",
                    "width": 540,
                    "height": 960,
                    "r_frame_rate": "24/1",
                    "nb_read_frames": "287",
                    "duration": "12.0",
                }]
            }
            completed = SimpleNamespace(stdout=json.dumps(metadata), stderr="")
            with patch("studio.render_check.subprocess.run", return_value=completed):
                with self.assertRaisesRegex(ValueError, "video contains 287 frames"):
                    validate_video(video, TIMELINE)


if __name__ == "__main__":
    unittest.main()
