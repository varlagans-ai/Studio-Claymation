"""Build and render a claymation episode from a compiled story timeline."""
import bpy
import json
import math
import os
import random
import re
import sys
import textwrap
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from studio.actions import classify_action, extract_actor_action

random.seed(29)
TIMELINE = os.environ.get("STUDIO_TIMELINE", "output/story_timeline.json")
OUT = "output"
CAMERA_ASPECT = 9.0 / 16.0
ANIMATION_RIGS = {}


def clay(name, color, roughness=0.94, bump_strength=0.12):
    material = bpy.data.materials.new(name)
    material.diffuse_color = (*color, 1)
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Roughness"].default_value = roughness
    noise = material.node_tree.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 38
    noise.inputs["Detail"].default_value = 3
    bump = material.node_tree.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = bump_strength
    bump.inputs["Distance"].default_value = 0.015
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


def block(name, location, dimensions, material, bevel=0.035):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = dimensions
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(material)
    if bevel:
        edge = obj.modifiers.new("Soft handmade edges", "BEVEL")
        edge.width = bevel
        edge.segments = 3
        obj.modifiers.new("Weighted normals", "WEIGHTED_NORMAL")
    return obj


def curve_tube(name, points, radius, material):
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.resolution_u = 16
    curve.bevel_depth = radius
    curve.bevel_resolution = 4
    spline = curve.splines.new("BEZIER")
    spline.bezier_points.add(len(points) - 1)
    for point, coordinate in zip(spline.bezier_points, points):
        point.co = coordinate
        point.handle_left_type = "AUTO"
        point.handle_right_type = "AUTO"
    obj = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(obj)
    curve.materials.append(material)
    return obj


def aim(camera, target):
    camera.rotation_euler = (Vector(target) - camera.location).to_track_quat("-Z", "Y").to_euler()


def text_object(name, body, location, size, material):
    curve = bpy.data.curves.new(name, "FONT")
    curve.body = body
    curve.size = size
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.space_line = 1.15
    curve.extrude = 0.0005
    obj = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = (math.pi / 2, 0, 0)
    curve.materials.append(material)
    return obj


def wrap_text(value, width=27):
    return "\n".join(textwrap.wrap(str(value), width=width, break_long_words=True, break_on_hyphens=False))


def timed_overlay(name, body, start, end, z, size, text_material, panel_material, panel_width=2.72, center_x=0.0):
    """Create a subtitle/location card that is hidden outside its own time range."""
    wrapped = wrap_text(body, 27)
    line_count = max(1, wrapped.count("\n") + 1)
    panel_height = max(0.30, 0.18 + line_count * size * 1.30)
    panel = block(
        name + "_panel",
        (center_x, -3.05, z),
        (panel_width, 0.055, panel_height),
        panel_material,
        0.045,
    )
    label = text_object(
        name,
        wrapped,
        (center_x, -3.09, z),
        size,
        text_material,
    )
    for obj in (panel, label):
        obj.hide_render = True
        obj.keyframe_insert(data_path="hide_render", frame=0)
        obj.hide_render = True
        obj.keyframe_insert(data_path="hide_render", frame=max(0, start - 1))
        obj.hide_render = False
        obj.keyframe_insert(data_path="hide_render", frame=start)
        obj.keyframe_insert(data_path="hide_render", frame=end)
        obj.hide_render = True
        obj.keyframe_insert(data_path="hide_render", frame=end + 1)
    return label


def pivot_for_parts(name, root, location, objects):
    """Create a joint pivot without changing the attached meshes' world transforms."""
    pivot = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(pivot)
    pivot.empty_display_type = "SPHERE"
    pivot.empty_display_size = 0.06
    pivot.parent = root
    pivot.location = location
    bpy.context.view_layer.update()

    # Parenting alone adds the pivot's transform to each mesh. Apply the inverse parent
    # matrix explicitly, then assert that every mesh stayed at its original world position.
    parent_inverse = pivot.matrix_world.inverted_safe()
    original_world = [(obj, obj.matrix_world.copy()) for obj in objects]
    for obj, world_matrix in original_world:
        obj.parent = pivot
        obj.matrix_parent_inverse = parent_inverse
        obj.matrix_world = world_matrix
    bpy.context.view_layer.update()
    for obj, world_matrix in original_world:
        offset = (obj.matrix_world.translation - world_matrix.translation).length
        if offset > 1e-4:
            raise RuntimeError(
                "Joint %s moved mesh %s by %.6f world units" % (name, obj.name, offset)
            )
    return pivot


