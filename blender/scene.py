import bpy, math, os, random
from mathutils import Vector

# STUDIO CLAYMATION - detailed handmade stop-motion scene
# Main cast remains: young man in black hoodie + chubby orange tabby cat.
random.seed(17)

def material(name, color, rough=0.88, subsurface=0.0, metallic=0.0, texture=True):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1)
    m.use_nodes = True
    bs = m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (*color, 1)
    bs.inputs["Roughness"].default_value = rough
    if "Metallic" in bs.inputs: bs.inputs["Metallic"].default_value = metallic
    if "Specular IOR Level" in bs.inputs: bs.inputs["Specular IOR Level"].default_value = 0.24
    if subsurface and "Subsurface Weight" in bs.inputs:
        bs.inputs["Subsurface Weight"].default_value = subsurface
        bs.inputs["Subsurface Radius"].default_value = (1.0, 0.48, 0.28)
    if texture:
        nodes=m.node_tree.nodes; links=m.node_tree.links
        noise=nodes.new("ShaderNodeTexNoise"); noise.inputs["Scale"].default_value=34
        noise.inputs["Detail"].default_value=3; noise.inputs["Roughness"].default_value=.78
        bump=nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value=.12
        bump.inputs["Distance"].default_value=.012
        links.new(noise.outputs["Fac"],bump.inputs["Height"])
        links.new(bump.outputs["Normal"],bs.inputs["Normal"])
        broad=nodes.new("ShaderNodeTexNoise"); broad.inputs["Scale"].default_value=5
        broad.inputs["Detail"].default_value=2
        ramp=nodes.new("ShaderNodeValToRGB")
        lo=tuple(max(0,c*.91) for c in color)+(1,)
        hi=tuple(min(1,c*1.07+.008) for c in color)+(1,)
        ramp.color_ramp.elements[0].color=lo; ramp.color_ramp.elements[1].color=hi
        links.new(broad.outputs["Fac"],ramp.inputs["Fac"])
        links.new(ramp.outputs["Color"],bs.inputs["Base Color"])
    return m

def uv(name, loc, scale, mat, seg=40, rings=28):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=rings, location=loc)
    o=bpy.context.object; o.name=name; o.scale=scale
    bpy.ops.object.shade_smooth(); o.data.materials.append(mat)
    return o

def cube(name, loc, scale, mat, bevel=.04):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o=bpy.context.object; o.name=name; o.dimensions=scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(mat)
    if bevel:
        b=o.modifiers.new("Soft rounded handmade edges","BEVEL"); b.width=bevel; b.segments=3
        o.modifiers.new("Weighted corner normals","WEIGHTED_NORMAL")
    return o

def rod(name, a, b, radius, mat, radius2=None):
    a=Vector(a); b=Vector(b); d=b-a
    bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=radius,
        radius2=(radius if radius2 is None else radius2), depth=d.length, location=(a+b)/2)
    o=bpy.context.object; o.name=name
    o.rotation_mode="QUATERNION"; o.rotation_quaternion=d.to_track_quat("Z","Y")
    bevel=o.modifiers.new("Rounded clay ends","BEVEL"); bevel.width=min(radius*.32,.055); bevel.segments=3
    o.modifiers.new("Weighted normals","WEIGHTED_NORMAL"); o.data.materials.append(mat)
    return o

def curve(name, points, mat, radius=.012, cyclic=False):
    c=bpy.data.curves.new(name,"CURVE"); c.dimensions="3D"; c.resolution_u=16
    c.bevel_depth=radius; c.bevel_resolution=4
    s=c.splines.new("BEZIER"); s.bezier_points.add(len(points)-1)
    for p,co in zip(s.bezier_points,points):
        p.co=co; p.handle_left_type="AUTO"; p.handle_right_type="AUTO"
    s.use_cyclic_u=cyclic
    o=bpy.data.objects.new(name,c); bpy.context.collection.objects.link(o); c.materials.append(mat)
    return o

def look_at(obj, point):
    obj.rotation_euler=(Vector(point)-obj.location).to_track_quat("-Z","Y").to_euler()

