import bpy, math, os
from mathutils import Vector

# Studio Claymation: first procedural portrait scene.
def mat(name, color, texture=True):
    """Handmade clay / fabric shader with layered, tactile surface detail."""
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1)
    m.use_nodes = True
    nodes = m.node_tree.nodes
    links = m.node_tree.links
    bs = nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (*color, 1)
    bs.inputs["Roughness"].default_value = 0.9

    # Clay should look matte and softly imperfect, never like shiny plastic.
    if "Specular IOR Level" in bs.inputs:
        bs.inputs["Specular IOR Level"].default_value = 0.22
    if "Subsurface Weight" in bs.inputs and ("skin" in name.lower()):
        bs.inputs["Subsurface Weight"].default_value = 0.055
        bs.inputs["Subsurface Radius"].default_value = (1.0, 0.42, 0.24)

    if texture:
        # Broad, subtle color variation gives the clay a handmade appearance.
        broad = nodes.new("ShaderNodeTexNoise")
        broad.inputs["Scale"].default_value = 7.0
        broad.inputs["Detail"].default_value = 3.0
        broad.inputs["Roughness"].default_value = 0.72
        ramp = nodes.new("ShaderNodeValToRGB")
        low = tuple(max(0.0, c * 0.82) for c in color) + (1,)
        high = tuple(min(1.0, c * 1.12 + 0.008) for c in color) + (1,)
        ramp.color_ramp.elements[0].position = 0.18
        ramp.color_ramp.elements[0].color = low
        ramp.color_ramp.elements[1].position = 0.82
        ramp.color_ramp.elements[1].color = high
        links.new(broad.outputs["Fac"], ramp.inputs["Fac"])
        links.new(ramp.outputs["Color"], bs.inputs["Base Color"])

        # Fine pores / tiny sculpting marks. Keep the bump restrained.
        fine = nodes.new("ShaderNodeTexNoise")
        fine.inputs["Scale"].default_value = 58.0
        fine.inputs["Detail"].default_value = 2.5
        fine.inputs["Roughness"].default_value = 0.78
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.19
        bump.inputs["Distance"].default_value = 0.014
        links.new(fine.outputs["Fac"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], bs.inputs["Normal"])
    return m

def ball(name, loc, scale, material):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=20, location=loc)
    o=bpy.context.object; o.name=name; o.scale=scale
    bpy.ops.object.shade_smooth(); o.data.materials.append(material)
    return o

def rod(name, a, b, radius, material):
    mid=(Vector(a)+Vector(b))/2; d=Vector(b)-Vector(a)
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=radius, depth=d.length, location=mid)
    o=bpy.context.object; o.name=name
    o.rotation_mode="QUATERNION"; o.rotation_quaternion=d.to_track_quat("Z","Y")
    bevel=o.modifiers.new("Soft clay edges","BEVEL"); bevel.width=radius*0.3; bevel.segments=3
    o.modifiers.new("Weighted normals","WEIGHTED_NORMAL"); o.data.materials.append(material)
    return o