def human_actor(character, index, root, materials):
    cid = character["id"]
    profile = (character.get("visual_profile") or "").lower()
    skin, hair, dark, cream, blue, accent, eye_white = materials

    if "hoodie hitam" in profile or cid.lower() == "raka":
        top = dark
        pants = dark
    elif "overall biru" in profile or "overalls" in profile:
        top = cream
        pants = blue
    elif "baju merah" in profile or "kaus merah" in profile:
        top = clay(cid + "_red_cloth", (.48, .055, .045), .97)
        pants = dark
    elif "baju hijau" in profile or "kaus hijau" in profile:
        top = clay(cid + "_green_cloth", (.10, .27, .12), .97)
        pants = dark
    else:
        # Stable, readable clothing variation without depending on Python hash randomization.
        palette = [(.20, .30, .42), (.38, .19, .13), (.20, .34, .24), (.38, .29, .14)]
        rgb = palette[sum(ord(ch) for ch in cid) % len(palette)]
        top = clay(cid + "_clothing", rgb, .97)
        pants = dark

    parts = []
    eye_objects = []
    head_parts = []
    brow_objects = []
    arm_pivots = []
    arm_sides = []
    leg_pivots = []
    leg_sides = []

    def add(obj):
        obj.parent = root
        parts.append(obj)
        return obj

    def add_head(obj):
        add(obj)
        head_parts.append(obj)
        return obj

    add(ball(cid + "_torso", (0, 0, 1.18), (.43, .31, .62), top))
    # Small neck tucked into the clothing.
    add(ball(cid + "_neck", (0, -.015, 1.77), (.16, .16, .20), skin))
    add_head(ball(cid + "_head", (0, -.045, 2.08), (.39, .34, .46), skin))
    for side in (-1, 1):
        add_head(ball(cid + "_ear", (side*.385, -.04, 2.09), (.095, .10, .14), skin))
        eye_white_obj = add_head(ball(cid + "_eye_white", (side*.145, -.355, 2.13), (.075, .035, .095), eye_white))
        pupil_obj = add_head(ball(cid + "_pupil", (side*.145, -.386, 2.13), (.032, .018, .050), dark))
        glint_obj = add_head(ball(cid + "_eye_glint", (side*.13, -.402, 2.16), (.014, .009, .018), eye_white))
        eye_objects.extend([eye_white_obj, pupil_obj, glint_obj])
        brow = ball(cid + "_eyebrow", (side*.145, -.36, 2.30), (.105, .035, .028), hair)
        brow.rotation_euler[1] = side * .08
        add(brow)
        brow_objects.append(brow)
        arm_obj = add(ball(cid + "_arm", (side*.49, -.015, 1.23), (.16, .19, .43), top))
        hand_obj = add(ball(cid + "_hand", (side*.51, -.045, .82), (.12, .13, .13), skin))
        leg_obj = add(ball(cid + "_leg", (side*.19, .02, .40), (.17, .20, .38), pants))
        shoe_obj = add(ball(cid + "_shoe", (side*.19, -.12, .14), (.20, .29, .12), dark))
        arm_pivots.append(pivot_for_parts(cid + ("_right_arm_joint" if side > 0 else "_left_arm_joint"), root, (side*.43, -.015, 1.58), [arm_obj, hand_obj]))
        arm_sides.append(side)
        leg_pivots.append(pivot_for_parts(cid + ("_right_leg_joint" if side > 0 else "_left_leg_joint"), root, (side*.19, .02, .66), [leg_obj, shoe_obj]))
        leg_sides.append(side)
    add_head(ball(cid + "_nose", (0, -.39, 2.04), (.055, .055, .065), skin))
    add_head(curve_tube(cid + "_smile", [(-.085, -.382, 1.91), (0, -.395, 1.89), (.085, -.382, 1.91)], .012, accent))
    open_mouth = add_head(ball(cid + "_mouth_open", (0, -.405, 1.90), (.045, .018, .004), dark))

    # Overalls are a separate front bib and straps over a cream shirt.
    if "overall biru" in profile or "overalls" in profile:
        add(ball(cid + "_overall_bib", (0, -.315, 1.30), (.275, .065, .30), blue))
        for side in (-1, 1):
            strap = block(
                cid + "_overall_strap",
                (side*.19, -.30, 1.58),
                (.085, .055, .42),
                blue,
                .025,
            )
            add(strap)
            add(ball(cid + "_overall_button", (side*.19, -.345, 1.43), (.035, .018, .035), accent))
        add(ball(cid + "_overall_pocket", (0, -.375, 1.25), (.105, .018, .09), accent))

    if "hoodie hitam" in profile or cid.lower() == "raka":
        # A hood rim, pocket and seam details distinguish the locked black-hoodie character.
        add(ball(cid + "_hood_back", (0, .20, 1.82), (.36, .22, .34), dark))
        add(ball(cid + "_hood_opening", (0, -.31, 1.82), (.25, .045, .13), hair))
        add(ball(cid + "_hoodie_pocket", (0, -.315, 1.12), (.23, .035, .12), dark))
        for side in (-1, 1):
            add(curve_tube(
                cid + "_drawstring",
                [(side*.08, -.34, 1.76), (side*.10, -.36, 1.52), (side*.10, -.36, 1.43)],
                .010,
                cream,
            ))

    # Curly fringe and side locks are identity cues for Raka; longer hair for Sari.
    if "hoodie hitam" in profile or cid.lower() == "raka":
        add_head(ball(cid + "_hair_cap", (0, .005, 2.43), (.43, .37, .24), hair))
        for row in range(3):
            count = 11 if row < 2 else 7
            for j in range(count):
                x = (j - (count - 1) / 2) * .073
                y = -.23 + row * .15
                add_head(ball(cid + "_curl", (x, y, 2.43 + row*.045), (.070, .075, .082), hair))
    else:
        add_head(ball(cid + "_hair_cap", (0, .025, 2.42), (.42, .37, .22), hair))
        if "sebahu" in profile or "bahu" in profile or "panjang" in profile:
            for side in (-1, 1):
                add_head(ball(cid + "_long_hair", (side*.31, .015, 2.08), (.13, .22, .48), hair))
        for j in range(9):
            x = (j - 4) * .085
            add_head(ball(cid + "_fringe", (x, -.29, 2.40), (.07, .07, .10), hair))
    head_pivot = pivot_for_parts(cid + "_head_joint", root, (0, -.045, 2.08), head_parts)
    brow_pivots = [
        pivot_for_parts(cid + ("_right_brow_joint" if side > 0 else "_left_brow_joint"), head_pivot, (side*.145, -.315, .22), [brow])
        for side, brow in zip((-1, 1), brow_objects)
    ]
    ANIMATION_RIGS[cid] = {
        "head": head_pivot,
        "brows": brow_pivots,
        "mouth": open_mouth,
        "mouth_rest_scale": open_mouth.scale.copy(),
        "arms": arm_pivots,
        "arm_sides": arm_sides,
        "legs": leg_pivots,
        "leg_sides": leg_sides,
        "eyes": eye_objects,
    }
    return parts