def build_man(mats):
    skin, hoodie, hair, dark, ivory, blush, seam = mats
    cx=-.48
    # Legs and chunky handmade sneakers
    for side,x in (("L",cx-.23),("R",cx+.23)):
        uv(side+" trouser upper",(x,.015,.76),(.205,.25,.48),hoodie)
        uv(side+" trouser cuff",(x,-.005,.39),(.19,.23,.16),hoodie)
        shoe=uv(side+" rounded sneaker",(x,-.13,.17),(.27,.40,.16),dark)
        uv(side+" sneaker toe",(x,-.39,.17),(.19,.17,.105),hoodie)
        curve(side+" shoe sole",[(x-.22,-.39,.105),(x,-.43,.095),(x+.22,-.36,.105)],seam,.012)
    # Body, neck and sculpted hood
    torso=uv("Hoodie torso - tailored soft silhouette",(cx,0,1.43),(.57,.36,.68),hoodie)
    uv("Hood back",(cx,.18,1.93),(.43,.30,.39),hoodie)
    uv("Neck",(cx,-.015,2.02),(.19,.19,.22),skin)
    # hood opening / collar
    uv("Hoodie collar",(cx,-.30,1.98),(.29,.10,.16),dark)
    # torso seam, zipper and folds facing camera
    rod("Hoodie zipper",(cx,-.365,1.25),(cx,-.365,1.82),.012,seam)
    for z in (1.31,1.40,1.49,1.58):
        uv("Zipper stitch",(cx,-.379,z),(.018,.009,.018),seam,20,12)
    for side in (-1,1):
        curve("Hoodie sculpted fabric fold",[(cx+side*.12,-.345,1.75),(cx+side*.20,-.37,1.59),(cx+side*.28,-.34,1.46)],seam,.009)
        curve("Hoodie hem seam",[(cx+side*.36,-.29,1.04),(cx+side*.18,-.35,1.02),(cx,-.36,1.03)],seam,.009)
    # Arms with shoulder, sleeve, cuff, palms and separate fingers
    armL=uv("Left shoulder", (cx-.48,-.005,1.77),(.25,.29,.27),hoodie)
    sleeveL=rod("Left hoodie sleeve",(cx-.48,0,1.78),(cx-.72,-.12,1.22),.19,hoodie,.145)
    uv("Left cuff",(cx-.72,-.12,1.20),(.16,.16,.11),dark)
    handL=uv("Left hand",(cx-.73,-.16,1.08),(.14,.13,.16),skin)
    for j in range(4):
        x=cx-.83+j*.065
        rod("Left fingers",(x,-.22,1.06),(x+.01,-.23,.98),.027,skin,.022)
    armR=uv("Right shoulder",(cx+.48,0,1.77),(.25,.29,.27),hoodie)
    sleeveR=rod("Right hoodie sleeve",(cx+.48,0,1.78),(cx+.72,-.14,1.38),.19,hoodie,.14)
    uv("Right cuff",(cx+.72,-.14,1.37),(.15,.15,.10),dark)
    hand=uv("Right hand",(cx+.73,-.17,1.26),(.14,.13,.16),skin)
    for j in range(4):
        x=cx+.66+j*.055
        finger=rod("Raised fingers",(x,-.24,1.27),(x+.015,-.25,1.39 if j in (1,2) else 1.34),.027,skin,.022)
    # Head and ears
    head=uv("Sculpted head",(cx,-.035,2.55),(.47,.39,.53),skin,64,40)
    for side in (-1,1):
        uv("Ear",(cx+side*.455,-.045,2.54),(.105,.12,.16),skin)
        uv("Ear inner",(cx+side*.49,-.142,2.55),(.045,.025,.085),blush)
        uv("Cheek",(cx+side*.25,-.335,2.39),(.19,.095,.14),skin)
        uv("Soft cheek blush",(cx+side*.25,-.421,2.38),(.075,.012,.035),blush,24,16)
    # Face eyes, eye sockets, eyelids, pupils and glints
    for side in (-1,1):
        x=cx+side*.17
        uv("Eye socket",(x,-.365,2.64),(.135,.065,.16),skin)
        uv("Eye white",(x,-.414,2.64),(.088,.045,.112),ivory)
        uv("Iris",(x+side*.012,-.454,2.635),(.047,.025,.065),hair)
        uv("Pupil",(x+side*.012,-.474,2.635),(.025,.014,.041),dark)
        uv("Eye catchlight",(x-.012,-.489,2.67),(.015,.009,.018),ivory,20,12)
        curve("Upper eyelid",[(x-.105,-.421,2.68),(x,-.45,2.75),(x+.105,-.421,2.68)],skin,.022)
        brow=uv("Thick expressive eyebrow",(x,-.405,2.83),(.145,.052,.045),hair)
        brow.rotation_euler[1]=side*.12
    uv("Nose bridge",(cx,-.405,2.52),(.075,.075,.13),skin)
    uv("Nose tip",(cx,-.48,2.47),(.085,.075,.065),skin)
    curve("Upper lip",[(cx-.105,-.439,2.31),(cx,-.46,2.295),(cx+.105,-.439,2.31)],dark,.012)
    curve("Lower lip",[(cx-.07,-.448,2.285),(cx,-.455,2.27),(cx+.07,-.448,2.285)],blush,.012)
    # Hair cap plus dense individual sculpted curls, wrapping scalp and forehead
    uv("Hair base cap",(cx,.005,2.91),(.50,.42,.31),hair,48,32)
    # crown clusters in staggered rows
    for row in range(5):
        z=2.78+row*.105
        count=15 if row<3 else 11
        for i in range(count):
            t=(i/(count-1))*math.pi*2
            x=cx+math.cos(t)*(.43-row*.018)
            y=.0+math.sin(t)*(.35-row*.02)
            if y < -.16 and z < 2.91: continue
            s=random.uniform(.075,.115)
            curl=uv("Individual sculpted hair curl",(x,y,z+random.uniform(-.025,.025)),(s*1.05,s*.9,s),hair,24,16)
            curl.rotation_euler[1]=random.uniform(-.45,.45)
    # forehead fringe curls
    for i in range(9):
        x=cx-.36+i*.09
        z=2.87+random.uniform(-.035,.045)
        uv("Forehead curl",(x,-.31,z),(.085,.085,.11),hair,24,16)
    # hoodie drawstrings
    for side in (-1,1):
        curve("Hood drawstring",[(cx+side*.10,-.37,1.96),(cx+side*.12,-.39,1.78),(cx+side*.13,-.39,1.68)],seam,.012)
    # subtle breathing and friendly wave
    for f,z in ((1,1.43),(30,1.45),(60,1.43),(90,1.45),(120,1.43)):
        torso.location.z=z; torso.keyframe_insert(data_path="location",frame=f)
    for f,ang in ((1,0),(24,0),(40,-.16),(58,-.16),(78,0),(120,0)):
        sleeveR.rotation_euler[1]=ang; sleeveR.keyframe_insert(data_path="rotation_euler",frame=f)
        hand.location.z=1.26+max(0,-ang)*.45; hand.keyframe_insert(data_path="location",frame=f)
    return

