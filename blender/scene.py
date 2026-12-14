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

def man(M):
    existing_objects = set(bpy.data.objects)
    skin,hood,hair,dark,white,iris,blush,stitch=M; x=-.72
    # compact stylized human proportions: oversized sculpted head, shaped hoodie, short legs
    for side,dx in (("L",-.23),("R",.23)):
        sculpted_loft(side+" sculpted trouser leg",(x+dx,.02,.72),[(-.50,.13,.15,0),(-.40,.17,.19,0),(-.20,.19,.20,0),(.05,.20,.21,0),(.32,.18,.19,0),(.49,.17,.18,0)],hood)
        ball(side+" shoe",(x+dx,-.13,.19),(.255,.36,.17),dark)
        ball(side+" shoe toe",(x+dx,-.36,.19),(.17,.17,.105),hood)
        stroke(side+" sole",[(x+dx-.20,-.34,.105),(x+dx,-.43,.09),(x+dx+.20,-.34,.105)],stitch,.012)
    torso=sculpted_loft("One-piece tailored hoodie torso",(x,0,1.43),[(-.72,.34,.29,0),(-.64,.43,.32,0),(-.48,.49,.34,0),(-.28,.52,.36,0),(-.06,.55,.36,0),(.20,.59,.36,0),(.43,.55,.34,0),(.60,.39,.29,0),(.69,.25,.22,0)],hood,64)
    # Continuous rounded hip/waist volume closes the visible gap above the trousers.
    ball("Integrated hoodie hem",(x,.005,1.015),(.445,.305,.105),hood,56,36)
    ball("Hood draped behind neck",(x,.18,1.94),(.39,.27,.34),hood)
    ball("Neck",(x,-.02,2.03),(.19,.19,.23),skin)
    # Hood opening, collar, pocket and seams
    ball("Shadow inside hood",(x,-.285,1.96),(.205,.045,.075),dark)
    ball("Kangaroo pocket",(x,-.346,1.34),(.31,.035,.16),hood)
    stroke("Pocket seam",[(x-.29,-.35,1.43),(x-.25,-.38,1.22),(x+.25,-.38,1.22),(x+.29,-.35,1.43)],stitch,.009)
    for side in (-1,1):
        stroke("Hoodie natural fold",[(x+side*.10,-.33,1.72),(x+side*.20,-.36,1.55),(x+side*.29,-.32,1.43)],stitch,.008)
    # Sleeves with separate pivot objects for a clear wave
    shoulders=[]
    for side in (-1,1):
        sx=x+side*.48
        sh=ball("Blended hoodie shoulder",(sx,-.005,1.72),(.165,.205,.18),hood)
        sleeve=sculpted_tube("Continuous tapered hoodie sleeve",(sx,-.015,1.72),(sx+side*.25,-.12,1.30),[(0,.19,.20),(.18,.18,.19),(.42,.16,.17),(.70,.145,.155),(.90,.13,.14),(1,.125,.135)],hood)
        sleeve.rotation_mode="XYZ"
        cuff=ball("Ribbed sleeve cuff",(sx+side*.22,-.12,1.29),(.15,.16,.12),dark)
        hand=ball("Sculpted palm",(sx+side*.23,-.16,1.15),(.125,.12,.135),skin,40,28)
        # Small clay fingers are attached to the palm, not floating beside it.
        hand_parts=[hand]
        hx=sx+side*.23
        for finger_i, dz in enumerate((-.085,-.030,.030,.085)):
            finger=ball("Hand finger %s %d"%(("L" if side<0 else "R"),finger_i+1),
                        (hx+side*.095,-.165,1.15+dz),(.085,.052,.038),skin,24,16)
            hand_parts.append(finger)
        thumb=ball("Hand thumb %s"%("L" if side<0 else "R"),
                   (hx+side*.025,-.245,1.08),(.075,.055,.065),skin,24,16)
        hand_parts.append(thumb)
        # Parent wrist pieces to the sleeve so a wave moves the whole arm as one form.
        bpy.context.view_layer.objects.active=sleeve
        bpy.context.scene.cursor.location=(sx,-.015,1.72)
        bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
        for part in [cuff]+hand_parts:
            part.parent=sleeve
            part.matrix_parent_inverse=sleeve.matrix_world.inverted()
        shoulders.append((sleeve,hand,side,sx))
    # Face: broad cheeks, eye sockets, eyelids, nose, shaped smile
    head=ball("Large sculpted head",(x,-.035,2.56),(.51,.405,.55),skin,72,48)
    # No separate scalp cap: the cap previously rendered as a gray dome
    # behind the dark curls. The dense individual curls below form the hairstyle.
    for side in (-1,1):
        ball("Ear",(x+side*.49,-.035,2.55),(.105,.12,.15),skin)
        ball("Ear inset",(x+side*.515,-.145,2.55),(.045,.022,.075),blush)
        ball("Cheek volume",(x+side*.28,-.335,2.39),(.19,.10,.15),skin)
        ball("Cheek warmth",(x+side*.28,-.427,2.38),(.075,.012,.035),blush,24,16)
        ex=x+side*.18
        ball("Eye socket",(ex,-.386,2.65),(.135,.055,.155),skin)
        ball("Eye white",(ex,-.43,2.65),(.091,.043,.115),white)
        ball("Iris",(ex+side*.012,-.469,2.645),(.049,.023,.067),iris)
        ball("Pupil",(ex+side*.012,-.488,2.645),(.026,.012,.043),dark)
        ball("Eye sparkle",(ex-.014,-.501,2.68),(.016,.008,.019),white,20,12)
        brow=ball("Sculpted thick eyebrow",(ex,-.423,2.85),(.15,.052,.045),hair,32,20); brow.rotation_euler[1]=side*.10
    ball("Nose bridge",(x,-.43,2.53),(.075,.075,.12),skin)
    ball("Rounded nose tip",(x,-.495,2.48),(.09,.075,.07),skin)
    stroke("Smile upper",[(x-.12,-.447,2.31),(x,-.47,2.285),(x+.12,-.447,2.31)],dark,.014)
    stroke("Smile lower",[(x-.065,-.455,2.275),(x,-.46,2.26),(x+.065,-.455,2.275)],blush,.009)
    # Hand-formed curls define the full visible hairstyle.
    curl_count=1100
    golden_angle=math.pi*(3-math.sqrt(5))
    for i in range(curl_count):
        nz=1-2*(i+.5)/curl_count
        if nz < -.12:
            continue
        radial=math.sqrt(max(0.0,1-nz*nz))
        phi=i*golden_angle
        cp,sp=math.cos(phi),math.sin(phi)
        # Preserve a higher, irregular hairline over the face; let the curls
        # descend farther around the temples and back of the skull.
        if sp < -.35 and nz < .42:
            continue
        if abs(sp) <= .35 and nz < -.04:
            continue
        surface=Vector((x+cp*radial*.51,
                        -.035+sp*radial*.405,
                        2.56+nz*.55))
        normal=Vector((cp*radial/.51,sp*radial/.405,nz/.55)).normalized()
        r=random.uniform(.072,.094)
        center=surface+normal*(r*.62)
        curl=ball("Individually pinched hair curl",
                  tuple(center),(r*1.12,r*.98,r*.92),hair,28,18)
        curl.rotation_euler[1]=random.uniform(-.42,.42)
    # A deliberately irregular fringe breaks the hairline into soft curls.
    for i in range(21):
        xx=x-.42+i*.042
        zz=2.875+random.uniform(-.035,.035)
        r=random.uniform(.052,.068)
        ball("Front fringe curl",(xx,-.365,zz),(r,r*.82,r*1.12),hair,28,18)
    # drawstrings
    for side in (-1,1):
        stroke("Hood drawstring",[(x+side*.10,-.37,1.98),(x+side*.12,-.39,1.78),(x+side*.13,-.39,1.69)],stitch,.012)
    # Body breathing and arm wave; hand movement is visibly readable
    # sculpted_loft vertices are already authored in world-space Z around
    # the torso center (1.43). Animate only a small breathing OFFSET here;
    # assigning 1.43 again translated the whole mesh upward and created the
    # huge gray dome above the character's head.
    for f,z_offset in ((1,0.0),(18,0.04),(36,0.0),(54,0.04),(72,0.0),(90,0.04),(108,0.0),(120,0.0)):
        torso.location.z=z_offset; torso.keyframe_insert(data_path="location",frame=f)
    sleeve,hand,side,sx=shoulders[1]
    # Raise the entire sleeve from its shoulder pivot; cuff, palm and fingers
    # are children, so the hand can no longer detach from a stationary arm.
    animate_rotation(sleeve,[(1,(0,0,0)),(32,(0,-.48,0)),(48,(0,-.40,0)),(64,(0,-.48,0)),(82,(0,0,0)),(120,(0,0,0))])
    animate_rotation(head,[(1,(0,0,0)),(28,(0,0,.035)),(52,(0,0,-.035)),(78,(0,0,.02)),(120,(0,0,0))])


    prototype_collection = bpy.data.collections.new("Prototype Character")
    bpy.context.scene.collection.children.link(prototype_collection)
    for obj in set(bpy.data.objects) - existing_objects:
        for old_collection in list(obj.users_collection):
            old_collection.objects.unlink(obj)
        prototype_collection.objects.link(obj)