def cat_actor(character, root, materials):
    cid = character["id"]
    profile = (character.get("visual_profile") or "").lower()
    _, hair, dark, cream, blue, accent, eye_white = materials
    if "abu-abu" in profile or "gray" in profile or "grey" in profile:
        fur_color = (.42, .44, .47)
        stripe_color = (.16, .18, .21)
    elif "putih" in profile:
        fur_color = (.82, .80, .75)
        stripe_color = (.38, .36, .33)
    else:
        fur_color = (.78, .25, .035)
        stripe_color = (.30, .075, .018)
    orange = clay(cid + "_fur", fur_color, .97, .16)
    stripe = clay(cid + "_tabby_stripe", stripe_color, .97, .08)
    pink = clay(cid + "_ear_pink", (.70, .22, .23), .95, .08)
    parts = []
    eye_objects = []
    head_parts = []
    ear_objects = []
    leg_pivots = []
    leg_sides = []
    leg_offsets = []

    def add(obj):
        obj.parent = root
        parts.append(obj)
        return obj

    def add_head(obj):
        add(obj)
        head_parts.append(obj)
        return obj

    add(ball(cid + "_body", (0, .035, .72), (.43, .35, .47), orange))
    add(ball(cid + "_chest", (0, -.22, .78), (.27, .15, .30), cream))
    add_head(ball(cid + "_head", (0, -.075, 1.32), (.39, .33, .35), orange))
    for side in (-1, 1):
        ear = add_head(ball(cid + "_ear", (side*.25, -.04, 1.61), (.14, .12, .22), orange))
        inner_ear = add_head(ball(cid + "_ear_inner", (side*.26, -.145, 1.62), (.075, .025, .12), pink))
        ear_objects.append((side, ear, inner_ear))
        eye_rim = add_head(ball(cid + "_eye_rim", (side*.14, -.36, 1.36), (.095, .035, .11), cream))
        eye_obj = add_head(ball(cid + "_eye", (side*.14, -.391, 1.36), (.052, .020, .072), dark))
        eye_glint = add_head(ball(cid + "_eye_glint", (side*.125, -.407, 1.39), (.014, .008, .016), eye_white))
        eye_objects.extend([eye_rim, eye_obj, eye_glint])
        add_head(ball(cid + "_muzzle", (side*.085, -.375, 1.18), (.12, .065, .075), cream))
    add_head(ball(cid + "_nose", (0, -.435, 1.20), (.045, .03, .035), pink))
    add_head(curve_tube(cid + "_mouth", [(0, -.42, 1.17), (0, -.425, 1.12), (-.055, -.405, 1.10)], .009, dark))
    add_head(curve_tube(cid + "_mouth2", [(0, -.425, 1.12), (.055, -.405, 1.10)], .009, dark))
    open_mouth = add_head(ball(cid + "_mouth_open", (0, -.427, 1.13), (.045, .018, .003), dark))
    for j in range(5):
        x = (j - 2) * .085
        add_head(curve_tube(cid + "_forehead_stripe", [(x, -.385, 1.57), (x*.9, -.397, 1.51), (x*.75, -.385, 1.46)], .014, stripe))
    for side in (-1, 1):
        for j in range(3):
            z = .55 + j*.13
            add(curve_tube(
                cid + "_flank_stripe",
                [(side*.31, -.15, z), (side*.40, -.19, z+.07), (side*.34, -.22, z+.14)],
                .018,
                stripe,
            ))
        front_paw = add(ball(cid + "_front_paw", (side*.20, -.22, .16), (.14, .18, .11), orange))
        rear_paw = add(ball(cid + "_rear_paw", (side*.29, .18, .16), (.15, .18, .11), orange))
        leg_pivots.append(pivot_for_parts(cid + ("_front_right_leg_joint" if side > 0 else "_front_left_leg_joint"), root, (side*.20, -.22, .25), [front_paw]))
        leg_sides.append(side)
        leg_offsets.append(0.0 if side < 0 else math.pi)
        leg_pivots.append(pivot_for_parts(cid + ("_rear_right_leg_joint" if side > 0 else "_rear_left_leg_joint"), root, (side*.29, .18, .25), [rear_paw]))
        leg_sides.append(side)
        leg_offsets.append(math.pi if side < 0 else 0.0)
        for j in range(2):
            add_head(curve_tube(
                cid + "_whisker",
                [(side*.12, -.43, 1.18-j*.035), (side*.30, -.44, 1.18-j*.055), (side*.40, -.42, 1.16-j*.06)],
                .006,
                cream,
            ))
    tail_obj = add(curve_tube(
        cid + "_tail",
        [(.33, .17, .55), (.56, .18, .68), (.66, .14, .94), (.58, .08, 1.08)],
        .065,
        orange,
    ))
    tail_pivot = pivot_for_parts(cid + "_tail_joint", root, (.33, .17, .55), [tail_obj])
    head_pivot = pivot_for_parts(cid + "_head_joint", root, (0, -.075, 1.32), head_parts)
    ear_pivots = [
        (pivot_for_parts(cid + ("_right_ear_joint" if side > 0 else "_left_ear_joint"), head_pivot, (side*.25, .035, .29), [ear, inner]), side)
        for side, ear, inner in ear_objects
    ]
    ANIMATION_RIGS[cid] = {
        "head": head_pivot,
        "ears": ear_pivots,
        "legs": leg_pivots,
        "leg_sides": leg_sides,
        "leg_offsets": leg_offsets,
        "tail": tail_pivot,
        "mouth": open_mouth,
        "mouth_rest_scale": open_mouth.scale.copy(),
        "eyes": eye_objects,
    }
    return parts


