"""Blender-only smoke test for storyboard .blend model import."""
import bpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from blender.scene import import_storyboard_models, apply_storyboard_animation_clips

output = ROOT / "output"
output.mkdir(exist_ok=True)
model_path = output / "model_import_smoke.blend"

bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0))
source_cube = bpy.context.object
source_cube.name = "Smoke Test Model"
bpy.ops.object.armature_add(location=(0, 0, 0))
source_rig = bpy.context.object
source_rig.name = "Smoke Test Rig"
source_cube.parent = source_rig
source_cube.matrix_parent_inverse = source_rig.matrix_world.inverted()
source_bone_for_weights = source_rig.data.bones[0]
source_group = source_cube.vertex_groups.new(name=source_bone_for_weights.name)
source_group.add([vertex.index for vertex in source_cube.data.vertices], 1.0, "REPLACE")
source_modifier = source_cube.modifiers.new("Smoke Test Armature Deform", "ARMATURE")
source_modifier.object = source_rig
source_rig.animation_data_create()
source_action = bpy.data.actions.new("Walk")
source_rig.animation_data.action = source_action
source_bone = source_rig.pose.bones[0]
source_bone.rotation_mode = "XYZ"
source_bone.rotation_euler = (0, 0, 0)
source_bone.keyframe_insert(data_path="rotation_euler", frame=1)
source_bone.rotation_euler = (0, 0, .35)
source_bone.keyframe_insert(data_path="rotation_euler", frame=24)
bpy.data.libraries.write(str(model_path), {source_cube, source_rig, source_action})
bpy.data.objects.remove(source_cube, do_unlink=True)
bpy.data.objects.remove(source_rig, do_unlink=True)
bpy.data.actions.remove(source_action)

storyboard = {
    "shots": [{
        "characters": [{
            "id": "smoke_character",
            "description": "Temporary Blender import test character",
            "model_path": "output/model_import_smoke.blend",
            "transform": {
                "location": [1, 2, 3],
                "rotation_degrees": [0, 90, 0],
                "scale": [2, 2, 2]
            }
        }],
        "props": [],
        "actions": [{"character_id": "smoke_character", "animation_clip": "Walk"}]
    }]
}
timeline = {
    "frame_start": 1,
    "shots": [
        {"shot_index": 1, "start_frame": 1, "end_frame": 24},
        {"shot_index": 2, "start_frame": 25, "end_frame": 48},
    ],
}
# The same model is referenced only in shot 2 for this visibility test.
storyboard["shots"] = [
    {"characters": [], "props": []},
    storyboard["shots"][0],
]
report = import_storyboard_models(storyboard, ROOT, timeline)
assert len(report) == 1, report
assert report[0]["id"] == "smoke_character", report
assert report[0]["object_count"] >= 1, report
anchor = bpy.data.objects.get("Storyboard character smoke_character")
assert anchor is not None, "Model anchor was not created"
assert tuple(round(v, 3) for v in anchor.location) == (1.0, 2.0, 3.0)
assert tuple(round(v, 3) for v in anchor.scale) == (2.0, 2.0, 2.0)
rig_objects = [obj for obj in anchor.children if obj.type == "ARMATURE"]
assert rig_objects, "Imported armature root was not parented to anchor"
assert report[0]["rigging"]["method"] == "existing_armature_validated", report[0]["rigging"]
assert report[0]["rigging"]["skinned_mesh_count"] >= 1, report[0]["rigging"]
model_objects = [obj for obj in bpy.context.scene.objects if obj.name.startswith("Smoke Test Model")]
assert model_objects, "Imported mesh object is missing"
model_obj = model_objects[0]
assert model_obj.parent == rig_objects[0], "Imported mesh-to-armature hierarchy was broken"
assert any(
    modifier.type == "ARMATURE" and modifier.object == rig_objects[0]
    for modifier in model_obj.modifiers
), "Imported mesh does not have a working armature modifier"
assert any(
    group.name in {bone.name for bone in rig_objects[0].data.bones}
    for group in model_obj.vertex_groups
), "Imported mesh has no vertex groups matching the armature bones"
assert "Walk" in report[0]["animation_clips"], report
applied = apply_storyboard_animation_clips(storyboard, timeline, report)
assert len(applied) == 1 and applied[0]["clip"] == "Walk", applied
assert len(rig_objects[0].animation_data.nla_tracks) == 1, "Animation clip was not placed on an NLA track"
assert round(rig_objects[0].animation_data.nla_tracks[0].strips[0].frame_start) == 25, "Animation clip did not start at its shot frame"
assert model_obj.data.materials, "Imported mesh should receive a clay material"
clay_material = model_obj.data.materials[0]
assert clay_material and clay_material.name.startswith("Clay Finish - "), clay_material
assert clay_material.use_nodes and any(node.type == "TEX_NOISE" for node in clay_material.node_tree.nodes), "Clay material must include procedural texture"
assert any(node.type == "BUMP" for node in clay_material.node_tree.nodes), "Clay material must include tactile bump detail"
bpy.context.scene.frame_set(1)
assert model_obj.hide_render, "Model should be hidden outside its assigned shot"
bpy.context.scene.frame_set(25)
assert not model_obj.hide_render, "Model should be visible in its assigned shot"
bpy.context.scene.frame_set(49)
assert model_obj.hide_render, "Model should be hidden after its assigned shot"
# An armature object by itself is not enough. Reject a model whose mesh
# has no vertex weights and no usable armature modifier.
bad_model_path = output / "unskinned_model_smoke.blend"
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0))
unskinned_mesh = bpy.context.object
bpy.ops.object.armature_add(location=(0, 0, 0))
unskinned_rig = bpy.context.object
unskinned_mesh.parent = unskinned_rig
unskinned_mesh.matrix_parent_inverse = unskinned_rig.matrix_world.inverted()
bpy.data.libraries.write(str(bad_model_path), {unskinned_mesh, unskinned_rig})
bpy.data.objects.remove(unskinned_mesh, do_unlink=True)
bpy.data.objects.remove(unskinned_rig, do_unlink=True)

