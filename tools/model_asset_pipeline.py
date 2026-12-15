"""Resolve optional, user-supplied 3D model files referenced by a storyboard.

This is a safe project-relative asset resolver, not a text-to-3D generator.
"""
from __future__ import annotations

from pathlib import Path
import base64
import json
import math
import shlex
import struct
from urllib.parse import unquote, unquote_to_bytes, urlsplit

SUPPORTED_MODEL_EXTENSIONS = {".glb", ".gltf", ".fbx", ".obj", ".blend"}


class ModelAssetError(ValueError):
    """Raised when a storyboard model reference cannot be resolved safely."""


def _resolve_gltf_resource(candidate: Path, project_root: Path, uri: str) -> Path | None:
    if not isinstance(uri, str) or not uri:
        raise ModelAssetError(f"{candidate.name}: glTF resource URI must be a non-empty string")
    if uri.startswith("data:"):
        return None
    parsed = urlsplit(uri)
    if parsed.scheme or parsed.netloc or parsed.query or parsed.fragment:
        raise ModelAssetError(
            f"{candidate.name}: remote or decorated glTF resource URLs are not supported"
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
    return resource


def _validate_gltf_document(
    data: dict,
    candidate: Path,
    project_root: Path,
    *,
    embedded_binary_length: int | None = None,
) -> None:
    if not isinstance(data, dict):
        raise ModelAssetError(f"{candidate.name}: glTF root must be an object")
    asset = data.get("asset")
    if not isinstance(asset, dict) or asset.get("version") != "2.0":
        raise ModelAssetError(f"{candidate.name} is not a valid glTF 2.0 document")

    buffers = data.get("buffers", [])
    images = data.get("images", [])
    for kind, entries in (("buffers", buffers), ("images", images)):
        if not isinstance(entries, list):
            raise ModelAssetError(f"{candidate.name}: glTF {kind} must be an array")
        for index, item in enumerate(entries):
            if not isinstance(item, dict):
                raise ModelAssetError(f"{candidate.name}: glTF {kind}[{index}] must be an object")
            uri = item.get("uri")
            if kind == "buffers":
                byte_length = item.get("byteLength")
                if (
                    isinstance(byte_length, bool)
                    or not isinstance(byte_length, int)
                    or byte_length < 0
                ):
                    raise ModelAssetError(
                        f"{candidate.name}: glTF buffers[{index}].byteLength must be a non-negative integer"
                    )
                if uri:
                    resource = _resolve_gltf_resource(candidate, project_root, uri)
                    if resource is not None and resource.stat().st_size < byte_length:
                        raise ModelAssetError(
                            f"{candidate.name}: glTF buffer resource {uri!r} is shorter than byteLength"
                        )
                    if resource is None:
                        try:
                            header, payload = uri.split(",", 1)
                            if ";base64" in header:
                                data_size = len(base64.b64decode(payload, validate=True))
                            else:
                                data_size = len(unquote_to_bytes(payload))
                        except (ValueError, base64.binascii.Error) as exc:
                            raise ModelAssetError(
                                f"{candidate.name}: invalid data URI for glTF buffers[{index}]"
                            ) from exc
                        if data_size < byte_length:
                            raise ModelAssetError(
                                f"{candidate.name}: embedded data URI is shorter than byteLength"
                            )
                else:
                    # Only the GLB's first buffer may be backed by its BIN chunk.
                    if index != 0 or embedded_binary_length is None:
                        raise ModelAssetError(
                            f"{candidate.name}: glTF buffers[{index}] has no URI or GLB BIN chunk"
                        )
                    if byte_length > embedded_binary_length:
                        raise ModelAssetError(
                            f"{candidate.name}: glTF buffers[0].byteLength exceeds its GLB BIN chunk"
                        )
            elif uri:
                _resolve_gltf_resource(candidate, project_root, uri)
            elif "bufferView" not in item:
                raise ModelAssetError(
                    f"{candidate.name}: glTF images[{index}] is missing its URI/bufferView"
                )


def _validate_model_container(candidate: Path, project_root: Path) -> None:
    extension = candidate.suffix.lower()
    size = candidate.stat().st_size
    if size < 16:
        raise ModelAssetError(f"model file is too small or invalid: {candidate.name}")

    if extension == ".glb":
        content = candidate.read_bytes()
        if content[:4] != b"glTF" or len(content) < 12:
            raise ModelAssetError(f"invalid GLB header: {candidate.name}")
        version, declared_length = struct.unpack_from("<II", content, 4)
        if version != 2 or declared_length != len(content):
            raise ModelAssetError(
                f"invalid GLB version/length in {candidate.name}: "
                f"version={version}, declared={declared_length}, actual={len(content)}"
            )

        offset = 12
        chunks = []
        while offset < len(content):
            if len(content) - offset < 8:
                raise ModelAssetError(f"{candidate.name}: truncated GLB chunk header")
            chunk_length, chunk_type = struct.unpack_from("<II", content, offset)
            offset += 8
            chunk_end = offset + chunk_length
            if chunk_length % 4 or chunk_end > len(content):
                raise ModelAssetError(f"{candidate.name}: invalid GLB chunk length")
            chunks.append((chunk_type, content[offset:chunk_end]))
            offset = chunk_end
        if offset != len(content) or not chunks or chunks[0][0] != 0x4E4F534A:
            raise ModelAssetError(f"{candidate.name}: first GLB chunk must be a complete JSON chunk")

        try:
            gltf_data = json.loads(chunks[0][1].decode("utf-8").rstrip(" \t\r\n\0"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ModelAssetError(f"{candidate.name}: invalid GLB JSON chunk") from exc
        binary_chunks = [payload for chunk_type, payload in chunks[1:] if chunk_type == 0x004E4942]
        if len(binary_chunks) > 1:
            raise ModelAssetError(f"{candidate.name}: GLB may contain only one BIN chunk")
        embedded_binary_length = len(binary_chunks[0]) if binary_chunks else None
        _validate_gltf_document(
            gltf_data, candidate, project_root,
            embedded_binary_length=embedded_binary_length,
        )
        return

    if extension == ".blend":
        with candidate.open("rb") as stream:
            header = stream.read(7)
        if header != b"BLENDER":
            raise ModelAssetError(f"invalid Blender file header: {candidate.name}")
        return

    if extension == ".gltf":
        try:
            data = json.loads(candidate.read_text(encoding="utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ModelAssetError(f"invalid glTF JSON file: {candidate.name}") from exc
        _validate_gltf_document(data, candidate, project_root)
        return

    if extension == ".obj":
        try:
            text = candidate.read_text(encoding="utf-8", errors="strict")
        except UnicodeDecodeError as exc:
            raise ModelAssetError(f"OBJ is not valid UTF-8 text: {candidate.name}") from exc
        vertex_count = 0
        face_count = 0
        material_libraries = []
        for line_number, line in enumerate(text.splitlines(), 1):
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            try:
                tokens = shlex.split(stripped)
            except ValueError as exc:
                raise ModelAssetError(
                    f"{candidate.name}:{line_number}: invalid quoted OBJ record {stripped!r}"
                ) from exc
            if not tokens:
                continue
            if tokens[0] == "v":
                if len(tokens) < 4:
                    raise ModelAssetError(
                        f"{candidate.name}:{line_number}: OBJ vertex needs at least 3 coordinates"
                    )
                try:
                    coordinates = [float(value) for value in tokens[1:4]]
                except ValueError as exc:
                    raise ModelAssetError(
                        f"{candidate.name}:{line_number}: OBJ vertex coordinates must be numeric"
                    ) from exc
                if not all(math.isfinite(value) for value in coordinates):
                    raise ModelAssetError(
                        f"{candidate.name}:{line_number}: OBJ vertex coordinates must be finite"
                    )
                vertex_count += 1
            elif tokens[0] == "f":
                if len(tokens) < 4:
                    raise ModelAssetError(
                        f"{candidate.name}:{line_number}: OBJ face needs at least 3 vertices"
                    )
                for reference in tokens[1:]:
                    vertex_token = reference.split("/", 1)[0]
                    try:
                        vertex_index = int(vertex_token)
                    except ValueError as exc:
                        raise ModelAssetError(
                            f"{candidate.name}:{line_number}: invalid OBJ face vertex {reference!r}"
                        ) from exc
                    if vertex_index == 0:
                        raise ModelAssetError(
                            f"{candidate.name}:{line_number}: OBJ face indices cannot be zero"
                        )
                    resolved_index = vertex_index if vertex_index > 0 else vertex_count + vertex_index + 1
                    if resolved_index < 1 or resolved_index > vertex_count:
                        raise ModelAssetError(
                            f"{candidate.name}:{line_number}: OBJ face index {vertex_index} "
                            f"references outside the {vertex_count} vertices defined so far"
                        )
                face_count += 1
            elif tokens[0] == "mtllib":
                material_libraries.extend(tokens[1:])
        if vertex_count < 3 or face_count < 1:
            raise ModelAssetError(f"{candidate.name}: OBJ must contain vertices and faces")
        for library in material_libraries:
            material_path = _resolve_gltf_resource(candidate, project_root, library)
            if material_path is None:
                continue
            try:
                material_text = material_path.read_text(encoding="utf-8")
            except UnicodeDecodeError as exc:
                raise ModelAssetError(f"{candidate.name}: invalid MTL file {library!r}") from exc
            for line in material_text.splitlines():
                stripped = line.strip()
                if not stripped or stripped.startswith("#"):
                    continue
                try:
                    tokens = shlex.split(stripped)
                except ValueError as exc:
                    raise ModelAssetError(
                        f"{candidate.name}: invalid quoted MTL record {stripped!r}"
                    ) from exc
                if tokens and tokens[0] in {
                    "map_Ka", "map_Kd", "map_Ks", "map_d", "map_Ke", "map_Ns",
                    "map_Pr", "map_Pm", "map_Bump", "map_bump", "bump", "norm",
                    "disp", "decal", "refl",
                }:
                    if len(tokens) < 2:
                        raise ModelAssetError(
                            f"{candidate.name}: MTL map record has no texture path"
                        )
                    # Standard MTL map records may carry options before the
                    # filename (for example: map_Kd -s 1 1 1 albedo.png).
                    # shlex keeps a quoted filename containing spaces as one token.
                    texture_uri = tokens[-1]
                    _resolve_gltf_resource(material_path, project_root, texture_uri)
        return

    if extension == ".fbx":
        with candidate.open("rb") as stream:
            header = stream.read(32)
        if not (header.startswith(b"Kaydara FBX Binary") or header.lstrip().startswith(b"; FBX")):
            raise ModelAssetError(f"invalid FBX header: {candidate.name}")
        return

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
