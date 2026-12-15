"""Resolve optional, user-supplied 3D model files referenced by a storyboard.

This is a safe project-relative asset resolver, not a text-to-3D generator.
"""
from __future__ import annotations

from pathlib import Path
import json
import math
import struct
from urllib.parse import unquote, urlsplit

SUPPORTED_MODEL_EXTENSIONS = {".glb", ".gltf", ".fbx", ".obj", ".blend"}


class ModelAssetError(ValueError):
    """Raised when a storyboard model reference cannot be resolved safely."""


def _validate_model_container(candidate: Path, project_root: Path) -> None:
    extension = candidate.suffix.lower()
    size = candidate.stat().st_size
    if size < 16:
        raise ModelAssetError(f"model file is too small or invalid: {candidate.name}")

    if extension == ".glb":
        with candidate.open("rb") as stream:
            header = stream.read(12)
        if len(header) != 12 or header[:4] != b"glTF":
            raise ModelAssetError(f"invalid GLB header: {candidate.name}")
        version, declared_length = struct.unpack("<II", header[4:12])
        if version != 2 or declared_length != size:
            raise ModelAssetError(
                f"invalid GLB version/length in {candidate.name}: "
                f"version={version}, declared={declared_length}, actual={size}"
            )
        return

    if extension == ".blend":
        with candidate.open("rb") as stream:
            header = stream.read(7)
        if header != b"BLENDER":
            raise ModelAssetError(f"invalid Blender file header: {candidate.name}")
        return

    if extension != ".gltf":
        return

    try:
        data = json.loads(candidate.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ModelAssetError(f"invalid glTF JSON file: {candidate.name}") from exc
    if not isinstance(data, dict) or data.get("asset", {}).get("version") != "2.0":
        raise ModelAssetError(f"{candidate.name} is not a valid glTF 2.0 document")

    resources = []
    for kind in ("buffers", "images"):
        entries = data.get(kind, [])
        if not isinstance(entries, list):
            raise ModelAssetError(f"{candidate.name}: glTF {kind} must be an array")
        for index, item in enumerate(entries):
            if not isinstance(item, dict):
                raise ModelAssetError(f"{candidate.name}: glTF {kind}[{index}] must be an object")
            uri = item.get("uri")
            if not uri:
                if kind == "buffers" or "bufferView" not in item:
                    raise ModelAssetError(
                        f"{candidate.name}: glTF {kind}[{index}] is missing its URI/bufferView"
                    )
                continue
            if not isinstance(uri, str):
                raise ModelAssetError(f"{candidate.name}: glTF resource URI must be a string")
            if uri.startswith("data:"):
                continue
            parsed = urlsplit(uri)
            if parsed.scheme or parsed.netloc:
                raise ModelAssetError(
                    f"{candidate.name}: remote glTF resource URLs are not supported"
                )
            decoded = unquote(parsed.path)
            resource_relative = Path(decoded)
            if resource_relative.is_absolute() or ".." in resource_relative.parts:
                raise ModelAssetError(
                    f"{candidate.name}: unsafe external resource path {uri!r}"
                )
            resource = (candidate.parent / resource_relative).resolve()
            try:
                resource.relative_to(project_root)
            except ValueError as exc:
                raise ModelAssetError(
                    f"{candidate.name}: external resource escapes the repository: {uri!r}"
                ) from exc
            if not resource.is_file() or resource.stat().st_size == 0:
                raise ModelAssetError(
                    f"{candidate.name}: external resource is missing or empty: {uri!r}"
                )
            resources.append(resource)

    # Report the number of local dependencies to make asset inspection easier.
    print(f"GLTF_DEPENDENCIES_VALID {candidate.name} resources={len(resources)}")


def resolve_model_file(project_root, relative_path):
    if not isinstance(relative_path, str) or not relative_path.strip():
        raise ModelAssetError("model_path must be a non-empty project-relative path")
    raw = Path(relative_path.strip())
    if raw.is_absolute() or ".." in raw.parts:
        raise ModelAssetError("model_path must stay inside the project root")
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
    _validate_model_container(candidate, root)
    return candidate


def _normalize_transform(asset, asset_type, asset_id):
    transform = asset.get("transform", {})
    if not isinstance(transform, dict):
        raise ModelAssetError(f"{asset_type} {asset_id!r} transform must be an object")
    values = {
        "location": transform.get("location", [0.0, 0.0, 0.0]),
        "rotation_degrees": transform.get("rotation_degrees", [0.0, 0.0, 0.0]),
        "scale": transform.get("scale", [1.0, 1.0, 1.0]),
    }
    normalized = {}
    for label, vector in values.items():
        if not isinstance(vector, (list, tuple)) or len(vector) != 3:
            raise ModelAssetError(
                f"{asset_type} {asset_id!r} transform.{label} must contain 3 numbers"
            )
        if any(
            isinstance(value, bool) or not isinstance(value, (int, float))
            for value in vector
        ):
            raise ModelAssetError(
                f"{asset_type} {asset_id!r} transform.{label} must contain numbers"
            )
        if any(not math.isfinite(float(value)) for value in vector):
            raise ModelAssetError(
                f"{asset_type} {asset_id!r} transform.{label} values must be finite"
            )
        if label == "scale" and any(float(value) <= 0 for value in vector):
            raise ModelAssetError(
                f"{asset_type} {asset_id!r} transform.scale values must be positive"
            )
        normalized[label] = [float(value) for value in vector]
    return normalized


def collect_model_references(storyboard):
    """Collect explicit character/prop model paths, reusing stable IDs."""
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
                asset_id = asset_id.strip()
                normalized_transform = _normalize_transform(asset, asset_type, asset_id)
                key = (asset_type, asset_id)
                previous = records.get(key)
                if previous:
                    if previous["model_path"] != model_path.strip():
                        raise ModelAssetError(
                            f"{asset_type} id {asset_id!r} uses conflicting model_path values"
                        )
                    if previous["transform"] != normalized_transform:
                        raise ModelAssetError(
                            f"{asset_type} id {asset_id!r} uses conflicting transforms"
                        )
                else:
                    records[key] = {
                        "type": asset_type[:-1],
                        "id": asset_id,
                        "model_path": model_path.strip(),
                        "transform": normalized_transform,
                        "used_in_shots": [],
                    }
                if shot_index not in records[key]["used_in_shots"]:
                    records[key]["used_in_shots"].append(shot_index)
    return list(records.values())


def resolve_storyboard_models(storyboard, project_root):
    resolved = []
    for record in collect_model_references(storyboard):
        item = dict(record)
        item["resolved_path"] = str(resolve_model_file(project_root, record["model_path"]))
        resolved.append(item)
    return resolved
