"""Fail closed when a full production render would only be a prototype.

This check deliberately distinguishes a successful Blender preview from a
production-ready storyboard. Model descriptions and action prose are metadata;
they are not substitutes for imported character assets and animation clips.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def validate(storyboard_path: str, project_root: str | Path = ".") -> list[str]:
    path = Path(storyboard_path)
    data = json.loads(path.read_text(encoding="utf-8"))
    errors: list[str] = []
    shots = data.get("shots")
    if not isinstance(shots, list) or not shots:
        return ["Storyboard must contain at least one shot."]

    character_ids: set[str] = set()
    assets: dict[tuple[str, str], dict] = {}
    actions: list[tuple[int, dict]] = []
    for shot_index, shot in enumerate(shots, 1):
        for kind in ("characters", "props"):
            for item in shot.get(kind, []):
                asset_id = str(item.get("id", "")).strip()
                if not asset_id:
                    errors.append(f"Shot {shot_index}: {kind} entry has no id.")
                    continue
                if kind == "characters":
                    character_ids.add(asset_id)
                key = (kind, asset_id)
                previous = assets.get(key)
                if previous and previous.get("model_path") != item.get("model_path"):
                    errors.append(f"{kind[:-1]} {asset_id}: conflicting model_path values.")
                assets[key] = item
        for action in shot.get("actions", []):
            actions.append((shot_index, action))
            actor = action.get("character_id")
            if actor and actor not in {
                str(item.get("id", "")).strip()
                for item in shot.get("characters", [])
            }:
                errors.append(
                    f"Shot {shot_index}: action actor {actor!r} is not listed in that shot."
                )

    if not assets:
        errors.append("No character or prop assets are defined.")
    root = Path(project_root).resolve()
    for (kind, asset_id), item in sorted(assets.items()):
        model_path = item.get("model_path")
        if not isinstance(model_path, str) or not model_path.strip():
            errors.append(
                f"{kind[:-1]} {asset_id}: missing model_path; text description alone "
                "cannot produce a production 3D asset."
            )
            continue
        raw = Path(model_path)
        if raw.is_absolute() or ".." in raw.parts:
            errors.append(f"{kind[:-1]} {asset_id}: model_path must stay inside the repository.")
            continue
        resolved = (root / raw).resolve()
        try:
            resolved.relative_to(root)
        except ValueError:
            errors.append(f"{kind[:-1]} {asset_id}: model_path escapes the repository.")
            continue
        if not resolved.is_file() or resolved.stat().st_size < 16:
            errors.append(f"{kind[:-1]} {asset_id}: model file is missing or invalid: {model_path}")

    if actions:
        missing = [
            f"shot {shot_index} ({action.get('character_id', 'unknown actor')})"
            for shot_index, action in actions
            if not isinstance(action.get("animation_clip"), str)
            or not action.get("animation_clip", "").strip()
        ]
        if missing:
            errors.append(
                "Action descriptions are currently metadata only; no animation_clip is "
                "bound for " + ", ".join(missing) + ". Full MP4 is blocked until the "
                "rig/action compiler is connected."
            )
    return errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("storyboard")
    parser.add_argument("--root", default=".")
    args = parser.parse_args()
    errors = validate(args.storyboard, args.root)
    if errors:
        print("PRODUCTION_NOT_READY")
        for error in errors:
            print(" - " + error)
        return 2
    print("PRODUCTION_ASSETS_READY")
    print("Note: visual inspection and motion validation are still required.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
