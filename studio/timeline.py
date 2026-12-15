"""Compile an episode manifest into a deterministic shot/frame timeline."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from studio.story import validate_story


def compile_timeline(story: dict[str, Any]) -> dict[str, Any]:
    """Return ordered, 1-based inclusive frame ranges for every shot."""
    errors = validate_story(story)
    if errors:
        raise ValueError("Invalid story manifest:\n" + "\n".join(f"- {e}" for e in errors))

    fps = story.get("project", {}).get("fps", 24)
    if isinstance(fps, bool) or not isinstance(fps, int) or fps <= 0:
        raise ValueError("project.fps: expected a positive integer")

    characters = {c["id"]: c for c in story["characters"]}
    cursor = 1
    compiled_scenes = []
    for scene_index, scene in enumerate(story["scenes"], start=1):
        compiled_shots = []
        for shot_index, shot in enumerate(scene["shots"], start=1):
            start = cursor
            end = start + shot["duration_frames"] - 1
            compiled_shots.append({
                "id": shot["id"],
                "shot_index": shot_index,
                "frame_start": start,
                "frame_end": end,
                "duration_frames": shot["duration_frames"],
                "time_start_seconds": round((start - 1) / fps, 6),
                "time_end_seconds": round(end / fps, 6),
                "camera": shot["camera"],
                "action": shot["action"],
                "characters": [
                    {"id": cid, "name": characters[cid]["name"]}
                    for cid in shot["characters"]
                ],
                "dialogue": shot.get("dialogue", []),
            })
            cursor = end + 1
        compiled_scenes.append({
            "id": scene["id"],
            "scene_index": scene_index,
            "location": scene["location"],
            "summary": scene["summary"],
            "shots": compiled_shots,
        })

    return {
        "timeline_version": 1,
        "project": story["project"],
        "episode": story["episode"],
        "fps": fps,
        "total_frames": cursor - 1,
        "duration_seconds": round((cursor - 1) / fps, 6),
        "characters": story["characters"],
        "scenes": compiled_scenes,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compile a Studio Claymation story timeline")
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--output", type=Path, default=Path("output/story_timeline.json"))
    args = parser.parse_args(argv)
    try:
        story = json.loads(args.manifest.read_text(encoding="utf-8"))
        timeline = compile_timeline(story)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(timeline, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(
        f"COMPILED: {len(timeline['scenes'])} scenes, "
        f"{sum(len(s['shots']) for s in timeline['scenes'])} shots, "
        f"{timeline['total_frames']} frames at {timeline['fps']} fps "
        f"({timeline['duration_seconds']} seconds) -> {args.output}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
