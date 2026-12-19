"""
Headless Blender 5.3 rigid-body physics simulation & cutaway animation of the
build123d Outdoor 1-Week Automatic Cat Food Dispenser (v2).

Usage:
    # Full pipeline (bake physics -> telemetry -> save .blend -> 5 keyframes -> MP4)
    /Applications/Blender.app/Contents/MacOS/Blender --background --python animate_feeder.py

    # Optional modes after `--`:
    --mode bake_keyframes   Bake physics, save cat_feeder_sim.blend, render 5 diagnostic keyframes
    --mode render_video     Open cat_feeder_sim.blend and render renders_v2/cat_feeder_physics.mp4
    --samples 20            Cycles samples per frame for video (default: 18; keyframes use max(32, samples))
"""

import json
import math
import os
import random
import sys
import time

import bmesh
import bpy
from mathutils import Matrix, Vector

# ---------------------------------------------------------------------------
# Paths, Scale & Mechanism Constants (10x physics scale: 1 mm -> 0.01 m)
# ---------------------------------------------------------------------------

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
EXPORTS_DIR = os.path.join(PROJECT_DIR, "exports")
MANIFEST_PATH = os.path.join(EXPORTS_DIR, "manifest.json")
RENDER_DIR = os.path.join(PROJECT_DIR, "renders_v2")
KEYFRAME_DIR = os.path.join(RENDER_DIR, "anim_keyframes")
BLEND_PATH = os.path.join(PROJECT_DIR, "cat_feeder_sim.blend")
VIDEO_PATH = os.path.join(RENDER_DIR, "cat_feeder_physics.mp4")

SCALE = 0.01  # 10x real scale so 8 mm kibble = 0.08 m in Bullet Physics
GRAVITY_Z = -98.1  # 10x gravity preserves real-world fall timing at 10x scale

FPS = 60
SUBSTEPS_PER_FRAME = 10  # 60 * 10 = 600 Hz physics step rate (matches 24 fps * 24 = 576 Hz)
FRAME_START = 1
FRAME_SETTLE_END = 70      # 1.17 s settle (was frame 28 @ 24 fps)
FRAME_ROTATE_START = 71    # was frame 29 @ 24 fps
FRAME_ROTATE_END = 480     # 8.00 s end of dispense (was frame 192 @ 24 fps)
FRAME_END = 540            # 9.00 s total duration (was frame 216 @ 24 fps)

# Diagnostic keyframe & telemetry checkpoints (scaled from 24 fps to 60 fps)
FRAME_VALVE_LOADING = 165      # 2.75 s (was frame 66 @ 24 fps)
FRAME_BOWL_FILLING = 400       # 6.67 s (was frame 160 @ 24 fps)
FLAP_SEARCH_START = 212        # 3.53 s (was frame 85 @ 24 fps)
FLAP_SEARCH_END = 363          # 6.05 s (was frame 145 @ 24 fps)
FLAP_SHOWCASE_DEFAULT = 240    # 4.00 s (was frame 96 @ 24 fps)

# Exact CAD centers in mm (from cad/params.py & cad/body_and_valve.py)
VALVE_Y_MM = -42.0
VALVE_Z_MM = 152.0
PINION_Y_MM = -68.693
PINION_Z_MM = 125.307
FLAP_PIN_Y_MM = 15.0
FLAP_PIN_Z_MM = 97.5
BOWL_Y_MM = 48.0
BOWL_R_MM = 68.0
BOWL_Z_MIN_MM = 22.0
BOWL_Z_MAX_MM = 64.0

# Dispensing rotation: 1.25 revolutions (7.5 pockets) in -X direction (top -> front +Y -> chute)
ROTOR_REVOLUTIONS = 1.25
GEAR_RATIO = 4.0


def parse_cli_args():
    argv = sys.argv
    extra = argv[argv.index("--") + 1 :] if "--" in argv else []
    mode = "all"
    samples = 64
    res_x, res_y = 1920, 1080

    i = 0
    while i < len(extra):
        if extra[i] == "--mode" and i + 1 < len(extra):
            mode = extra[i + 1]
            i += 2
        elif extra[i] == "--samples" and i + 1 < len(extra):
            samples = int(extra[i + 1])
            i += 2
        elif extra[i] == "--res" and i + 1 < len(extra):
            w, h = extra[i + 1].lower().split("x")
            res_x, res_y = int(w), int(h)
            i += 2
        else:
            i += 1
    return mode, samples, res_x, res_y


# ---------------------------------------------------------------------------
# Scene & Material Helpers (Consistent with render_cad.py)
# ---------------------------------------------------------------------------

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def get_or_create_collection(name):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col


