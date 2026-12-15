"""Fail closed unless every storyboard asset and action can be rendered.

Built-in prototypes are deliberate, versioned scene assets. All other characters
and every prop must resolve to a real project-local model file. A text description
alone is never treated as geometry or animation.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.asset_manifest import AssetManifestError, build_asset_manifest
from tools.model_asset_pipeline import ModelAssetError, resolve_model_file
from tools.storyboard_engine import StoryboardError, load_storyboard

SUPPORTED_PROTOTYPES = {
    "hero": {"idle_breathe", "look_to_cat", "head_nod"},
    "orange_tabby": {"cat_idle", "cat_tail_sway", "cat_blink", "cat_bounce"},
}
SUPPORTED_MODEL_EXTENSIONS = {".glb", ".gltf", ".fbx", ".obj", ".blend"}
BUILTIN_LOCATION = (
    "Sudut studio miniatur yang hangat dengan dinding plester dan lantai kayu"
)


def validate(storyboard_path: str, project_root: str | Path = ".") -> list[str]:
    path = Path(storyboard_path)
    data = json.loads(path.read_text(encoding="utf-8"))
    errors: list[str] = []
    shots = data.get("shots")
    if not isinstance(shots, list) or not shots:
        return ["Storyboard must contain at least one shot."]

    root = Path(project_root).resolve()
    assets: dict[tuple[str, str], dict] = {}
    actions: list[tuple[int, dict, dict]] = []
    prototype_ids: dict[str, set[str]] = {}

    for shot_index, shot in enumerate(shots, 1):
        if not isinstance(shot, dict):
            errors.append(f"Shot {shot_index}: entry must be an object.")
            continue
        location = shot.get("location")
        if location != BUILTIN_LOCATION:
            errors.append(
                f"Shot {shot_index}: location {location!r} is not built by the current scene. "
                f"The only bundled environment is {BUILTIN_LOCATION!r}; "
                "custom locations need an explicit environment asset/builder before rendering."
            )

        shot_characters: dict[str, dict] = {}
        for kind in ("characters", "props"):
            items = shot.get(kind, [])
            if not isinstance(items, list):
                errors.append(f"Shot {shot_index}: {kind} must be an array.")
                continue
            for item in items:
                if not isinstance(item, dict):
                    errors.append(f"Shot {shot_index}: {kind} entries must be objects.")
                    continue
                asset_id = str(item.get("id", "")).strip()
                if not asset_id:
                    errors.append(f"Shot {shot_index}: {kind} entry has no id.")
                    continue
                if kind == "characters":
                    shot_characters[asset_id] = item
                    prototype = item.get("prototype")
                    if prototype:
                        prototype_ids.setdefault(str(prototype), set()).add(asset_id)
                key = (kind, asset_id)
                previous = assets.get(key)
                if previous:
                    for field in ("description", "prototype", "model_path"):
                        if previous.get(field) != item.get(field):
                            errors.append(
                                f"{kind[:-1]} {asset_id}: conflicting {field} values."
                            )
                else:
                    assets[key] = item

        action_items = shot.get("actions", [])
        if not isinstance(action_items, list):
            errors.append(f"Shot {shot_index}: actions must be an array.")
            continue
        for action in action_items:
            if not isinstance(action, dict):
                errors.append(f"Shot {shot_index}: action entries must be objects.")
                continue
            actor = str(action.get("character_id", "")).strip()
            if not actor or actor not in shot_characters:
                errors.append(
                    f"Shot {shot_index}: action actor {actor or '<missing>'!r} "
                    "is not listed in that shot."
                )
                continue
            actions.append((shot_index, action, shot_characters[actor]))

    if not assets:
        errors.append("No character or prop assets are defined.")

    # Each built-in prototype currently represents one concrete scene model.
    # Reusing it for two IDs would animate/show the same mesh as two actors.
    for prototype, ids in sorted(prototype_ids.items()):
        if len(ids) > 1:
            errors.append(
                f"Built-in prototype {prototype!r} is referenced by multiple character IDs "
                f"{sorted(ids)}; only one instance is available per prototype."
            )

    for (kind, asset_id), item in sorted(assets.items()):
        prototype = item.get("prototype")
        model_path = item.get("model_path")
        if prototype is not None and (
            not isinstance(prototype, str) or not prototype.strip()
        ):
            errors.append(f"{kind[:-1]} {asset_id}: prototype must be a non-empty string.")
            continue
        if model_path is not None and (
            not isinstance(model_path, str) or not model_path.strip()
        ):
            errors.append(f"{kind[:-1]} {asset_id}: model_path must be a non-empty string.")
            continue
        if prototype:
            if kind != "characters":
                errors.append(f"Prop {asset_id}: built-in prototypes are only valid for characters.")
                continue
            if prototype not in SUPPORTED_PROTOTYPES:
                errors.append(
                    f"Character {asset_id}: unsupported prototype {prototype!r}; "
                    f"available={sorted(SUPPORTED_PROTOTYPES)}."
                )
                continue
            if model_path:
                errors.append(
                    f"Character {asset_id}: choose either a built-in prototype or model_path, not both."
                )
            continue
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
        if raw.suffix.lower() not in SUPPORTED_MODEL_EXTENSIONS:
            errors.append(
                f"{kind[:-1]} {asset_id}: unsupported model format {raw.suffix!r}."
            )
            continue
        resolved = (root / raw).resolve()
        try:
            resolved.relative_to(root)
        except ValueError:
            errors.append(f"{kind[:-1]} {asset_id}: model_path escapes the repository.")
            continue
        if not resolved.is_file() or resolved.stat().st_size < 16:
            errors.append(f"{kind[:-1]} {asset_id}: model file is missing or invalid: {model_path}")
            continue
        try:
            resolve_model_file(root, model_path)
        except ModelAssetError as exc:
            errors.append(f"{kind[:-1]} {asset_id}: {exc}")

    for shot_index, action, character in actions:
        clip = action.get("animation_clip")
        if not isinstance(clip, str) or not clip.strip():
            errors.append(
                f"Shot {shot_index} ({character['id']}): missing animation_clip; "
                "action descriptions are not executable animation."
            )
            continue
        prototype = character.get("prototype")
        if prototype in SUPPORTED_PROTOTYPES and clip not in SUPPORTED_PROTOTYPES[prototype]:
            errors.append(
                f"Shot {shot_index} ({character['id']}): clip {clip!r} is unsupported "
                f"for prototype {prototype!r}; available={sorted(SUPPORTED_PROTOTYPES[prototype])}."
            )

    return errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("storyboard")
    parser.add_argument("--root", default=".")
    args = parser.parse_args()
    try:
        storyboard = load_storyboard(args.storyboard)
        build_asset_manifest(storyboard)
    except (StoryboardError, AssetManifestError) as exc:
        print("STORYBOARD_NOT_READY")
        print(" - " + str(exc))
        return 2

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
