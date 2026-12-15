"""Validate Studio Claymation episode manifests without third-party dependencies.

The manifest is the source of truth for story structure. Character IDs are stable
across scenes and shots; any number of characters and scenes may be declared.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _is_nonempty_string(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def validate_story(story: Any) -> list[str]:
    """Return all structural errors found in an episode manifest."""
    errors: list[str] = []
    if not isinstance(story, dict):
        return ["root: expected a JSON object"]

    if type(story.get("schema_version")) is not int or story.get("schema_version") != 1:
        errors.append("schema_version: expected integer 1")

    project = story.get("project")
    if not isinstance(project, dict):
        errors.append("project: expected an object")
    elif not _is_nonempty_string(project.get("title")):
        errors.append("project.title: expected a non-empty string")

    episode = story.get("episode")
    if not isinstance(episode, dict):
        errors.append("episode: expected an object")
    else:
        for field in ("id", "title"):
            if not _is_nonempty_string(episode.get(field)):
                errors.append(f"episode.{field}: expected a non-empty string")

    characters = story.get("characters")
    character_ids: set[str] = set()
    if not isinstance(characters, list) or not characters:
        errors.append("characters: expected a non-empty array")
        characters = []
    for index, character in enumerate(characters):
        prefix = f"characters[{index}]"
        if not isinstance(character, dict):
            errors.append(f"{prefix}: expected an object")
            continue
        cid = character.get("id")
        if not _is_nonempty_string(cid):
            errors.append(f"{prefix}.id: expected a non-empty string")
        elif cid in character_ids:
            errors.append(f"{prefix}.id: duplicate character id {cid!r}")
        else:
            character_ids.add(cid)
        for field in ("name", "visual_profile"):
            if not _is_nonempty_string(character.get(field)):
                errors.append(f"{prefix}.{field}: expected a non-empty string")

    scenes = story.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        errors.append("scenes: expected a non-empty array")
        scenes = []

    scene_ids: set[str] = set()
    shot_ids: set[str] = set()
    for si, scene in enumerate(scenes):
        sp = f"scenes[{si}]"
        if not isinstance(scene, dict):
            errors.append(f"{sp}: expected an object")
            continue
        sid = scene.get("id")
        if not _is_nonempty_string(sid):
            errors.append(f"{sp}.id: expected a non-empty string")
        elif sid in scene_ids:
            errors.append(f"{sp}.id: duplicate scene id {sid!r}")
        else:
            scene_ids.add(sid)
        for field in ("location", "summary"):
            if not _is_nonempty_string(scene.get(field)):
                errors.append(f"{sp}.{field}: expected a non-empty string")

        shots = scene.get("shots")
        if not isinstance(shots, list) or not shots:
            errors.append(f"{sp}.shots: expected a non-empty array")
            continue
        for qi, shot in enumerate(shots):
            qp = f"{sp}.shots[{qi}]"
            if not isinstance(shot, dict):
                errors.append(f"{qp}: expected an object")
                continue
            qid = shot.get("id")
            if not _is_nonempty_string(qid):
                errors.append(f"{qp}.id: expected a non-empty string")
            elif qid in shot_ids:
                errors.append(f"{qp}.id: duplicate shot id {qid!r}")
            else:
                shot_ids.add(qid)
            frames = shot.get("duration_frames")
            if isinstance(frames, bool) or not isinstance(frames, int) or frames <= 0:
                errors.append(f"{qp}.duration_frames: expected a positive integer")
            for field in ("action", "camera"):
                if not _is_nonempty_string(shot.get(field)):
                    errors.append(f"{qp}.{field}: expected a non-empty string")

            participants = shot.get("characters")
            if not isinstance(participants, list):
                errors.append(f"{qp}.characters: expected an array of character ids")
                participants = []
            participant_ids: set[str] = set()
            for cid in participants:
                if not _is_nonempty_string(cid):
                    errors.append(f"{qp}.characters: ids must be non-empty strings")
                elif cid not in character_ids:
                    errors.append(f"{qp}.characters: unknown character id {cid!r}")
                elif cid in participant_ids:
                    errors.append(f"{qp}.characters: duplicate participant {cid!r}")
                participant_ids.add(cid)

            dialogue = shot.get("dialogue", [])
            if not isinstance(dialogue, list):
                errors.append(f"{qp}.dialogue: expected an array")
                continue
            for di, line in enumerate(dialogue):
                dp = f"{qp}.dialogue[{di}]"
                if not isinstance(line, dict):
                    errors.append(f"{dp}: expected an object")
                    continue
                speaker = line.get("speaker_id")
                if not _is_nonempty_string(speaker) or speaker not in character_ids:
                    errors.append(f"{dp}.speaker_id: unknown character id {speaker!r}")
                elif speaker not in participant_ids:
                    errors.append(f"{dp}.speaker_id: speaker {speaker!r} is not in this shot")
                if not _is_nonempty_string(line.get("text")):
                    errors.append(f"{dp}.text: expected a non-empty string")

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate a Studio Claymation episode manifest")
    parser.add_argument("manifest", type=Path, help="Path to episode JSON")
    args = parser.parse_args(argv)
    try:
        story = json.loads(args.manifest.read_text(encoding="utf-8"))
    except OSError as exc:
        print(f"ERROR: cannot read {args.manifest}: {exc}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        print(f"ERROR: invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}", file=sys.stderr)
        return 2

    errors = validate_story(story)
    if errors:
        print(f"INVALID: {len(errors)} issue(s) in {args.manifest}")
        for error in errors:
            print(f"- {error}")
        return 1

    print(
        f"VALID: {story['project']['title']} / {story['episode']['id']} — "
        f"{len(story['characters'])} characters, {len(story['scenes'])} scenes, "
        f"{sum(len(scene['shots']) for scene in story['scenes'])} shots"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
