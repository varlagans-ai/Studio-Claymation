import bpy, math, os, random, bmesh, sys, json
from pathlib import Path
from mathutils import Vector

# STUDIO CLAYMATION v2 — sculpted silhouettes, tactile clay, readable motion
random.seed(29)

def clay(name, color, rough=.9, subsurface=.04, noise_scale=42, bump_strength=.16):
    m=bpy.data.materials.new(name); m.diffuse_color=(*color,1); m.use_nodes=True
    n=m.node_tree.nodes; l=m.node_tree.links; bs=n.get("Principled BSDF")
    bs.inputs["Base Color"].default_value=(*color,1); bs.inputs["Roughness"].default_value=rough
    if "Subsurface Weight" in bs.inputs: bs.inputs["Subsurface Weight"].default_value=subsurface
    tex=n.new("ShaderNodeTexNoise"); tex.inputs["Scale"].default_value=noise_scale; tex.inputs["Detail"].default_value=3.5; tex.inputs["Roughness"].default_value=.78
    bump=n.new("ShaderNodeBump"); bump.inputs["Strength"].default_value=bump_strength; bump.inputs["Distance"].default_value=.018
    l.new(tex.outputs["Fac"],bump.inputs["Height"]); l.new(bump.outputs["Normal"],bs.inputs["Normal"])
    broad=n.new("ShaderNodeTexNoise"); broad.inputs["Scale"].default_value=5; broad.inputs["Detail"].default_value=2
    ramp=n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position=.18; ramp.color_ramp.elements[0].color=(*(c*.88 for c in color),1)
    ramp.color_ramp.elements[1].position=.82; ramp.color_ramp.elements[1].color=(*(min(1,c*1.08) for c in color),1)
    l.new(broad.outputs["Fac"],ramp.inputs["Fac"]); l.new(ramp.outputs["Color"],bs.inputs["Base Color"])
    return m

def apply_clay_finish(objects):
    """Give imported meshes a tactile clay surface while preserving their base colors."""
    converted = 0
    for obj in objects:
        if obj.type != "MESH":
            continue
        slots = list(obj.data.materials)
        if not slots:
            slots = [None]
        for index, source in enumerate(slots):
            color = tuple(source.diffuse_color[:3]) if source else (0.52, 0.34, 0.24)
            if source and source.use_nodes and source.node_tree:
                principled = next((node for node in source.node_tree.nodes if node.type == "BSDF_PRINCIPLED"), None)
                if principled:
                    base = principled.inputs.get("Base Color")
                    if base and not base.is_linked:
                        color = tuple(base.default_value[:3])
            finish = clay(
                "Clay Finish - " + (source.name if source else obj.name),
                color, rough=.92, subsurface=.07, noise_scale=72, bump_strength=.20,
            )
            if index < len(obj.data.materials):
                obj.data.materials[index] = finish
            else:
                obj.data.materials.append(finish)
            converted += 1
    return converted


def ball(name, loc, scale, mat, seg=48, rings=32):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg,ring_count=rings,location=loc)
    o=bpy.context.object; o.name=name; o.scale=scale; bpy.ops.object.shade_smooth(); o.data.materials.append(mat)
    sub=o.modifiers.new("Soft sculpt finish","SUBSURF"); sub.levels=1
    return o

def sculpted_loft(name, center, rings, mat, sides=48):
    """Organic vertical clay form from elliptical sculpt cross-sections.
    Each ring is (z_offset, radius_x, radius_y, y_offset)."""
    verts=[]; faces=[]
    for z,rx,ry,dy in rings:
        for i in range(sides):
            a=math.tau*i/sides
            verts.append((center[0]+math.cos(a)*rx,center[1]+dy+math.sin(a)*ry,center[2]+z))
    for j in range(len(rings)-1):
        for i in range(sides):
            a=j*sides+i; b=j*sides+(i+1)%sides
            faces.append((a,b,b+sides,a+sides))
    faces.append(tuple(range(sides-1,-1,-1)))
    start=(len(rings)-1)*sides
    faces.append(tuple(start+i for i in range(sides)))
    mesh=bpy.data.meshes.new(name+" sculpt mesh"); mesh.from_pydata(verts,[],faces)
    bm=bmesh.new(); bm.from_mesh(mesh); bmesh.ops.recalc_face_normals(bm,faces=bm.faces); bm.to_mesh(mesh); bm.free()
    mesh.materials.append(mat)
    obj=bpy.data.objects.new(name,mesh); bpy.context.collection.objects.link(obj)
    for p in mesh.polygons: p.use_smooth=True
    sub=obj.modifiers.new("Sculpted surface smoothing","SUBSURF"); sub.levels=2
    return obj

def sculpted_tube(name, a, b, profile, mat, sides=40):
    """Curved tapered tube; profile entries are (t, radius, depth_radius)."""
    a=Vector(a); b=Vector(b); axis=(b-a).normalized()
    ref=Vector((0,1,0))
    if abs(axis.dot(ref))>.94: ref=Vector((1,0,0))
    u=axis.cross(ref).normalized(); v=axis.cross(u).normalized()
    verts=[]; faces=[]
    for t,r,depth in profile:
        c=a.lerp(b,t)
        for i in range(sides):
            ang=math.tau*i/sides
            p=c+u*(math.cos(ang)*r)+v*(math.sin(ang)*depth)
            verts.append(tuple(p))
    for j in range(len(profile)-1):
        for i in range(sides):
            q=j*sides+i; qn=j*sides+(i+1)%sides
            faces.append((q,qn,qn+sides,q+sides))
    faces.append(tuple(range(sides-1,-1,-1)))
    st=(len(profile)-1)*sides; faces.append(tuple(st+i for i in range(sides)))
    mesh=bpy.data.meshes.new(name+" sculpt mesh"); mesh.from_pydata(verts,[],faces)
    bm=bmesh.new(); bm.from_mesh(mesh); bmesh.ops.recalc_face_normals(bm,faces=bm.faces); bm.to_mesh(mesh); bm.free()
    mesh.materials.append(mat)
    obj=bpy.data.objects.new(name,mesh); bpy.context.collection.objects.link(obj)
    for p in mesh.polygons: p.use_smooth=True
    sub=obj.modifiers.new("Soft sculpt finish","SUBSURF"); sub.levels=2
    return obj

def capsule(name,a,b,r,mat,r2=None):
    a=Vector(a); b=Vector(b); d=b-a
    bpy.ops.mesh.primitive_cone_add(vertices=40,radius1=r,radius2=(r if r2 is None else r2),depth=d.length,location=(a+b)/2)
    o=bpy.context.object; o.name=name; o.rotation_mode="QUATERNION"; o.rotation_quaternion=d.to_track_quat("Z","Y")
    o.data.materials.append(mat); bpy.ops.object.shade_smooth()
    bevel=o.modifiers.new("Rounded clay edges","BEVEL"); bevel.width=min(r*.48,.09); bevel.segments=5
    o.modifiers.new("Weighted normals","WEIGHTED_NORMAL")
    return o

def stroke(name, pts, mat, radius=.014):
    c=bpy.data.curves.new(name,"CURVE"); c.dimensions="3D"; c.resolution_u=20; c.bevel_depth=radius; c.bevel_resolution=4
    s=c.splines.new("BEZIER"); s.bezier_points.add(len(pts)-1)
    for p,co in zip(s.bezier_points,pts): p.co=co; p.handle_left_type="AUTO"; p.handle_right_type="AUTO"
    o=bpy.data.objects.new(name,c); bpy.context.collection.objects.link(o); c.materials.append(mat); return o