def auto_rig_imported_character(imported, asset_id):
    """Build a local FK armature for an unrigged character mesh.

    This uses the vendored generic Blender character pipeline. It avoids a
    second external auto-rig service call and keeps the rig attached to the
    imported mesh hierarchy.
    """
    if any(obj.type == "ARMATURE" for obj in imported):
        return imported, {"method": "existing_armature", "rigged": True}

    meshes = [obj for obj in imported if obj.type == "MESH"]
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

    if any(item["type"] == "character" for item in imported_report):
        prototype = bpy.data.collections.get("Prototype Character")
        if prototype:
            for obj in prototype.objects:
                obj.hide_render = True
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
    for wx in (1.65,2.65):
        box("Cream window frame",(wx,3.32,2.45),(.85,.12,1.05),trim)
        box("Blue window glass",(wx,3.24,2.45),(.70,.035,.88),glass,.015)
    for px in (-2.4,2.5):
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


def apply_storyboard_timeline(scene, camera):
    """Apply storyboard shot timing and camera blocking to the current prototype set.

    Character, prop, and location descriptions remain metadata until dedicated
    asset builders are connected; this function only controls timeline/camera.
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
    with open("output/model_import_report.json", "w", encoding="utf-8") as report_file:
        json.dump(imported_models, report_file, ensure_ascii=False, indent=2)
    animation_report = apply_storyboard_animation_clips(data, timeline, imported_models)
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
    torso_obj = bpy.data.objects.get("One-piece tailored hoodie torso")
    if torso_obj is None:
        raise RuntimeError("Expected hoodie torso mesh was not created")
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
    bpy.ops.object.camera_add(location=(-.48,-9.8,2.85)); cam=bpy.context.object; aim(cam,(-.48,1.0,1.83)); cam.data.type="ORTHO"; cam.data.ortho_scale=5.05; bpy.context.scene.camera=cam
    scene=bpy.context.scene; scene.frame_start=1; scene.frame_end=120; scene.render.fps=24
    engines={i.identifier for i in scene.render.bl_rna.properties["engine"].enum_items}
    scene.render.engine="BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engines else "BLENDER_EEVEE"
    scene.render.resolution_x=540; scene.render.resolution_y=960; scene.render.resolution_percentage=100
    apply_storyboard_timeline(scene, cam)
    if hasattr(scene,"eevee") and hasattr(scene.eevee,"taa_render_samples"): scene.eevee.taa_render_samples=16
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
        scene.render.filepath=os.path.abspath("output/preview.png")
        scene.frame_set(min(32, scene.frame_end))
        bpy.ops.render.render(write_still=True)
    else:
        bpy.ops.render.render(animation=True)
