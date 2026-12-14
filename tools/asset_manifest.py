"""Compile storyboard descriptions into a deterministic reusable asset manifest.

This is a data contract for later asset generation/import. It does not claim to
create meshes, textures, rigs, or performances.
"""
from __future__ import annotations

import re
from collections import OrderedDict


class AssetManifestError(ValueError):
    """Raised when storyboard assets cannot be represented consistently."""


def _slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "location"


def _register(registry, asset_type, asset, shot_index):
    asset_id = asset.get("id")
    description = asset.get("description")
    if not isinstance(asset_id, str) or not asset_id.strip():
        raise AssetManifestError(
            f"shots[{shot_index}].{asset_type} entries require a non-empty id"
        )
    if not isinstance(description, str) or not description.strip():
        raise AssetManifestError(
            f"shots[{shot_index}].{asset_type}[{asset_id!r}] requires a description"
        )
    asset_id = asset_id.strip()
    description = description.strip()
    existing = registry.get(asset_id)
    if existing and existing["description"] != description:
        raise AssetManifestError(
            f"{asset_type} id {asset_id!r} has conflicting descriptions"
        )
    if existing is None:
        existing = {"id": asset_id, "description": description, "used_in_shots": []}
        registry[asset_id] = existing
    if shot_index not in existing["used_in_shots"]:
        existing["used_in_shots"].append(shot_index)


def build_asset_manifest(storyboard):
    """Return stable character, prop, location and action records by shot."""
    if not isinstance(storyboard, dict) or not isinstance(storyboard.get("shots"), list):
        raise AssetManifestError("storyboard must contain a shots array")

    characters = OrderedDict()
    props = OrderedDict()
    locations = OrderedDict()
    shot_actions = []

    for shot_index, shot in enumerate(storyboard["shots"], 1):
        if not isinstance(shot, dict):
            raise AssetManifestError(f"shots[{shot_index}] must be an object")

        location = shot.get("location")
        if not isinstance(location, str) or not location.strip():
            raise AssetManifestError(f"shots[{shot_index}].location is required")
        location = location.strip()
        location_id = _slug(location)
        # Avoid silently merging distinct locations that normalize to one slug.
        if location_id in locations and locations[location_id]["description"] != location:
            raise AssetManifestError(
                f"location id {location_id!r} collides; provide distinct location names"
            )
        if location_id not in locations:
            locations[location_id] = {
                "id": location_id, "description": location, "used_in_shots": []
            }
        locations[location_id]["used_in_shots"].append(shot_index)

        for character in shot.get("characters", []):
            _register(characters, "characters", character, shot_index)
        for prop in shot.get("props", []):
            _register(props, "props", prop, shot_index)

        actions = shot.get("actions", [])
        if not isinstance(actions, list):
            raise AssetManifestError(f"shots[{shot_index}].actions must be an array")
        normalized_actions = []
        for action_index, action in enumerate(actions, 1):
            if not isinstance(action, dict):
                raise AssetManifestError(
                    f"shots[{shot_index}].actions[{action_index}] must be an object"
                )
            description = action.get("description")
            if not isinstance(description, str) or not description.strip():
                raise AssetManifestError(
                    f"shots[{shot_index}].actions[{action_index}].description is required"
                )
            character_id = action.get("character_id")
            if character_id and character_id not in {
                item.get("id") for item in shot.get("characters", [])
            }:
                raise AssetManifestError(
                    f"shots[{shot_index}] action references character {character_id!r} "
                    "not listed in that shot"
                )
            normalized_actions.append({
                "character_id": character_id,
                "description": description.strip(),
            })
        shot_actions.append({
            "shot_index": shot_index,
            "name": shot.get("name", f"Shot {shot_index}"),
            "actions": normalized_actions,
        })

    return {
        "schema_version": 1,
        "story_title": storyboard.get("title", "Untitled"),
        "characters": list(characters.values()),
        "props": list(props.values()),
        "locations": list(locations.values()),
        "shot_actions": shot_actions,
    }
