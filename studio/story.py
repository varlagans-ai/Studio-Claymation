"""Validate Studio Claymation episode manifests and reusable character identities."""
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
    else:
        for field in ("id", "title", "format"):
            if not _is_nonempty_string(project.get(field)):
                errors.append(f"project.{field}: expected a non-empty string")
        if project.get("aspect_ratio") != "9:16":
            errors.append("project.aspect_ratio: this renderer currently requires 9:16")
        fps = project.get("fps", 24)
        if isinstance(fps, bool) or not isinstance(fps, int) or fps <= 0:
            errors.append("project.fps: expected a positive integer")

    episode = story.get("episode")
    if not isinstance(episode, dict):
        errors.append("episode: expected an object")
    else:
        for field in ("id", "title", "logline", "theme"):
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
        personality = character.get("personality")
        if personality is not None and (
            not isinstance(personality, list)
            or any(not _is_nonempty_string(item) for item in personality)
        ):
            errors.append(f"{prefix}.personality: expected an array of non-empty strings")
        voice_profile = character.get("voice_profile")
        if voice_profile is not None and not _is_nonempty_string(voice_profile):
            errors.append(f"{prefix}.voice_profile: expected a non-empty string")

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
                    continue
                if cid not in character_ids:
                    errors.append(f"{qp}.characters: unknown character id {cid!r}")
                    continue
                if cid in participant_ids:
                    errors.append(f"{qp}.characters: duplicate participant {cid!r}")
                    continue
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


def validate_character_library(story: Any, library: Any) -> list[str]:
    """Ensure each episode character matches its canonical reusable design entry."""
    errors: list[str] = []
    if not isinstance(library, dict):
        return ["character_library: expected a JSON object"]
    if type(library.get("schema_version")) is not int or library.get("schema_version") != 1:
        errors.append("character_library.schema_version: expected integer 1")

    entries = library.get("characters")
    if not isinstance(entries, list) or not entries:
        return errors + ["character_library.characters: expected a non-empty array"]

    canonical: dict[str, dict[str, Any]] = {}
    for index, entry in enumerate(entries):
        prefix = f"character_library.characters[{index}]"
        if not isinstance(entry, dict):
            errors.append(f"{prefix}: expected an object")
            continue
        cid = entry.get("id")
        if not _is_nonempty_string(cid):
            errors.append(f"{prefix}.id: expected a non-empty string")
            continue
        if cid in canonical:
            errors.append(f"{prefix}.id: duplicate character id {cid!r}")
            continue
        canonical[cid] = entry
        for field in ("name", "visual_profile"):
            if not _is_nonempty_string(entry.get(field)):
                errors.append(f"{prefix}.{field}: expected a non-empty string")

    if not isinstance(story, dict) or not isinstance(story.get("characters"), list):
        return errors + ["story.characters: expected an array before library matching"]

    for index, character in enumerate(story["characters"]):
        if not isinstance(character, dict):
            continue
        cid = character.get("id")
        if not _is_nonempty_string(cid):
            continue
        canonical_entry = canonical.get(cid)
        if canonical_entry is None:
            errors.append(f"characters[{index}].id: {cid!r} is missing from the reusable character library")
            continue
        for field in ("name", "visual_profile"):
            if character.get(field) != canonical_entry.get(field):
                errors.append(
                    f"characters[{index}].{field}: does not match canonical character {cid!r}"
                )
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate a Studio Claymation episode manifest")
    parser.add_argument("manifest", type=Path, help="Path to episode JSON")
    parser.add_argument(
        "--character-library",
        type=Path,
        help="Optional canonical reusable character registry JSON",
    )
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
    if args.character_library:
        try:
            library = json.loads(args.character_library.read_text(encoding="utf-8"))
        except OSError as exc:
            print(f"ERROR: cannot read {args.character_library}: {exc}", file=sys.stderr)
            return 2
        except json.JSONDecodeError as exc:
            print(
                f"ERROR: invalid character library JSON at line {exc.lineno}, "
                f"column {exc.colno}: {exc.msg}",
                file=sys.stderr,
            )
            return 2
        errors.extend(validate_character_library(story, library))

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