def make_actor(character, index, materials):
    root = bpy.data.objects.new("ACTOR_" + character["id"], None)
    bpy.context.collection.objects.link(root)
    root.empty_display_type = "PLAIN_AXES"
    root.location = (0, 0, 0)
    root.hide_render = True
    root.keyframe_insert(data_path="hide_render", frame=0)
    profile = (character.get("visual_profile") or "").lower()
    cid = character["id"]
    if any(word in profile for word in ("kucing", "cat", "tabby")) or "mimi" in cid.lower():
        parts = cat_actor(character, root, materials)
        if "anak kucing" in profile or "kitten" in profile:
            root.scale = (.72, .72, .72)
        elif "kucing dewasa" in profile or "induk" in cid.lower():
            root.scale = (1.06, 1.06, 1.06)
        kind = "cat"
    else:
        parts = human_actor(character, index, root, materials)
        kind = "human"
    for part in parts:
        part.hide_render = True
        part.keyframe_insert(data_path="hide_render", frame=0)
    root["character_id"] = cid
    root["character_name"] = character["name"]
    root["visual_profile"] = character.get("visual_profile", "")
    root["actor_kind"] = kind
    return root, parts, kind


def make_scene_props(location, scene_id, start, end, materials):
    """Build a small location-specific set and key it to the matching scene."""
    wood, green, flower, stone = materials
    phrase = location.lower()
    props = []

    def add(obj):
        props.append(obj)
        return obj

    is_garden = any(word in phrase for word in ("kebun", "taman", "halaman", "pot"))
    if is_garden:
        for x in (-2.2, -1.1, 1.1, 2.2):
            add(block(scene_id + "_fence_post", (x, 1.30, 1.12), (.12, .15, 2.20), wood, .025))
        for z in (.55, 1.45):
            add(block(scene_id + "_fence_rail", (0, 1.30, z), (4.55, .14, .12), wood, .025))
        # A small gate gives the opening location a recognizable focal prop.
        if "pintu" in phrase or "gerbang" in phrase:
            add(block(scene_id + "_gate", (0, 1.17, .88), (.90, .12, 1.45), wood, .035))
        for x in (-1.85, 1.85):
            bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=.28, radius2=.20, depth=.42, location=(x, .35, .22))
            pot = bpy.context.object
            pot.name = scene_id + "_flower_pot"
            pot.data.materials.append(stone)
            add(pot)
            for j in range(5):
                angle = j * math.tau / 5
                center = (x + math.cos(angle)*.23, .30, .65 + (j%2)*.10)
                leaf = ball(scene_id + "_plant_leaf", center, (.10,.07,.20), green)
                add(leaf)
            bloom = ball(scene_id + "_flower", (x, .22, .88), (.11,.09,.11), flower)
            add(bloom)
    elif any(word in phrase for word in ("kamar", "ruang", "dapur", "dalam")):
        add(block(scene_id + "_interior_cabinet", (-1.6, 1.40, 1.0), (.65,.38,2.0), wood, .05))
        add(block(scene_id + "_interior_shelf", (1.45, 1.35, 1.55), (1.0,.28,.12), wood, .03))
        for x in (-.9, .9):
            add(ball(scene_id + "_decor", (x, 1.25, 1.75), (.20,.14,.22), flower))
    else:
        for x in (-2.0, 2.0):
            add(block(scene_id + "_boundary", (x, 1.4, .75), (.18,.16,1.5), wood, .025))

    for obj in props:
        obj.hide_render = True
        obj.keyframe_insert(data_path="hide_render", frame=0)
        obj.hide_render = True
        obj.keyframe_insert(data_path="hide_render", frame=max(0, start - 1))
        obj.hide_render = False
        obj.keyframe_insert(data_path="hide_render", frame=start)
        obj.keyframe_insert(data_path="hide_render", frame=end)
        obj.hide_render = True
        obj.keyframe_insert(data_path="hide_render", frame=end + 1)
    return props