def aim(o,p): o.rotation_euler=(Vector(p)-o.location).to_track_quat("-Z","Y").to_euler()

def animate_location(o, keys):
    for f,loc in keys: o.location=loc; o.keyframe_insert(data_path="location",frame=f)

def animate_rotation(o, keys):
    for f,rot in keys: o.rotation_euler=rot; o.keyframe_insert(data_path="rotation_euler",frame=f)

def organic_metaball(name, elements, material, resolution=.035):
    """Fuse neighboring clay volumes into one continuous sculpted surface."""
    mb=bpy.data.metaballs.new(name); mb.resolution=resolution; mb.render_resolution=resolution; mb.threshold=.62
    ob=bpy.data.objects.new(name,mb); bpy.context.collection.objects.link(ob)
    for co, radius, stiffness in elements:
        e=mb.elements.new(); e.co=co; e.radius=radius; e.stiffness=stiffness
    bpy.context.view_layer.objects.active=ob; ob.select_set(True)
    bpy.ops.object.convert(target="MESH")
    ob=bpy.context.object; ob.name=name; ob.data.materials.append(material)
    for poly in ob.data.polygons: poly.use_smooth=True
    ob.select_set(False)
    return ob


def man(M):
    existing_objects=set(bpy.data.objects)
    skin,hood,hair,dark,white,iris,blush,stitch=M
    x=-.58
    # Legs: softly tapered sculpted forms, tucked under a continuous hoodie hem.
    for side,dx in (("L",-.235),("R",.235)):
        leg=sculpted_loft(side+" tailored trouser leg",(x+dx,.035,.66),
            [(-.49,.125,.145,0),(-.40,.155,.17,0),(-.20,.17,.18,0),(.06,.175,.18,0),(.31,.16,.17,0),(.46,.145,.16,0)],hood,48)
        ball(side+" handmade sneaker",(x+dx,-.16,.19),(.235,.34,.16),dark)
        ball(side+" sneaker toe",(x+dx,-.385,.19),(.17,.16,.105),hood)
        stroke(side+" sneaker welt",[(x+dx-.18,-.36,.095),(x+dx,-.43,.085),(x+dx+.18,-.36,.095)],stitch,.012)

    # One fused torso/shoulder/upper-sleeve volume avoids the glued-on toy silhouette.
    organic_metaball("Unified sculpted hoodie body",[
        ((x,.015,1.39),.67,2.0),((x-.30,.02,1.62),.42,2.0),((x+.30,.02,1.62),.42,2.0),
        ((x-.48,.00,1.56),.31,2.0),((x+.48,.00,1.56),.31,2.0),
        ((x,-.005,1.04),.39,2.0)],hood,.028)
    # Hood mass rises behind the neck; neck disappears naturally into collar.
    organic_metaball("Draped hood and collar",[
        ((x,.18,1.91),.38,2.0),((x-.19,.12,1.86),.25,2.0),((x+.19,.12,1.86),.25,2.0)],hood,.032)
    ball("Neck",(x,-.01,2.02),(.17,.17,.22),skin)
    ball("Hood opening shadow",(x,-.285,1.96),(.19,.035,.09),dark)
    # Sleeves blend into shoulder, taper toward the wrists.
    for side in (-1,1):
        sx=x+side*.48
        sculpted_tube(("Left" if side<0 else "Right")+" naturally bent hoodie sleeve",
            (sx,-.005,1.63),(sx+side*.28,-.17,1.23),
            [(0,.205,.205),(.16,.19,.19),(.38,.165,.17),(.62,.145,.15),(.84,.125,.13),(1,.115,.12)],hood,48)
        ball("Soft ribbed cuff",(sx+side*.28,-.17,1.23),(.13,.14,.115),dark)
        palm=organic_metaball(("Left" if side<0 else "Right")+" sculpted hand",[
            ((sx+side*.31,-.19,1.10),.115,2.0),
            ((sx+side*.36,-.20,1.055),.09,2.0)],skin,.025)
        # Four individually shaped tapered fingers with rounded ends.
        for j in range(4):
            z=1.105+(j-1.5)*.047
            xx=sx+side*(.405+j*.008)
            sculpted_tube("Rounded clay finger", (xx,-.205,z),(xx+side*.035,-.22,z-.055),
                [(0,.036,.032),(.42,.032,.03),(.82,.027,.027),(1,.018,.018)],skin,20)
        sculpted_tube("Thumb", (sx+side*.32,-.27,1.075),(sx+side*.27,-.30,1.015),
            [(0,.047,.04),(.55,.04,.035),(1,.025,.024)],skin,24)

    # Tailored details sit on top of the cloth form instead of outlining every edge.
    ball("Kangaroo pocket volume",(x,-.365,1.32),(.285,.045,.145),hood,56,36)
    stroke("Kangaroo pocket seam",[(x-.27,-.39,1.42),(x-.23,-.405,1.22),(x+.23,-.405,1.22),(x+.27,-.39,1.42)],stitch,.008)
    for side in (-1,1):
        stroke("Hood drawstring",[(x+side*.095,-.32,1.94),(x+side*.11,-.37,1.72),(x+side*.12,-.38,1.59)],stitch,.012)
        ball("Drawstring tip",(x+side*.12,-.38,1.57),(.025,.022,.035),stitch,20,12)

    # Keep every facial feature, ear, and curl under one pivot so head acting
    # never rotates the skin mesh independently from its eyes and hair.
    head_objects_start = set(bpy.data.objects)

    # A tapered jaw and cheek planes give the face a human silhouette.
    head=sculpted_loft("Single tapered sculpted face",(x,-.045,2.55),[
        (-.47,.22,.25,0),(-.39,.32,.30,0),(-.22,.405,.345,0),(.02,.445,.37,0),
        (.25,.43,.36,0),(.43,.36,.31,0),(.53,.24,.22,0)],skin,72)
    bpy.ops.object.select_all(action="DESELECT")
    head.select_set(True)
    bpy.context.view_layer.objects.active=head
    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="MEDIAN")
    head.select_set(False)
    for side in (-1,1):
        ball("Ear",(x+side*.425,-.04,2.54),(.09,.105,.135),skin)
        ball("Ear inner clay",(x+side*.455,-.132,2.54),(.038,.018,.065),blush,24,16)
        ball("Soft cheek",(x+side*.245,-.337,2.39),(.14,.075,.105),skin)
        ball("Subtle cheek warmth",(x+side*.275,-.402,2.385),(.055,.009,.025),blush,24,16)
        ex=x+side*.155
        # Eyes are set into the face, not mounted as protruding white marbles.
        ball("Upper eyelid",(ex,-.377,2.635),(.105,.032,.092),skin,36,24)
        ball("Eye white",(ex,-.397,2.625),(.071,.025,.077),white,36,24)
        ball("Iris",(ex+side*.008,-.419,2.62),(.038,.014,.048),iris,28,20)
        ball("Pupil",(ex+side*.008,-.431,2.62),(.020,.009,.031),dark,24,16)
        ball("Eye catchlight",(ex-.012,-.44,2.642),(.010,.006,.012),white,16,12)
        brow=stroke("Expressive sculpted brow",[(ex-.095,-.389,2.755),(ex,-.414,2.78),(ex+.095,-.389,2.755)],hair,.022)
    # Small bridge and nose follow the face plane.
    sculpted_tube("Nose bridge",(x,-.36,2.61),(x,-.405,2.48),
        [(0,.045,.04),(.55,.055,.05),(1,.065,.055)],skin,32)
    ball("Nose tip",(x,-.414,2.475),(.068,.055,.052),skin,36,24)
    stroke("Gentle clay smile",[(x-.095,-.395,2.315),(x,-.412,2.295),(x+.095,-.395,2.315)],dark,.010)

    # Hair is a continuous cap with sculpted flowing locks, not hundreds of beads.
    ball("Unified dark clay hair cap",(x,.005,2.91),(.465,.385,.34),hair,72,48)
    # Distinct sculpted S-curls: broad locks overlap into a continuous hand-shaped hairstyle.
    for row in range(3):
        zrow=2.985+row*.075
        yrow=-.335+row*.075
        for col in range(9):
            xx=x-.37+col*.092+(row%2)*.035
            phase=(col%2)*.42
            pts=[]
            for k in range(9):
                t=k/8
                ang=phase+t*math.pi*1.45
                pts.append((xx+.050*math.sin(ang),yrow-.030*math.sin(t*math.pi),zrow+.045*math.cos(ang)))
            stroke("Thick sculpted clay curl",pts,hair,.052 if row==0 else .048)
    # Larger temple ringlets frame both sides of the face.
    for side in (-1,1):
        for j in range(6):
            z=2.68+j*.075
            xx=x+side*(.405-j*.012)
            pts=[]
            for k in range(9):
                t=k/8; ang=t*math.tau
                pts.append((xx+side*.045*math.sin(ang),-.245+.028*math.cos(ang),z+.045*math.sin(ang)))
            stroke("Rounded temple ringlet",pts,hair,.050)
    # Crown locks sweep backwards over the cap, giving the silhouette sculpted volume.
    for col in range(8):
        xx=x-.32+col*.092
        pts=[(xx,-.27,3.12),(xx-.035,-.18,3.19),(xx+.015,-.06,3.22),(xx+.07,.08,3.17),(xx+.10,.16,3.10)]
        stroke("Swept crown clay lock",pts,hair,.050)

    # Use a shared world-space pivot for the complete head assembly.
    head_objects = set(bpy.data.objects) - head_objects_start
    head_pivot = bpy.data.objects.new("Hero head pivot", None)
    bpy.context.scene.collection.objects.link(head_pivot)
    head_pivot.location = (x, -.02, 2.62)
    bpy.context.view_layer.update()
    inverse_pivot = head_pivot.matrix_world.inverted()
    for part in head_objects:
        part.parent = head_pivot
        part.matrix_parent_inverse = inverse_pivot

    # Keep the approved human hero separate from the companion for shot-level visibility.
    human_objects = set(bpy.data.objects) - existing_objects

    # Companion cat: compact seated silhouette, fully inside the portrait frame.
    cx=.56
    cat_orange=clay("Orange tabby clay",(.78,.255,.055),.97,.07)
    cat_cream=clay("Warm cream muzzle",(.91,.70,.48),.96,.04)
    cat_stripe=clay("Burnt orange stripes",(.30,.075,.025),.96,.03)
    cat_pink=clay("Cat nose pink",(.62,.20,.18),.9,.02)
    cat_body = organic_metaball("Plump orange tabby body",[
        ((cx,.12,.35),.30,2.0),((cx-.15,.09,.34),.24,2.0),((cx+.15,.09,.34),.24,2.0)],cat_orange,.026)
    # Four short visible paws anchor the body to the floor.
    for side in (-1,1):
        for front in (-1,1):
            ball("Tabby rounded paw",(cx+side*.17,-.12 if front<0 else .22,.105),(.105,.13,.105),cat_orange,32,20)
    cat_head = organic_metaball("Rounded tabby head",[
        ((cx,-.12,.72),.245,2.0),((cx-.085,-.13,.72),.17,2.0),((cx+.085,-.13,.72),.17,2.0)],cat_orange,.026)
    for side in (-1,1):
        organic_metaball("Soft triangular cat ear",[
            ((cx+side*.16,-.12,.88),.125,2.0),((cx+side*.18,-.12,.98),.075,2.0)],cat_orange,.024)
        ball("Cat inner ear",(cx+side*.18,-.235,.93),(.036,.016,.060),cat_pink,24,16)
        cat_eye = ball("Cat eye",(cx+side*.09,-.345,.75),(.034,.014,.022),dark,24,16)
        ball("Cat muzzle",(cx+side*.045,-.35,.65),(.060,.028,.045),cat_cream,28,20)
    ball("Cat nose",(cx,-.378,.67),(.024,.016,.019),cat_pink,20,12)
    for j in range(5):
        xx=cx-.13+j*.065
        stroke("Tabby forehead marking",[(xx,-.315,.87),(xx+.014,-.34,.81)],cat_stripe,.010)
    for side in (-1,1):
        for j in range(3):
            z=.27+j*.075
            stroke("Tabby flank marking",[(cx+side*.19,-.10,z),(cx+side*.265,-.06,z+.04)],cat_stripe,.013)
    cat_tail = stroke("Curled tabby tail",[(cx+.22,.18,.31),(cx+.37,.18,.42),(cx+.40,.12,.58),(cx+.32,.04,.65)],cat_orange,.045)

    # Prototype objects are tagged so the storyboard can address and animate them.
    created_objects = set(bpy.data.objects) - existing_objects
    cat_objects = created_objects - human_objects
    for obj in human_objects:
        obj["studio_prototype"] = "hero"
    for obj in cat_objects:
        obj["studio_prototype"] = "orange_tabby"

    prototype_collection=bpy.data.collections.new("Prototype Character")
    bpy.context.scene.collection.children.link(prototype_collection)
    for obj in created_objects:
        for old in list(obj.users_collection): old.objects.unlink(obj)
        prototype_collection.objects.link(obj)