def main():
    bpy.ops.object.select_all(action="SELECT"); bpy.ops.object.delete(use_global=False)
    hoodie=mat("Charcoal black hoodie",(0.018,0.022,0.03))
    skin=mat("Warm clay skin",(0.58,0.29,0.18))
    hair=mat("Dark curly hair",(0.035,0.018,0.012))
    eye=mat("Eye ivory",(0.92,0.86,0.72),False)
    dark=mat("Pupils and details",(0.025,0.012,0.008),False)
    orange=mat("Orange cat",(0.82,0.25,0.045))
    stripe=mat("Tabby stripes",(0.30,0.075,0.018))
    pink=mat("Pink details",(0.55,0.12,0.13),False)
    groundmat=mat("Warm miniature floor",(0.32,0.22,0.14))

    bpy.ops.mesh.primitive_plane_add(size=200, location=(0,0,-0.08))
    bpy.context.object.data.materials.append(groundmat)

    # Main young man, black hoodie, thick dark curls and expressive face.
    torso=ball("Young man hoodie body",(-0.72,0,1.18),(0.60,0.38,0.78),hoodie)
    ball("Hood",(-0.72,0.12,1.78),(0.53,0.43,0.58),hoodie)
    ball("Neck",(-0.72,-0.015,1.86),(0.19,0.18,0.24),skin)
    head=ball("Main character face",(-0.72,-0.06,2.25),(0.48,0.39,0.52),skin)
    ball("Hair cap",(-0.72,0.005,2.60),(0.50,0.40,0.30),hair)
    for i in range(11):
        ang=math.pi*i/10
        ball("Sculpted hair curl",(-0.72+math.cos(ang)*0.43,-0.10,2.58+math.sin(ang)*0.16),(0.13,0.13,0.14),hair)
    for x in (-0.89,-0.55):
        ball("Eye white",(x,-0.414,2.31),(0.085,0.035,0.105),eye)
        ball("Eye pupil",(x,-0.447,2.30),(0.039,0.022,0.055),dark)
        ball("Thick eyebrow",(x,-0.425,2.45),(0.12,0.045,0.035),hair)
    ball("Nose",(-0.72,-0.47,2.20),(0.075,0.07,0.08),skin)
    # Smile as a small curved bevelled line.
    cv=bpy.data.curves.new("Friendly smile","CURVE"); cv.dimensions="3D"; cv.bevel_depth=0.012; cv.bevel_resolution=3
    sp=cv.splines.new("BEZIER"); sp.bezier_points.add(2)
    for p,co in zip(sp.bezier_points,[(-0.83,-0.438,2.10),(-0.72,-0.46,2.075),(-0.61,-0.438,2.10)]):
        p.co=co; p.handle_left_type="AUTO"; p.handle_right_type="AUTO"
    smile=bpy.data.objects.new("Clay smile",cv); bpy.context.collection.objects.link(smile); cv.materials.append(dark)

    left=rod("Left sleeve",(-1.18,0,1.55),(-1.48,-0.04,1.03),0.16,hoodie)
    right=rod("Right waving sleeve",(-0.26,0,1.55),(0.04,-0.04,1.18),0.16,hoodie)
    hand=ball("Waving hand",(0.04,-0.05,1.15),(0.14,0.12,0.15),skin)
    for x in (-0.98,-0.46):
        rod("Trousers",(x,0,0.70),(x,0,0.18),0.19,hoodie)
        ball("Shoes",(x,-0.12,0.10),(0.25,0.38,0.12),dark)

    # Chubby orange striped companion cat.
    body=ball("Chubby orange cat",(0.95,0.02,0.48),(0.53,0.40,0.43),orange)
    cathead=ball("Cat head",(0.98,-0.04,1.00),(0.40,0.34,0.36),orange)
    for x in (0.70,1.25):
        ear=ball("Cat ear",(x,-0.02,1.30),(0.16,0.14,0.24),orange)
        ear.rotation_euler[1]= -0.25 if x<1 else 0.25
        ball("Inner ear",(x,-0.15,1.31),(0.075,0.035,0.13),pink)
    for x in (0.84,1.12):
        ball("Cat eye",(x,-0.355,1.06),(0.055,0.025,0.075),eye)
        ball("Cat pupil",(x,-0.38,1.055),(0.025,0.018,0.045),dark)
    ball("Cat nose",(0.98,-0.39,0.94),(0.045,0.03,0.035),pink)
    for x,z in ((0.78,1.22),(0.98,1.29),(1.18,1.22),(0.67,0.55),(1.20,0.55)):
        ball("Tabby marking",(x,-0.20,z),(0.055,0.035,0.13),stripe)
    tail=rod("Cat tail",(1.35,0.12,0.48),(1.62,0.12,0.88),0.09,orange)

    # Tiny miniature set dressing.
    prop=mat("Terracotta crate",(0.38,0.12,0.055))
    bpy.ops.mesh.primitive_cube_add(size=1,location=(-1.65,0.35,0.22))
    crate=bpy.context.object; crate.name="Miniature crate"; crate.scale=(0.42,0.38,0.22)
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); crate.data.materials.append(prop)
    bevel=crate.modifiers.new("Rounded corners","BEVEL"); bevel.width=0.08; bevel.segments=4

    world=bpy.context.scene.world; world.color=(0.22,0.22,0.22)
    bpy.ops.object.light_add(type="AREA",location=(-3.5,-4.5,6))
    key=bpy.context.object; key.name="Warm softbox"; key.data.energy=850; key.data.shape="DISK"; key.data.size=5
    bpy.ops.object.light_add(type="AREA",location=(3,1.5,4))
    fill=bpy.context.object; fill.name="Rim light"; fill.data.energy=500; fill.data.size=3
    bpy.ops.object.camera_add(location=(0,-8.5,2.25))
    cam=bpy.context.object; cam.name="Portrait camera"
    target=Vector((0,0,1.35)); cam.rotation_euler=(target-cam.location).to_track_quat("-Z","Y").to_euler()
    cam.data.type="ORTHO"; cam.data.ortho_scale=4.8; bpy.context.scene.camera=cam

    scene=bpy.context.scene; scene.frame_start=1; scene.frame_end=120
    for frame,angle in ((1,0.0),(30,0.0),(48,0.28),(66,0.0),(90,0.18),(120,0.0)):
        right.rotation_euler[1]=angle; right.keyframe_insert(data_path="rotation_euler",frame=frame)
        hand.location.z=1.15+angle*0.55; hand.keyframe_insert(data_path="location",frame=frame)
    for frame,z in ((1,0.48),(30,0.48),(45,0.55),(60,0.48),(90,0.53),(120,0.48)):
        body.location.z=z; body.keyframe_insert(data_path="location",frame=frame)
    for frame,angle in ((1,-0.2),(30,0.15),(60,-0.2),(90,0.15),(120,-0.2)):
        tail.rotation_euler[1]=angle; tail.keyframe_insert(data_path="rotation_euler",frame=frame)

    # Choose an Eevee engine identifier supported by this Blender build.
    available_engines = {item.identifier for item in scene.render.bl_rna.properties["engine"].enum_items}
    if "BLENDER_EEVEE_NEXT" in available_engines:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    elif "BLENDER_EEVEE" in available_engines:
        scene.render.engine = "BLENDER_EEVEE"
    else:
        raise RuntimeError(f"No supported Eevee engine found. Available: {sorted(available_engines)}")
    # Cloud runner is CPU-rendering Eevee; use a lighter portrait render preset.
    # Keep exact 9:16 framing while reducing pixels and temporal samples.
    scene.render.resolution_x=450; scene.render.resolution_y=800; scene.render.resolution_percentage=100
    if hasattr(scene, "eevee") and hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = 8
    scene.render.fps=24
    # Render an image sequence; Blender 5 removed the legacy FFMPEG output enum.
    scene.render.image_settings.file_format="PNG"
    scene.render.image_settings.color_mode="RGB"
    scene.render.filepath=os.path.abspath("output/frame_")
    scene.view_settings.view_transform="Standard"
    scene.view_settings.look="Medium High Contrast"
    scene.frame_set(1)

if __name__=="__main__":
    os.makedirs("output",exist_ok=True)
    main()
    bpy.ops.render.render(animation=True)
