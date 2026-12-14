"""Resolve optional, user-supplied 3D model files referenced by a storyboard.

This is intentionally a local-file resolver, not a text-to-3D generator. It
prevents unsafe paths and gives Blender import code one normalized asset list.
"""
from __future__ import annotations

from pathlib import Path

SUPPORTED_MODEL_EXTENSIONS = {".glb", ".gltf", ".fbx", ".obj", ".blend"}


class ModelAssetError(ValueError):
    """Raised when a storyboard model reference cannot be resolved safely."""


def resolve_model_file(project_root, relative_path):
    """Resolve a project-relative model path and verify it exists and is supported."""
    if not isinstance(relative_path, str) or not relative_path.strip():
        raise ModelAssetError("model_path must be a non-empty project-relative path")

    raw = Path(relative_path.strip())
    if raw.is_absolute():
        raise ModelAssetError("model_path must be relative to the project root")
    if ".." in raw.parts:
        raise ModelAssetError("model_path cannot contain parent-directory traversal")
    if raw.suffix.lower() not in SUPPORTED_MODEL_EXTENSIONS:
        allowed = ", ".join(sorted(SUPPORTED_MODEL_EXTENSIONS))
        raise ModelAssetError(f"unsupported model format {raw.suffix!r}; supported: {allowed}")

    root = Path(project_root).resolve()
    candidate = (root / raw).resolve()
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise ModelAssetError("model_path resolves outside the project root") from exc
    if not candidate.is_file():
        raise ModelAssetError(f"model file does not exist: {relative_path}")
    return candidate


def collect_model_references(storyboard):
    """Collect explicitly assigned character/prop model paths, reusing stable IDs."""
    if not isinstance(storyboard, dict) or not isinstance(storyboard.get("shots"), list):
        raise ModelAssetError("storyboard must contain a shots array")

    records = {}
    for shot_index, shot in enumerate(storyboard["shots"], 1):
        if not isinstance(shot, dict):
            raise ModelAssetError(f"shots[{shot_index}] must be an object")
        for asset_type in ("characters", "props"):
            assets = shot.get(asset_type, [])
            if not isinstance(assets, list):
                raise ModelAssetError(f"shots[{shot_index}].{asset_type} must be an array")
            for asset in assets:
                if not isinstance(asset, dict):
                    raise ModelAssetError(f"shots[{shot_index}].{asset_type} entries must be objects")
                asset_id = asset.get("id")
                if not isinstance(asset_id, str) or not asset_id.strip():
                    raise ModelAssetError(f"shots[{shot_index}].{asset_type} entries require an id")
                model_path = asset.get("model_path")
                if model_path is None:
                    continue
                if not isinstance(model_path, str) or not model_path.strip():
                    raise ModelAssetError(f"{asset_type} {asset_id!r} has an empty model_path")
                key = (asset_type, asset_id.strip())
                previous = records.get(key)
                if previous and previous["model_path"] != model_path.strip():
                    raise ModelAssetError(
                        f"{asset_type} id {asset_id!r} uses conflicting model_path values"
                    )
                if previous and previous["transform"] != normalized_transform:
                    raise ModelAssetError(
                        f"{asset_type} id {asset_id!r} uses conflicting transforms"
                    )
                if previous is None:
                    transform = asset.get("transform", {})
                    if not isinstance(transform, dict):
                        raise ModelAssetError(
                            f"characters/props {asset_id!r} transform must be an object"
                        )
                    location = transform.get("location", [0.0, 0.0, 0.0])
                    rotation = transform.get("rotation_degrees", [0.0, 0.0, 0.0])
                    scale = transform.get("scale", [1.0, 1.0, 1.0])
                    for label, values in (("location", location), ("rotation_degrees", rotation), ("scale", scale)):
                        if not isinstance(values, (list, tuple)) or len(values) != 3:
                            raise ModelAssetError(
                                f"{asset_type} {asset_id!r} transform.{label} must contain 3 numbers"
                            )
                        if any(not isinstance(value, (int, float)) for value in values):
                            raise ModelAssetError(
                                f"{asset_type} {asset_id!r} transform.{label} must contain numbers"
                            )
                    normalized_transform = {
                        "location": [float(v) for v in location],
                        "rotation_degrees": [float(v) for v in rotation],
                        "scale": [float(v) for v in scale],
                    }
                    records[key] = {
                        "type": asset_type[:-1],
                        "id": asset_id.strip(),
                        "model_path": model_path.strip(),
                        "transform": normalized_transform,
                        "used_in_shots": [],
                    }
                if shot_index not in records[key]["used_in_shots"]:
                    records[key]["used_in_shots"].append(shot_index)
    return list(records.values())


def resolve_storyboard_models(storyboard, project_root):
    """Return model references with verified absolute paths; omit unassigned assets."""
    resolved = []
    for record in collect_model_references(storyboard):
        item = dict(record)
        item["resolved_path"] = str(resolve_model_file(project_root, record["model_path"]))
        resolved.append(item)
    return resolved