def auto_rig_imported_character(imported, asset_id):
    """Build a local FK armature for an unrigged character mesh.

    This uses the vendored generic Blender character pipeline. It avoids a
    second external auto-rig service call and keeps the rig attached to the
    imported mesh hierarchy.
    """
    armatures = [obj for obj in imported if obj.type == "ARMATURE"]
    meshes = [obj for obj in imported if obj.type == "MESH"]
    if armatures:
        if len(armatures) != 1:
            raise RuntimeError(
                f"Character {asset_id!r} must contain exactly one armature; "
                f"found {len(armatures)}."
            )
        if not meshes:
            raise RuntimeError(f"Character {asset_id!r} has an armature but no mesh objects.")

        rig = armatures[0]
        bone_names = {bone.name for bone in rig.data.bones}
        skinned_meshes = []
        rigid_bone_meshes = []
        invalid_meshes = []
        for mesh in meshes:
            groups = {group.name: group.index for group in mesh.vertex_groups}
            matching_groups = set(groups) & bone_names
            modifiers = [
                modifier for modifier in mesh.modifiers
                if modifier.type == "ARMATURE" and modifier.object == rig
            ]
            if not modifiers and mesh.parent == rig and matching_groups:
                modifier = mesh.modifiers.new(
                    name=f"Validated Armature - {asset_id}", type="ARMATURE"
                )
                modifier.object = rig
                modifiers = [modifier]

            if modifiers and matching_groups and len(mesh.data.vertices) > 0:
                weighted_group_indices = {groups[name] for name in matching_groups}
                weighted_vertices = sum(
                    1 for vertex in mesh.data.vertices
                    if any(
                        assignment.group in weighted_group_indices and assignment.weight > 0
                        for assignment in vertex.groups
                    )
                )
                if weighted_vertices == len(mesh.data.vertices):
                    skinned_meshes.append(mesh)
                else:
                    invalid_meshes.append(
                        f"{mesh.name} ({weighted_vertices}/{len(mesh.data.vertices)} vertices weighted)"
                    )
                continue

            # Explicit bone-parenting is a valid way to attach rigid details
            # (eyes, buttons, accessories) without deforming their vertices.
            if (
                mesh.parent == rig
                and mesh.parent_type == "BONE"
                and mesh.parent_bone in bone_names
            ):
                rigid_bone_meshes.append(mesh)
            else:
                invalid_meshes.append(mesh.name)

        if invalid_meshes:
            raise RuntimeError(
                f"Character {asset_id!r} has mesh parts that are not fully skinned "
                "or attached to a named deform bone: " + ", ".join(invalid_meshes)
            )
        if not skinned_meshes:
            raise RuntimeError(
                f"Character {asset_id!r} contains an armature, but no mesh has a "
                "complete set of non-zero vertex weights. The model is not actually skinned."
            )
        result = {
            "method": "existing_armature_validated",
            "rigged": True,
            "armature_count": 1,
            "skinned_mesh_count": len(skinned_meshes),
            "rigid_bone_mesh_count": len(rigid_bone_meshes),
            "bone_count": len(bone_names),
            "unweighted_vertices": 0,
        }
        print("EXISTING_ARMATURE_VALIDATED", asset_id, result)
        return imported, result

    if not meshes:
        raise RuntimeError(f"Character {asset_id!r} has no mesh objects to rig")

    bpy.ops.object.select_all(action="DESELECT")
    for obj in meshes:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    mesh = meshes[0]
    mesh.name = f"{asset_id}_ClayCharacterMesh"

    vendor_scripts = Path(__file__).resolve().parents[1] / "vendor" / "blender-ai-character-skill" / "scripts"
    if str(vendor_scripts) not in sys.path:
        sys.path.insert(0, str(vendor_scripts))
    import measure, archetypes, fit_rig, rig_build, weights

    measurements = measure.measure(mesh)
    archetype, reason = measure.guess_archetype(measurements)
    if archetype not in {"humanoid", "biped_small", "quadruped"}:
        raise RuntimeError(f"Unsupported auto-rig archetype for {asset_id}: {archetype}")
    spec = archetypes.build_spec(measurements, archetype, keep_tail=None)
    spec["height"] = measurements["height"]
    spec = fit_rig.fit_spec(spec, mesh, iters=8)
    rig = rig_build.build_armature(spec, name=f"Rig_{asset_id}")
    # Bake the imported object transform before writing world-space envelope
    # weights. Let weights.auto_weights add the single Armature modifier.
    rig_build.attach_mesh(mesh, rig, add_modifier=False)
    stats = weights.auto_weights(mesh, rig, spec, method="envelope", smooth_iters=2, verbose=True)
    if stats.get("unweighted", 0) > 0 or stats.get("validate"):
        raise RuntimeError(
            f"Auto-rig validation failed for {asset_id}: "
            f"unweighted={stats.get('unweighted')} validate={stats.get('validate')}"
        )

    surviving = [obj for obj in imported if obj.name in bpy.data.objects and obj != mesh]
    surviving.extend([mesh, rig])
    result = {
        "method": "local_envelope_auto_rig",
        "rigged": True,
        "archetype": archetype,
        "reason": reason,
        "height": round(float(measurements["height"]), 4),
        "bone_count": len(spec["bones"]),
        "weight_method": stats.get("method"),
        "unweighted_vertices": stats.get("unweighted"),
        "dead_bones": stats.get("dead_bones", []),
    }
    print("LOCAL_AUTO_RIG_OK", asset_id, result)
    return surviving, result