def build_cat(mats):
    orange, stripe, cream, pink, dark = mats
    x=.91
    body=uv("Cat plump body",(x,.04,.58),(.48,.38,.48),orange)
    chest=uv("Cat chest",(x,-.22,.73),(.32,.22,.35),cream)
    head=uv("Cat rounded head",(x,-.06,1.18),(.39,.34,.36),orange,56,36)
    # legs and paws
    legs=[]
    for side,dx in (("frontL",-.22),("frontR",.22),("backL",-.29),("backR",.29)):
        y=-.22 if "front" in side else .20
        leg=uv("Cat "+side+" leg",(x+dx,y,.29),(.13,.15,.30),orange)
        uv("Cat "+side+" paw",(x+dx,y-.10,.12),(.16,.19,.105),orange)
        legs.append(leg)
    # ears with inset clay
    for side,dx in (("L",-.27),("R",.27)):
        ear=uv("Pointed rounded cat ear",(x+dx,-.035,1.48),(.145,.13,.22),orange)
        ear.rotation_euler[1]=side=="L" and -.22 or .22
        uv("Cat inner ear",(x+dx,-.15,1.48),(.075,.025,.13),pink)
    # muzzle and expressive eyes
    for side,dx in (("L",-.13),("R",.13)):
        uv("Cat eye patch",(x+dx,-.355,1.23),(.105,.045,.115),cream)
        uv("Cat eye",(x+dx,-.397,1.23),(.063,.026,.078),dark)
        uv("Cat eye glint",(x+dx-.018,-.42,1.26),(.018,.012,.022),cream,20,12)
        uv("Cat whisker pad",(x+dx*.7,-.37,1.04),(.13,.07,.09),cream)
        for j in range(3):
            curve("Cat whisker",[(x+dx*.7,-.405,1.04-j*.025),(x+dx*1.6,-.43,1.06-j*.045)],dark,.006)
    uv("Cat pink nose",(x,-.45,1.10),(.055,.035,.04),pink)
    curve("Cat mouth",[(x,-.448,1.08),(x,-.45,1.02),(x-.055,-.43,1.00)],dark,.009)
    curve("Cat mouth other",[(x,-.45,1.02),(x+.055,-.43,1.00)],dark,.009)
    # tabby stripes as raised curved clay marks on forehead and body
    for dx in (-.20,-.10,0,.10,.20):
        curve("Forehead tabby stripe",[(x+dx,-.385,1.48),(x+dx*.9,-.405,1.42),(x+dx*.75,-.40,1.37)],stripe,.018)
    for side in (-1,1):
        for j in range(3):
            curve("Flank tabby stripe",[(x+side*.31,-.12,.62+j*.11),(x+side*.42,-.18,.68+j*.11),(x+side*.45,-.12,.74+j*.11)],stripe,.025)
    tail=curve("Curled cat tail",[(x+.35,.18,.48),(x+.62,.18,.65),(x+.70,.16,.94),(x+.58,.14,1.02)],orange,.085)
    for f,angle in ((1,0),(30,.18),(60,0),(90,-.15),(120,0)):
        tail.rotation_euler[1]=angle; tail.keyframe_insert(data_path="rotation_euler",frame=f)

