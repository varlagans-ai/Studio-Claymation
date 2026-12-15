"""Storyboard data layer for Studio Claymation.

This module is independent of bpy so malformed storyboards fail before Blender
starts rendering. It compiles deterministic frame ranges and validates camera
instructions that the renderer knows how to execute.
"""
from __future__ import annotations

import json
import math
from pathlib import Path


class StoryboardError(ValueError):
    pass


SUPPORTED_ASPECT_RATIOS = {"9:16", "16:9", "1:1", "4:5"}
SUPPORTED_CAMERA_SHOTS = {
    "wide", "establishing", "medium", "medium_two_shot",
    "close_up", "closeup", "over_shoulder", "low_angle",
}
SUPPORTED_CAMERA_MOVEMENTS = {"static", "slow_push_in", "slow_pull_out"}


def _finite_number(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise StoryboardError(f"{label} must be a number")
    if not math.isfinite(float(value)):
        raise StoryboardError(f"{label} must be finite")
    return float(value)


def load_storyboard(path):
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise StoryboardError(f"Storyboard file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise StoryboardError(
            f"Invalid storyboard JSON at line {exc.lineno}: {exc.msg}"
        ) from exc
    validate_storyboard(data)
    return data


def validate_storyboard(data):
    if not isinstance(data, dict):
        raise StoryboardError("Storyboard root must be an object")
    if not isinstance(data.get("title"), str) or not data["title"].strip():
        raise StoryboardError("title must be a non-empty string")

    fps = data.get("fps", 24)
    if isinstance(fps, bool) or not isinstance(fps, int) or fps < 1 or fps > 120:
        raise StoryboardError("fps must be an integer between 1 and 120")

    aspect = data.get("aspect_ratio", "9:16")
    if not isinstance(aspect, str) or aspect not in SUPPORTED_ASPECT_RATIOS:
        raise StoryboardError(
            "aspect_ratio must be one of " + ", ".join(sorted(SUPPORTED_ASPECT_RATIOS))
        )

    shots = data.get("shots")
    if not isinstance(shots, list) or not shots:
        raise StoryboardError("shots must be a non-empty array")

    for index, shot in enumerate(shots, 1):
        prefix = f"shots[{index}]"
        if not isinstance(shot, dict):
            raise StoryboardError(f"{prefix} must be an object")

        duration = _finite_number(shot.get("duration_seconds"), f"{prefix}.duration_seconds")
        if duration <= 0 or duration > 300:
            raise StoryboardError(f"{prefix}.duration_seconds must be > 0 and <= 300")

        if not isinstance(shot.get("location"), str) or not shot["location"].strip():
            raise StoryboardError(f"{prefix}.location must describe the setting")

        for field in ("characters", "props", "actions"):
            if field in shot and (
                not isinstance(shot[field], list)
                or not all(isinstance(item, dict) for item in shot[field])
            ):
                raise StoryboardError(f"{prefix}.{field} must be an array of objects")

        for ci, character in enumerate(shot.get("characters", []), 1):
            if not isinstance(character.get("id"), str) or not character["id"].strip():
                raise StoryboardError(f"{prefix}.characters[{ci}].id is required")
            if (
                not isinstance(character.get("description"), str)
                or not character["description"].strip()
            ):
                raise StoryboardError(f"{prefix}.characters[{ci}].description is required")

        camera = shot.get("camera", {})
        if not isinstance(camera, dict):
            raise StoryboardError(f"{prefix}.camera must be an object")
        camera_shot = camera.get("shot", "wide")
        if not isinstance(camera_shot, str) or camera_shot not in SUPPORTED_CAMERA_SHOTS:
            raise StoryboardError(
                f"{prefix}.camera.shot {camera_shot!r} is unsupported; "
                f"available={sorted(SUPPORTED_CAMERA_SHOTS)}"
            )
        movement = camera.get("movement", "static")
        if not isinstance(movement, str) or movement not in SUPPORTED_CAMERA_MOVEMENTS:
            raise StoryboardError(
                f"{prefix}.camera.movement {movement!r} is unsupported; "
                f"available={sorted(SUPPORTED_CAMERA_MOVEMENTS)}"
            )
        if "target" in camera:
            target = camera["target"]
            if not isinstance(target, (list, tuple)) or len(target) != 3:
                raise StoryboardError(f"{prefix}.camera.target must contain 3 numbers")
            for axis, value in enumerate(target):
                _finite_number(value, f"{prefix}.camera.target[{axis}]")
        if "ortho_scale" in camera:
            scale = _finite_number(camera["ortho_scale"], f"{prefix}.camera.ortho_scale")
            if scale <= 0:
                raise StoryboardError(f"{prefix}.camera.ortho_scale must be positive")

    return True


def compile_timeline(data):
    validate_storyboard(data)
    fps = data.get("fps", 24)
    cursor = 1
    compiled = []
    for index, shot in enumerate(data["shots"], 1):
        frames = max(1, round(shot["duration_seconds"] * fps))
        end = cursor + frames - 1
        compiled.append({
            "shot_index": index,
            "name": shot.get("name", f"Shot {index}"),
            "start_frame": cursor,
            "end_frame": end,
            "frame_count": frames,
            "location": shot["location"],
            "characters": shot.get("characters", []),
            "props": shot.get("props", []),
            "actions": shot.get("actions", []),
            "camera": shot.get("camera", {}),
        })
        cursor = end + 1
    return {
        "fps": fps,
        "frame_start": 1,
        "frame_end": cursor - 1,
        "aspect_ratio": data.get("aspect_ratio", "9:16"),
        "shots": compiled,
    }


def blender_resolution(aspect_ratio, long_edge=960):
    ratios = {"9:16": (9, 16), "16:9": (16, 9), "1:1": (1, 1), "4:5": (4, 5)}
    if not isinstance(aspect_ratio, str) or aspect_ratio not in ratios:
        raise StoryboardError(f"Unsupported aspect ratio: {aspect_ratio!r}")
    if isinstance(long_edge, bool) or not isinstance(long_edge, int) or long_edge < 64:
        raise StoryboardError("long_edge must be an integer of at least 64")
    w, h = ratios[aspect_ratio]
    if w <= h:
        return round(long_edge * w / h), long_edge
    return long_edge, round(long_edge * h / w)