def import_storyboard_models(storyboard, project_root, timeline=None):
    """Import assigned character/prop models, transforms, and shot visibility."""
    from model_asset_pipeline import resolve_storyboard_models

    records = resolve_storyboard_models(storyboard, project_root)
    imported_report = []
    for record in records:
        path = record["resolved_path"]
        extension = Path(path).suffix.lower()
        before = set(bpy.data.objects)
        actions_before = set(bpy.data.actions)
        if extension in (".glb", ".gltf"):
            bpy.ops.import_scene.gltf(filepath=path)
        elif extension == ".fbx":
            bpy.ops.import_scene.fbx(filepath=path)
        elif extension == ".obj":
            if hasattr(bpy.ops.wm, "obj_import"):
                bpy.ops.wm.obj_import(filepath=path)
            else:
                bpy.ops.import_scene.obj(filepath=path)
        elif extension == ".blend":
            with bpy.data.libraries.load(path, link=False) as (source, target):
                target.objects = list(source.objects)
                target.actions = list(source.actions)
            for obj in target.objects:
                if obj is not None:
                    bpy.context.scene.collection.objects.link(obj)

        imported = list(set(bpy.data.objects) - before)
        imported_actions = sorted(
            (action for action in bpy.data.actions if action not in actions_before),
            key=lambda action: action.name.lower(),
        )
        if not imported:
            raise RuntimeError(f"Model import produced no objects: {record['id']} ({path})")

        if record["type"] == "prop":
            geometry_objects = [
                obj for obj in imported
                if (
                    (obj.type == "MESH" and len(obj.data.vertices) > 0 and len(obj.data.polygons) > 0)
                    or obj.type in {"CURVE", "SURFACE", "META", "FONT"}
                )
            ]
            if not geometry_objects:
                raise RuntimeError(
                    f"Prop {record['id']!r} imported no renderable geometry; "
                    "the model must contain at least one mesh/curve/surface object."
                )

        clay_material_count = apply_clay_finish(imported)
        print(f"Applied tactile clay finish to {clay_material_count} material slot(s) for {record['id']}")
        rigging_report = {"method": "not_applicable", "rigged": False}
        if record["type"] == "character":
            imported, rigging_report = auto_rig_imported_character(imported, record["id"])

        transform = record["transform"]
        anchor = bpy.data.objects.new(f"Storyboard {record['type']} {record['id']}", None)
        bpy.context.scene.collection.objects.link(anchor)
        anchor.location = transform["location"]
        anchor.rotation_euler = tuple(math.radians(v) for v in transform["rotation_degrees"])
        anchor.scale = transform["scale"]
        # Preserve the model's internal hierarchy. In particular, a skinned
        # mesh must remain parented to its armature; parenting every imported
        # object directly to the anchor silently disconnects the rig.
        for obj in imported:
            if obj.parent not in imported:
                obj.parent = anchor

        imported_collection = bpy.data.collections.new(
            f"Storyboard {record['type']} - {record['id']}"
        )
        bpy.context.scene.collection.children.link(imported_collection)
        for obj in [anchor] + imported:
            for old_collection in list(obj.users_collection):
                old_collection.objects.unlink(obj)
            imported_collection.objects.link(obj)

        if timeline:
            shot_frames = timeline.get("shots", [])
            boundaries = {timeline.get("frame_start", 1)}
            for shot_info in shot_frames:
                boundaries.add(shot_info["start_frame"])
                boundaries.add(shot_info["end_frame"] + 1)
            for obj in [anchor] + imported:
                for frame in sorted(boundaries):
                    active_shot = next(
                        (item for item in shot_frames
                         if item["start_frame"] <= frame <= item["end_frame"]),
                        None,
                    )
                    visible = bool(
                        active_shot
                        and active_shot["shot_index"] in record["used_in_shots"]
                    )
                    obj.hide_render = not visible
                    obj.keyframe_insert(data_path="hide_render", frame=frame)

        imported_report.append({
            "type": record["type"], "id": record["id"],
            "model_path": record["model_path"],
            "object_count": len(imported),
            "armature_count": sum(1 for obj in imported if obj.type == "ARMATURE"),
            "animation_clips": [action.name for action in imported_actions],
            "rigging": rigging_report,
            "used_in_shots": record["used_in_shots"],
        })

    return imported_report

