"""Prepare only storyboard characters that do not already use a built-in or supplied model."""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

# Direct execution sets sys.path[0] to tools/, so add the repository root
# before importing sibling modules through the tools namespace.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.threews_generator import generate_model


def safe_id(value: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Character id must be a non-empty string")
    result = re.sub(r"[^A-Za-z0-9_-]+", "_", value.strip()).strip("_")
    if not result:
        raise ValueError("Character id cannot be converted to a safe filename")
    return result[:80]


def prepare_storyboard(storyboard_path: str, output_dir: str, api_key: str) -> int:
    if not api_key or not api_key.strip():
        raise RuntimeError("THREE_WS_API_KEY is missing; generation was not started.")

    path = Path(storyboard_path)
    data = json.loads(path.read_text(encoding="utf-8"))
    root = Path.cwd().resolve()
    target_dir = Path(output_dir).resolve()
    try:
        target_dir.relative_to(root)
    except ValueError as exc:
        raise ValueError("output_dir must remain inside the repository root") from exc
    target_dir.mkdir(parents=True, exist_ok=True)

    characters = {}
    filenames = {}
    for shot_index, shot in enumerate(data.get("shots", []), 1):
        for character in shot.get("characters", []):
            cid = character.get("id")
            if not isinstance(cid, str) or not cid.strip():
                raise ValueError(f"Shot {shot_index}: character id must be a non-empty string")
            previous = characters.get(cid)
            if previous:
                for field in ("description", "prototype", "model_path"):
                    if previous.get(field) != character.get(field):
                        raise ValueError(
                            f"Character {cid!r} has conflicting {field} values across shots"
                        )
            else:
                characters[cid] = character

    prepared = 0
    for cid, character in characters.items():
        prototype = character.get("prototype")
        model_path = character.get("model_path")

        if prototype:
            if model_path:
                raise ValueError(
                    f"Character {cid!r} cannot use both prototype and model_path"
                )
            print(f"MODEL_SKIP_BUILTIN {cid}: prototype={prototype}")
            continue

        if model_path:
            print(f"MODEL_SKIP_SUPPLIED {cid}: model_path={model_path}")
            continue

        description = str(character.get("description", "")).strip()
        if not description:
            raise ValueError(f"Character {cid!r} needs a description before 3D generation")

        filename = safe_id(cid) + ".glb"
        previous_owner = filenames.get(filename)
        if previous_owner and previous_owner != cid:
            raise ValueError(
                f"Character IDs {previous_owner!r} and {cid!r} map to the same output filename"
            )
        filenames[filename] = cid

        final_path = target_dir / filename
        relative_path = final_path.relative_to(root).as_posix()
        if not final_path.is_file():
            prompt = (
                "Create one complete full-body humanoid character for a 3D stop-motion "
                "claymation film. Subject: " + description +
                ". Hand-molded plasticine material, softly rounded sculpted forms, "
                "clear separated arms and legs, anatomically readable hands and feet, "
                "neutral symmetrical A-pose, facing forward, single character only, "
                "no props, no scenery, centered, clean mesh suitable for humanoid auto-rigging."
            )
            print(f"THREEWS_GENERATE_START {cid}")
            generate_model(prompt, final_path, api_key)
            if not final_path.is_file() or final_path.stat().st_size < 16:
                raise RuntimeError(f"Generated model for {cid!r} is missing or invalid")
            print(
                f"THREEWS_CHARACTER_DRAFT_READY {cid}: {relative_path} "
                "(local Blender auto-rig follows on import)"
            )
        else:
            print(f"THREEWS_CHARACTER_REUSE {cid}: {relative_path}")

        for shot in data.get("shots", []):
            for item in shot.get("characters", []):
                if item.get("id") == cid:
                    item["model_path"] = relative_path
        prepared += 1

    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"THREEWS_STORYBOARD_READY characters={prepared}")
    return prepared


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--storyboard", default="storyboard/example.json")
    parser.add_argument("--output-dir", default="assets/generated")
    args = parser.parse_args()
    prepare_storyboard(
        args.storyboard,
        args.output_dir,
        os.environ.get("THREE_WS_API_KEY", ""),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
