"""Storyboard data layer for Studio Claymation.

This module is deliberately independent of bpy so story input can be validated
in CI before Blender is launched. It does not pretend to generate finished
character meshes; it compiles a general storyboard into a deterministic timeline.
"""
from __future__ import annotations
import json
from pathlib import Path

class StoryboardError(ValueError):
    pass

def load_storyboard(path):
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise StoryboardError(f"Storyboard file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise StoryboardError(f"Invalid storyboard JSON at line {exc.lineno}: {exc.msg}") from exc
    validate_storyboard(data)
    return data

def validate_storyboard(data):
    if not isinstance(data, dict):
        raise StoryboardError("Storyboard root must be an object")
    if not isinstance(data.get("title"), str) or not data["title"].strip():
        raise StoryboardError("title must be a non-empty string")
    fps = data.get("fps", 24)
    if not isinstance(fps, int) or fps < 1 or fps > 120:
        raise StoryboardError("fps must be an integer between 1 and 120")
    aspect = data.get("aspect_ratio", "9:16")
    if aspect not in ("9:16", "16:9", "1:1", "4:5"):
        raise StoryboardError("aspect_ratio must be 9:16, 16:9, 1:1, or 4:5")
    shots = data.get("shots")
    if not isinstance(shots, list) or not shots:
        raise StoryboardError("shots must be a non-empty array")
    for index, shot in enumerate(shots, 1):
        prefix = f"shots[{index}]"
        if not isinstance(shot, dict):
            raise StoryboardError(f"{prefix} must be an object")
        if not isinstance(shot.get("duration_seconds"), (int, float)) or shot["duration_seconds"] <= 0:
            raise StoryboardError(f"{prefix}.duration_seconds must be positive")
        if not isinstance(shot.get("location"), str) or not shot["location"].strip():
            raise StoryboardError(f"{prefix}.location must describe the setting")
        for field in ("characters", "props", "actions"):
            if field in shot and (not isinstance(shot[field], list) or not all(isinstance(x, dict) for x in shot[field])):
                raise StoryboardError(f"{prefix}.{field} must be an array of objects")
        for ci, character in enumerate(shot.get("characters", []), 1):
            if not isinstance(character.get("id"), str) or not character["id"].strip():
                raise StoryboardError(f"{prefix}.characters[{ci}].id is required")
            if not isinstance(character.get("description"), str) or not character["description"].strip():
                raise StoryboardError(f"{prefix}.characters[{ci}].description is required")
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
    return {"fps": fps, "frame_start": 1, "frame_end": cursor - 1,
            "aspect_ratio": data.get("aspect_ratio", "9:16"), "shots": compiled}

def blender_resolution(aspect_ratio, long_edge=960):
    ratios = {"9:16": (9, 16), "16:9": (16, 9), "1:1": (1, 1), "4:5": (4, 5)}
    w, h = ratios[aspect_ratio]
    if w <= h:
        return round(long_edge * w / h), long_edge
    return long_edge, round(long_edge * h / w)