def environment(M):
    wall,trim,wood,glass,pot,leaf,ground,stone=M
    # handcrafted miniature studio courtyard, softened rather than a blank cyclorama
    bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.02)); floor=bpy.context.object; floor.name="Warm studio floor"; floor.data.materials.append(ground)
    bpy.ops.mesh.primitive_plane_add(size=200,location=(0,3.5,4),rotation=(math.pi/2,0,0)); back=bpy.context.object; back.name="Warm plaster backdrop"; back.data.materials.append(wall)
    def box(n,loc,scale,mat,bev=.04):
        bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object; o.name=n; o.dimensions=scale; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(mat)
        if bev: b=o.modifiers.new("Rounded miniature edges","BEVEL"); b.width=bev; b.segments=4; o.modifiers.new("Weighted normals","WEIGHTED_NORMAL")
        return o
    box("Walnut door",(-2.1,3.35,1.45),(1.05,.12,2.55),wood)
    for wx in (1.55,2.55):
        box("Cream window frame",(wx,3.32,2.45),(.85,.12,1.05),trim)
        box("Blue window glass",(wx,3.24,2.45),(.70,.035,.88),glass,.015)

    # Wall dressing sits inside the portrait camera's field of view, so the
    # miniature reads as a furnished room rather than an empty beige backdrop.
    box("Floating walnut shelf",(-1.55,3.25,2.05),(1.15,.20,.12),wood,.035)
    box("Miniature picture frame",(-1.62,3.28,2.72),(.78,.12,.84),trim,.045)
    box("Miniature picture canvas",(-1.62,3.205,2.72),(.64,.025,.70),glass,.018)
    ball("Clay artwork sun",(-1.78,3.18,2.84),(.13,.018,.13),pot,32,20)
    stroke("Clay artwork hillside",[
        (-1.94,3.17,2.55),(-1.78,3.16,2.67),(-1.60,3.16,2.56),
        (-1.43,3.16,2.64),(-1.31,3.17,2.56)
    ],leaf,.035)
    # Small handmade books and a ceramic cup add scale without competing with
    # the two characters in the foreground.
    for i, (bx, height) in enumerate(((-1.20,.27),(-1.07,.32),(-.94,.24))):
        box("Miniature shelf book %02d" % i,(bx,3.10,2.05+height/2),(.105,.16,height),trim if i==1 else glass,.012)
    ball("Shelf ceramic cup",(-.72,3.08,2.19),(.09,.09,.12),pot,28,18)

    for px in (-1.55,1.58):
        bpy.ops.mesh.primitive_cone_add(vertices=40,radius1=.22,radius2=.16,depth=.40,location=(px,.65,.20))
        bpy.context.object.data.materials.append(pot)
        for i in range(6):
            a=i*math.tau/6
            end=(px+math.cos(a)*.32,.60,random.uniform(.78,1.2))
            capsule("Plant stem",(px,.65,.38),end,.018,leaf,.008)
            leafob=ball("Sculpted leaf",end,(.09,.05,.19),leaf,24,16); leafob.rotation_euler[1]=random.uniform(-.6,.6)
    # scattered handmade stone pavers
    for ix in range(-5,6):
        for iy in range(3):
            bpy.ops.mesh.primitive_cube_add(size=1,location=(ix*.55,iy*.48,.005))
            o=bpy.context.object; o.name="Irregular courtyard tile"; o.dimensions=(.51,.44,.025); bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(stone)
            b=o.modifiers.new("Soft tile corners","BEVEL"); b.width=.025; b.segments=3


def apply_storyboard_animation_clips(storyboard, timeline, imported_report):
    """Place named imported animation clips into the matching storyboard shots."""
    reports = {item["id"]: item for item in imported_report if item["type"] == "character"}
    applied = []
    rigs_by_id = {}
    for asset_id in reports:
        anchor = bpy.data.objects.get(f"Storyboard character {asset_id}")
        if anchor:
            rigs_by_id[asset_id] = [
                obj for obj in anchor.children_recursive if obj.type == "ARMATURE"
            ]

    for shot_index, shot in enumerate(storyboard.get("shots", []), 1):
        shot_info = next(
            (item for item in timeline.get("shots", [])
             if item["shot_index"] == shot_index),
            None,
        )
        if not shot_info:
            continue
        for action_spec in shot.get("actions", []):
            clip_name = action_spec.get("animation_clip")
            if not clip_name:
                continue
            asset_id = action_spec.get("character_id")
            prototype_ids = {
                str(item.get("id")) for shot_data in storyboard.get("shots", [])
                for item in shot_data.get("characters", []) if item.get("prototype")
            }
            if asset_id in prototype_ids:
                continue
            if asset_id not in reports:
                raise RuntimeError(
                    f"Shot {shot_index}: no imported character asset for {asset_id!r}"
                )
            report = reports[asset_id]
            match = next(
                (name for name in report.get("animation_clips", [])
                 if name.casefold() == clip_name.casefold()),
                None,
            )
            if not match:
                raise RuntimeError(
                    f"Shot {shot_index}: animation clip {clip_name!r} not found for "
                    f"{asset_id!r}; available={report.get('animation_clips', [])}"
                )
            clip = bpy.data.actions.get(match)
            rigs = rigs_by_id.get(asset_id, [])
            if clip is None or len(rigs) != 1:
                raise RuntimeError(
                    f"Shot {shot_index}: expected one armature and clip {match!r} "
                    f"for {asset_id!r}; armatures={len(rigs)}"
                )
            rig = rigs[0]
            if rig.animation_data is None:
                rig.animation_data_create()
            rig.animation_data.action = None
            rig.animation_data.use_nla = True
            track = rig.animation_data.nla_tracks.new()
            track.name = f"Shot_{shot_index}_{match}"
            start = int(shot_info["start_frame"])
            end = int(shot_info["end_frame"])
            strip = track.strips.new(match, start, clip)
            clip_start, clip_end = clip.frame_range
            clip_length = max(1.0, float(clip_end - clip_start))
            shot_length = max(1.0, float(end - start + 1))
            strip.action_frame_start = clip_start
            strip.action_frame_end = clip_end
            strip.scale = shot_length / clip_length
            strip.blend_type = "REPLACE"
            strip.extrapolation = "NOTHING"
            applied.append({
                "shot_index": shot_index,
                "character_id": asset_id,
                "clip": match,
                "start_frame": start,
                "end_frame": end,
            })
    return applied