def active_character_positions(active_ids, actor_records):
    count = len(active_ids)
    spacing = 1.25
    return {
        cid: (index - (count - 1) / 2) * spacing
        for index, cid in enumerate(active_ids)
    }


def animate_actor(root, cid, character_names, action, start, mid, end, target_x, slot, dialogue_text=""):
    # Preserve canonical scale so kitten/adult proportions remain stable between shots.
    base_scale = root.scale.copy()
    root.location = (target_x, 0, 0)
    root.rotation_euler = (0, 0, 0)
    root.scale = base_scale
    root.keyframe_insert(data_path="location", frame=start)
    root.keyframe_insert(data_path="rotation_euler", frame=start)
    root.keyframe_insert(data_path="scale", frame=start)

    motion_text = extract_actor_action(action, character_names[cid], list(character_names.values()))
    cues = classify_action(motion_text + " " + dialogue_text)
    movement = .30 if cues["walk"] else (-.28 if cues["retreat"] else (.035 if slot % 2 == 0 else -.035))
    root.location = (target_x + movement, 0, .035)
    if cues["turn"] or cues["listen"]:
        root.rotation_euler.z = -.13 if slot % 2 == 0 else .13
    if cues["crouch"]:
        root.scale.z = base_scale.z * .82
    root.keyframe_insert(data_path="location", frame=mid)
    root.keyframe_insert(data_path="rotation_euler", frame=mid)
    root.keyframe_insert(data_path="scale", frame=mid)

    rig = ANIMATION_RIGS.get(cid, {})
    span = max(1, end - start)
    sample_frames = sorted({
        start + round(span * fraction)
        for fraction in (0, .125, .25, .375, .5, .625, .75, .875, 1)
    })
    walking = cues["walk"] or cues["retreat"]
    reaching = cues["reach"] or cues["point"]

    for pivots, sides, is_arm, offsets in (
        (rig.get("arms", []), rig.get("arm_sides", []), True, []),
        (rig.get("legs", []), rig.get("leg_sides", []), False, rig.get("leg_offsets", [])),
    ):
        for index, (pivot, side) in enumerate(zip(pivots, sides)):
            offset = offsets[index] if index < len(offsets) else (0 if side < 0 else math.pi)
            for frame in sample_frames:
                t = (frame - start) / span
                pivot.rotation_euler = (0.0, 0.0, 0.0)
                if walking:
                    phase = math.tau * 2.0 * t + offset
                    amplitude = .38 if is_arm else (.25 if rig.get("tail") else .52)
                    pivot.rotation_euler[0] = amplitude * math.sin(phase)
                elif is_arm and reaching and side > 0:
                    lift = math.sin(math.pi * min(1.0, max(0.0, t / .35))) if t < .35 else (1.0 if t < .78 else max(0.0, (1.0 - t) / .22))
                    pivot.rotation_euler[1] = -side * 0.82 * lift
                    if cues["wave"]:
                        pivot.rotation_euler[0] = 0.24 * math.sin(math.tau * 3.0 * t) * lift
                pivot.keyframe_insert(data_path="rotation_euler", frame=frame)

    head = rig.get("head")
    if head:
        for frame in sample_frames:
            t = (frame - start) / span
            pulse = math.sin(math.pi * t)
            yaw = (0.22 if slot % 2 == 0 else -0.22) * pulse if cues["turn"] or cues["listen"] else 0.0
            roll = (0.12 if slot % 2 == 0 else -0.12) * pulse if cues["curious"] else 0.0
            pitch = (0.16 * pulse if cues["lower_head"] else (-0.10 * pulse if cues["surprised"] else (0.08 * pulse if cues["sad"] else (-0.045 * pulse if cues["happy"] else 0.0))))
            head.rotation_euler = (pitch, yaw, roll)
            head.keyframe_insert(data_path="rotation_euler", frame=frame)

    for ear, side in rig.get("ears", []):
        for frame in sample_frames:
            t = (frame - start) / span
            pulse = math.sin(math.pi * t)
            perk = .24 * pulse if cues["ear_raise"] or cues["curious"] else .025 * math.sin(math.tau * t)
            ear.rotation_euler = (perk, side * .06 * pulse, 0.0)
            ear.keyframe_insert(data_path="rotation_euler", frame=frame)

    for brow in rig.get("brows", []):
        base_location = brow.location.copy()
        for frame in sample_frames:
            t = (frame - start) / span
            pulse = math.sin(math.pi * t)
            lift = .045 if cues["surprised"] else (.025 if cues["happy"] else 0.0)
            brow.location = (base_location.x, base_location.y, base_location.z + lift * pulse)
            brow.keyframe_insert(data_path="location", frame=frame)

    tail = rig.get("tail")
    if tail:
        for frame in sample_frames:
            t = (frame - start) / span
            amplitude = .22 if cues["walk"] or cues["curious"] or cues["happy"] else .10
            tail.rotation_euler = (0, 0, amplitude * math.sin(math.tau * 2.0 * t))
            tail.keyframe_insert(data_path="rotation_euler", frame=frame)

    mouth = rig.get("mouth")
    if mouth:
        base_mouth_scale = rig.get("mouth_rest_scale", mouth.scale.copy())
        mouth.scale = base_mouth_scale
        if cues["meow"] or dialogue_text:
            for fraction, amount in ((0, .15), (.20, 1.0), (.42, .15), (.62, 1.0), (.82, .15), (1, .15)):
                frame = start + round(span * fraction)
                mouth.scale = (base_mouth_scale.x, base_mouth_scale.y, max(.001, base_mouth_scale.z * (4.0 if amount >= 1.0 else amount)))
                mouth.keyframe_insert(data_path="scale", frame=frame)
        else:
            mouth.scale = base_mouth_scale
            mouth.keyframe_insert(data_path="scale", frame=start)
            mouth.keyframe_insert(data_path="scale", frame=end)

    # Natural eye blinks; the eye meshes follow the character's head pivot.
    for eye in rig.get("eyes", []):
        eye_base_scale = eye.scale.copy()
        eye.scale = eye_base_scale
        eye.keyframe_insert(data_path="scale", frame=start)
        for fraction in (.32, .72):
            blink_frame = start + round(span * fraction)
            eye.scale = (eye_base_scale.x, eye_base_scale.y, eye_base_scale.z * .10)
            eye.keyframe_insert(data_path="scale", frame=blink_frame)
            eye.scale = eye_base_scale
            eye.keyframe_insert(data_path="scale", frame=min(end, blink_frame + 2))
        eye.scale = eye_base_scale
        eye.keyframe_insert(data_path="scale", frame=end)

    root.location = (target_x, 0, 0)
    root.rotation_euler = (0, 0, 0)
    root.scale = base_scale
    root.keyframe_insert(data_path="location", frame=end)
    root.keyframe_insert(data_path="rotation_euler", frame=end)
    root.keyframe_insert(data_path="scale", frame=end)


