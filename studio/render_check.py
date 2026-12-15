"""Validate Blender image sequences and the MP4 produced from a story timeline."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any


FRAME_PATTERN = re.compile(r"^frame_(\d+)\.png$")
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def png_dimensions(path: Path) -> tuple[int, int]:
    with path.open("rb") as stream:
        header = stream.read(24)
    if len(header) != 24 or header[:8] != PNG_SIGNATURE or header[12:16] != b"IHDR":
        raise ValueError(f"{path}: invalid or truncated PNG header")
    width = int.from_bytes(header[16:20], "big")
    height = int.from_bytes(header[20:24], "big")
    if width <= 0 or height <= 0:
        raise ValueError(f"{path}: invalid PNG dimensions {width}x{height}")
    return width, height


def validate_frame_sequence(output_dir: Path, expected_frames: int) -> list[Path]:
    if expected_frames <= 0:
        raise ValueError("expected frame count must be positive")
    found: dict[int, Path] = {}
    for path in output_dir.iterdir():
        match = FRAME_PATTERN.match(path.name)
        if not match:
            continue
        number = int(match.group(1))
        if number in found:
            raise ValueError(f"duplicate frame number {number}")
        found[number] = path
    expected_numbers = set(range(1, expected_frames + 1))
    actual_numbers = set(found)
    missing = sorted(expected_numbers - actual_numbers)
    extra = sorted(actual_numbers - expected_numbers)
    if missing or extra:
        details = []
        if missing:
            details.append("missing frames: " + ", ".join(map(str, missing[:20])))
        if extra:
            details.append("unexpected frames: " + ", ".join(map(str, extra[:20])))
        raise ValueError("; ".join(details))
    paths = [found[number] for number in range(1, expected_frames + 1)]
    dimensions = {png_dimensions(path) for path in paths}
    if len(dimensions) != 1:
        raise ValueError(f"frame dimensions are inconsistent: {sorted(dimensions)}")
    return paths


def validate_previews(output_dir: Path, timeline: dict[str, Any]) -> list[Path]:
    expected = ["preview.png"]
    for scene in timeline["scenes"]:
        for shot in scene["shots"]:
            safe_id = re.sub(r"[^A-Za-z0-9_-]+", "_", shot["id"])
            expected.append(f"preview_{safe_id}.png")
    missing = [name for name in expected if not (output_dir / name).is_file()]
    if missing:
        raise ValueError("missing preview images: " + ", ".join(missing))
    paths = [output_dir / name for name in expected]
    for path in paths:
        png_dimensions(path)
    return paths


def validate_video(video: Path, timeline: dict[str, Any]) -> dict[str, Any]:
    if not video.is_file() or video.stat().st_size <= 0:
        raise ValueError(f"video file is missing or empty: {video}")
    command = [
        "ffprobe", "-v", "error",
        "-count_frames",
        "-select_streams", "v:0",
        "-show_entries", "stream=codec_name,width,height,r_frame_rate,nb_read_frames,duration",
        "-of", "json",
        str(video),
    ]
    try:
        result = subprocess.run(command, check=True, capture_output=True, text=True)
    except FileNotFoundError as exc:
        raise ValueError("ffprobe is required to validate the rendered MP4") from exc
    except subprocess.CalledProcessError as exc:
        raise ValueError("ffprobe failed: " + exc.stderr.strip()) from exc
    payload = json.loads(result.stdout)
    streams = payload.get("streams") or []
    if not streams:
        raise ValueError("MP4 contains no video stream")
    stream = streams[0]
    fps_num, fps_den = map(int, stream["r_frame_rate"].split("/"))
    actual_fps = fps_num / fps_den
    if int(stream.get("width", 0)) != 540 or int(stream.get("height", 0)) != 960:
        raise ValueError(f"unexpected video dimensions: {stream.get('width')}x{stream.get('height')}")
    if abs(actual_fps - timeline["fps"]) > 0.001:
        raise ValueError(f"video FPS {actual_fps} does not match timeline FPS {timeline['fps']}")
    actual_frames = int(stream.get("nb_read_frames") or stream.get("nb_frames") or 0)
    if actual_frames != timeline["total_frames"]:
        raise ValueError(
            f"video contains {actual_frames} frames; expected {timeline['total_frames']}"
        )
    expected_duration = timeline["total_frames"] / timeline["fps"]
    actual_duration = float(stream.get("duration") or 0)
    if actual_duration and abs(actual_duration - expected_duration) > (1.0 / timeline["fps"]):
        raise ValueError(
            f"video duration {actual_duration:.3f}s does not match expected {expected_duration:.3f}s"
        )
    return {
        "codec": stream.get("codec_name"),
        "width": stream["width"],
        "height": stream["height"],
        "fps": actual_fps,
        "frames": actual_frames,
        "duration_seconds": actual_duration or expected_duration,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check story render outputs")
    parser.add_argument("--timeline", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, default=Path("output"))
    parser.add_argument("--mode", choices=("preview", "full"), required=True)
    parser.add_argument("--video", type=Path, default=Path("output/studio_claymation.mp4"))
    args = parser.parse_args(argv)
    try:
        timeline = json.loads(args.timeline.read_text(encoding="utf-8"))
        if args.mode == "preview":
            previews = validate_previews(args.output_dir, timeline)
            print(f"PREVIEWS_VALID: {len(previews)} PNG files")
        else:
            frames = validate_frame_sequence(args.output_dir, timeline["total_frames"])
            video = validate_video(args.video, timeline)
            print(
                "RENDER_VALID: %s PNG frames; %s"
                % (len(frames), json.dumps(video, ensure_ascii=False))
            )
    except (OSError, ValueError, KeyError, json.JSONDecodeError, subprocess.SubprocessError) as exc:
        print(f"RENDER_INVALID: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
