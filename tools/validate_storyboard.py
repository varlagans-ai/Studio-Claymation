#!/usr/bin/env python3
"""Fail-fast validation for declarative Studio Claymation storyboard JSON."""
import json, pathlib, sys
path = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "storyboards/storyboard.example.json")
data = json.loads(path.read_text(encoding="utf-8"))
if data.get("format") not in {"vertical_9_16", "horizontal_16_9", "square_1_1"}:
    raise SystemExit("Unsupported or missing storyboard format")
fps = int(data.get("fps", 24))
if fps < 1 or fps > 60: raise SystemExit("fps must be between 1 and 60")
characters = data.get("characters", [])
ids = [c.get("id") for c in characters]
if not ids or len(ids) != len(set(ids)): raise SystemExit("Character IDs must be present and unique")
if not data.get("shots"): raise SystemExit("Storyboard must contain at least one shot")
shot_ids = set()
for index, shot in enumerate(data["shots"], 1):
    sid = shot.get("id")
    if not sid or sid in shot_ids: raise SystemExit("Shot IDs must be present and unique")
    shot_ids.add(sid)
    duration = float(shot.get("duration_seconds", 0))
    if duration <= 0 or duration > 300: raise SystemExit(f"{sid}: invalid duration_seconds")
    if not isinstance(shot.get("camera"), dict): raise SystemExit(f"{sid}: camera object required")
    for action in shot.get("action", []):
        if action.get("character") not in ids:
            raise SystemExit(f"{sid}: unknown character {action.get('character')}")
        if not action.get("animation"):
            raise SystemExit(f"{sid}: every action needs an animation name")
print(f"STORYBOARD_VALID shots={len(data['shots'])} characters={len(ids)} fps={fps} duration={sum(float(s['duration_seconds']) for s in data['shots']):.2f}s")