def _shot_key_frames(start, end):
    span = max(0, int(end) - int(start))
    return [
        int(start),
        int(start + round(span * .25)),
        int(start + round(span * .50)),
        int(start + round(span * .75)),
        int(end),
    ]


def _key_object_axis(obj, data_path, axis, key_frames, values, multiply=False):
    baseline = getattr(obj, data_path).copy()
    for frame, value in zip(key_frames, values):
        updated = baseline.copy()
        updated[axis] = baseline[axis] * value if multiply else baseline[axis] + value
        setattr(obj, data_path, updated)
        obj.keyframe_insert(data_path=data_path, frame=int(frame))
    setattr(obj, data_path, baseline)


def _key_head_pose(head, key_frames, pitches, yaws):
    """Key pitch and yaw together so one vector action cannot erase the other."""
    baseline = head.rotation_euler.copy()
    for frame, pitch, yaw in zip(key_frames, pitches, yaws):
        pose = baseline.copy()
        pose.x = float(pitch)
        pose.z = float(yaw)
        head.rotation_euler = pose
        head.keyframe_insert(data_path="rotation_euler", frame=int(frame))
    head.rotation_euler = baseline


def apply_storyboard_prototype_assets(storyboard, timeline):
    """Show only built-in prototype characters referenced by each shot."""
    used_by_prototype = {"hero": set(), "orange_tabby": set()}
    ids_by_prototype = {}
    for shot_index, shot in enumerate(storyboard.get("shots", []), 1):
        for character in shot.get("characters", []):
            prototype = character.get("prototype")
            if not prototype:
                continue
            if prototype not in used_by_prototype:
                raise RuntimeError(
                    f"Shot {shot_index}: unsupported built-in prototype {prototype!r}."
                )
            used_by_prototype[prototype].add(shot_index)
            ids_by_prototype.setdefault(prototype, set()).add(str(character["id"]))

    shot_frames = timeline.get("shots", [])
    boundaries = {int(timeline.get("frame_start", 1))}
    for shot in shot_frames:
        boundaries.add(int(shot["start_frame"]))
        boundaries.add(int(shot["end_frame"]) + 1)

    report = []
    for prototype, used_shots in used_by_prototype.items():
        objects = [
            obj for obj in bpy.context.scene.objects
            if obj.get("studio_prototype") == prototype
        ]
        if used_shots and not objects:
            raise RuntimeError(
                f"Built-in prototype {prototype!r} was referenced but its scene objects are missing."
            )
        for obj in objects:
            for frame in sorted(boundaries):
                active_shot = next(
                    (shot for shot in shot_frames
                     if shot["start_frame"] <= frame <= shot["end_frame"]),
                    None,
                )
                visible = bool(
                    active_shot and active_shot["shot_index"] in used_shots
                )
                obj.hide_render = not visible
                obj.keyframe_insert(data_path="hide_render", frame=frame)
        if used_shots:
            report.append({
                "type": "character",
                "id": ", ".join(sorted(ids_by_prototype.get(prototype, set()))),
                "prototype": prototype,
                "object_count": len(objects),
                "used_in_shots": sorted(used_shots),
            })
    return report


def apply_storyboard_prototype_clips(storyboard, timeline):
    """Create local keyframed performances for the bundled hero and tabby."""
    prototype_by_id = {}
    for shot in storyboard.get("shots", []):
        for character in shot.get("characters", []):
            if character.get("prototype"):
                prototype_by_id[str(character["id"])] = character["prototype"]

    applied = []
    # Persist the hero's head orientation between adjacent shots. Without this
    # state, look_to_cat ends turned toward the cat but head_nod resets yaw to
    # zero on the very next frame, creating a visible snap.
    hero_yaw_by_id = {}
    for shot_index, shot in enumerate(storyboard.get("shots", []), 1):
        shot_info = next(
            (item for item in timeline.get("shots", [])
             if item["shot_index"] == shot_index),
            None,
        )
        if not shot_info:
            continue
        start, end = int(shot_info["start_frame"]), int(shot_info["end_frame"])
        frames = _shot_key_frames(start, end)
        for action_spec in shot.get("actions", []):
            asset_id = str(action_spec.get("character_id", ""))
            prototype = prototype_by_id.get(asset_id)
            if not prototype:
                continue
            clip = str(action_spec.get("animation_clip", "")).strip()
            if not clip:
                raise RuntimeError(
                    f"Shot {shot_index}: prototype action for {asset_id!r} "
                    "requires animation_clip."
                )

            if prototype == "hero":
                body = bpy.data.objects.get("Unified sculpted hoodie body")
                head = bpy.data.objects.get("Hero head pivot")
                current_yaw = hero_yaw_by_id.get(asset_id, 0.0)
                if clip == "idle_breathe" and body:
                    _key_object_axis(body, "location", 2, frames, [0, .012, .020, .012, 0])
                elif clip == "look_to_cat" and head:
                    target_yaw = .52
                    _key_head_pose(
                        head, frames,
                        [0] * len(frames),
                        [current_yaw, current_yaw + (target_yaw-current_yaw)*.45,
                         target_yaw, target_yaw, target_yaw]
                    )
                    hero_yaw_by_id[asset_id] = target_yaw
                elif clip == "head_nod" and head:
                    # Pitch and yaw are keyed together so the nod cannot reset
                    # the direction established by the previous look-to-cat shot.
                    _key_head_pose(
                        head, frames,
                        [0, .16, -.20, .10, 0],
                        [current_yaw] * len(frames)
                    )
                else:
                    raise RuntimeError(
                        f"Unsupported hero animation {clip!r} in shot {shot_index}."
                    )
            elif prototype == "orange_tabby":
                tagged = [
                    obj for obj in bpy.context.scene.objects
                    if obj.get("studio_prototype") == "orange_tabby"
                ]
                if not tagged:
                    raise RuntimeError("Orange tabby prototype objects are missing.")
                if clip == "cat_tail_sway":
                    tail = bpy.data.objects.get("Curled tabby tail")
                    if tail is None:
                        raise RuntimeError("Orange tabby tail object is missing.")
                    _key_object_axis(tail, "location", 0, frames, [0, .055, -.045, .045, 0])
                elif clip == "cat_blink":
                    eyes = [obj for obj in tagged if obj.name.startswith("Cat eye")]
                    if len(eyes) != 2:
                        raise RuntimeError(f"Expected two cat eyes for blinking, found {len(eyes)}.")
                    for eye in eyes:
                        _key_object_axis(eye, "scale", 2, frames, [1, 1, .10, 1, 1], multiply=True)
                elif clip == "cat_bounce":
                    for obj in tagged:
                        _key_object_axis(obj, "location", 2, frames, [0, .018, .050, .018, 0])
                elif clip == "cat_idle":
                    tail = bpy.data.objects.get("Curled tabby tail")
                    if tail is None:
                        raise RuntimeError("Orange tabby tail object is missing.")
                    _key_object_axis(tail, "location", 0, frames, [0, .025, -.020, .025, 0])
                else:
                    raise RuntimeError(
                        f"Unsupported orange_tabby animation {clip!r} in shot {shot_index}."
                    )
            else:
                raise RuntimeError(f"Unknown built-in prototype {prototype!r}.")

            applied.append({
                "shot_index": shot_index,
                "character_id": asset_id,
                "prototype": prototype,
                "clip": clip,
                "start_frame": start,
                "end_frame": end,
                "source": "procedural_prototype",
            })
    return applied