def build_environment(m):
    wall, trim, wood, glass, pot, leaf, tile, ground, metal = m
    # miniature courtyard floor and backdrop architecture
    cube("Courtyard ground",(0,1.45,-.13),(8,5,.22),ground,.02)
    cube("House facade",(0,2.45,2.1),(7,.24,4.5),wall,.04)
    cube("Facade upper trim",(0,2.29,4.25),(7.1,.32,.16),trim,.035)
    # door behind cast, offset left
    cube("Front door",(-1.65,2.29,1.55),(1.05,.10,2.45),wood,.045)
    cube("Door inset panel",(-1.65,2.22,1.55),(.78,.035,2.12),trim,.035)
    cube("Door inner wood",(-1.65,2.19,1.55),(.67,.025,1.98),wood,.025)
    uv("Door knob",(-1.28,2.12,1.52),(.045,.045,.045),metal,24,16)
    # windows
    for wx in (1.05,2.55):
        cube("Window frame",(wx,2.27,2.45),(1.0,.10,1.05),trim,.04)
        cube("Window glass",(wx,2.20,2.45),(.82,.035,.87),glass,.02)
        cube("Window vertical mullion",(wx,2.16,2.45),(.035,.035,.87),trim,.01)
        cube("Window horizontal mullion",(wx,2.16,2.45),(.82,.035,.035),trim,.01)
    # tiled courtyard foreground
    for ix in range(-4,5):
        for iy in range(-1,4):
            cube("Handmade courtyard paver",(ix*.52,iy*.48,-.008),(.49,.45,.025),tile,.012)
    # potted plants on either side of scene
    for px in (-2.0,2.0):
        bpy.ops.mesh.primitive_cone_add(vertices=40, radius1=.25, radius2=.17, depth=.42, location=(px,.55,.20))
        p=bpy.context.object; p.name="Terracotta plant pot"; p.data.materials.append(pot)
        uv("Pot soil",(px,.55,.42),(.18,.18,.035),ground)
        for i in range(7):
            ang=i*math.tau/7
            end=(px+math.cos(ang)*random.uniform(.22,.42),.48+math.sin(ang)*.10,random.uniform(.85,1.35))
            start=(px,.55,.42)
            rod("Plant stem",start,end,.018,leaf,.009)
            leafobj=uv("Broad sculpted leaf",end,(.09,.055,.22),leaf,24,16)
            leafobj.rotation_euler[1]=random.uniform(-.6,.6)
    # little garden wall and warm string light
    cube("Low courtyard wall",(-3.1,.65,.36),(.18,2.5,.72),trim,.04)
    for x in (-2.8,-2.2,-1.6,-1.0,-.4,.2,.8,1.4,2.0,2.6):
        uv("Warm festoon bulb",(x,2.08,3.9),(.035,.035,.045),metal,20,12)

