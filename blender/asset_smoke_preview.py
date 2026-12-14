"""Import and validate starter characters, then render a single CI preview."""
import bpy, os
from mathutils import Vector
ROOT = os.path.abspath("assets/library")
human_file = os.path.join(ROOT, "human", "Superhero_Male_FullBody.gltf")
cat_file = os.path.join(ROOT, "cat", "animal_cat.glb")
for required in (human_file, cat_file):
    if not os.path.isfile(required):
        raise RuntimeError("Starter asset missing: %s; run tools/fetch_story_assets.py first" % required)
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
bpy.ops.import_scene.gltf(filepath=human_file)
human_objects = list(bpy.context.scene.objects)
human_meshes = [o for o in human_objects if o.type == "MESH"]
human_rigs = [o for o in human_objects if o.type == "ARMATURE"]
if not human_meshes or not human_rigs:
    raise RuntimeError("Human starter did not import with both mesh and armature")
bone_count = sum(len(rig.data.bones) for rig in human_rigs)
if bone_count < 10:
    raise RuntimeError("Human starter armature has too few bones: %d" % bone_count)
for obj in human_objects: obj.location.x -= 1.15

# Import the separate CC0 cat starter and validate that a mesh is present.
bpy.ops.import_scene.gltf(filepath=cat_file)
cat_objects = [o for o in bpy.context.scene.objects if o not in human_objects]
cat_meshes = [o for o in cat_objects if o.type == "MESH"]
cat_rigs = [o for o in cat_objects if o.type == "ARMATURE"]
if not cat_meshes:
    raise RuntimeError("Cat starter GLB imported without a mesh")
for obj in cat_objects:
    obj.location.x += 1.15
print("ASSET_CHECK cat_meshes=%d cat_rigs=%d" % (len(cat_meshes), len(cat_rigs)))

actions = list(bpy.data.actions)
print("ASSET_CHECK human_meshes=%d human_rigs=%d bones=%d actions=%d" %
      (len(human_meshes), len(human_rigs), bone_count, len(actions)))
if not actions:
    print("ASSET_NOTE starter GLTF has a valid armature but no embedded animation clips")
# Preserve the downloaded starter model materials.
for obj in human_meshes:
    for material in obj.data.materials:
        if material and material.use_nodes:
            shader = material.node_tree.nodes.get("Principled BSDF")
            if shader and "Roughness" in shader.inputs:
                shader.inputs["Roughness"].default_value = max(0.68, shader.inputs["Roughness"].default_value)

bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, -0.04))
floor = bpy.context.object
floor.name = "Preview_Ground"
floor_mat = bpy.data.materials.new("Warm_Backdrop")
floor_mat.diffuse_color = (0.12, 0.095, 0.08, 1)
floor.data.materials.append(floor_mat)
def point(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()
bpy.ops.object.camera_add(location=(0, -9.5, 3.4))
camera = bpy.context.object
point(camera, (0, 0, 1.05))
camera.data.type = "ORTHO"
camera.data.ortho_scale = 5.7
bpy.context.scene.camera = camera
for name, loc, power, size in [
    ("Key", (-3.5, -4.5, 6), 900, 4.0),
    ("Fill", (4, -1.5, 3.8), 450, 3.0),
    ("Rim", (0.5, 4, 5), 1100, 3.0)]:
    bpy.ops.object.light_add(type="AREA", location=loc)
    light = bpy.context.object
    light.name = name
    light.data.energy = power
    light.data.shape = "DISK"
    light.data.size = size
    point(light, (0, 0, 1))
scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"
scene.eevee.taa_render_samples = 32
scene.render.resolution_x = 1280
scene.render.resolution_y = 720
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.world.color = (0.12, 0.12, 0.12)
scene.view_settings.view_transform = "AgX"
os.makedirs("output", exist_ok=True)
scene.render.filepath = os.path.abspath("output/asset-smoke-preview.png")
bpy.ops.render.render(write_still=True)
print("ASSET_PREVIEW_OK output/asset-smoke-preview.png")
