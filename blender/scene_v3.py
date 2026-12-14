import bpy, math, os, random
from mathutils import Vector
random.seed(17)

def mat(name, color, rough=.9, noise=38, bump=.12):
    m=bpy.data.materials.new(name); m.diffuse_color=(*color,1); m.use_nodes=True
    n=m.node_tree.nodes; l=m.node_tree.links; p=n.get("Principled BSDF")
    p.inputs["Base Color"].default_value=(*color,1); p.inputs["Roughness"].default_value=rough
    tex=n.new("ShaderNodeTexNoise"); tex.inputs["Scale"].default_value=noise; tex.inputs["Detail"].default_value=3
    b=n.new("ShaderNodeBump"); b.inputs["Strength"].default_value=bump; b.inputs["Distance"].default_value=.022
    l.new(tex.outputs["Fac"],b.inputs["Height"]); l.new(b.outputs["Normal"],p.inputs["Normal"])
    return m

def uv(name, loc, scale, material, seg=48):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg,ring_count=32,location=loc)
    o=bpy.context.object; o.name=name; o.scale=scale; o.data.materials.append(material)
    bpy.ops.object.shade_smooth()
    s=o.modifiers.new("Sculpt smooth","SUBSURF"); s.levels=1
    return o

def tube(name, points, radius, material, resolution=12):
    c=bpy.data.curves.new(name,"CURVE"); c.dimensions="3D"; c.resolution_u=20
    c.bevel_depth=radius; c.bevel_resolution=resolution
    sp=c.splines.new("BEZIER"); sp.bezier_points.add(len(points)-1)
    for bp,pt in zip(sp.bezier_points,points):
        bp.co=pt; bp.handle_left_type="AUTO"; bp.handle_right_type="AUTO"
    o=bpy.data.objects.new(name,c); bpy.context.collection.objects.link(o); c.materials.append(material)
    return o

def meta_form(name, elements, material, resolution=.055):
    mb=bpy.data.metaballs.new(name); mb.resolution=resolution; mb.render_resolution=resolution; mb.threshold=.62
    ob=bpy.data.objects.new(name,mb); bpy.context.collection.objects.link(ob)
    for co, radius, stiffness in elements:
        e=mb.elements.new(); e.co=co; e.radius=radius; e.stiffness=stiffness
    bpy.context.view_layer.objects.active=ob; ob.select_set(True); bpy.ops.object.convert(target="MESH")
    ob=bpy.context.object; ob.name=name; ob.data.materials.append(material)
    for f in ob.data.polygons: f.use_smooth=True
    ob.select_set(False)
    return ob

def cube(name, loc, scale, material, bevel=.04):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc); o=bpy.context.object; o.name=name
    o.dimensions=scale; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(material)
    if bevel:
        b=o.modifiers.new("Soft handmade corners","BEVEL"); b.width=bevel; b.segments=5
        o.modifiers.new("Weighted normals","WEIGHTED_NORMAL")
    return o

def aim(o, target):
    o.rotation_euler=(Vector(target)-o.location).to_track_quat("-Z","Y").to_euler()