def validate_built_scene(scene, timeline, actors, subtitles):
    if scene.frame_end != timeline["total_frames"]:
        raise RuntimeError(
            "Frame range mismatch: Blender has %s, timeline has %s"
            % (scene.frame_end, timeline["total_frames"])
        )
    expected_actor_ids = {item["id"] for item in timeline["characters"]}
    actual_actor_ids = {record[0]["character_id"] for record in actors.values()}
    if actual_actor_ids != expected_actor_ids:
        raise RuntimeError("Blender actor registry does not match the story character registry")
    for cid, (_, _, kind) in actors.items():
        rig = ANIMATION_RIGS.get(cid, {})
        if not rig.get("head") or len(rig.get("eyes", [])) < 2:
            raise RuntimeError("Character %s is missing its head or eye rig" % cid)
        if kind == "human" and (len(rig.get("arms", [])) != 2 or len(rig.get("legs", [])) != 2 or len(rig.get("brows", [])) != 2 or not rig.get("mouth")):
            raise RuntimeError("Human character %s has an incomplete limb or brow rig" % cid)
        if kind == "cat" and (len(rig.get("legs", [])) != 4 or len(rig.get("ears", [])) != 2 or not rig.get("tail") or not rig.get("mouth")):
            raise RuntimeError("Cat character %s has an incomplete paw, ear, tail, or mouth rig" % cid)
    expected_dialogue = sum(
        len(shot.get("dialogue", []))
        for story_scene in timeline["scenes"]
        for shot in story_scene["shots"]
    )
    actual_dialogue = sum(len(lines) for lines in subtitles.values())
    if actual_dialogue != expected_dialogue:
        raise RuntimeError(
            "Dialogue overlay count mismatch: Blender has %s, story has %s"
            % (actual_dialogue, expected_dialogue)
        )

    for story_scene in timeline["scenes"]:
        for shot in story_scene["shots"]:
            frame = shot["frame_start"]
            scene.frame_set(frame)
            active = {item["id"] for item in shot["characters"]}
            for cid, (root, parts, kind) in actors.items():
                if root.hide_render != (cid not in active):
                    raise RuntimeError("Character visibility mismatch for %s at frame %s" % (cid, frame))
                if cid in active:
                    scene.frame_set(shot["frame_end"])
                    profile = str(root.get("visual_profile", "")).lower()
                    if kind == "cat" and ("anak kucing" in profile or "kitten" in profile):
                        expected_scale = (0.72, 0.72, 0.72)
                    elif kind == "cat" and ("kucing dewasa" in profile or "induk" in cid.lower()):
                        expected_scale = (1.06, 1.06, 1.06)
                    else:
                        expected_scale = (1.0, 1.0, 1.0)
                    actual_scale = tuple(root.scale)
                    if any(abs(actual - expected) > 0.001 for actual, expected in zip(actual_scale, expected_scale)):
                        raise RuntimeError(
                            "Actor %s root scale drifted by shot end: %s (expected %s)"
                            % (cid, actual_scale, expected_scale)
                        )
                    scene.frame_set(frame)
            for subtitle in subtitles.get(shot["id"], []):
                scene.frame_set(subtitle["start"])
                if subtitle["text"].hide_render:
                    raise RuntimeError("Dialogue subtitle is hidden during its assigned time range")
                scene.frame_set(subtitle["end"] + 1)
                if not subtitle["text"].hide_render:
                    raise RuntimeError("Dialogue subtitle leaks into the next dialogue time range")
    scene.frame_set(1)
    return {
        "characters": len(actors),
        "scenes": len(timeline["scenes"]),
        "shots": sum(len(item["shots"]) for item in timeline["scenes"]),
        "dialogue_lines": expected_dialogue,
        "frames": timeline["total_frames"],
    }