bad_storyboard = {
    "shots": [{
        "characters": [{
            "id": "unskinned_character",
            "description": "Invalid unskinned test actor",
            "model_path": "output/unskinned_model_smoke.blend",
        }],
        "props": [],
        "actions": [],
    }]
}
try:
    import_storyboard_models(bad_storyboard, ROOT)
except RuntimeError as exc:
    assert "not fully skinned" in str(exc), str(exc)
else:
    raise AssertionError("An unskinned armature was incorrectly accepted as a rigged character")
finally:
    bad_model_path.unlink(missing_ok=True)

# A mesh with one weighted vertex is also invalid: all deforming vertices
# must be weighted or explicitly parented to a named rig bone.
partial_model_path = output / "partial_skin_smoke.blend"
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0))
partial_mesh = bpy.context.object
bpy.ops.object.armature_add(location=(0, 0, 0))
partial_rig = bpy.context.object
partial_bone = partial_rig.data.bones[0]
partial_group = partial_mesh.vertex_groups.new(name=partial_bone.name)
partial_group.add([0], 1.0, "REPLACE")
partial_modifier = partial_mesh.modifiers.new("Partial Armature Deform", "ARMATURE")
partial_modifier.object = partial_rig
partial_mesh.parent = partial_rig
partial_mesh.matrix_parent_inverse = partial_rig.matrix_world.inverted()
bpy.data.libraries.write(str(partial_model_path), {partial_mesh, partial_rig})
bpy.data.objects.remove(partial_mesh, do_unlink=True)
bpy.data.objects.remove(partial_rig, do_unlink=True)

partial_storyboard = {
    "shots": [{
        "characters": [{
            "id": "partial_character",
            "description": "Partially weighted test actor",
            "model_path": "output/partial_skin_smoke.blend",
        }],
        "props": [],
        "actions": [],
    }]
}
try:
    import_storyboard_models(partial_storyboard, ROOT)
except RuntimeError as exc:
    assert "not fully skinned" in str(exc), str(exc)
    assert "1/8 vertices weighted" in str(exc), str(exc)
else:
    raise AssertionError("A partially weighted character mesh was incorrectly accepted")
finally:
    partial_model_path.unlink(missing_ok=True)

# A prop import containing only an Empty object must not be treated as
# a usable asset: it would render nothing while the pipeline reported success.
empty_prop_path = output / "empty_prop_smoke.blend"
empty_prop = bpy.data.objects.new("Empty Prop", None)
bpy.context.scene.collection.objects.link(empty_prop)
bpy.data.libraries.write(str(empty_prop_path), {empty_prop})
bpy.data.objects.remove(empty_prop, do_unlink=True)

empty_prop_storyboard = {
    "shots": [{
        "characters": [],
        "props": [{
            "id": "empty_prop",
            "description": "Invalid empty prop test",
            "model_path": "output/empty_prop_smoke.blend",
        }],
        "actions": [],
    }]
}
try:
    import_storyboard_models(empty_prop_storyboard, ROOT)
except RuntimeError as exc:
    assert "imported no renderable geometry" in str(exc), str(exc)
else:
    raise AssertionError("A prop with no renderable geometry was incorrectly accepted")
finally:
    empty_prop_path.unlink(missing_ok=True)

print("BLENDER_MODEL_IMPORT_SMOKE_OK", report)
model_path.unlink(missing_ok=True)