def build():
    bpy.ops.object.select_all(action="SELECT"); bpy.ops.object.delete(use_global=False)
    skin=mat("Warm peach skin plasticine",(.64,.36,.27),.94,52,.19)
    hoodie=mat("Deep charcoal hoodie clay",(.025,.032,.045),.98,48,.2)
    hair=mat("Dark espresso sculpted clay hair",(.065,.038,.029),.97,34,.2)
    dark=mat("Deep detail",(.025,.018,.016),.72,35,.04)
    eye=mat("Ivory eye whites",(.96,.89,.79),.5,60,.03)
    iris=mat("Warm dark brown iris",(.16,.075,.04),.48,45,.03)
    glint=mat("Eye glint",(.99,.96,.88),.25,70,.01)
    blush=mat("Soft rose clay",(.73,.30,.27),.96,45,.08)
    seam=mat("Hoodie seam charcoal",(.12,.13,.15),.99,45,.12)
    orange=mat("Burnt orange cat clay",(.88,.34,.075),.96,42,.18)
    cream=mat("Cat cream clay",(.96,.77,.55),.95,42,.12)
    stripe=mat("Tabby stripe clay",(.42,.13,.035),.96,40,.12)
    pink=mat("Ear pink",(.75,.25,.27),.94,40,.08)
    wood=mat("Walnut wood",(.20,.085,.045),.95,18,.06)
    wall=mat("Warm blue grey plaster",(.22,.22,.27),.98,24,.05)
    gold=mat("Warm lamp metal",(.24,.15,.08),.6,24,.04)
    green=mat("Plant green",(.10,.25,.12),.96,30,.1)
    paper=mat("Poster charcoal",(.035,.045,.06),.98,25,.04)
    # Room and creator desk, framed like the reference portrait
    cube("Back wall",(0,2.8,2.8),(7,.18,5.6),wall,.02)
    cube("Desk",(0,.75,.48),(5.8,1.25,.18),wood,.05)
    cube("Left floating shelf",(-2.05,2.45,3.55),(2.0,.34,.13),wood,.035)
    cube("Left lower shelf",(-2.05,2.45,2.15),(2.0,.34,.13),wood,.035)
    cube("Dream Bigger poster",(1.85,2.65,3.25),(1.35,.06,1.85),paper,.02)
    # poster lettering via text
    for idx,word in enumerate(("DREAM","BIGGER")):
        cu=bpy.data.curves.new("Poster lettering","FONT"); cu.body=word; cu.size=.31; cu.extrude=.002
        ob=bpy.data.objects.new(word,cu); bpy.context.collection.objects.link(ob); ob.location=(1.32,2.60,3.48-idx*.42); ob.rotation_euler=(math.pi/2,0,0); cu.materials.append(eye)
    # Silver creator plaque
    plaque=mat("Silver play button",(.48,.52,.55),.42,55,.03)
    cube("Creator award",(-2.05,2.22,3.02),(.92,.055,.72),plaque,.045)
    cube("Play triangle",(-2.05,2.17,3.02),(.20,.025,.18),dark,.015)
    # shelf books, plant and lamp
    for i in range(5):
        cube("Handmade book",(-2.72+i*.19,2.20,2.43),(.13,.20, .48+(.08 if i%2 else 0)),[orange,cream,green,hoodie,wood][i],.015)
    uv("Plant pot",(-2.8,2.2,3.80),(.20,.20,.24),cream)
    for i in range(7):
        a=i*math.tau/7
        tube("Plant stem",[(-2.8,2.2,3.85),(-2.8+math.cos(a)*.22,2.2,4.18)],.025,green,5)
        uv("Plant leaf",(-2.8+math.cos(a)*.22,2.2,4.15),(.10,.055,.18),green,24)
    # Main figure: one continuous, softly sculpted silhouette
    x=-.28
    torso=uv("Single rounded hoodie torso",(x,0,1.38),(.62,.34,.78),hoodie,64)
    torso.rotation_euler[1]=-.035
    for side in (-1,1):
        uv("Soft hoodie shoulder",(x+side*.48,-.005,1.78),(.30,.34,.34),hoodie,40)
    # short neck tucked naturally into the hood
    uv("Short neck",(x,-.08,2.13),(.22,.22,.30),skin,48)
    uv("Hood collar",(x,-.10,1.98),(.39,.30,.20),hoodie,48)
    # single head mesh with a gentle jaw taper
    head=uv("Unified sculpted head",(x,-.08,2.83),(.49,.39,.66),skin,64)
    head.scale=(.49,.39,.66)
    # ears and cheeks merge visually with head
    for side in (-1,1):
        uv("Ear",(x+side*.57,-.08,2.95),(.14,.13,.20),skin)
        uv("Inner ear",(x+side*.60,-.205,2.96),(.065,.025,.105),blush,32)
        uv("Soft cheek",(x+side*.27,-.425,2.66),(.105,.055,.09),skin,40)
        uv("Cheek blush",(x+side*.27,-.475,2.65),(.055,.009,.022),blush,24)
        ex=x+side*.17
        uv("Eye socket",(ex,-.435,2.98),(.125,.045,.135),skin,40)
        uv("Eye white",(ex,-.474,2.98),(.078,.035,.091),eye,40)
        uv("Iris",(ex+side*.008,-.507,2.975),(.041,.018,.054),iris,32)
        uv("Pupil",(ex+side*.008,-.524,2.975),(.023,.010,.036),dark,32)
        uv("Eye catchlight",(ex-.018,-.538,3.005),(.014,.007,.017),glint,20)
        tube("Natural eyebrow",[(ex-.105,-.47,3.145),(ex,-.49,3.17),(ex+.105,-.47,3.145)],.027,hair,8)
    # bridge and rounded nose
    uv("Soft nose bridge",(x,-.445,2.82),(.075,.07,.13),skin,40)
    uv("Rounded nose",(x,-.505,2.77),(.09,.075,.065),skin,40)
    # restrained friendly smile
    tube("Smile crease",[(x-.095,-.475,2.57),(x,-.49,2.545),(x+.095,-.475,2.57)],.018,dark,8)
    uv("Lower lip",(x,-.475,2.525),(.07,.018,.018),blush,24)
    # hair cap and individual thick sculpted locks sweeping over forehead
    # Rounded hair mass with small sculpted curls, not thick pipe-like strands
    uv("Sculpted hair cap",(x,.015,3.34),(.53,.405,.31),hair,64)
    for i in range(17):
        angle=(i/17)*math.tau
        xx=x+math.cos(angle)*.39
        yy=-.035+math.sin(angle)*.30
        zz=3.38+random.uniform(-.035,.09)
        curl=uv("Individual clay curl",(xx,yy,zz),(.105,.105,.12),hair,32)
        curl.rotation_euler[1]=random.uniform(-.35,.35)
    for i in range(9):
        xx=x-.32+i*.08
        uv("Soft curly fringe",(xx,-.365,3.22+random.uniform(-.025,.035)),(.085,.075,.105),hair,32)
    # hoodie details: drawstrings, pocket seam, natural folds
    for side in (-1,1):
        tube("Hood drawstring",[(x+side*.13,-.39,2.02),(x+side*.15,-.43,1.72),(x+side*.16,-.43,1.48)],.025,seam,6)
        uv("Drawstring tip",(x+side*.16,-.43,1.46),(.04,.035,.07),seam,24)
    tube("Kangaroo pocket seam",[(x-.40,-.47,1.22),(x-.32,-.50,1.02),(x+.32,-.50,1.02),(x+.40,-.47,1.22)],.018,seam,5)
    for side in (-1,1):
        tube("Sleeve fold",[(x+side*.48,-.26,1.82),(x+side*.63,-.43,1.52),(x+side*.72,-.42,1.25)],.026,seam,6)
    # Foreground arm and open gesturing hand
    # Sleeves follow the torso with rounded continuous-looking forms
    for side in (-1,1):
        arm=uv("Integrated hoodie sleeve",(x+side*.62,-.12,1.42),(.23,.29,.48),hoodie,48)
        arm.rotation_euler[1]=side*-.42
    uv("Left hand palm",(x-.82,-.43,1.12),(.15,.10,.14),skin,40)
    for i in range(4):
        xx=x-.94+i*.075
        tube("Short rounded clay finger",[(xx,-.49,1.12),(xx-.015,-.52,1.22),(xx-.02,-.52,1.28)],.032,skin,8)
    # cat lounging on desk to the right, visible behind shoulder
    cx=1.18
    meta_form("Plump orange cat body",[
        ((cx,.35,.83),.43,2),((cx-.22,.30,.77),.34,2),((cx+.20,.30,.77),.34,2)],orange,.045)
    uv("Cat head",(cx,.04,1.25),(.39,.31,.34),orange)
    for side in (-1,1):
        ear=uv("Cat ear",(cx+side*.25,.04,1.52),(.14,.12,.23),orange)
        uv("Cat inner ear",(cx+side*.25,-.075,1.53),(.07,.025,.13),pink,24)
        uv("Cat muzzle",(cx+side*.09,-.245,1.16),(.12,.08,.09),cream)
        uv("Cat closed eye",(cx+side*.14,-.285,1.31),(.075,.025,.025),stripe,24)
    uv("Cat nose",(cx,-.33,1.16),(.045,.03,.035),pink,24)
    for j in range(4):
        tube("Cat tabby forehead stripe",[(cx-.18+j*.12,-.27,1.48),(cx-.16+j*.12,-.30,1.43)],.018,stripe,5)
    for side in (-1,1):
        for j in range(3):
            tube("Cat flank stripe",[(cx+side*.28,-.02,.72+j*.10),(cx+side*.39,-.02,.79+j*.10)],.025,stripe,5)
    tube("Cat curled tail",[(cx+.28,.35,.73),(cx+.56,.34,.86),(cx+.62,.30,1.12),(cx+.48,.26,1.20)],.075,orange,8)
    # warm desk lamp on far left
    cube("Lamp base",(-2.15,.40,.62),(.55,.45,.10),gold,.08)
    tube("Lamp stem",[(-2.15,.40,.68),(-2.20,.40,1.05),(-2.45,.40,1.35)],.045,gold,6)
    uv("Lamp shade",(-2.48,.40,1.38),(.38,.30,.20),gold)
    # Camera and cinematic mixed lighting
    world=bpy.data.worlds.new("Studio ambient"); world.use_nodes=True
    world.node_tree.nodes["Background"].inputs["Color"].default_value=(.12,.15,.22,1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value=.38; bpy.context.scene.world=world
    for name,loc,power,size,color,target in [
        ("Warm key",(-3,-4,5.6),650,4,(1,.70,.48),(0,0,2.3)),
        ("Cool window rim",(3,1,4.8),850,3,(.38,.55,1),(0,0,2.6)),
        ("Soft face fill",(0,-4,3),140,3,(1,.88,.73),(0,0,2.8))]:
        bpy.ops.object.light_add(type="AREA",location=loc); l=bpy.context.object
        l.name=name; l.data.energy=power; l.data.shape="DISK"; l.data.size=size; l.data.color=color; aim(l,target)
    bpy.ops.object.camera_add(location=(.18,-10.5,3.0)); cam=bpy.context.object
    aim(cam,(.18,.65,2.35)); cam.data.type="ORTHO"; cam.data.ortho_scale=5.95; bpy.context.scene.camera=cam
    scene=bpy.context.scene; scene.frame_start=1; scene.frame_end=120; scene.render.fps=24
    ids={e.identifier for e in scene.render.bl_rna.properties["engine"].enum_items}
    scene.render.engine="BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in ids else "BLENDER_EEVEE"
    scene.render.resolution_x=540; scene.render.resolution_y=960; scene.render.resolution_percentage=100
    if hasattr(scene,"eevee") and hasattr(scene.eevee,"taa_render_samples"): scene.eevee.taa_render_samples=24
    scene.render.image_settings.file_format="PNG"; scene.render.image_settings.color_mode="RGB"
    scene.render.filepath=os.path.abspath("output/frame_"); scene.render.film_transparent=False
    scene.view_settings.view_transform="Standard"; scene.view_settings.look="Medium High Contrast"
    scene.camera.data.dof.use_dof=False; scene.frame_set(1)

if __name__=="__main__":
    os.makedirs("output",exist_ok=True); build()
    scene=bpy.context.scene
    if os.environ.get("STUDIO_PREVIEW","1")=="1":
        scene.render.resolution_x=360; scene.render.resolution_y=640
        scene.render.filepath=os.path.abspath("output/preview.png"); scene.frame_set(1)
        bpy.ops.render.render(write_still=True)
    else:
        bpy.ops.render.render(animation=True)
