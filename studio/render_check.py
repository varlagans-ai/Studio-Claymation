"""Validate Blender PNG outputs and the MP4 produced from a story timeline."""
from __future__ import annotations

import argparse
import json
import re
import struct
import subprocess
import sys
import zlib
from pathlib import Path
from typing import Any


FRAME_PATTERN = re.compile(r"^frame_(\d+)\.png$")
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
PNG_CHANNELS = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}
PNG_BIT_DEPTHS = {
    0: {1, 2, 4, 8, 16},
    2: {8, 16},
    3: {1, 2, 4, 8},
    4: {8, 16},
    6: {8, 16},
}


def png_dimensions(path: Path) -> tuple[int, int]:
    """Validate PNG chunk CRCs and decompressed pixel payload, then return dimensions."""
    with path.open("rb") as stream:
        if stream.read(8) != PNG_SIGNATURE:
            raise ValueError(f"{path}: invalid PNG signature")

        width = height = bit_depth = color_type = interlace = None
        seen_ihdr = False
        seen_idat = False
        seen_iend = False
        compressed = bytearray()

        while not seen_iend:
            length_bytes = stream.read(4)
            if len(length_bytes) != 4:
                raise ValueError(f"{path}: truncated PNG chunk length")
            length = struct.unpack(">I", length_bytes)[0]
            chunk_type = stream.read(4)
            if len(chunk_type) != 4:
                raise ValueError(f"{path}: truncated PNG chunk type")
            data = stream.read(length)
            crc_bytes = stream.read(4)
            if len(data) != length or len(crc_bytes) != 4:
                raise ValueError(f"{path}: truncated {chunk_type!r} chunk")
            expected_crc = struct.unpack(">I", crc_bytes)[0]
            actual_crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
            if actual_crc != expected_crc:
                raise ValueError(f"{path}: CRC mismatch in {chunk_type.decode('ascii', 'replace')}")

            if not seen_ihdr and chunk_type != b"IHDR":
                raise ValueError(f"{path}: IHDR must be the first PNG chunk")

            if chunk_type == b"IHDR":
                if seen_ihdr or length != 13:
                    raise ValueError(f"{path}: invalid or duplicate IHDR chunk")
                width, height, bit_depth, color_type, compression, filter_method, interlace = struct.unpack(
                    ">IIBBBBB", data
                )
                if width <= 0 or height <= 0:
                    raise ValueError(f"{path}: invalid PNG dimensions {width}x{height}")
                if color_type not in PNG_CHANNELS or bit_depth not in PNG_BIT_DEPTHS[color_type]:
                    raise ValueError(f"{path}: unsupported PNG color type / bit depth")
                if compression != 0 or filter_method != 0 or interlace != 0:
                    raise ValueError(f"{path}: unsupported PNG compression, filter, or interlacing")
                seen_ihdr = True
            elif chunk_type == b"IDAT":
                if not seen_ihdr or seen_iend:
                    raise ValueError(f"{path}: IDAT chunk is out of order")
                seen_idat = True
                compressed.extend(data)
            elif chunk_type == b"IEND":
                if length != 0 or not seen_idat:
                    raise ValueError(f"{path}: invalid IEND or missing image data")
                seen_iend = True

        if stream.read(1):
            raise ValueError(f"{path}: trailing data after IEND")

    try:
        decompressor = zlib.decompressobj()
        pixels = decompressor.decompress(bytes(compressed)) + decompressor.flush()
    except zlib.error as exc:
        raise ValueError(f"{path}: invalid compressed image data: {exc}") from exc
    if not decompressor.eof or decompressor.unused_data:
        raise ValueError(f"{path}: incomplete or trailing compressed image data")

    channels = PNG_CHANNELS[color_type]
    row_bytes = (width * channels * bit_depth + 7) // 8
    expected_bytes = (row_bytes + 1) * height
    if len(pixels) != expected_bytes:
        raise ValueError(
            f"{path}: decompressed pixel payload has {len(pixels)} bytes; expected {expected_bytes}"
        )
    for row in range(height):
        filter_byte = pixels[row * (row_bytes + 1)]
        if filter_byte > 4:
            raise ValueError(f"{path}: invalid PNG row filter {filter_byte} at row {row}")
    return width, height


def validate_frame_sequence(
    output_dir: Path,
    expected_frames: int,
    expected_dimensions: tuple[int, int] = (540, 960),
) -> list[Path]:
    if expected_frames <= 0:
        raise ValueError("expected frame count must be positive")
    found: dict[int, Path] = {}
    for path in output_dir.iterdir():
        match = FRAME_PATTERN.match(path.name)
        if not match:
            continue
        if not path.is_file():
            raise ValueError(f"frame path is not a file: {path}")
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
    for path in paths:
        dimensions = png_dimensions(path)
        if dimensions != expected_dimensions:
            raise ValueError(
                f"{path}: dimensions are {dimensions[0]}x{dimensions[1]}; "
                f"expected {expected_dimensions[0]}x{expected_dimensions[1]}"
            )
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
        dimensions = png_dimensions(path)
        if dimensions != (360, 640):
            raise ValueError(
                f"{path}: preview dimensions are {dimensions[0]}x{dimensions[1]}; expected 360x640"
            )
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
    try:
        payload = json.loads(result.stdout)
        streams = payload.get("streams") or []
        if not streams:
            raise ValueError("MP4 contains no video stream")
        stream = streams[0]
        fps_num, fps_den = map(int, stream["r_frame_rate"].split("/"))
        if fps_den <= 0:
            raise ValueError("MP4 has an invalid frame rate")
        actual_fps = fps_num / fps_den
        if stream.get("codec_name") != "h264":
            raise ValueError(f"unexpected video codec: {stream.get('codec_name')}")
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
    except (KeyError, TypeError, ValueError, ZeroDivisionError) as exc:
        if isinstance(exc, ValueError):
            raise
        raise ValueError(f"ffprobe returned invalid video metadata: {exc}") from exc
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
    parser.add_argument("--frame-width", type=int, default=540)
    parser.add_argument("--frame-height", type=int, default=960)
    args = parser.parse_args(argv)
    try:
        timeline = json.loads(args.timeline.read_text(encoding="utf-8"))
        if args.mode == "preview":
            previews = validate_previews(args.output_dir, timeline)
            print(f"PREVIEWS_VALID: {len(previews)} PNG files")
        else:
            frames = validate_frame_sequence(
                args.output_dir,
                timeline["total_frames"],
                (args.frame_width, args.frame_height),
            )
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