def apply_storyboard_timeline(scene, camera):
    """Compile storyboard timing, built-in prototypes, imported models, and camera blocking.

    Built-in hero/tabby objects and their supported clips are rendered locally.
    External characters and props need explicit model files; unmodelled scene
    descriptions remain metadata rather than being silently fabricated.
    """
    tools_dir = str(Path(__file__).resolve().parents[1] / "tools")
    if tools_dir not in sys.path:
        sys.path.insert(0, tools_dir)
    from storyboard_engine import load_storyboard, compile_timeline, blender_resolution
    from asset_manifest import build_asset_manifest

    storyboard_path = os.environ.get("STUDIO_STORYBOARD", "storyboard/example.json")
    data = load_storyboard(storyboard_path)
    timeline = compile_timeline(data)
    manifest = build_asset_manifest(data)
    os.makedirs("output", exist_ok=True)
    with open("output/asset_manifest.json", "w", encoding="utf-8") as manifest_file:
        json.dump(manifest, manifest_file, ensure_ascii=False, indent=2)
    imported_models = import_storyboard_models(data, Path(__file__).resolve().parents[1], timeline)
    prototype_models = apply_storyboard_prototype_assets(data, timeline)
    model_report = imported_models + prototype_models
    with open("output/model_import_report.json", "w", encoding="utf-8") as report_file:
        json.dump(model_report, report_file, ensure_ascii=False, indent=2)
    animation_report = apply_storyboard_animation_clips(data, timeline, imported_models)
    animation_report.extend(apply_storyboard_prototype_clips(data, timeline))
    with open("output/animation_clip_report.json", "w", encoding="utf-8") as report_file:
        json.dump(animation_report, report_file, ensure_ascii=False, indent=2)
    print(f"Imported {len(imported_models)} storyboard model asset(s); "
          f"bound {len(animation_report)} animation clip(s)")
    scene.frame_start = timeline["frame_start"]
    scene.frame_end = timeline["frame_end"]
    scene.render.fps = timeline["fps"]
    scene.render.resolution_x, scene.render.resolution_y = blender_resolution(
        timeline["aspect_ratio"], long_edge=960
    )

    base_location = Vector((0.0, -9.8, 2.85))
    shot_scale = {"wide": 5.35, "establishing": 5.35, "medium": 4.65,
                  "medium_two_shot": 4.9, "close_up": 3.65, "closeup": 3.65,
                  "over_shoulder": 4.2, "low_angle": 4.8}
    for shot in timeline["shots"]:
        camera_spec = shot.get("camera") or {}
        shot_type = camera_spec.get("shot", "wide")
        scale = float(camera_spec.get("ortho_scale", shot_scale.get(shot_type, 5.0)))
        target = camera_spec.get("target", [0.0, 1.0, 1.83])
        if not isinstance(target, (list, tuple)) or len(target) != 3:
            raise ValueError(f"Shot {shot['shot_index']} camera.target must contain 3 numbers")
        target = Vector(tuple(float(v) for v in target))
        loc = base_location.copy()
        if shot_type in ("close_up", "closeup"):
            loc.y = -7.2
            target.z += 0.35
        elif shot_type == "low_angle":
            loc.z = 1.55
            target.z -= 0.25
        elif shot_type == "over_shoulder":
            loc.x = -1.15
            target.x -= 0.25

        movement = camera_spec.get("movement", "static")
        start_scale, end_scale = scale, scale
        if movement == "slow_push_in":
            end_scale = scale * 0.88
        elif movement == "slow_pull_out":
            start_scale = scale * 0.88
        start = shot["start_frame"]
        end = shot["end_frame"]
        camera.location = loc
        aim(camera, target)
        camera.data.ortho_scale = start_scale
        camera.keyframe_insert(data_path="location", frame=start)
        camera.keyframe_insert(data_path="rotation_euler", frame=start)
        camera.data.keyframe_insert(data_path="ortho_scale", frame=start)
        camera.data.ortho_scale = end_scale
        camera.keyframe_insert(data_path="location", frame=end)
        camera.keyframe_insert(data_path="rotation_euler", frame=end)
        camera.data.keyframe_insert(data_path="ortho_scale", frame=end)

    # Blender 5.0 uses layered Actions without the legacy .fcurves API.
    # Keyframes use Blender's default Bezier interpolation, so no legacy
    # F-Curve traversal is needed here.
    scene.frame_set(scene.frame_start)
    print(f"Storyboard '{data['title']}' loaded: {len(timeline['shots'])} shots, "
          f"{scene.frame_end} frames at {scene.render.fps} fps, "
          f"{scene.render.resolution_x}x{scene.render.resolution_y}")


