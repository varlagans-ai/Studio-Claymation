"""Render a Blender scene from the compiled Studio Claymation story timeline.

This is the first end-to-end story renderer: registry entries instantiate actors,
shot membership controls visibility, scene locations label/set the environment,
shot durations control animation ranges, camera descriptions influence framing,
and dialogue is rendered as timed subtitles.
"""
import bpy
import json
import math
import os
import random
import re
from mathutils import Vector

random.seed(29)
TIMELINE = os.environ.get("STUDIO_TIMELINE", "output/story_timeline.json")
OUT = "output"


def clay(name, color, roughness=0.94):
    material = bpy.data.materials.new(name)
    material.diffuse_color = (*color, 1)
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Roughness"].default_value = roughness
    noise = material.node_tree.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 42
    noise.inputs["Detail"].default_value = 3
    bump = material.node_tree.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.16
    bump.inputs["Distance"].default_value = 0.018
    material.node_tree.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    material.node_tree.links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    return material


def ball(name, location, scale, material):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=20, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    obj.data.materials.append(material)
    bpy.ops.object.shade_smooth()
    return obj


def text_object(name, body, location, size, material):
    curve = bpy.data.curves.new(name, "FONT")
    curve.body = body
    curve.size = size
    curve.align_x = "CENTER"
    curve.extrude = 0.001
    obj = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = (math.pi / 2, 0, 0)
    curve.materials.append(material)
    return obj


def actor(character, index, materials):
    cid = character["id"]
    profile = (character.get("visual_profile") or "").lower()
    is_cat = any(word in profile for word in ("kucing", "cat", "tabby")) or "mimi" in cid.lower()
    is_raka = "hoodie hitam" in profile or cid.lower() == "raka"
    skin, dark, orange, cream, pink, eye_white = materials
    root = bpy.data.objects.new("ACTOR_" + cid, None)
    bpy.context.collection.objects.link(root)
    root.empty_display_type = "PLAIN_AXES"
    root.location = (0, 0, 0)
    parts = []
    def add(obj):
        obj.parent = root
        parts.append(obj)
        return obj
    if is_cat:
        add(ball(cid + "_body", (0, 0, .78), (.46, .34, .48), orange))
        add(ball(cid + "_head", (0, -.06, 1.34), (.39, .33, .36), orange))
        for side in (-1, 1):
            add(ball(cid + "_ear", (side*.25, -.04, 1.63), (.13, .12, .22), orange))
            add(ball(cid + "_eye", (side*.14, -.36, 1.38), (.055, .025, .075), dark))
            add(ball(cid + "_muzzle", (side*.08, -.36, 1.20), (.12, .06, .08), cream))
        add(ball(cid + "_nose", (0, -.42, 1.22), (.045, .03, .035), pink))
        for side in (-1, 1):
            for j in range(3):
                add(ball(cid + "_tabby", (side*.30, -.20, .68+j*.12), (.045, .025, .025), dark))
        for side in (-1, 1):
            add(ball(cid + "_paw", (side*.22, -.12, .18), (.15, .20, .12), orange))
    else:
        shirt = dark if is_raka else clay(cid + "_clothing", (.12 + .08*(index%3), .24, .52), .97)
        hair = dark
        add(ball(cid + "_body", (0, 0, 1.12), (.43, .29, .62), shirt))
        add(ball(cid + "_head", (0, -.03, 2.02), (.39, .34, .47), skin))
        for side in (-1, 1):
            add(ball(cid + "_eye", (side*.14, -.35, 2.10), (.055, .025, .075), eye_white))
            add(ball(cid + "_pupil", (side*.14, -.375, 2.10), (.025, .014, .045), dark))
            add(ball(cid + "_arm", (side*.48, -.02, 1.24), (.16, .18, .43), shirt))
            add(ball(cid + "_leg", (side*.19, .02, .40), (.17, .20, .38), dark))
        add(ball(cid + "_hair", (0, .015, 2.40), (.42, .37, .22), hair))
        # Raka keeps a recognizable thick, dark curly silhouette.
        if is_raka:
            for row in range(2):
                for i in range(9):
                    x = (i-4)*.085
                    add(ball(cid + "_curl", (x, -.20+row*.20, 2.40+row*.045), (.075, .075, .085), hair))
    root["character_id"] = cid
    root["visual_profile"] = character.get("visual_profile", "")
    return root, parts


