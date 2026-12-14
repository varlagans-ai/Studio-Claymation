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
    # Main figure seated, torso broad and close to camera
    x=-.12
    meta_form("Unified hoodie torso",[
        ((x,0,1.42),.76,2.0),((x-.42,0,1.55),.43,2),((x+.42,0,1.55),.43,2),
        ((x,-.02,1.92),.48,2),((x,-.04,1.08),.48,2)],hoodie,.045)
    # thick hood collar around neck
    meta_form("Thick folded hood collar",[
        ((x-.34,-.28,2.02),.30,2),((x+.34,-.28,2.02),.30,2),((x,-.32,1.91),.30,2),
        ((x-.22,.15,2.05),.28,2),((x+.22,.15,2.05),.28,2)],hoodie,.04)
    # neck and head as soft sculpted forms
    meta_form("Neck and jaw",[
        ((x,-.08,2.24),.25,2),((x,-.10,2.42),.30,2),((x,-.12,2.58),.34,2)],skin,.035)
    head=meta_form("Organic sculpted head",[
        ((x,-.08,2.93),.59,2),((x,-.08,3.25),.55,2),((x-.30,-.08,2.87),.36,2),
        ((x+.30,-.08,2.87),.36,2),((x,-.10,2.70),.39,2)],skin,.028)
    # ears and cheeks merge visually with head
    for side in (-1,1):
        uv("Ear",(x+side*.57,-.08,2.95),(.14,.13,.20),skin)
        uv("Inner ear",(x+side*.60,-.205,2.96),(.065,.025,.105),blush,32)
        uv("Soft cheek",(x+side*.29,-.47,2.78),(.16,.085,.115),skin)
        uv("Cheek blush",(x+side*.29,-.575,2.76),(.09,.012,.04),blush,24)
        ex=x+side*.205
        uv("Eye socket",(ex,-.505,3.04),(.17,.07,.18),skin)
        uv("Eye white",(ex,-.565,3.04),(.092,.045,.108),eye)
        uv("Iris",(ex+side*.015,-.612,3.035),(.052,.023,.068),iris)
        uv("Pupil",(ex+side*.015,-.635,3.035),(.029,.012,.043),dark)
        uv("Eye catchlight",(ex-.025,-.65,3.075),(.021,.009,.024),glint,20)
        brow= tube("Thick sculpted eyebrow",[(ex-.14,-.57,3.27),(ex,-.61,3.31),(ex+.14,-.57,3.28)],.045,hair,8)
    # bridge and rounded nose
    meta_form("Sculpted nose",[
        ((x,-.57,2.91),.11,2),((x,-.63,2.84),.095,2)],skin,.025)
    # open friendly smile and lips
    uv("Open mouth shadow",(x,-.575,2.66),(.13,.035,.065),dark)
    uv("Lower lip",(x,-.61,2.615),(.12,.025,.035),blush)
    # hair cap and individual thick sculpted locks sweeping over forehead
    meta_form("Hair cap",[
        ((x,.02,3.43),.62,2),((x-.36,.02,3.27),.42,2),((x+.36,.02,3.28),.42,2)],hair,.035)
    for i in range(13):
        side=-1 if i%2==0 else 1
        sx=x+side*random.uniform(.12,.48)
        z=3.52+random.uniform(-.10,.16)
        y=-.20+random.uniform(-.04,.08)
        pts=[(sx+.10*side,y+.10,z+.05),(sx,y-.04,z+.08),(sx-.13*side,y-.13,z-.12),(sx-.18*side,y-.16,z-.24)]
        tube("Thick hand-sculpted curl lock",pts,random.uniform(.065,.085),hair,9)
    for i in range(8):
        xx=x-.39+i*.11
        tube("Curly fringe lock",[(xx,-.36,3.39),(xx+.035,-.48,3.30),(xx+.07,-.50,3.17)],.075,hair,8)
    # hoodie details: drawstrings, pocket seam, natural folds
    for side in (-1,1):
        tube("Hood drawstring",[(x+side*.13,-.39,2.02),(x+side*.15,-.43,1.72),(x+side*.16,-.43,1.48)],.025,seam,6)
        uv("Drawstring tip",(x+side*.16,-.43,1.46),(.04,.035,.07),seam,24)
    tube("Kangaroo pocket seam",[(x-.40,-.47,1.22),(x-.32,-.50,1.02),(x+.32,-.50,1.02),(x+.40,-.47,1.22)],.018,seam,5)
    for side in (-1,1):
        tube("Sleeve fold",[(x+side*.48,-.26,1.82),(x+side*.63,-.43,1.52),(x+side*.72,-.42,1.25)],.026,seam,6)
    # Foreground arm and open gesturing hand
    meta_form("Left sleeve",[
        ((x-.55,-.03,1.65),.31,2),((x-.78,-.20,1.38),.27,2),((x-.91,-.36,1.15),.24,2)],hoodie,.04)
    meta_form("Right sleeve",[
        ((x+.55,-.03,1.65),.31,2),((x+.76,-.19,1.38),.26,2),((x+.82,-.32,1.12),.23,2)],hoodie,.04)
    uv("Hand palm",(x-.93,-.57,1.28),(.22,.11,.20),skin)
    for i in range(4):
        xx=x-1.08+i*.10
        tube("Natural clay finger",[(xx,-.60,1.30),(xx-.04,-.67,1.48+(.05 if i in (1,2) else 0)),(xx-.06,-.68,1.57)],.055,skin,7)
    # cat lounging on desk to the right, visible behind shoulder
    cx=1.55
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
    bpy.ops.object.camera_add(location=(.22,-9.6,3.05)); cam=bpy.context.object
    aim(cam,(.22,.7,2.55)); cam.data.type="ORTHO"; cam.data.ortho_scale=5.35; bpy.context.scene.camera=cam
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