def build_scene(timeline):
    ANIMATION_RIGS.clear()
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
    if hasattr(scene, "eevee") and hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = int(os.environ.get("STUDIO_EEVEE_SAMPLES", "16"))
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "Medium High Contrast"
    os.makedirs(OUT, exist_ok=True)

    floor_mat = clay("Warm handmade ground", (.38, .29, .22))
    wall_mat = clay("Warm muted garden backdrop", (.27, .32, .25))
    skin = clay("Warm peach skin", (.62, .34, .25), .94, .08)
    hair = clay("Dark sculpted hair", (.035, .022, .018), .97, .10)
    dark = clay("Charcoal hoodie and details", (.025, .032, .045), .97, .12)
    cream = clay("Warm cream fabric", (.82, .70, .53), .95, .08)
    blue = clay("Denim blue overall", (.055, .19, .42), .97, .10)
    accent = clay("Rose detail clay", (.68, .24, .23), .94, .07)
    eye_white = clay("Warm ivory eyes", (.96, .89, .78), .55, .02)
    wood = clay("Garden walnut wood", (.22, .095, .045), .96, .06)
    green = clay("Leaf green", (.12, .27, .12), .96, .10)
    flower = clay("Soft flower clay", (.76, .30, .25), .90, .08)
    stone = clay("Terracotta and stone", (.43, .22, .13), .96, .06)
    text_mat = clay("Ivory story lettering", (.99, .95, .84), .65, .02)
    panel_mat = clay("Deep warm subtitle panel", (.035, .045, .055), .98, .02)
    materials = (skin, hair, dark, cream, blue, accent, eye_white)

    bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, -.03))
    bpy.context.object.name = "Story ground"
    bpy.context.object.data.materials.append(floor_mat)
    bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 4, 3.4), rotation=(math.pi/2, 0, 0))
    bpy.context.object.name = "Story backdrop"
    bpy.context.object.data.materials.append(wall_mat)

    world = bpy.data.worlds.new("Story warm ambience")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (.20, .17, .13, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = .28
    scene.world = world
    for name, location, energy, size, color, target in [
        ("Soft golden key", (-3, -4, 6), 560, 4, (1, .82, .66), (0, 0, 1.4)),
        ("Warm rim", (3, 1, 4), 420, 3, (1, .66, .42), (0, 0, 1.5)),
        ("Face fill", (0, -4, 2.5), 145, 3, (1, .92, .82), (0, 0, 1.7)),
    ]:
        bpy.ops.object.light_add(type="AREA", location=location)
        light = bpy.context.object
        light.name = name
        light.data.energy = energy
        light.data.shape = "DISK"
        light.data.size = size
        light.data.color = color
        aim(light, target)

    bpy.ops.object.camera_add(location=(0, -10, 3.1))
    camera = bpy.context.object
    camera.name = "Story camera"
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 5.3
    aim(camera, (0, 0, 1.4))
    scene.camera = camera

    actors = {}
    character_names = {}
    for index, character in enumerate(timeline["characters"]):
        cid = character["id"]
        actors[cid] = make_actor(character, index, materials)
        character_names[cid] = character["name"]

    subtitles = {}
    story_set_materials = (wood, green, flower, stone)
    for story_scene in timeline["scenes"]:
        first_shot = story_scene["shots"][0]
        last_shot = story_scene["shots"][-1]
        scene_start = first_shot["frame_start"]
        scene_end = last_shot["frame_end"]
        make_scene_props(
            story_scene["location"],
            story_scene["id"],
            scene_start,
            scene_end,
            story_set_materials,
        )
        for shot in story_scene["shots"]:
            start = shot["frame_start"]
            end = shot["frame_end"]
            mid = (start + end) // 2
            active_ids = [item["id"] for item in shot["characters"]]
            positions = active_character_positions(active_ids, actors)
            for cid, (root, parts, _) in actors.items():
                visible = cid in positions
                for obj in [root] + parts:
                    obj.hide_render = not visible
                    obj.keyframe_insert(data_path="hide_render", frame=start)
                    obj.keyframe_insert(data_path="hide_render", frame=end)
                if visible:
                    slot = active_ids.index(cid)
                    animate_actor(
                        root,
                        cid,
                        character_names,
                        shot["action"],
                        start,
                        mid,
                        end,
                        positions[cid],
                        slot,
                        " ".join(line["text"] for line in shot.get("dialogue", []) if line["speaker_id"] == cid),
                    )

            camera_note = shot["camera"].lower()
            close_up = bool(re.search(r"close|close-up|detail", camera_note))
            focus_id = active_ids[0] if active_ids else None
            for cid in active_ids:
                name = character_names[cid].lower()
                if name and name in camera_note:
                    focus_id = cid
                    break
            if shot.get("dialogue"):
                speaker = shot["dialogue"][0]["speaker_id"]
                if close_up:
                    focus_id = speaker
            if close_up and focus_id is not None:
                focus_x = positions[focus_id]
            elif positions:
                focus_x = (min(positions.values()) + max(positions.values())) / 2
            else:
                focus_x = 0.0
            spacing = 1.25
            group_width = max(1.8, (len(active_ids) - 1) * spacing + 1.55)
            wide_scale = max(5.5, group_width / CAMERA_ASPECT + .12)
            target_z = 1.35
            if close_up and focus_id is not None:
                shot_scale = 3.95 if actors[focus_id][2] == "cat" else 4.25
                target_z = 1.42 if actors[focus_id][2] == "cat" else 1.72
            else:
                shot_scale = wide_scale
            if close_up and ("over-the-shoulder" in camera_note or "over the shoulder" in camera_note):
                focus_x += -.25
            camera.location = (focus_x, -10, target_z + 1.55)
            aim(camera, (focus_x, 0, target_z))
            camera.keyframe_insert(data_path="location", frame=start)
            camera.keyframe_insert(data_path="rotation_euler", frame=start)
            camera.data.ortho_scale = shot_scale + (.25 if "push-in" in camera_note else 0)
            camera.data.keyframe_insert(data_path="ortho_scale", frame=start)
            camera.location = (focus_x, -10, target_z + 1.55)
            aim(camera, (focus_x, 0, target_z))
            camera.keyframe_insert(data_path="location", frame=end)
            camera.keyframe_insert(data_path="rotation_euler", frame=end)
            camera.data.ortho_scale = shot_scale
            camera.data.keyframe_insert(data_path="ortho_scale", frame=end)

            scene_label = timed_overlay(
                "Location_" + shot["id"],
                story_scene["location"],
                start,
                end,
                3.0 if close_up else 3.35,
                .115,
                text_mat,
                panel_mat,
                max(1.80, min(2.70, shot_scale * CAMERA_ASPECT - .14)),
                center_x=focus_x,
            )
            lines = shot.get("dialogue", [])
            subtitles[shot["id"]] = []
            for line_index, line in enumerate(lines):
                line_start = start + (end - start + 1) * line_index // len(lines)
                line_end = start + (end - start + 1) * (line_index + 1) // len(lines) - 1
                dialogue_text = "%s: %s" % (
                    character_names[line["speaker_id"]],
                    line["text"],
                )
                subtitle = timed_overlay(
                    "Dialogue_%s_%s" % (shot["id"], line_index + 1),
                    dialogue_text,
                    line_start,
                    line_end,
                    .42,
                    .105,
                    text_mat,
                    panel_mat,
                    max(1.80, min(2.70, shot_scale * CAMERA_ASPECT - .14)),
                    center_x=focus_x,
                )
                subtitles[shot["id"]].append({
                    "start": line_start,
                    "end": line_end,
                    "text": subtitle,
                })

            scene["shot_" + shot["id"] + "_action"] = shot["action"]
            scene["shot_" + shot["id"] + "_camera"] = shot["camera"]
            scene["shot_" + shot["id"] + "_location"] = story_scene["location"]

    # Keep every actor hidden outside the declared timeline.
    for root, parts, _ in actors.values():
        for obj in [root] + parts:
            obj.hide_render = True
            obj.keyframe_insert(data_path="hide_render", frame=timeline["total_frames"] + 1)

    report = validate_built_scene(scene, timeline, actors, subtitles)
    return scene, report


def render_previews(scene, timeline):
    scene.render.resolution_x = 360
    scene.render.resolution_y = 640
    for story_scene in timeline["scenes"]:
        for shot in story_scene["shots"]:
            frame = (shot["frame_start"] + shot["frame_end"]) // 2
            scene.frame_set(frame)
            safe_id = re.sub(r"[^A-Za-z0-9_-]+", "_", shot["id"])
            scene.render.filepath = os.path.abspath(os.path.join(OUT, "preview_%s.png" % safe_id))
            bpy.ops.render.render(write_still=True)
    first = timeline["scenes"][0]["shots"][0]
    scene.frame_set((first["frame_start"] + first["frame_end"]) // 2)
    scene.render.filepath = os.path.abspath(os.path.join(OUT, "preview.png"))
    bpy.ops.render.render(write_still=True)


def render_full_animation(scene, timeline):
    """Render numbered PNG frames individually and report progress to the CI log."""
    total = int(timeline["total_frames"])
    for frame in range(1, total + 1):
        scene.frame_set(frame)
        scene.render.filepath = os.path.abspath(os.path.join(OUT, "frame_%04d.png" % frame))
        bpy.ops.render.render(write_still=True)
        if frame == 1 or frame % 12 == 0 or frame == total:
            print("RENDER_PROGRESS: frame %s/%s" % (frame, total), flush=True)


def main():
    with open(TIMELINE, encoding="utf-8") as handle:
        timeline = json.load(handle)
    scene, report = build_scene(timeline)
    print("STORY_SCENE_VALID: " + json.dumps(report, ensure_ascii=False))
    if os.environ.get("STUDIO_VALIDATE_ONLY", "0") == "1":
        return
    scene.render.filepath = os.path.abspath(os.path.join(OUT, "frame_"))
    if os.environ.get("STUDIO_PREVIEW", "0") == "1":
        render_previews(scene, timeline)
    else:
        render_full_animation(scene, timeline)


if __name__ == "__main__":
    main()