def main():
    bpy.ops.object.select_all(action="SELECT"); bpy.ops.object.delete(use_global=False)
    # Handmade matte palette
    skin=material("Warm peach clay skin",(.58,.30,.22),.91,.075)
    hoodie=material("Deep charcoal black hoodie",(.018,.022,.032),.94)
    hair=material("Dark espresso sculpted curls",(.035,.020,.016),.93)
    dark=material("Deep brown details",(.018,.012,.010),.82)
    ivory=material("Warm ivory eyes",(.92,.86,.73),.5)
    blush=material("Rose clay blush",(.62,.20,.18),.92)
    seam=material("Muted charcoal stitching",(.12,.13,.15),.94)
    orange=material("Tangerine orange cat clay",(.82,.29,.065),.92)
    stripe=material("Burnt orange tabby stripes",(.34,.085,.025),.92)
    cream=material("Cream cat muzzle and chest",(.94,.69,.42),.92)
    pink=material("Pink cat details",(.65,.19,.23),.85)
    wall=material("Warm ivory miniature plaster",(.73,.61,.46),.95)
    trim=material("Cream painted trim",(.91,.79,.62),.88)
    wood=material("Dark walnut door",(.20,.075,.035),.9)
    glass=material("Muted blue window glass",(.20,.34,.38),.38)
    pot=material("Terracotta",(.48,.14,.065),.95)
    leaf=material("Deep green leaves",(.12,.28,.12),.92)
    tile=material("Stone courtyard pavers",(.39,.34,.29),.95)
    ground=material("Warm stone ground",(.30,.24,.19),.96)
    metal=material("Aged brass",(.42,.28,.10),.45,0,.55)
    build_environment((wall,trim,wood,glass,pot,leaf,tile,ground,metal))
    build_man((skin,hoodie,hair,dark,ivory,blush,seam))
    build_cat((orange,stripe,cream,pink,dark))
    # Lighting: large warm key, soft fill and edge separation
    world=bpy.context.scene.world or bpy.data.worlds.new("Warm studio world")
    bpy.context.scene.world=world; world.use_nodes=True
    world.node_tree.nodes["Background"].inputs["Color"].default_value=(.22,.18,.13,1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value=.35
    bpy.ops.object.light_add(type="AREA",location=(-3.8,-4.8,6.2))
    key=bpy.context.object; key.name="Large warm softbox"; key.data.energy=950; key.data.shape="DISK"; key.data.size=4.5
    look_at(key,(0,0,1.5))
    bpy.ops.object.light_add(type="AREA",location=(3.5,1.0,4.6))
    rim=bpy.context.object; rim.name="Golden rim light"; rim.data.energy=700; rim.data.size=3.0
    look_at(rim,(0,0,1.7))
    bpy.ops.object.light_add(type="AREA",location=(0,-4,2.0))
    fill=bpy.context.object; fill.name="Soft facial fill"; fill.data.energy=180; fill.data.size=3.0
    look_at(fill,(0,0,1.8))
    # Vertical cinematic camera framing both characters and miniature set
    bpy.ops.object.camera_add(location=(0.10,-9.2,2.65))
    cam=bpy.context.object; cam.name="Claymation portrait camera"
    look_at(cam,(.05,.55,1.78)); cam.data.type="ORTHO"; cam.data.ortho_scale=5.15
    cam.data.lens=52; bpy.context.scene.camera=cam
    scene=bpy.context.scene
    scene.frame_start=1; scene.frame_end=120
    # Blender version compatible Eevee selection
    engines={i.identifier for i in scene.render.bl_rna.properties["engine"].enum_items}
    scene.render.engine="BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engines else "BLENDER_EEVEE"
    scene.render.resolution_x=450; scene.render.resolution_y=800; scene.render.resolution_percentage=100
    if hasattr(scene,"eevee") and hasattr(scene.eevee,"taa_render_samples"):
        scene.eevee.taa_render_samples=8
    scene.render.fps=24
    scene.render.image_settings.file_format="PNG"; scene.render.image_settings.color_mode="RGB"
    scene.render.filepath=os.path.abspath("output/frame_")
    scene.render.film_transparent=False
    scene.view_settings.view_transform="Standard"
    scene.view_settings.look="Medium High Contrast"
    scene.camera.data.dof.use_dof=True
    scene.camera.data.dof.focus_object=None
    scene.camera.data.dof.focus_distance=9.5
    scene.camera.data.dof.aperture_fstop=8.0
    scene.render.image_settings.color_mode="RGB"
    scene.frame_set(1)

if __name__=="__main__":
    os.makedirs("output",exist_ok=True)
    main()
    bpy.ops.render.render(animation=True)