def main():
    bpy.ops.object.select_all(action="SELECT"); bpy.ops.object.delete(use_global=False)
    skin=clay("Peach skin clay",(.62,.34,.25),.92,.09)
    hoodie=clay("Charcoal hoodie clay",(.075,.082,.095),.96,.015)
    hair=clay("Espresso hair clay",(.035,.020,.018),.94,.01)
    dark=clay("Dark detail clay",(.025,.018,.016),.84,.01)
    white=clay("Warm ivory eye clay",(.95,.88,.76),.58,.015)
    iris=clay("Brown iris clay",(.19,.105,.065),.65,.01)
    blush=clay("Rose clay",(.70,.27,.25),.92,.06)
    stitch=clay("Subtle seam clay",(.16,.17,.19),.96,.01)
    wall=clay("Warm plaster",(.43,.32,.24),.98,.01)
    trim=clay("Cream painted trim",(.75,.62,.46),.96,.01)
    wood=clay("Walnut wood",(.20,.075,.035),.94,.01)
    glass=clay("Muted window glass",(.17,.30,.32),.42,.01)
    pot=clay("Terracotta pot",(.48,.15,.07),.96,.01)
    leaf=clay("Deep green leaf",(.12,.27,.12),.94,.02)
    ground=clay("Warm beige floor",(.48,.37,.27),.98,.01)
    stone=clay("Stone pavers",(.36,.30,.24),.98,.01)
    environment((wall,trim,wood,glass,pot,leaf,ground,stone))
    man((skin,hoodie,hair,dark,white,iris,blush,stitch))
    # Export geometry/material diagnostics around the head so unexplained
    # visible shapes can be traced to their actual Blender objects.
    bpy.context.view_layer.update()
    head_diag = []
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH":
            continue
        corners = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
        lo = [min(v[i] for v in corners) for i in range(3)]
        hi = [max(v[i] for v in corners) for i in range(3)]
        if hi[0] < -1.65 or lo[0] > .25 or hi[1] < -.72 or lo[1] > .55 or hi[2] < 2.35 or lo[2] > 3.45:
            continue
        head_diag.append({
            "name": obj.name, "dimensions": [round(v, 4) for v in obj.dimensions],
            "bounds_min": [round(v, 4) for v in lo],
            "bounds_max": [round(v, 4) for v in hi],
            "materials": [m.name if m else None for m in obj.data.materials],
            "material_colors": [
                [round(float(c), 4) for c in m.diffuse_color]
                for m in obj.data.materials if m
            ],
        })
    os.makedirs("output", exist_ok=True)
    torso_obj = bpy.data.objects.get("Unified sculpted hoodie body")
    if torso_obj is None:
        raise RuntimeError("Expected unified hoodie body mesh was not created")
    torso_corners = [torso_obj.matrix_world @ Vector(corner) for corner in torso_obj.bound_box]
    torso_top = max(v.z for v in torso_corners)
    if torso_top > 2.30:
        raise RuntimeError("Torso geometry intrudes into the head region: top_z=" + str(torso_top))
    with open("output/head_diagnostics.json", "w", encoding="utf-8") as diag_file:
        json.dump(head_diag, diag_file, indent=2)
    print("HEAD_DIAGNOSTICS " + json.dumps(head_diag))
    # Keep render logs concise; detailed head diagnostics belong in debug runs only.
    world=bpy.data.worlds.new("Warm cinematic world"); bpy.context.scene.world=world; world.use_nodes=True
    world.node_tree.nodes["Background"].inputs["Color"].default_value=(.20,.15,.11,1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value=.28
    for name,loc,power,size,color,target in [
        ("Large soft key",(-3.8,-4.8,6.2),620,4.8,(1.0,.82,.68),(0,0,1.6)),
        ("Golden rim",(3.5,1.0,4.6),360,3.4,(1.0,.68,.45),(0,0,1.7)),
        ("Face fill",(0,-4,2.2),115,3.2,(1.0,.92,.82),(0,0,1.8))]:
        bpy.ops.object.light_add(type="AREA",location=loc); l=bpy.context.object; l.name=name; l.data.energy=power; l.data.shape="DISK"; l.data.size=size; l.data.color=color; aim(l,target)
    # Frame the actual character center instead of the world origin.
    bpy.ops.object.camera_add(location=(.02,-10.2,3.00)); cam=bpy.context.object; aim(cam,(.02,1.0,1.72)); cam.data.type="ORTHO"; cam.data.ortho_scale=5.75; bpy.context.scene.camera=cam
    scene=bpy.context.scene; scene.frame_start=1; scene.frame_end=120; scene.render.fps=24
    engines={i.identifier for i in scene.render.bl_rna.properties["engine"].enum_items}
    scene.render.engine="BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engines else "BLENDER_EEVEE"
    scene.render.resolution_x=540; scene.render.resolution_y=960
    render_percentage = int(os.environ.get("STUDIO_RENDER_PERCENTAGE", "100"))
    render_samples = int(os.environ.get("STUDIO_RENDER_SAMPLES", "16"))
    if not 25 <= render_percentage <= 100:
        raise ValueError("STUDIO_RENDER_PERCENTAGE must be between 25 and 100")
    if not 1 <= render_samples <= 64:
        raise ValueError("STUDIO_RENDER_SAMPLES must be between 1 and 64")
    scene.render.resolution_percentage = render_percentage
    apply_storyboard_timeline(scene, cam)
    if hasattr(scene,"eevee") and hasattr(scene.eevee,"taa_render_samples"):
        scene.eevee.taa_render_samples = render_samples
    print(
        f"RENDER_PROFILE resolution={scene.render.resolution_x}x{scene.render.resolution_y} "
        f"percentage={render_percentage} samples={render_samples}"
    )
    with open("output/render_profile.json", "w", encoding="utf-8") as profile_file:
        json.dump({
            "purpose": "full_frame_sequence",
            "render_engine": scene.render.engine,
            "output_width": scene.render.resolution_x,
            "output_height": scene.render.resolution_y,
            "render_percentage": render_percentage,
            "effective_width": round(scene.render.resolution_x * render_percentage / 100),
            "effective_height": round(scene.render.resolution_y * render_percentage / 100),
            "eevee_samples": render_samples,
            "fps": scene.render.fps,
            "frame_start": scene.frame_start,
            "frame_end": scene.frame_end,
            "frame_count": scene.frame_end - scene.frame_start + 1,
        }, profile_file, ensure_ascii=False, indent=2)
    scene.render.image_settings.file_format="PNG"; scene.render.image_settings.color_mode="RGB"; scene.render.filepath=os.path.abspath("output/frame_")
    scene.render.film_transparent=False; scene.view_settings.view_transform="Standard"; scene.view_settings.look="Medium High Contrast"
    scene.camera.data.dof.use_dof=False
    scene.render.image_settings.color_mode="RGB"; scene.frame_set(1)

if __name__=="__main__":
    os.makedirs("output",exist_ok=True); main()
    if os.environ.get("STUDIO_PREVIEW","0")=="1":
        scene=bpy.context.scene
        aspect = scene.render.resolution_x / scene.render.resolution_y
        scene.render.resolution_y = 640
        scene.render.resolution_x = round(640 * aspect)
        # main() writes the production render profile before preview mode
        # changes the output size. Refresh it so uploaded diagnostics describe
        # the actual files rather than the full-frame settings.
        profile_path = os.path.abspath("output/render_profile.json")
        if os.path.isfile(profile_path):
            with open(profile_path, "r", encoding="utf-8") as profile_file:
                profile = json.load(profile_file)
            profile.update({
                "purpose": "per_shot_preview",
                "output_width": scene.render.resolution_x,
                "output_height": scene.render.resolution_y,
                "render_percentage": scene.render.resolution_percentage,
                "effective_width": round(
                    scene.render.resolution_x * scene.render.resolution_percentage / 100
                ),
                "effective_height": round(
                    scene.render.resolution_y * scene.render.resolution_percentage / 100
                ),
                "eevee_samples": int(os.environ.get("STUDIO_RENDER_SAMPLES", "16")),
            })
            with open(profile_path, "w", encoding="utf-8") as profile_file:
                json.dump(profile, profile_file, ensure_ascii=False, indent=2)
        tools_dir = str(Path(__file__).resolve().parents[1] / "tools")
        if tools_dir not in sys.path:
            sys.path.insert(0, tools_dir)
        from storyboard_engine import load_storyboard, compile_timeline
        storyboard_path = os.environ.get("STUDIO_STORYBOARD", "storyboard/example.json")
        timeline = compile_timeline(load_storyboard(storyboard_path))
        preview_frames = [
            (int(shot["start_frame"]) + int(shot["end_frame"]) + 1) // 2
            for shot in timeline["shots"]
        ]
        if os.path.isfile(profile_path):
            with open(profile_path, "r", encoding="utf-8") as profile_file:
                profile = json.load(profile_file)
            profile["storyboard_frame_count"] = profile.get("frame_count")
            profile["frame_count"] = len(preview_frames)
            profile["rendered_frame_numbers"] = preview_frames
            with open(profile_path, "w", encoding="utf-8") as profile_file:
                json.dump(profile, profile_file, ensure_ascii=False, indent=2)
        # Render one center frame from each shot so CI checks the entire edit,
        # not only the first shot's idle pose.
        for index, shot in enumerate(timeline["shots"], 1):
            frame = preview_frames[index - 1]
            filename = "preview.png" if index == 1 else f"shot_preview_{index:02d}.png"
            scene.render.filepath = os.path.abspath(os.path.join("output", filename))
            scene.frame_set(frame)
            bpy.ops.render.render(write_still=True)
    else:
        bpy.ops.render.render(animation=True)
