#!/usr/bin/env python3
"""Fail-fast validation for the separate legacy storyboard-asset schema."""
import json
import math
import pathlib
import sys

SUPPORTED_FORMATS = {"vertical_9_16", "horizontal_16_9", "square_1_1"}
SUPPORTED_SHOTS = {
    "wide", "medium", "medium_two_shot", "close_up", "low_angle", "over_shoulder",
}
SUPPORTED_MOVEMENTS = {"static", "slow_push_in", "slow_pull_out"}


def fail(message):
    raise SystemExit(message)


def main():
    path = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "storyboards/storyboard.example.json")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        fail("Storyboard file not found: " + str(path))
    except json.JSONDecodeError as exc:
        fail(f"Invalid storyboard JSON at line {exc.lineno}: {exc.msg}")

    if not isinstance(data, dict):
        fail("Storyboard root must be an object")
    storyboard_format = data.get("format")
    if not isinstance(storyboard_format, str) or storyboard_format not in SUPPORTED_FORMATS:
        fail("Unsupported or missing storyboard format")

    fps = data.get("fps", 24)
    if isinstance(fps, bool) or not isinstance(fps, int):
        fail("fps must be an integer")
    if fps < 1 or fps > 60:
        fail("fps must be between 1 and 60")

    characters = data.get("characters", [])
    if not isinstance(characters, list) or not characters:
        fail("Storyboard must define at least one character")
    if not all(isinstance(c, dict) for c in characters):
        fail("Character entries must be objects")
    ids = [c.get("id") for c in characters]
    if any(not isinstance(cid, str) or not cid.strip() for cid in ids):
        fail("Character IDs must be non-empty strings")
    if len(ids) != len(set(ids)):
        fail("Character IDs must be unique")

    shots = data.get("shots")
    if not isinstance(shots, list) or not shots:
        fail("Storyboard must contain at least one shot")

    shot_ids = set()
    total_duration = 0.0
    for index, shot in enumerate(shots, 1):
        if not isinstance(shot, dict):
            fail(f"Shot {index} must be an object")
        sid = shot.get("id")
        if not isinstance(sid, str) or not sid.strip():
            fail("Shot IDs must be present and non-empty")
        if sid in shot_ids:
            fail("Shot IDs must be unique")
        shot_ids.add(sid)

        raw_duration = shot.get("duration_seconds", 0)
        if isinstance(raw_duration, bool) or not isinstance(raw_duration, (int, float)):
            fail(f"{sid}: duration_seconds must be numeric")
        duration = float(raw_duration)
        if not math.isfinite(duration) or duration <= 0 or duration > 300:
            fail(f"{sid}: invalid duration_seconds")
        total_duration += duration

        location = shot.get("location")
        if not isinstance(location, str) or not location.strip():
            fail(f"{sid}: location must be a non-empty string")

        camera = shot.get("camera")
        if not isinstance(camera, dict):
            fail(f"{sid}: camera object required")
        camera_shot = camera.get("shot", "wide")
        if not isinstance(camera_shot, str) or camera_shot not in SUPPORTED_SHOTS:
            fail(f"{sid}: unsupported camera shot")
        movement = camera.get("movement", "static")
        if not isinstance(movement, str) or movement not in SUPPORTED_MOVEMENTS:
            fail(f"{sid}: unsupported camera movement")

        actions = shot.get("action", [])
        if not isinstance(actions, list) or not all(isinstance(a, dict) for a in actions):
            fail(f"{sid}: action must be an array of objects")
        for action in actions:
            if action.get("character") not in ids:
                fail(f"{sid}: unknown character {action.get('character')}")
            animation = action.get("animation")
            if not isinstance(animation, str) or not animation.strip():
                fail(f"{sid}: every action needs a non-empty animation name")

    print(
        f"STORYBOARD_VALID shots={len(shots)} characters={len(ids)} "
        f"fps={fps} duration={total_duration:.2f}s"
    )


if __name__ == "__main__":
    main()