def main():
    with open(TIMELINE, encoding="utf-8") as handle:
        timeline = json.load(handle)
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in {
        item.identifier for item in scene.render.bl_rna.properties["engine"].enum_items
    } else "BLENDER_EEVEE"
    scene.render.fps = timeline["fps"]
    scene.frame_start = 1
    scene.frame_end = timeline["total_frames"]
    scene.render.resolution_x = 540
    scene.render.resolution_y = 960
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "Medium High Contrast"
    os.makedirs(OUT, exist_ok=True)
    floor_mat = clay("Warm handmade ground", (.38, .28, .19))
    wall_mat = clay("Garden plaster", (.34, .42, .29))
    skin = clay("Warm peach skin", (.66, .39, .29))
    dark = clay("Charcoal and dark detail clay", (.025, .032, .045))
    orange = clay("Tangerine cat clay", (.91, .36, .075))
    cream = clay("Cream clay", (.96, .78, .56))
    pink = clay("Rose clay", (.78, .28, .30))
    white = clay("Eye ivory", (.97, .91, .80))
    title_mat = clay("Warm lettering", (.98, .88, .68))
    materials = (skin, dark, orange, cream, pink, white)
    bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, 0))
    bpy.context.object.name = "Story ground"
    bpy.context.object.data.materials.append(floor_mat)
    bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 4, 4), rotation=(math.pi/2, 0, 0))
    bpy.context.object.name = "Story backdrop"
    bpy.context.object.data.materials.append(wall_mat)
    # Miniature props provide a tangible story setting rather than the old studio demo.
    leaf_mat = clay("Leaf green", (.13,.29,.12))
    for x in (-2.5, 2.5):
        bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=.32, radius2=.22, depth=.42, location=(x, .25, .21))
        bpy.context.object.data.materials.append(cream)
        for i in range(5):
            a = i*math.tau/5
            ball("Garden leaf", (x+math.cos(a)*.27, .25, .66+random.random()*.25), (.12,.07,.22), leaf_mat)
    world = bpy.data.worlds.new("Story warm ambience")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (.22,.17,.12,1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = .45
    scene.world = world
    for name, loc, power, size, color, target in [
        ("Soft golden key", (-3,-4,6), 950, 4, (1,.76,.55), (0,0,1.4)),
        ("Warm rim", (3,1,4), 700, 3, (1,.55,.28), (0,0,1.5)),
        ("Face fill", (0,-4,2.5), 240, 3, (1,.90,.75), (0,0,1.7))]:
        bpy.ops.object.light_add(type="AREA", location=loc)
        light = bpy.context.object
        light.name = name
        light.data.energy = power
        light.data.shape = "DISK"
        light.data.size = size
        light.data.color = color
        light.rotation_euler = (Vector(target)-light.location).to_track_quat("-Z","Y").to_euler()
    bpy.ops.object.camera_add(location=(0,-10,3.1))
    camera = bpy.context.object
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 5.6
    camera.rotation_euler = (Vector((0,0,1.45))-camera.location).to_track_quat("-Z","Y").to_euler()
    scene.camera = camera

    actors = {}
    for index, character in enumerate(timeline["characters"]):
        actors[character["id"]] = actor(character, index, materials)

    # Scene cards, shot participation, motion beats and dialogue all come from the story.
    for sc in timeline["scenes"]:
        for shot in sc["shots"]:
            start, end = shot["frame_start"], shot["frame_end"]
            mid = (start + end) // 2
            label = text_object("Location_" + shot["id"], sc["location"], (0,-3.5,3.65), .22, title_mat)
            label.keyframe_insert(data_path="hide_render", frame=start-1)
            label.hide_render = False
            label.keyframe_insert(data_path="hide_render", frame=start)
            label.keyframe_insert(data_path="hide_render", frame=end)
            label.hide_render = True
            label.keyframe_insert(data_path="hide_render", frame=end+1)
            active = set(item["id"] for item in shot["characters"])
            for cid, (root, parts) in actors.items():
                visible = cid in active
                for obj in [root] + parts:
                    obj.hide_render = not visible
                    obj.keyframe_insert(data_path="hide_render", frame=start)
                    obj.keyframe_insert(data_path="hide_render", frame=end)
                if visible:
                    slot = sorted(active).index(cid)
                    target_x = (slot - (len(active)-1)/2) * 1.25
                    root.location = (target_x, 0, 0)
                    root.keyframe_insert(data_path="location", frame=start)
                    action = shot["action"].lower()
                    if any(word in action for word in ("berjalan", "melangkah", "mendekat", "maju")):
                        movement = 0.38
                    elif any(word in action for word in ("mundur", "menjauh")):
                        movement = -0.32
                    else:
                        movement = 0.10 if slot % 2 == 0 else -0.10
                    root.location = (target_x + movement, 0, .035)
                    root.keyframe_insert(data_path="location", frame=mid)
                    root.location = (target_x, 0, 0)
                    root.keyframe_insert(data_path="location", frame=end)
                    if any(word in action for word in ("menoleh", "melihat", "menatap")):
                        root.rotation_euler.z = -0.16 if slot % 2 == 0 else 0.16
                        root.keyframe_insert(data_path="rotation_euler", frame=mid)
                        root.rotation_euler.z = 0
                        root.keyframe_insert(data_path="rotation_euler", frame=end)
            camera.data.ortho_scale = 4.0 if re.search(r"close|close-up", shot["camera"], re.I) else 5.6
            camera.data.keyframe_insert(data_path="ortho_scale", frame=start)
            camera.data.keyframe_insert(data_path="ortho_scale", frame=end)
            # A subtitle card is timed to the shot; speaker name is included for clarity.
            lines = shot.get("dialogue", [])
            names = {c["id"]: c["name"] for c in timeline["characters"]}
            for line_index, line in enumerate(lines):
                line_start = start + (end-start+1) * line_index // len(lines)
                line_end = start + (end-start+1) * (line_index+1) // len(lines) - 1
                subtitle = text_object(
                    "Dialogue_" + shot["id"] + "_" + str(line_index+1),
                    names.get(line["speaker_id"], line["speaker_id"]) + ": " + line["text"],
                    (0,-3.55,.42), .17, title_mat
                )
                subtitle.keyframe_insert(data_path="hide_render", frame=line_start-1)
                subtitle.hide_render = False
                subtitle.keyframe_insert(data_path="hide_render", frame=line_start)
                subtitle.keyframe_insert(data_path="hide_render", frame=line_end)
                subtitle.hide_render = True
                subtitle.keyframe_insert(data_path="hide_render", frame=line_end+1)
            # The action remains traceable in scene metadata for future semantic animation.
            scene["shot_" + shot["id"] + "_action"] = shot["action"]
            scene["shot_" + shot["id"] + "_camera"] = shot["camera"]
            scene["shot_" + shot["id"] + "_location"] = sc["location"]

    scene.render.filepath = os.path.abspath(os.path.join(OUT, "frame_"))
    scene.frame_set(1)
    if os.environ.get("STUDIO_PREVIEW", "0") == "1":
        scene.render.resolution_x = 360
        scene.render.resolution_y = 640
        scene.render.filepath = os.path.abspath(os.path.join(OUT, "preview.png"))
        bpy.ops.render.render(write_still=True)
    else:
        bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main()
