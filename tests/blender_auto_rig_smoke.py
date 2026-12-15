"""Blender smoke test for the local generic character auto-rig path."""
import bpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from blender.scene import auto_rig_imported_character

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

parts = []
def sphere(name, location, scale):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=24, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    parts.append(obj)
    return obj

def cylinder(name, location, radius, depth, rotation=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=radius, depth=depth, location=location, rotation=rotation)
    obj = bpy.context.object
    obj.name = name
    parts.append(obj)
    return obj

sphere("Head", (0, 0, 2.48), (.29, .27, .31))
sphere("Torso", (0, 0, 1.62), (.43, .29, .62))
sphere("Pelvis", (0, 0, 1.08), (.34, .28, .25))
for side, x in (("L", -.18), ("R", .18)):
    cylinder("Leg_" + side, (x, 0, .60), .13, .95)
    sphere("Foot_" + side, (x, -.10, .12), (.18, .31, .12))
    cylinder("Arm_" + side, (x * 3.0, 0, 1.83), .12, .62, (0, 1.5708, 0))
    sphere("Hand_" + side, (x * 4.0, -.02, 1.83), (.14, .13, .13))

bpy.ops.object.select_all(action="DESELECT")
for obj in parts:
    obj.select_set(True)
bpy.context.view_layer.objects.active = parts[0]
bpy.ops.object.join()
mesh = parts[0]
mesh.name = "AutoRigSmokeCharacter"

rigged, report = auto_rig_imported_character([mesh], "auto_rig_smoke")
assert report["rigged"], report
assert report["method"] == "local_envelope_auto_rig", report
rigs = [obj for obj in rigged if obj.type == "ARMATURE"]
meshes = [obj for obj in rigged if obj.type == "MESH"]
assert len(rigs) == 1, rigged
assert len(meshes) == 1, rigged
assert any(mod.type == "ARMATURE" for mod in meshes[0].modifiers), "Armature modifier missing"
assert len(rigs[0].data.bones) >= 10, len(rigs[0].data.bones)
assert report["unweighted_vertices"] == 0, report
print("BLENDER_LOCAL_AUTO_RIG_SMOKE_OK", report)