def link_only_to(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def srgb_to_linear_channel(c):
    c = max(0.0, min(1.0, float(c)))
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def cad_color_to_linear(rgba):
    r = srgb_to_linear_channel(rgba[0])
    g = srgb_to_linear_channel(rgba[1])
    b = srgb_to_linear_channel(rgba[2])
    a = float(rgba[3]) if len(rgba) > 3 else 1.0
    return (r, g, b, a)


def build_transmissive_material(name, base_rgba, roughness=0.04, ior=1.49, transmission=0.90, coat=0.40):
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix = nt.nodes.new("ShaderNodeMixShader")
    lp = nt.nodes.new("ShaderNodeLightPath")
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")

    bsdf.inputs["Base Color"].default_value = (base_rgba[0], base_rgba[1], base_rgba[2], 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["IOR"].default_value = ior
    bsdf.inputs["Transmission Weight"].default_value = transmission
    bsdf.inputs["Coat Weight"].default_value = coat
    bsdf.inputs["Coat Roughness"].default_value = 0.03

    transp.inputs["Color"].default_value = (
        0.74 + 0.26 * base_rgba[0],
        0.74 + 0.26 * base_rgba[1],
        0.74 + 0.26 * base_rgba[2],
        1.0,
    )

    nt.links.new(lp.outputs["Is Shadow Ray"], mix.inputs["Fac"])
    nt.links.new(bsdf.outputs["BSDF"], mix.inputs[1])
    nt.links.new(transp.outputs["BSDF"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return mat


def build_principled_material(
    name,
    base_rgba,
    metallic=0.0,
    roughness=0.35,
    specular=0.5,
    coat=0.0,
    coat_roughness=0.12,
):
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf is None:
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    bsdf.inputs["Base Color"].default_value = (base_rgba[0], base_rgba[1], base_rgba[2], 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = specular
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
    if "Coat Roughness" in bsdf.inputs:
        bsdf.inputs["Coat Roughness"].default_value = coat_roughness
    return mat


def make_material_for_part(part_name, rgba):
    lname = part_name.lower()
    lin = cad_color_to_linear(rgba)
    alpha = float(rgba[3]) if len(rgba) > 3 else 1.0

    if ("hopper" in lname and "clear" in lname) or ("hopper" in lname and alpha < 0.7):
        return build_transmissive_material(
            f"Mat_{part_name}",
            base_rgba=(0.90, 0.96, 1.0, 1.0),
            roughness=0.035,
            ior=1.49,
            transmission=0.92,
            coat=0.45,
        )

    if "water" in lname:
        return build_transmissive_material(
            f"Mat_{part_name}",
            base_rgba=(0.08, 0.60, 0.85, 1.0),
            roughness=0.02,
            ior=1.333,
            transmission=0.84,
            coat=0.30,
        )

    if "gearbox" in lname or "brass" in lname:
        return build_principled_material(
            f"Mat_{part_name}",
            base_rgba=(0.82, 0.54, 0.10, 1.0),
            metallic=0.97,
            roughness=0.18,
            specular=0.65,
        )

    if any(k in lname for k in ("stainless", "bowl", "shaft", "bearing", "motorcan", "magnet")):
        rough = 0.18 if "bowl" in lname else (0.10 if "magnet" in lname or "bearing" in lname else 0.15)
        return build_principled_material(
            f"Mat_{part_name}",
            base_rgba=(0.72, 0.75, 0.78, 1.0),
            metallic=0.96,
            roughness=rough,
            specular=0.6,
            coat=0.08 if "bowl" in lname else 0.0,
            coat_roughness=0.10,
        )

    if "tpu" in lname:
        return build_principled_material(
            f"Mat_{part_name}",
            base_rgba=(0.86, 0.11, 0.004, 1.0),
            metallic=0.0,
            roughness=0.38,
            specular=0.45,
            coat=0.08,
            coat_roughness=0.22,
        )

    if "gear_" in lname or "pinion" in lname or "driven" in lname:
        return build_principled_material(
            f"Mat_{part_name}",
            base_rgba=(0.006, 0.21, 0.28, 1.0),
            metallic=0.0,
            roughness=0.26,
            specular=0.55,
            coat=0.22,
            coat_roughness=0.14,
        )

    if any(k in lname for k in ("pcb", "esp32", "rtc", "drv8833", "bms", "hall")):
        deep_pcb = (lin[0] * 0.72, lin[1] * 0.72, lin[2] * 0.72, 1.0)
        return build_principled_material(
            f"Mat_{part_name}",
            base_rgba=deep_pcb,
            metallic=0.06,
            roughness=0.22,
            specular=0.55,
            coat=0.42,
            coat_roughness=0.08,
        )

    if "18650" in lname or "cell_" in lname:
        deep_cell = (lin[0] * 0.72, lin[1] * 0.75, lin[2] * 0.82, 1.0)
        return build_principled_material(
            f"Mat_{part_name}",
            base_rgba=deep_cell,
            metallic=0.24,
            roughness=0.18,
            specular=0.60,
            coat=0.48,
            coat_roughness=0.08,
        )

    if any(k in lname for k in ("holder", "endcap", "gland")):
        return build_principled_material(
            f"Mat_{part_name}",
            base_rgba=(0.015, 0.016, 0.020, 1.0),
            metallic=0.0,
            roughness=0.46,
            specular=0.40,
        )

    luma = 0.2126 * rgba[0] + 0.7152 * rgba[1] + 0.0722 * rgba[2]
    if luma > 0.60:
        return build_principled_material(
            f"Mat_{part_name}",
            base_rgba=(0.48, 0.52, 0.56, 1.0),
            metallic=0.0,
            roughness=0.28,
            specular=0.50,
            coat=0.16,
            coat_roughness=0.15,
        )

    asa_col = (0.022, 0.026, 0.033, 1.0) if luma < 0.20 else (0.068, 0.085, 0.112, 1.0)
    return build_principled_material(
        f"Mat_{part_name}",
        base_rgba=asa_col,
        metallic=0.0,
        roughness=0.36,
        specular=0.48,
        coat=0.12,
        coat_roughness=0.18,
    )


def create_kibble_material():
    """Warm organic roasted-brown dry cat kibble with per-pellet tonal variation."""
    mat = bpy.data.materials.new("Mat_Cat_Kibble")
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    obj_info = nt.nodes.new("ShaderNodeObjectInfo")
    ramp = nt.nodes.new("ShaderNodeValToRGB")

    # Rich roasted brown / toasted tan palette (distinct against light grey PETG & orange TPU)
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.11, 0.048, 0.016, 1.0)
    ramp.color_ramp.elements[1].position = 1.0
    ramp.color_ramp.elements[1].color = (0.26, 0.125, 0.042, 1.0)
    mid = ramp.color_ramp.elements.new(0.5)
    mid.color = (0.18, 0.082, 0.026, 1.0)

    bsdf.inputs["Roughness"].default_value = 0.72
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.25

    nt.links.new(obj_info.outputs["Random"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def create_studio_floor_material():
    return build_principled_material(
        "Mat_Studio_Floor",
        base_rgba=(0.76, 0.79, 0.83, 1.0),
        metallic=0.0,
        roughness=0.68,
        specular=0.25,
    )


# ---------------------------------------------------------------------------
# STL Manifest Import & Geometry Utilities
# ---------------------------------------------------------------------------

def load_manifest(path):
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data["parts"] if isinstance(data, dict) and "parts" in data else data


def resolve_stl_path(stl_field):
    if os.path.isabs(stl_field) and os.path.exists(stl_field):
        return stl_field
    for cand in (
        os.path.join(PROJECT_DIR, stl_field),
        os.path.join(EXPORTS_DIR, stl_field),
        os.path.join(EXPORTS_DIR, "meshes", os.path.basename(stl_field)),
    ):
        if os.path.exists(cand):
            return cand
    raise FileNotFoundError(f"Missing STL: {stl_field}")


def configure_mesh_shading(obj, split_angle_deg=32.0):
    mesh = obj.data
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()
    mod = obj.modifiers.new("EdgeSplit", "EDGE_SPLIT")
    mod.use_edge_angle = True
    mod.split_angle = math.radians(split_angle_deg)
    mod.use_edge_sharp = True


def recenter_origin_to(obj, pivot_world):
    """Shift mesh vertices so obj.location == pivot_world without moving world-space geometry."""
    p = Vector(pivot_world)
    delta = obj.location - p
    # Transform mesh vertices by +delta, then move obj.location to p
    obj.data.transform(Matrix.Translation(delta))
    obj.data.update()
    obj.location = p


def import_all_parts(entries):
    col_print = get_or_create_collection("01_Printable_Parts")
    col_ref = get_or_create_collection("02_Reference_Hardware")

    parts = {}
    for entry in entries:
        name = entry["name"]
        category = entry.get("category", "printable")
        stl_path = resolve_stl_path(entry["stl"])
        rgba = entry.get("color", [0.6, 0.6, 0.6, 1.0])

        before = set(bpy.data.objects)
        bpy.ops.wm.stl_import(
            filepath=stl_path,
            global_scale=SCALE,
            forward_axis="Y",
            up_axis="Z",
            use_mesh_validate=True,
        )
        obj = (set(bpy.data.objects) - before).pop()
        obj.name = name
        obj.data.name = f"Mesh_{name}"

        # Bake import scale directly into mesh vertices so obj.scale == (1, 1, 1)
        # (critical for Bullet rigid-body accuracy and clean axis-aligned recentering!)
        if any(abs(s - 1.0) > 1e-6 for s in obj.scale):
            scale_mat = Matrix.Diagonal((obj.scale.x, obj.scale.y, obj.scale.z, 1.0))
            obj.data.transform(scale_mat)
            obj.data.update()
            obj.scale = (1.0, 1.0, 1.0)

        link_only_to(obj, col_ref if category == "reference" else col_print)
        obj.data.materials.clear()
        obj.data.materials.append(make_material_for_part(name, rgba))
        configure_mesh_shading(obj, split_angle_deg=32.0)

        parts[name] = {
            "obj": obj,
            "category": category,
            "color": rgba,
            "bbox": entry.get("bbox"),
        }

    print(f"Imported {len(parts)}/45 CAD STLs at {SCALE} m/mm (10x physics scale)")
    return parts


def make_box(name, size_xyz, center_xyz, col, hide=True):
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size_xyz), verts=bm.verts)
    bm.to_mesh(mesh)
    bm.free()
    obj.location = Vector(center_xyz)
    if hide:
        obj.hide_render = True
        obj.hide_viewport = True
    return obj


def add_boolean_before_edgesplit(obj, cutter_obj, mod_name="SectionCut", solver="EXACT"):
    mod = obj.modifiers.new(mod_name, "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.solver = solver
    mod.object = cutter_obj
    bpy.context.view_layer.objects.active = obj
    try:
        bpy.ops.object.modifier_move_to_index(modifier=mod.name, index=0)
    except Exception:
        pass
    return mod


def duplicate_collider(src_obj, name, col):
    """Create a clean, uncut, invisible collider duplicate of src_obj (without EdgeSplit/Boolean)."""
    mesh_copy = src_obj.data.copy()
    mesh_copy.name = f"Mesh_{name}"
    obj = bpy.data.objects.new(name, mesh_copy)
    obj.location = src_obj.location.copy()
    obj.rotation_euler = src_obj.rotation_euler.copy()
    obj.scale = src_obj.scale.copy()
    col.objects.link(obj)
    obj.hide_render = True
    obj.hide_viewport = True
    return obj


# ---------------------------------------------------------------------------
# Rigid Body Physics Setup (10x Scale, Zero-Leak Cutaway Simulation)
# ---------------------------------------------------------------------------

def set_rb_collections(rb, layers):
    """Set rigid body collision_collections bitmask from 0-indexed layer indices."""
    rb.collision_collections = [i in layers for i in range(20)]


def add_rigid_body(
    obj,
    rb_type="PASSIVE",
    shape="MESH",
    mesh_source="BASE",
    kinematic=False,
    mass=1.0,
    friction=0.25,
    restitution=0.08,
    margin=0.0015,
    lin_damp=0.04,
    ang_damp=0.10,
    layers=(0,),
):
    was_hidden = obj.hide_viewport
    obj.hide_viewport = False
    bpy.context.view_layer.objects.active = obj
    bpy.ops.rigidbody.object_add(type=rb_type)
    rb = obj.rigid_body
    rb.collision_shape = shape
    if shape == "MESH":
        rb.mesh_source = mesh_source
    rb.kinematic = kinematic
    if rb_type == "ACTIVE":
        rb.mass = mass
        rb.linear_damping = lin_damp
        rb.angular_damping = ang_damp
    rb.friction = friction
    rb.restitution = restitution
    rb.use_margin = True
    rb.collision_margin = margin
    set_rb_collections(rb, layers)
    obj.hide_viewport = was_hidden
    return rb


def setup_cutaway_and_physics(parts):
    scene = bpy.context.scene
    scene.frame_start = FRAME_START
    scene.frame_end = FRAME_END
    scene.render.fps = FPS
    scene.render.fps_base = 1.0
    scene.gravity = Vector((0.0, 0.0, GRAVITY_Z))

    bpy.ops.rigidbody.world_add()
    rbw = scene.rigidbody_world
    rbw.substeps_per_frame = SUBSTEPS_PER_FRAME
    rbw.solver_iterations = 24
    rbw.time_scale = 1.0
    rbw.point_cache.frame_start = FRAME_START
    rbw.point_cache.frame_end = FRAME_END

    col_col = get_or_create_collection("97_Physics_Colliders")
    col_cut = get_or_create_collection("98_Cutaway")
    col_kib = get_or_create_collection("03_Kibble_Pellets")

    valve_pivot = Vector((0.0, VALVE_Y_MM * SCALE, VALVE_Z_MM * SCALE))
    pinion_pivot = Vector((0.0, PINION_Y_MM * SCALE, PINION_Z_MM * SCALE))
    flap_pivot = Vector((0.0, FLAP_PIN_Y_MM * SCALE, FLAP_PIN_Z_MM * SCALE))

    # 1. Create UNCUT invisible passive colliders BEFORE adding visual cutaway booleans
    col_body = duplicate_collider(parts["03_Main_Pedestal_Valve_Body"]["obj"], "Col_03_Valve_Body", col_col)
    col_funnel = duplicate_collider(parts["15_Upper_Funnel_Bayonet"]["obj"], "Col_15_Funnel", col_col)
    col_hopper = duplicate_collider(parts["18_Hopper_2L_Clear"]["obj"], "Col_18_Hopper", col_col)
    col_base = duplicate_collider(parts["01_Base_AntMoat"]["obj"], "Col_01_Base", col_col)
    col_cap = duplicate_collider(parts["04_Rotor_Access_Cap"]["obj"], "Col_04_Rotor_Cap", col_col)

    for c_obj, fric in (
        (col_body, 0.20),
        (col_funnel, 0.22),
        (col_hopper, 0.22),
        (col_base, 0.35),
        (col_cap, 0.22),
    ):
        add_rigid_body(
            c_obj,
            rb_type="PASSIVE",
            shape="MESH",
            mesh_source="BASE",
            friction=fric,
            restitution=0.06,
            margin=0.0015,
            layers=(0,),
        )

    # Stainless steel bowl stays UNCUT visually AND serves directly as its own passive mesh collider!
    bowl_obj = parts["Ref_Stainless_Bowl"]["obj"]
    add_rigid_body(
        bowl_obj,
        rb_type="PASSIVE",
        shape="MESH",
        mesh_source="BASE",
        friction=0.22,
        restitution=0.10,
        margin=0.0015,
        layers=(0,),
    )

    # Invisible cutaway retaining wall at X <= 0 (Layer 1 ONLY -> holds kibble in X >= 0
    # through hopper, funnel, valve chamber & chute, releases freely over bowl at Z < 72 mm,
    # and NEVER collides with Layer-0 hinged flap!).
    retainer_wall = make_box(
        "Col_Cutaway_Retainer_Wall",
        size_xyz=(0.20, 1.55, 3.45),
        center_xyz=(-0.10, -0.50, 2.445),  # X: -0.20..0.00, Y: -1.275..+0.275, Z: 0.72..4.17
        col=col_col,
        hide=True,
    )
    add_rigid_body(
        retainer_wall,
        rb_type="PASSIVE",
        shape="BOX",
        friction=0.12,
        restitution=0.05,
        margin=0.001,
        layers=(1,),
    )

    # 2. Rotating Valve Assembly + Coupled 4:1 Gears
    # Recenter origins onto exact rotation axes so Euler X keyframes spin cleanly with zero drift
    valve_group_names = [
        "05_TPU_Rotary_Star_Valve",
        "07_Gear_Driven_48T",
        "Ref_Shaft_8mm_D",
        "Ref_Index_Magnet_1",
        "Ref_Index_Magnet_2",
        "Ref_Index_Magnet_3",
        "Ref_Index_Magnet_4",
        "Ref_Index_Magnet_5",
        "Ref_Index_Magnet_6",
    ]
    pinion_group_names = [
        "08_Gear_Pinion_12T",
        "Ref_GM16_Shaft",
    ]

    for name in valve_group_names:
        if name in parts:
            recenter_origin_to(parts[name]["obj"], valve_pivot)
    for name in pinion_group_names:
        if name in parts:
            recenter_origin_to(parts[name]["obj"], pinion_pivot)

    # Dedicated uncut kinematic mesh collider for TPU star valve (slight 0.972 radial compliance
    # mimics flexible TPU 95A vane tip flex so rigid pellets never wedge violently on throat edge!)
    col_rotor = duplicate_collider(parts["05_TPU_Rotary_Star_Valve"]["obj"], "Col_05_TPU_Rotor", col_col)
    col_rotor.data.transform(Matrix.Diagonal((1.0, 0.972, 0.972, 1.0)))
    col_rotor.data.update()
    add_rigid_body(
        col_rotor,
        rb_type="PASSIVE",
        shape="MESH",
        mesh_source="BASE",
        kinematic=True,
        friction=0.22,
        restitution=0.06,
        margin=0.0015,
        layers=(0,),
    )

    # Smooth rotation curve: stationary 1..FRAME_SETTLE_END, smooth dispense, stationary through FRAME_END
    total_rad = -ROTOR_REVOLUTIONS * 2.0 * math.pi  # Negative X rotates top -> front (+Y) -> chute!
    ease_frames = round(0.75 * FPS)  # 0.75 s ease-in / ease-out (45 frames @ 60 fps)

    def keyframe_rotation(obj, angle_rad):
        obj.rotation_euler = (0.0, 0.0, 0.0)
        obj.keyframe_insert("rotation_euler", index=0, frame=FRAME_START)
        obj.keyframe_insert("rotation_euler", index=0, frame=FRAME_SETTLE_END)
        # Gentle ease-in over first 0.75 s, steady rotation, gentle ease-out over last 0.75 s
        t_in = FRAME_ROTATE_START + ease_frames
        t_out = FRAME_ROTATE_END - ease_frames
        obj.rotation_euler.x = angle_rad * 0.06
        obj.keyframe_insert("rotation_euler", index=0, frame=t_in)
        obj.rotation_euler.x = angle_rad * 0.94
        obj.keyframe_insert("rotation_euler", index=0, frame=t_out)
        obj.rotation_euler.x = angle_rad
        obj.keyframe_insert("rotation_euler", index=0, frame=FRAME_ROTATE_END)
        obj.keyframe_insert("rotation_euler", index=0, frame=FRAME_END)

        # Ensure smooth Bezier handles with flat velocity at start/stop
        if obj.animation_data and obj.animation_data.action:
            act = obj.animation_data.action
            fcurves = getattr(act, "fcurves", None)
            if fcurves:
                for fc in fcurves:
                    for kp in fc.keyframe_points:
                        kp.interpolation = "BEZIER"
                        kp.handle_left_type = "AUTO_CLAMPED"
                        kp.handle_right_type = "AUTO_CLAMPED"

    for name in valve_group_names:
        if name in parts:
            keyframe_rotation(parts[name]["obj"], total_rad)
    keyframe_rotation(col_rotor, total_rad)

    for name in pinion_group_names:
        if name in parts:
            keyframe_rotation(parts[name]["obj"], -GEAR_RATIO * total_rad)

    # 3. Hinged Active Rigid Body for 06_PETG_AntiPaw_Flap (lightweight pin-hinge PETG blade)
    # Use a clean box collider centered on the blade (no hinge pin collision bind!)
    # and parent the visual flap (with X<0 cutaway) directly to it.
    flap_vis = parts["06_PETG_AntiPaw_Flap"]["obj"]
    recenter_origin_to(flap_vis, flap_pivot)

    # Build clean physics blade collider for lightweight 0.9 mm PETG flap
    col_flap = make_box(
        "Col_06_PETG_Flap",
        size_xyz=(0.44, 0.014, 0.125),
        center_xyz=(0.0, FLAP_PIN_Y_MM * SCALE, (FLAP_PIN_Z_MM - 6.5) * SCALE),
        col=col_col,
        hide=True,
    )
    add_rigid_body(
        col_flap,
        rb_type="ACTIVE",
        shape="BOX",
        mass=0.04,
        friction=0.06,
        restitution=0.05,
        margin=0.001,
        lin_damp=0.03,
        ang_damp=0.06,
        layers=(0,),  # Layer 0 ONLY -> collides with kibble, ignores Layer-1 cutaway retainer wall!
    )

    # Hinge constraint along +X at exact flap pin axis (Y=15 mm, Z=97.5 mm)
    # Empirically verified in Blender 5.3: with object1=col_body, object2=col_flap, rot=(0,+90deg,0),
    # limit_ang_z in [-78 deg, 0 deg] allows outward +Y swing (0..+78 deg) and hard-stops inward swing!
    hinge_empty = bpy.data.objects.new("Constraint_Flap_Hinge", None)
    hinge_empty.location = flap_pivot
    hinge_empty.rotation_euler = (0.0, math.radians(90.0), 0.0)
    col_col.objects.link(hinge_empty)
    bpy.context.view_layer.objects.active = hinge_empty
    bpy.ops.rigidbody.constraint_add(type="HINGE")
    hc = hinge_empty.rigid_body_constraint
    hc.object1 = col_body
    hc.object2 = col_flap
    hc.disable_collisions = True
    hc.use_limit_ang_z = True
    hc.limit_ang_z_lower = math.radians(-78.0)
    hc.limit_ang_z_upper = 0.0

    # Parent visual flap cleanly to physics flap collider (update matrices first!)
    bpy.context.view_layer.update()
    flap_vis.parent = col_flap
    flap_vis.matrix_parent_inverse = col_flap.matrix_world.inverted()

    # 4. Apply Visual Cutaway (X < 0) to shells (leaving bowl & all physics colliders intact!)
    cutter_main = make_box(
        "Section_Cutter_Main",
        size_xyz=(6.0, 9.0, 9.0),
        center_xyz=(-3.0015, 0.0, 2.5),  # Cuts X < -0.0015 (avoids coplanar Z-fighting at X=0)
        col=col_cut,
        hide=True,
    )
    cutter_rotor = make_box(
        "Section_Cutter_Rotor",
        size_xyz=(6.0, 9.0, 9.0),
        center_xyz=(-3.020, 0.0, 2.5),  # Leaves rotor & shaft 2 mm proud of cut plane for crisp readability
        col=col_cut,
        hide=True,
    )

    cutaway_hide = [
        "04_Rotor_Access_Cap",
        "Ref_Bearing_608ZZ_Left",
        "Ref_Battery_Holder_2x18650",
        "Ref_Cell_18650_1",
        "Ref_Cell_18650_2",
        "Ref_BMS_USBC_Board",
    ]
    for name in cutaway_hide:
        if name in parts:
            parts[name]["obj"].hide_render = True
            parts[name]["obj"].hide_viewport = True

    cut_main_targets = [
        "01_Base_AntMoat",
        "02_Base_Ballast_Plug",
        "Ref_AntMoat_Water",
        "03_Main_Pedestal_Valve_Body",
        "06_PETG_AntiPaw_Flap",
        "12_Electronics_Bay_Housing",
        "13_TPU_Electronics_Gasket",
        "14_Electronics_Bay_Lid",
        "15_Upper_Funnel_Bayonet",
        "16_Sloped_Rain_Hood",
        "17_TPU_Hopper_Seal",
        "18_Hopper_2L_Clear",
        "19_TPU_Lid_Gasket",
        "20_Hopper_Weatherproof_Lid",
        "20b_Hopper_Lid_Handle",
        "21_Desiccant_Basket",
    ]
    cut_rotor_targets = [
        "05_TPU_Rotary_Star_Valve",
        "Ref_Shaft_8mm_D",
    ]

    for name in cut_main_targets:
        if name in parts:
            add_boolean_before_edgesplit(parts[name]["obj"], cutter_main, "SectionCut", solver="EXACT")
    for name in cut_rotor_targets:
        if name in parts:
            add_boolean_before_edgesplit(parts[name]["obj"], cutter_rotor, "SectionCut", solver="EXACT")

    # 5. Spawn ~260 Realistic Cat Kibble Pellets (Active Convex Hull Rigid Bodies on Layers 0 & 1)
    kibble_objs = spawn_kibble_pellets(col_kib)
    print(f"Spawned {len(kibble_objs)} realistic cat kibble pellets inside +X hopper & funnel")

    return {
        "kibble": kibble_objs,
        "col_flap": col_flap,
        "col_rotor": col_rotor,
        "hinge_empty": hinge_empty,
    }


def make_kibble_mesh():
    """Create a realistic flattened irregular cat kibble pellet (~7.8 mm dia x 4.6 mm thick at 10x scale)."""
    mesh = bpy.data.meshes.new("Mesh_Kibble_Pellet")
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.039)  # 7.8 mm diameter at 10x
    bmesh.ops.scale(bm, vec=(1.04, 0.96, 0.59), verts=bm.verts)  # ~8.1 x 7.5 x 4.6 mm
    bm.to_mesh(mesh)
    bm.free()
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()
    mesh.materials.append(create_kibble_material())
    return mesh


def spawn_kibble_pellets(col_kib):
    """Spawn non-overlapping pellets on a jittered lattice inside the +X half of funnel & hopper."""
    rng = random.Random(2026)
    base_mesh = make_kibble_mesh()
    pellets = []

    def r_inner_at_z_mm(z_mm):
        if z_mm >= 246.0:
            return 68.0  # Hopper ID = 136 mm
        # Funnel cone: Z=194 (R~28 mm) -> Z=246 (R=68 mm)
        t = max(0.0, min(1.0, (z_mm - 194.0) / (246.0 - 194.0)))
        return 26.0 + t * (68.0 - 26.0)

    # Layer Z coordinates (mm): cleanly above valve throat (Z>=206) and well below desiccant basket (Z<=365)
    # 7.4 mm vertical spacing (> 4.6 mm thickness -> zero vertical contact on Frame 1!)
    z_layers_mm = [206.0 + k * 7.4 for k in range(22)]  # 206 .. 361.4 mm
    dx_mm = 10.6
    dy_mm = 10.6

    target_count = 360
    for li, z_mm in enumerate(z_layers_mm):
        if len(pellets) >= target_count:
            break
        r_max = r_inner_at_z_mm(z_mm) - 6.8  # Safe radial clearance from hopper/funnel walls
        if r_max < 10.0:
            continue

        # Offset alternate layers like hexagonal packing for natural fill
        ox = (li % 2) * (dx_mm * 0.5)
        oy = (li % 2) * (dy_mm * 0.5)

        ix = 0
        while True:
            x_mm = 6.2 + ox + ix * dx_mm  # Strictly >= 6.2 mm from X=0 retaining wall!
            if x_mm > r_max:
                break
            y_span = math.sqrt(max(0.0, r_max * r_max - x_mm * x_mm))
            y_start = -y_span + 1.0
            y_mm = y_start + (oy % dy_mm)
            while y_mm <= y_span - 1.0:
                if len(pellets) >= target_count:
                    break
                jx = rng.uniform(-0.8, 0.8)
                jy = rng.uniform(-0.8, 0.8)
                jz = rng.uniform(-0.5, 0.5)
                px = x_mm + jx
                py = y_mm + jy
                if px >= 5.6 and (px * px + py * py) <= r_max * r_max:
                    obj = bpy.data.objects.new(f"Kibble_{len(pellets) + 1:03d}", base_mesh)
                    obj.location = Vector((px * SCALE, (VALVE_Y_MM + py) * SCALE, (z_mm + jz) * SCALE))
                    obj.rotation_euler = (
                        rng.uniform(0.0, 2.0 * math.pi),
                        rng.uniform(0.0, 2.0 * math.pi),
                        rng.uniform(0.0, 2.0 * math.pi),
                    )
                    sc = rng.uniform(0.92, 1.06)
                    obj.scale = (sc, sc, sc)
                    col_kib.objects.link(obj)
                    add_rigid_body(
                        obj,
                        rb_type="ACTIVE",
                        shape="CONVEX_HULL",
                        mass=0.26,
                        friction=0.22,
                        restitution=0.08,
                        margin=0.0015,
                        lin_damp=0.04,
                        ang_damp=0.10,
                        layers=(0, 1),  # Collides with machine/flap (0) AND cutaway retainer wall (1)!
                    )
                    pellets.append(obj)
                y_mm += dy_mm
            ix += 1

    return pellets


# ---------------------------------------------------------------------------
# Studio Lighting, Floor & Camera (Scaled 10x to match Physics Scene)
# ---------------------------------------------------------------------------

def enable_best_cycles_device(scene):
    """Enable GPU rendering (OptiX -> CUDA -> HIP -> Metal) if available, otherwise fall back to CPU."""
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for dev_type in ("OPTIX", "CUDA", "HIP", "METAL"):
            try:
                prefs.compute_device_type = dev_type
                prefs.get_devices()
            except Exception:
                continue
            gpu_devs = [d for d in prefs.devices if d.type == dev_type]
            if gpu_devs:
                for d in prefs.devices:
                    d.use = d.type == dev_type
                scene.cycles.device = "GPU"
                if hasattr(scene.cycles, "denoising_use_gpu"):
                    scene.cycles.denoising_use_gpu = True
                print(f"Cycles render device: GPU ({dev_type}: {', '.join(d.name for d in gpu_devs)})")
                return
    except Exception:
        pass
    scene.cycles.device = "CPU"
    if hasattr(scene.cycles, "denoising_use_gpu"):
        scene.cycles.denoising_use_gpu = False
    print("Cycles render device: CPU")


def configure_cycles(samples=18, res_x=1920, res_y=1080):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    enable_best_cycles_device(scene)
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.025
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 4
    scene.cycles.transmission_bounces = 6
    scene.cycles.transparent_max_bounces = 6
    scene.cycles.sample_clamp_indirect = 6.0

    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100

    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = -0.50


def add_area_light(name, loc, target, energy, size_x, size_y, color, col):
    ldata = bpy.data.lights.new(name, type="AREA")
    ldata.shape = "RECTANGLE"
    ldata.size = size_x
    ldata.size_y = size_y
    ldata.energy = energy
    ldata.color = color
    lobj = bpy.data.objects.new(name, ldata)
    lobj.location = Vector(loc)
    direction = Vector(target) - Vector(loc)
    lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    col.objects.link(lobj)
    return lobj


def setup_studio(samples=18, res_x=1920, res_y=1080):
    configure_cycles(samples=samples, res_x=res_x, res_y=res_y)
    scene = bpy.context.scene
    col_studio = get_or_create_collection("99_Studio")

    world = bpy.data.worlds.new("Studio_World")
    scene.world = world
    bg = world.node_tree.nodes.get("Background")
    if bg is not None:
        bg.inputs["Color"].default_value = (0.86, 0.89, 0.93, 1.0)
        bg.inputs["Strength"].default_value = 0.42

    # Seamless studio floor (10x scaled)
    floor_mesh = bpy.data.meshes.new("Studio_Floor_Mesh")
    floor = bpy.data.objects.new("Studio_Floor", floor_mesh)
    col_studio.objects.link(floor)
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=140.0)
    bm.to_mesh(floor_mesh)
    bm.free()
    floor.location = (0.0, 0.0, -0.004)
    floor_mesh.materials.append(create_studio_floor_material())

    # Studio lighting scaled 10x in position/size -> 100x in Watts (inverse-square law!)
    add_area_light(
        "Light_Key_Cutaway", (-8.5, 4.2, 4.8), (0.0, 0.1, 1.9),
        energy=3600.0, size_x=7.0, size_y=7.5, color=(1.0, 0.985, 0.96), col=col_studio,
    )
    add_area_light(
        "Light_Fill_Front", (-3.5, 10.5, 6.5), (0.0, 0.2, 1.8),
        energy=2200.0, size_x=9.0, size_y=7.0, color=(0.93, 0.96, 1.0), col=col_studio,
    )
    add_area_light(
        "Light_Rim_Rear", (-3.0, -10.5, 8.5), (0.0, -0.2, 2.0),
        energy=2400.0, size_x=8.5, size_y=5.5, color=(1.0, 1.0, 1.0), col=col_studio,
    )
    add_area_light(
        "Light_Top", (0.0, 0.5, 14.5), (0.0, 0.0, 2.0),
        energy=1600.0, size_x=9.0, size_y=9.0, color=(0.98, 0.99, 1.0), col=col_studio,
    )

    # Crisp cutaway camera from -X slightly front-3/4 showing hopper -> funnel -> valve -> chute -> flap -> bowl
    cam_data = bpy.data.cameras.new("Anim_Camera")
    cam_data.lens = 48.0
    cam_data.sensor_fit = "VERTICAL"
    cam_data.sensor_height = 27.0  # Preserves vertical framing across 4:3 and 16:9 (1920x1080)
    cam_data.clip_start = 0.05
    cam_data.clip_end = 500.0
    cam = bpy.data.objects.new("Anim_Camera", cam_data)
    col_studio.objects.link(cam)
    scene.camera = cam

    # Slightly elevated cutaway camera from -X front-3/4 so BOTH cutaway internals AND bowl mound shine!
    cam_loc = Vector((-8.0, 3.6, 3.15))
    cam_target = Vector((0.0, 0.08, 1.98))
    cam.location = cam_loc
    cam.rotation_euler = (cam_target - cam_loc).to_track_quat("-Z", "Y").to_euler()
    return cam


# ---------------------------------------------------------------------------
# Baking, Telemetry, Keyframe & Video Rendering
# ---------------------------------------------------------------------------

def classify_pellet_mm(x, y, z):
    """Classify a pellet's world position (converted back to mm) into functional zones."""
    # Check inside stainless bowl first (Y=48, R=68, Z=22..64)
    dbowl = math.hypot(x, y - BOWL_Y_MM)
    if dbowl <= BOWL_R_MM and BOWL_Z_MIN_MM <= z <= BOWL_Z_MAX_MM:
        return "bowl"
    # Check inside hopper / funnel (Z >= 186, radial around valve axis Y=-42)
    dhop = math.hypot(x, y - VALVE_Y_MM)
    if z >= 186.0 and dhop <= 72.0 and x >= -5.0:
        return "hopper_funnel"
    # Check inside valve chamber or chute or falling straight from chute into bowl
    if -48.0 <= x <= 42.0 and -82.0 <= y <= 115.0 and 50.0 <= z < 186.0:
        return "valve_chute"
    return "escaped"


def evaluate_telemetry(sim):
    """Bake rigid-body cache and measure pellet distribution & flap swing across the animation."""
    scene = bpy.context.scene
    t0 = time.time()
    print(
        f"Baking rigid-body physics cache (Frames {FRAME_START}..{FRAME_END} @ {FPS} fps, "
        f"{SUBSTEPS_PER_FRAME} substeps/frame)..."
    )
    bpy.ops.ptcache.bake_all(bake=True)
    print(f"Physics bake finished in {time.time() - t0:.2f} s")

    kibble = sim["kibble"]
    col_flap = sim["col_flap"]
    depsgraph = bpy.context.evaluated_depsgraph_get()

    max_flap_deg = 0.0
    max_flap_frame = FRAME_ROTATE_START
    flap_angles = {}

    # Sample periodically to find peak flap swing accurately (and best mid-dispense flap-open frame)
    sample_step = max(1, FPS // 12)
    best_dispense_flap_frame = FLAP_SHOWCASE_DEFAULT
    best_dispense_flap_deg = 0.0
    for f in range(FRAME_START, FRAME_END + 1, sample_step):
        scene.frame_set(f)
        depsgraph.update()
        eval_flap = col_flap.evaluated_get(depsgraph)
        ang_deg = math.degrees(eval_flap.matrix_world.to_euler().x)
        flap_angles[f] = ang_deg
        if ang_deg > max_flap_deg:
            max_flap_deg = ang_deg
            max_flap_frame = f
        if FLAP_SEARCH_START <= f <= FLAP_SEARCH_END and ang_deg > best_dispense_flap_deg:
            best_dispense_flap_deg = ang_deg
            best_dispense_flap_frame = f

    # Refine peak around max_flap_frame and best_dispense_flap_frame
    for f in range(max(FRAME_START, max_flap_frame - sample_step + 1), min(FRAME_END, max_flap_frame + sample_step)):
        scene.frame_set(f)
        depsgraph.update()
        eval_flap = col_flap.evaluated_get(depsgraph)
        ang_deg = math.degrees(eval_flap.matrix_world.to_euler().x)
        if ang_deg > max_flap_deg:
            max_flap_deg = ang_deg
            max_flap_frame = f

    for f in range(
        max(FLAP_SEARCH_START, best_dispense_flap_frame - sample_step + 1),
        min(FLAP_SEARCH_END, best_dispense_flap_frame + sample_step - 1) + 1,
    ):
        scene.frame_set(f)
        depsgraph.update()
        eval_flap = col_flap.evaluated_get(depsgraph)
        ang_deg = math.degrees(eval_flap.matrix_world.to_euler().x)
        if ang_deg > best_dispense_flap_deg:
            best_dispense_flap_deg = ang_deg
            best_dispense_flap_frame = f
        if ang_deg > max_flap_deg:
            max_flap_deg = ang_deg
            max_flap_frame = f

    checkpoints = [FRAME_SETTLE_END, FRAME_VALVE_LOADING, best_dispense_flap_frame, FRAME_BOWL_FILLING, FRAME_END]
    print("\n--- PHYSICS TELEMETRY ---")
    final_counts = None
    for f in checkpoints:
        scene.frame_set(f)
        depsgraph.update()
        counts = {"hopper_funnel": 0, "valve_chute": 0, "bowl": 0, "escaped": 0}
        escaped_samples = []
        for k in kibble:
            ek = k.evaluated_get(depsgraph)
            pos = ek.matrix_world.translation / SCALE  # back to mm
            zone = classify_pellet_mm(pos.x, pos.y, pos.z)
            counts[zone] += 1
            if zone == "escaped" and len(escaped_samples) < 5:
                escaped_samples.append((k.name, round(pos.x, 1), round(pos.y, 1), round(pos.z, 1)))
        eval_flap = col_flap.evaluated_get(depsgraph)
        fang = math.degrees(eval_flap.matrix_world.to_euler().x)
        print(
            f"Frame {f:3d}: hopper/funnel={counts['hopper_funnel']:3d}, "
            f"valve/chute={counts['valve_chute']:3d}, bowl={counts['bowl']:3d}, "
            f"escaped={counts['escaped']:2d} | flap_deg={fang:5.1f}"
        )
        if escaped_samples:
            print(f"   escaped samples (mm): {escaped_samples}")
        if f == FRAME_END:
            final_counts = counts

    print(f"Peak flap swing: {max_flap_deg:.1f} deg at frame {max_flap_frame} (mid-dispense showcase: {best_dispense_flap_deg:.1f} deg at frame {best_dispense_flap_frame})")
    print("-------------------------\n")
    return best_dispense_flap_frame, max_flap_deg, final_counts


def render_keyframes(flap_showcase_frame, samples=24, res_x=1920, res_y=1080):
    os.makedirs(KEYFRAME_DIR, exist_ok=True)
    scene = bpy.context.scene
    scene.render.image_settings.media_type = "IMAGE"
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.cycles.samples = samples

    flap_f = flap_showcase_frame
    keyframe_specs = [
        (FRAME_SETTLE_END, f"kf_01_f{FRAME_SETTLE_END:03d}_settled.png"),
        (FRAME_VALVE_LOADING, f"kf_02_f{FRAME_VALVE_LOADING:03d}_valve_loading.png"),
        (flap_f, f"kf_03_f{flap_f:03d}_chute_flap_open.png"),
        (FRAME_BOWL_FILLING, f"kf_04_f{FRAME_BOWL_FILLING:03d}_bowl_filling.png"),
        (FRAME_END, f"kf_05_f{FRAME_END:03d}_final_settled.png"),
    ]
    paths = []
    for frame, fname in keyframe_specs:
        scene.frame_set(frame)
        out_path = os.path.join(KEYFRAME_DIR, fname)
        scene.render.filepath = out_path
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"Rendered keyframe {fname} (frame {frame}) in {time.time() - t0:.2f} s")
        paths.append(out_path)
    return paths


def bake_cutaway_modifiers_for_render():
    """Apply X-plane SectionCut & EdgeSplit modifiers once before animation render.

    Every cut object is either stationary or rotates strictly around the X axis
    (valve, shaft, hinged flap), so an X-constant Boolean plane cut is invariant
    across all frames. Baking it once eliminates per-frame CPU EXACT Boolean work.
    """
    scene = bpy.context.scene
    prev_frame = scene.frame_current
    scene.frame_set(FRAME_START)
    bpy.context.view_layer.update()

    applied = 0
    for obj in list(bpy.data.objects):
        if obj.type != "MESH" or "SectionCut" not in obj.modifiers:
            continue
        was_hidden = obj.hide_viewport
        obj.hide_viewport = False
        bpy.context.view_layer.objects.active = obj
        for mod_name in ("SectionCut", "EdgeSplit"):
            if mod_name in obj.modifiers:
                bpy.ops.object.modifier_apply(modifier=mod_name)
        obj.hide_viewport = was_hidden
        applied += 1

    scene.frame_set(prev_frame)
    print(f"Pre-baked SectionCut modifiers on {applied} cutaway meshes for fast animation render")


def render_mp4(samples=64, res_x=1920, res_y=1080):
    os.makedirs(RENDER_DIR, exist_ok=True)
    scene = bpy.context.scene
    enable_best_cycles_device(scene)
    bake_cutaway_modifiers_for_render()
    scene.frame_start = FRAME_START
    scene.frame_end = FRAME_END
    scene.render.fps = FPS
    scene.render.fps_base = 1.0
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.use_persistent_data = True
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.015
    scene.cycles.use_denoising = True
    scene.cycles.use_animated_seed = False
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 6
    scene.cycles.transmission_bounces = 8
    scene.cycles.transparent_max_bounces = 8
    scene.cycles.sample_clamp_indirect = 8.0

    scene.render.image_settings.media_type = "VIDEO"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    if hasattr(scene.render.ffmpeg, "custom_constant_rate_factor"):
        scene.render.ffmpeg.constant_rate_factor = "CUSTOM"
        scene.render.ffmpeg.custom_constant_rate_factor = 14
    else:
        scene.render.ffmpeg.constant_rate_factor = "PERC_LOSSLESS"
    scene.render.ffmpeg.ffmpeg_preset = "BEST"
    scene.render.ffmpeg.gopsize = 30
    scene.render.ffmpeg.use_max_b_frames = True
    scene.render.ffmpeg.max_b_frames = 2
    scene.render.use_file_extension = False
    scene.render.filepath = VIDEO_PATH

    t0 = time.time()
    print(f"Rendering {FRAME_END - FRAME_START + 1} frames to {VIDEO_PATH} ({res_x}x{res_y} @ {FPS}fps, {samples} spp)...")
    bpy.ops.render.render(animation=True)
    print(f"Video render complete in {time.time() - t0:.1f} s -> {VIDEO_PATH}")


def main():
    mode, samples, res_x, res_y = parse_cli_args()

    if mode == "render_video":
        if not os.path.exists(BLEND_PATH):
            raise FileNotFoundError(f"Baked blend file not found: {BLEND_PATH}")
        bpy.ops.wm.open_mainfile(filepath=BLEND_PATH)
        render_mp4(samples=samples, res_x=res_x, res_y=res_y)
        return

    clear_scene()
    entries = load_manifest(MANIFEST_PATH)
    parts = import_all_parts(entries)
    setup_studio(samples=samples, res_x=res_x, res_y=res_y)
    sim = setup_cutaway_and_physics(parts)

    max_flap_frame, max_flap_deg, final_counts = evaluate_telemetry(sim)

    # Save baked, directly playable .blend file at frame 1
    bpy.context.scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
    print(f"Saved baked simulation blend file: {BLEND_PATH}")

    # Render 5 diagnostic keyframes
    kf_samples = max(24, samples)
    render_keyframes(max_flap_frame, samples=kf_samples, res_x=res_x, res_y=res_y)

    if mode == "all":
        render_mp4(samples=samples, res_x=res_x, res_y=res_y)


if __name__ == "__main__":
    main()
