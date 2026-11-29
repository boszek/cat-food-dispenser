"""
Parametric 3D CAD & Studio Render Generator for Outdoor 1-Week Automatic Cat Food Dispenser.
Designed for Bambu Lab P1S (256x256x256 mm build plate) + N20 brushed geared motor (no steppers).

Run with:
  /Applications/Blender.app/Contents/MacOS/Blender --background --python build_cat_feeder.py
"""

import math
import os
import random
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
RENDER_DIR = os.path.join(OUT_DIR, "renders")
os.makedirs(RENDER_DIR, exist_ok=True)


# ---------------------------------------------------------------------------
# Helpers & Materials
# ---------------------------------------------------------------------------

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def get_or_create_collection(name, parent=None):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    if parent is None:
        bpy.context.scene.collection.children.link(col)
    else:
        parent.children.link(col)
    return col


def link_obj(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def make_material(name, base_color, roughness=0.45, metallic=0.0,
                  transmission=0.0, ior=1.49, alpha=1.0, coat=0.0):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = transmission
    elif "Transmission" in bsdf.inputs:
        bsdf.inputs["Transmission"].default_value = transmission
    bsdf.inputs["IOR"].default_value = ior
    bsdf.inputs["Alpha"].default_value = alpha
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
    return mat


def create_materials():
    return {
        "asa_charcoal": make_material("ASA_Charcoal", (0.055, 0.062, 0.075), roughness=0.40, coat=0.10),
        "asa_slate": make_material("ASA_Slate", (0.14, 0.16, 0.19), roughness=0.38, coat=0.10),
        "petg_light": make_material("PETG_LightGrey", (0.64, 0.67, 0.70), roughness=0.32, coat=0.14),
        "tpu_orange": make_material("TPU_95A_Orange", (0.96, 0.27, 0.02), roughness=0.48, coat=0.06),
        "clear_pet": make_material("Hopper_ClearPET", (0.96, 0.98, 1.0), roughness=0.025, transmission=0.94, ior=1.49, coat=0.25),
        "steel": make_material("Stainless_Steel", (0.76, 0.78, 0.80), roughness=0.20, metallic=0.95),
        "brass": make_material("N20_Brass", (0.80, 0.58, 0.16), roughness=0.26, metallic=0.92),
        "gear_teal": make_material("Gear_PETG_Teal", (0.04, 0.44, 0.52), roughness=0.34, coat=0.12),
        "pcb_blue": make_material("PCB_ESP32_Blue", (0.02, 0.16, 0.42), roughness=0.34, coat=0.25),
        "pcb_red": make_material("PCB_Driver_Red", (0.58, 0.05, 0.06), roughness=0.34, coat=0.25),
        "pcb_black": make_material("IC_Black", (0.03, 0.03, 0.04), roughness=0.42),
        "cell_blue": make_material("LiIon_18650_Blue", (0.08, 0.38, 0.78), roughness=0.26, coat=0.2),
        "kibble": make_material("Cat_Kibble", (0.15, 0.068, 0.025), roughness=0.72),
        "water": make_material("AntMoat_Water", (0.10, 0.62, 0.82), roughness=0.05, transmission=0.75, ior=1.33),
        "silica": make_material("Silica_Pack", (0.90, 0.89, 0.85), roughness=0.80),
        "cut_face": make_material("Cutaway_Section", (0.24, 0.36, 0.48), roughness=0.50),
        "floor": make_material("Studio_Floor", (0.78, 0.81, 0.85), roughness=0.62),
    }


def set_smooth_with_bevel(obj, bevel_width=0.0012, segments=2):
    if bevel_width > 0:
        mod = obj.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel_width
        mod.segments = segments
        mod.limit_method = "ANGLE"
        mod.angle_limit = math.radians(32)
    mesh = obj.data
    for p in mesh.polygons:
        p.use_smooth = True


def assign_mat(obj, mat):
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)


def make_box(name, size, loc, col, mat, bevel=0.0015):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj, col)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    bm.to_mesh(mesh)
    bm.free()
    obj.location = loc
    assign_mat(obj, mat)
    set_smooth_with_bevel(obj, bevel)
    return obj


def make_cylinder(name, radius, depth, loc, col, mat, rot=(0, 0, 0), verts=64, bevel=0.001):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj, col)
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=verts,
        radius1=radius,
        radius2=radius,
        depth=depth,
    )
    bm.to_mesh(mesh)
    bm.free()
    obj.location = loc
    obj.rotation_euler = rot
    assign_mat(obj, mat)
    set_smooth_with_bevel(obj, bevel)
    return obj


def make_hollow_cylinder(name, r_outer, r_inner, depth, loc, col, mat, rot=(0, 0, 0), verts=64, bevel=0.0008):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj, col)
    bm = bmesh.new()
    hz = depth / 2.0
    rings = []
    for z in (-hz, hz):
        outer = []
        inner = []
        for i in range(verts):
            a = 2.0 * math.pi * i / verts
            ca, sa = math.cos(a), math.sin(a)
            outer.append(bm.verts.new((r_outer * ca, r_outer * sa, z)))
            inner.append(bm.verts.new((r_inner * ca, r_inner * sa, z)))
        rings.append((outer, inner))
    o_bot, i_bot = rings[0]
    o_top, i_top = rings[1]
    for i in range(verts):
        j = (i + 1) % verts
        bm.faces.new((o_bot[i], o_bot[j], o_top[j], o_top[i]))
        bm.faces.new((i_bot[j], i_bot[i], i_top[i], i_top[j]))
        bm.faces.new((o_top[i], o_top[j], i_top[j], i_top[i]))
        bm.faces.new((i_bot[i], i_bot[j], o_bot[j], o_bot[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj.location = loc
    obj.rotation_euler = rot
    assign_mat(obj, mat)
    set_smooth_with_bevel(obj, bevel)
    return obj


def make_revolved_profile(name, profile_rz, loc, col, mat, verts=64, bevel=0.0006):
    """Revolve a closed 2D (radius, z) polygon around the Z axis."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj, col)
    bm = bmesh.new()
    n = len(profile_rz)
    grid = []
    for i in range(verts):
        a = 2.0 * math.pi * i / verts
        ca, sa = math.cos(a), math.sin(a)
        col_v = [bm.verts.new((r * ca, r * sa, z)) for (r, z) in profile_rz]
        grid.append(col_v)
    for i in range(verts):
        ni = (i + 1) % verts
        for k in range(n):
            nk = (k + 1) % n
            v1 = grid[i][k]
            v2 = grid[ni][k]
            v3 = grid[ni][nk]
            v4 = grid[i][nk]
            # Avoid degenerate zero-radius faces
            if (v1.co - v2.co).length < 1e-6:
                bm.faces.new((v1, v3, v4))
            elif (v3.co - v4.co).length < 1e-6:
                bm.faces.new((v1, v2, v3))
            else:
                bm.faces.new((v1, v2, v3, v4))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj.location = loc
    assign_mat(obj, mat)
    set_smooth_with_bevel(obj, bevel)
    return obj


def make_extruded_polygon_x(name, pts_yz, x_min, x_max, col, mat, bevel=0.001):
    """Extrude a 2D (y, z) polygon along X from x_min to x_max."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj, col)
    bm = bmesh.new()
    v_left = [bm.verts.new((x_min, y, z)) for (y, z) in pts_yz]
    v_right = [bm.verts.new((x_max, y, z)) for (y, z) in pts_yz]
    n = len(pts_yz)
    bm.faces.new(list(reversed(v_left)))
    bm.faces.new(v_right)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((v_left[i], v_left[j], v_right[j], v_right[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    assign_mat(obj, mat)
    set_smooth_with_bevel(obj, bevel)
    return obj


def make_spur_gear(name, teeth, module, thickness, bore_r, loc, col, mat, axis='X'):
    """Generate a clean procedural involute-style spur gear."""
    pitch_r = teeth * module / 2.0
    addendum = module * 0.9
    dedendum = module * 1.1
    r_tip = pitch_r + addendum
    r_root = max(bore_r + 0.002, pitch_r - dedendum)

    pts = []
    step = 2.0 * math.pi / teeth
    for i in range(teeth):
        a0 = i * step
        # 4 points per tooth: root_start, tip_start, tip_end, root_end
        a1 = a0 + step * 0.14
        a2 = a0 + step * 0.28
        a3 = a0 + step * 0.52
        a4 = a0 + step * 0.66
        pts.append((r_root * math.cos(a1), r_root * math.sin(a1)))
        pts.append((r_tip * math.cos(a2), r_tip * math.sin(a2)))
        pts.append((r_tip * math.cos(a3), r_tip * math.sin(a3)))
        pts.append((r_root * math.cos(a4), r_root * math.sin(a4)))

    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj, col)
    bm = bmesh.new()
    ht = thickness / 2.0
    n = len(pts)

    # Outer ring and inner bore ring
    out_b = [bm.verts.new((x, y, -ht)) for (x, y) in pts]
    out_t = [bm.verts.new((x, y, ht)) for (x, y) in pts]
    in_b = []
    in_t = []
    for i in range(n):
        a = 2.0 * math.pi * i / n
        in_b.append(bm.verts.new((bore_r * math.cos(a), bore_r * math.sin(a), -ht)))
        in_t.append(bm.verts.new((bore_r * math.cos(a), bore_r * math.sin(a), ht)))

    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((out_b[i], out_b[j], out_t[j], out_t[i]))
        bm.faces.new((in_b[j], in_b[i], in_t[i], in_t[j]))
        bm.faces.new((out_t[i], out_t[j], in_t[j], in_t[i]))
        bm.faces.new((in_b[i], in_b[j], out_b[j], out_b[i]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj.location = loc
    if axis == 'X':
        obj.rotation_euler = (0.0, math.pi / 2.0, 0.0)
    assign_mat(obj, mat)
    set_smooth_with_bevel(obj, 0.0003, segments=1)
    return obj


def make_tpu_paddle_wheel(name, hub_r, tip_r, length_x, vanes, loc, col, mat):
    """6-vane flexible TPU 95A rotary star valve rotor with slightly curved wiper tips."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj, col)
    bm = bmesh.new()

    hx = length_x / 2.0
    bore_r = 0.0042  # 8.4 mm bore for 8 mm shaft

    # Build 2D cross-section polygon in (Y, Z) plane
    pts = []
    step = 2.0 * math.pi / vanes
    for i in range(vanes):
        base_a = i * step
        # Hub arc before vane
        for s in range(4):
            a = base_a + step * (0.08 + 0.14 * s / 3.0)
            pts.append((hub_r * math.cos(a), hub_r * math.sin(a)))
        # Vane trailing root -> mid -> curved wiper tip -> leading root
        a_root1 = base_a + step * 0.28
        a_mid1 = base_a + step * 0.30
        a_tip1 = base_a + step * 0.36
        a_tip2 = base_a + step * 0.44
        a_mid2 = base_a + step * 0.38
        a_root2 = base_a + step * 0.40

        r_mid = (hub_r + tip_r) * 0.55
        pts.append((hub_r * math.cos(a_root1), hub_r * math.sin(a_root1)))
        pts.append((r_mid * math.cos(a_mid1), r_mid * math.sin(a_mid1)))
        pts.append((tip_r * math.cos(a_tip1), tip_r * math.sin(a_tip1)))
        pts.append((tip_r * math.cos(a_tip2), tip_r * math.sin(a_tip2)))
        pts.append((r_mid * math.cos(a_mid2), r_mid * math.sin(a_mid2)))
        pts.append((hub_r * math.cos(a_root2), hub_r * math.sin(a_root2)))

    n = len(pts)
    out_l = [bm.verts.new((-hx, y, z)) for (y, z) in pts]
    out_r = [bm.verts.new((hx, y, z)) for (y, z) in pts]
    in_l = []
    in_r = []
    for i in range(n):
        a = 2.0 * math.pi * i / n
        in_l.append(bm.verts.new((-hx, bore_r * math.cos(a), bore_r * math.sin(a))))
        in_r.append(bm.verts.new((hx, bore_r * math.cos(a), bore_r * math.sin(a))))

    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((out_l[i], out_l[j], out_r[j], out_r[i]))
        bm.faces.new((in_l[j], in_l[i], in_r[i], in_r[j]))
        bm.faces.new((out_r[i], out_r[j], in_r[j], in_r[i]))
        bm.faces.new((in_l[i], in_l[j], out_l[j], out_l[i]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj.location = loc
    assign_mat(obj, mat)
    set_smooth_with_bevel(obj, 0.0005, segments=2)
    return obj


def apply_boolean_diff(target_obj, cutter_obj):
    mod = target_obj.modifiers.new("BoolDiff", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.solver = "FLOAT"
    mod.object = cutter_obj
    bpy.context.view_layer.objects.active = target_obj
    bpy.ops.object.modifier_apply(modifier=mod.name)


# ---------------------------------------------------------------------------
# Build Full Parametric Cat Food Dispenser Assembly
# ---------------------------------------------------------------------------

def build_feeder(mats):
    parts = {}

    col_base = get_or_create_collection("01_Base_And_AntMoat")
    col_bowl = get_or_create_collection("02_Bowl_Tray")
    col_body = get_or_create_collection("03_Main_Body_And_Chute")
    col_valve = get_or_create_collection("04_Rotary_Star_Valve_TPU")
    col_drive = get_or_create_collection("05_N20_Motor_And_Gears")
    col_elec = get_or_create_collection("06_Electronics_Bay")
    col_hood = get_or_create_collection("07_Rain_Hood")
    col_hopper = get_or_create_collection("08_Hopper_2L_And_Lid")
    col_kibble = get_or_create_collection("09_Cat_Kibble")

    # -----------------------------------------------------------------------
    # 1. WEIGHTED BASE + INTEGRATED ANT MOAT (Z = 0 .. 0.024)
    #    Footprint: X = -0.102..+0.102 (204mm), Y = -0.098..+0.160 (258mm -> split moat tray)
    #    Let's keep total base Y = -0.095 .. +0.145 (240mm <= 256mm P1S bed!)
    # -----------------------------------------------------------------------
    base_outer = make_box("Base_AntMoat_Outer", (0.206, 0.244, 0.018), (0.0, 0.024, 0.009), col_base, mats["asa_charcoal"], bevel=0.003)
    # Carve ant moat trough around perimeter
    moat_cutter = make_box("Temp_MoatCutter", (0.194, 0.232, 0.015), (0.0, 0.024, 0.0145), col_base, mats["asa_charcoal"], bevel=0.001)
    apply_boolean_diff(base_outer, moat_cutter)
    bpy.data.objects.remove(moat_cutter, do_unlink=True)

    # Raised central island (sits inside the moat so ants can't cross the water channel!)
    base_island = make_box("Base_Weighted_Island", (0.168, 0.206, 0.024), (0.0, 0.024, 0.012), col_base, mats["asa_slate"], bevel=0.0025)
    # Recess on front of island for removable bowl
    bowl_recess_cutter = make_cylinder("Temp_BowlRecess", 0.059, 0.018, (0.0, 0.072, 0.024), col_base, mats["asa_slate"], bevel=0.0)
    apply_boolean_diff(base_island, bowl_recess_cutter)
    bpy.data.objects.remove(bowl_recess_cutter, do_unlink=True)

    # Translucent cyan water ring inside ant moat
    moat_water_outer = make_box("AntMoat_Water_Ring", (0.193, 0.231, 0.006), (0.0, 0.024, 0.0105), col_base, mats["water"], bevel=0.0005)
    moat_water_hole = make_box("Temp_WaterHole", (0.170, 0.208, 0.012), (0.0, 0.024, 0.011), col_base, mats["water"], bevel=0.0)
    apply_boolean_diff(moat_water_outer, moat_water_hole)
    bpy.data.objects.remove(moat_water_hole, do_unlink=True)

    # 4 corner anchor mounting tabs (screw down to deck/patio)
    for sx in (-1, 1):
        for sy in (-1, 1):
            tx = sx * 0.106
            ty = 0.024 + sy * 0.114
            tab = make_cylinder(f"Anchor_Tab_{sx}_{sy}", 0.010, 0.006, (tx, ty, 0.003), col_base, mats["asa_charcoal"], verts=24, bevel=0.0008)
            hole = make_cylinder("Temp_Hole", 0.0032, 0.012, (tx, ty, 0.003), col_base, mats["asa_charcoal"], verts=16, bevel=0.0)
            apply_boolean_diff(tab, hole)
            bpy.data.objects.remove(hole, do_unlink=True)

    parts["base"] = [base_outer, base_island, moat_water_outer]

    # -----------------------------------------------------------------------
    # 2. REMOVABLE STAINLESS STEEL CAT BOWL (whisker-friendly shallow dish)
    #    Centered at (0, +0.072, Z = 0.018 .. 0.048), OD = 114 mm
    # -----------------------------------------------------------------------
    bowl_profile = [
        (0.000, 0.000),
        (0.044, 0.000),
        (0.055, 0.012),
        (0.057, 0.030),
        (0.060, 0.032),
        (0.060, 0.034),
        (0.055, 0.034),
        (0.053, 0.014),
        (0.042, 0.0025),
        (0.000, 0.0025),
    ]
    bowl = make_revolved_profile("Stainless_Food_Bowl", bowl_profile, (0.0, 0.072, 0.018), col_bowl, mats["steel"], verts=72, bevel=0.0004)
    parts["bowl"] = [bowl]

    # -----------------------------------------------------------------------
    # 3. MAIN BODY TOWER + FUNNEL + VALVE CHAMBER + ANTI-PAW CHUTE
    #    Rotor center: (0, -0.012, 0.112)
    # -----------------------------------------------------------------------
    VALVE_Y = -0.012
    VALVE_Z = 0.112
    VALVE_R_IN = 0.036    # 72 mm ID
    VALVE_R_OUT = 0.043   # 86 mm OD
    VALVE_LEN_X = 0.064   # 64 mm internal width

    # Main structural pedestal tower (ASA/PETG)
    body_pts_yz = [
        (-0.062, 0.024),   # rear base
        ( 0.036, 0.024),   # front base behind bowl
        ( 0.036, 0.058),   # chute nose base
        ( 0.048, 0.072),   # chute exit lip
        ( 0.042, 0.165),   # front upper wall
        ( 0.054, 0.192),   # funnel flare front
        (-0.072, 0.192),   # funnel flare rear
        (-0.062, 0.165),   # rear upper wall
    ]
    main_body = make_extruded_polygon_x("Main_Body_Housing", body_pts_yz, -0.044, 0.044, col_body, mats["petg_light"], bevel=0.002)

    # Outer conical funnel shell so the 64 mm internal funnel is completely watertight along +/-X
    outer_funnel_prof = [
        (0.032, 0.136),
        (0.071, 0.192),
        (0.071, 0.195),
        (0.064, 0.195),
        (0.026, 0.138),
        (0.026, 0.136),
    ]
    upper_funnel_shell = make_revolved_profile("Upper_Funnel_Cone", outer_funnel_prof, (0.0, VALVE_Y, 0.0), col_body, mats["petg_light"], verts=72, bevel=0.0006)

    # Carve rotary valve cylindrical chamber inside main body
    valve_cavity = make_cylinder(
        "Temp_ValveCavity", VALVE_R_IN, VALVE_LEN_X,
        (0.0, VALVE_Y, VALVE_Z), col_body, mats["petg_light"],
        rot=(0.0, math.pi / 2.0, 0.0), verts=64, bevel=0.0
    )
    apply_boolean_diff(main_body, valve_cavity)
    bpy.data.objects.remove(valve_cavity, do_unlink=True)

    # Carve shaft bore through +X wall to gear pod
    shaft_bore = make_cylinder(
        "Temp_ShaftBore", 0.0055, 0.030,
        (0.038, VALVE_Y, VALVE_Z), col_body, mats["petg_light"],
        rot=(0.0, math.pi / 2.0, 0.0), verts=32, bevel=0.0
    )
    apply_boolean_diff(main_body, shaft_bore)
    bpy.data.objects.remove(shaft_bore, do_unlink=True)

    # Carve steep 52-deg internal funnel (from Z = 0.196 down into valve top Z = 0.140)
    funnel_cutter_prof = [
        (0.000, 0.138),
        (0.026, 0.138),
        (0.064, 0.194),
        (0.064, 0.210),
        (0.000, 0.210),
    ]
    funnel_cutter = make_revolved_profile("Temp_FunnelCutter", funnel_cutter_prof, (0.0, VALVE_Y, 0.0), col_body, mats["petg_light"], verts=64, bevel=0.0)
    apply_boolean_diff(main_body, funnel_cutter)
    bpy.data.objects.remove(funnel_cutter, do_unlink=True)

    # Carve rectangular throat connecting funnel bottom to rotor pockets
    throat_cutter = make_box("Temp_Throat", (0.056, 0.042, 0.032), (0.0, VALVE_Y, 0.146), col_body, mats["petg_light"], bevel=0.0)
    apply_boolean_diff(main_body, throat_cutter)
    bpy.data.objects.remove(throat_cutter, do_unlink=True)

    # Carve angled anti-paw exit chute from bottom of rotor (VALVE_Z - 0.035 = 0.077) forward to bowl (Y=+0.062, Z=0.052)
    chute_pts_yz = [
        (VALVE_Y - 0.022, 0.084),
        (VALVE_Y + 0.024, 0.084),
        (0.068, 0.072),
        (0.068, 0.046),
        (VALVE_Y - 0.014, 0.064),
    ]
    chute_cutter = make_extruded_polygon_x("Temp_ChuteCutter", chute_pts_yz, -0.027, 0.027, col_body, mats["petg_light"], bevel=0.0)
    apply_boolean_diff(main_body, chute_cutter)
    bpy.data.objects.remove(chute_cutter, do_unlink=True)

    # Extended projecting chute spout overhanging back edge of bowl (cleanly above bowl rim)
    spout_outer = make_extruded_polygon_x(
        "AntiPaw_Chute_Spout",
        [(0.026, 0.056), (0.062, 0.048), (0.062, 0.078), (0.026, 0.088)],
        -0.031, 0.031, col_body, mats["asa_slate"], bevel=0.0012
    )
    spout_inner = make_extruded_polygon_x(
        "Temp_SpoutInner",
        [(0.020, 0.060), (0.068, 0.052), (0.068, 0.073), (0.020, 0.083)],
        -0.026, 0.026, col_body, mats["asa_slate"], bevel=0.0
    )
    apply_boolean_diff(spout_outer, spout_inner)
    bpy.data.objects.remove(spout_inner, do_unlink=True)

    # Internal anti-paw baffle tongue + hinged orange TPU anti-paw flap at chute mouth
    anti_paw_flap = make_box(
        "TPU_AntiPaw_Flap", (0.049, 0.003, 0.019),
        (0.0, 0.059, 0.062), col_body, mats["tpu_orange"], bevel=0.0006
    )
    anti_paw_flap.rotation_euler = (math.radians(-14), 0.0, 0.0)

    # Upper funnel adapter ring & collar (receives 2L clear hopper)
    hopper_collar = make_hollow_cylinder(
        "Hopper_Adapter_Collar", 0.073, 0.063, 0.022,
        (0.0, VALVE_Y, 0.198), col_body, mats["asa_charcoal"], verts=72, bevel=0.001
    )
    collar_gasket = make_hollow_cylinder(
        "TPU_Hopper_Seal", 0.070, 0.065, 0.005,
        (0.0, VALVE_Y, 0.207), col_body, mats["tpu_orange"], verts=72, bevel=0.0005
    )

    # Removable left inspection / rotor access cap (-X face of main body)
    rotor_cap = make_cylinder(
        "Rotor_Access_Cap", 0.041, 0.008,
        (-0.046, VALVE_Y, VALVE_Z), col_body, mats["asa_charcoal"],
        rot=(0.0, math.pi / 2.0, 0.0), verts=48, bevel=0.001
    )

    parts["body"] = [main_body, upper_funnel_shell, spout_outer, anti_paw_flap, hopper_collar, collar_gasket, rotor_cap]

    # -----------------------------------------------------------------------
    # 4. 6-VANE FLEXIBLE TPU 95A ROTARY PADDLE WHEEL ("STAR VALVE")
    # -----------------------------------------------------------------------
    paddle_wheel = make_tpu_paddle_wheel(
        "TPU_Rotary_Paddle_Wheel",
        hub_r=0.0125, tip_r=0.0355, length_x=0.061, vanes=6,
        loc=(0.0, VALVE_Y, VALVE_Z), col=col_valve, mat=mats["tpu_orange"]
    )
    paddle_wheel.rotation_euler = (math.radians(15), 0.0, 0.0)

    # Steel/stainless 8mm central drive shaft extending out +X to the 36T gear
    rotor_shaft = make_cylinder(
        "Rotor_Drive_Shaft_8mm", 0.004, 0.098,
        (0.012, VALVE_Y, VALVE_Z), col_valve, mats["steel"],
        rot=(0.0, math.pi / 2.0, 0.0), verts=32, bevel=0.0004
    )
    parts["valve"] = [paddle_wheel, rotor_shaft]

    # -----------------------------------------------------------------------
    # 5. N20 BRUSHED GEARED MOTOR + 3:1 PRINTED SPUR GEAR REDUCTION + SENSOR
    #    Located on +X side (X = +0.044 .. +0.088), enclosed in weatherproof side pod
    # -----------------------------------------------------------------------
    GEAR_X = 0.054
    MODULE = 0.00133
    # 36T driven gear on rotor shaft (pitch R = 24 mm)
    driven_gear = make_spur_gear(
        "Gear_Driven_36T", teeth=36, module=MODULE, thickness=0.009, bore_r=0.004,
        loc=(GEAR_X, VALVE_Y, VALVE_Z), col=col_drive, mat=mats["gear_teal"], axis='X'
    )
    # 12T pinion gear on N20 motor shaft (pitch R = 8 mm), center distance = 32 mm along -Y
    PINION_Y = VALVE_Y - 0.032
    pinion_gear = make_spur_gear(
        "Gear_Pinion_12T", teeth=12, module=MODULE, thickness=0.009, bore_r=0.0016,
        loc=(GEAR_X, PINION_Y, VALVE_Z), col=col_drive, mat=mats["gear_teal"], axis='X'
    )
    pinion_gear.rotation_euler = (math.radians(15), math.pi / 2.0, 0.0)

    # 6 tiny neodymium indexing magnets around driven gear face (for Hall sensor!)
    magnets = []
    for k in range(6):
        ang = math.radians(k * 60 + 15)
        my = VALVE_Y + 0.018 * math.cos(ang)
        mz = VALVE_Z + 0.018 * math.sin(ang)
        mag = make_cylinder(
            f"Index_Magnet_{k+1}", 0.0022, 0.0025,
            (GEAR_X + 0.005, my, mz), col_drive, mats["steel"],
            rot=(0.0, math.pi / 2.0, 0.0), verts=20, bevel=0.0002
        )
        magnets.append(mag)

    # Hall sensor module mounted facing the 6 index magnets
    hall_pcb = make_box(
        "Hall_Sensor_Module", (0.002, 0.014, 0.010),
        (GEAR_X + 0.009, VALVE_Y + 0.018, VALVE_Z + 0.018), col_drive, mats["pcb_blue"], bevel=0.0003
    )

    # N20 Brushed Geared Motor (authentic 12x10mm brass gearbox + silver motor body)
    n20_shaft = make_cylinder(
        "N20_Output_Shaft_3mm", 0.0015, 0.012,
        (GEAR_X + 0.006, PINION_Y, VALVE_Z), col_drive, mats["steel"],
        rot=(0.0, math.pi / 2.0, 0.0), verts=20, bevel=0.0002
    )
    n20_gearbox = make_box(
        "N20_Brass_Gearbox", (0.010, 0.012, 0.010),
        (GEAR_X + 0.015, PINION_Y, VALVE_Z), col_drive, mats["brass"], bevel=0.0004
    )
    n20_motor = make_box(
        "N20_Brushed_Motor_Can", (0.016, 0.012, 0.010),
        (GEAR_X + 0.028, PINION_Y, VALVE_Z), col_drive, mats["steel"], bevel=0.0022
    )
    n20_endcap = make_box(
        "N20_Motor_Endcap", (0.003, 0.011, 0.009),
        (GEAR_X + 0.037, PINION_Y, VALVE_Z), col_drive, mats["pcb_black"], bevel=0.0005
    )

    # Side Motor & Gear Weatherproof Cover Pod (+X side, fully enclosing N20 endcap)
    motor_pod = make_box(
        "Motor_Pod_Cover", (0.056, 0.088, 0.084),
        (0.072, VALVE_Y - 0.008, VALVE_Z), col_drive, mats["asa_charcoal"], bevel=0.003
    )
    motor_pod_cav = make_box(
        "Temp_MotorPodCav", (0.052, 0.080, 0.076),
        (0.068, VALVE_Y - 0.008, VALVE_Z), col_drive, mats["asa_charcoal"], bevel=0.002
    )
    apply_boolean_diff(motor_pod, motor_pod_cav)
    bpy.data.objects.remove(motor_pod_cav, do_unlink=True)

    parts["drive"] = [driven_gear, pinion_gear, hall_pcb, n20_shaft, n20_gearbox, n20_motor, n20_endcap, motor_pod] + magnets

    # -----------------------------------------------------------------------
    # 6. ELEVATED WEATHERPROOF ELECTRONICS BAY (Rear: Y = -0.095 .. -0.058, Z = 0.078 .. 0.184)
    # -----------------------------------------------------------------------
    elec_box = make_box("Electronics_Bay_Housing", (0.092, 0.038, 0.106), (0.0, -0.076, 0.132), col_elec, mats["asa_slate"], bevel=0.0025)
    elec_cav = make_box("Temp_ElecCav", (0.084, 0.034, 0.098), (0.0, -0.079, 0.132), col_elec, mats["asa_slate"], bevel=0.001)
    apply_boolean_diff(elec_box, elec_cav)
    bpy.data.objects.remove(elec_cav, do_unlink=True)

    # TPU waterproof perimeter gasket on rear opening
    elec_gasket = make_box("TPU_Electronics_Gasket", (0.090, 0.003, 0.104), (0.0, -0.0955, 0.132), col_elec, mats["tpu_orange"], bevel=0.0005)
    elec_gasket_hole = make_box("Temp_GasketHole", (0.082, 0.010, 0.096), (0.0, -0.0955, 0.132), col_elec, mats["tpu_orange"], bevel=0.0)
    apply_boolean_diff(elec_gasket, elec_gasket_hole)
    bpy.data.objects.remove(elec_gasket_hole, do_unlink=True)

    # Rear weatherproof cover plate
    elec_lid = make_box("Electronics_Bay_Lid", (0.094, 0.006, 0.108), (0.0, -0.099, 0.132), col_elec, mats["asa_charcoal"], bevel=0.0018)

    # Inside electronics: ESP32 board, H-bridge motor driver, DS3231 RTC, 2x 18650 Li-ion cells
    esp32_pcb = make_box("ESP32_MCU_Board", (0.028, 0.002, 0.052), (0.022, -0.074, 0.150), col_elec, mats["pcb_blue"], bevel=0.0004)
    esp32_shield = make_box("ESP32_RF_Shield", (0.016, 0.003, 0.018), (0.022, -0.0765, 0.162), col_elec, mats["steel"], bevel=0.0004)
    hbridge_pcb = make_box("DRV8833_HBridge_Driver", (0.020, 0.002, 0.020), (0.024, -0.074, 0.106), col_elec, mats["pcb_red"], bevel=0.0003)
    rtc_pcb = make_box("DS3231_RTC_Module", (0.022, 0.002, 0.022), (0.000, -0.074, 0.106), col_elec, mats["pcb_blue"], bevel=0.0003)
    rtc_coin = make_cylinder("RTC_CR2032_Cell", 0.008, 0.003, (0.000, -0.0765, 0.106), col_elec, mats["steel"], rot=(math.pi / 2.0, 0.0, 0.0), verts=24, bevel=0.0003)

    cell1 = make_cylinder("Battery_18650_Cell1", 0.009, 0.065, (-0.026, -0.076, 0.136), col_elec, mats["cell_blue"], verts=28, bevel=0.0008)
    cell2 = make_cylinder("Battery_18650_Cell2", 0.009, 0.065, (-0.007, -0.076, 0.136), col_elec, mats["cell_blue"], verts=28, bevel=0.0008)

    # Downward-facing waterproof cable gland on bottom of electronics bay
    cable_gland = make_cylinder("Waterproof_Cable_Gland", 0.006, 0.014, (0.024, -0.076, 0.074), col_elec, mats["pcb_black"], verts=20, bevel=0.0008)

    parts["elec"] = [elec_box, elec_gasket, elec_lid, esp32_pcb, esp32_shield, hbridge_pcb, rtc_pcb, rtc_coin, cell1, cell2, cable_gland]

    # -----------------------------------------------------------------------
    # 7. SLOPED OVERHANGING RAIN HOOD (ASA, covers bowl & upper electronics)
    #    Cat headroom: ~115 mm clearance above bowl rim, extends to Y = +0.155
    # -----------------------------------------------------------------------
    hood_outer_pts = [
        (-0.095, 0.184),   # rear eave over electronics
        (-0.095, 0.194),   # rear top
        ( 0.042, 0.194),   # top behind hopper edge
        ( 0.156, 0.162),   # front sloped rain lip (past bowl edge!)
        ( 0.156, 0.152),   # front drip lip underside
        ( 0.042, 0.184),   # underside transition
    ]
    rain_hood_roof = make_extruded_polygon_x("Rain_Hood_Roof", hood_outer_pts, -0.082, 0.082, col_hood, mats["asa_charcoal"], bevel=0.0022)
    # Cut circular pass-through for hopper collar!
    hopper_pass = make_cylinder("Temp_HopperPass", 0.0725, 0.060, (0.0, VALVE_Y, 0.190), col_hood, mats["asa_charcoal"], verts=72, bevel=0.0)
    apply_boolean_diff(rain_hood_roof, hopper_pass)
    bpy.data.objects.remove(hopper_pass, do_unlink=True)

    # Left & right rain/wind cheek shields extending down from hood sides
    cheek_pts = [
        (0.036, 0.118),
        (0.146, 0.128),
        (0.154, 0.156),
        (0.036, 0.186),
    ]
    cheek_l = make_extruded_polygon_x("Rain_Hood_Shield_Left", cheek_pts, -0.082, -0.075, col_hood, mats["asa_charcoal"], bevel=0.0015)
    cheek_r = make_extruded_polygon_x("Rain_Hood_Shield_Right", cheek_pts, 0.075, 0.082, col_hood, mats["asa_charcoal"], bevel=0.0015)

    parts["hood"] = [rain_hood_roof, cheek_l, cheek_r]

    # -----------------------------------------------------------------------
    # 8. 2.0 L AIRTIGHT CLEAR HOPPER + SCREW LID + TPU GASKET + DESICCANT CAGE
    #    Centered at (0, VALVE_Y, Z = 0.200 .. 0.342) -> 2.03 L internal volume!
    # -----------------------------------------------------------------------
    hopper_cyl = make_hollow_cylinder(
        "Hopper_2L_Clear_Container", 0.071, 0.068, 0.140,
        (0.0, VALVE_Y, 0.270), col_hopper, mats["clear_pet"], verts=80, bevel=0.0005
    )

    # Lid TPU O-ring gasket
    lid_gasket = make_hollow_cylinder(
        "TPU_Lid_O_Ring_Gasket", 0.0715, 0.0665, 0.005,
        (0.0, VALVE_Y, 0.339), col_hopper, mats["tpu_orange"], verts=72, bevel=0.0005
    )

    # Weatherproof overhanging screw-on lid with dome crown (sheds rainwater!)
    lid_prof = [
        (0.000, 0.342),
        (0.066, 0.342),
        (0.066, 0.334),
        (0.075, 0.334),
        (0.078, 0.348),
        (0.074, 0.354),
        (0.045, 0.358),
        (0.000, 0.359),
    ]
    hopper_lid = make_revolved_profile("Hopper_Weatherproof_Lid", lid_prof, (0.0, VALVE_Y, 0.0), col_hopper, mats["asa_charcoal"], verts=72, bevel=0.0012)

    # Knurled grip handle / tabs on lid
    lid_handle = make_box("Lid_Grip_Bar", (0.062, 0.012, 0.009), (0.0, VALVE_Y, 0.361), col_hopper, mats["tpu_orange"], bevel=0.0025)

    # Silica gel desiccant holder cage tucked under lid
    desiccant_cage = make_hollow_cylinder(
        "Desiccant_Holder_Cage", 0.028, 0.025, 0.018,
        (0.0, VALVE_Y, 0.331), col_hopper, mats["petg_light"], verts=32, bevel=0.0004
    )
    desiccant_pack = make_box(
        "Silica_Gel_Desiccant_Pack", (0.036, 0.028, 0.010),
        (0.0, VALVE_Y, 0.332), col_hopper, mats["silica"], bevel=0.003
    )

    parts["hopper"] = [hopper_cyl, lid_gasket, hopper_lid, lid_handle, desiccant_cage, desiccant_pack]

    # -----------------------------------------------------------------------
    # 9. REALISTIC CAT KIBBLE PELLETS (Hopper 75% full + Valve Pockets + Bowl)
    # -----------------------------------------------------------------------
    rng = random.Random(42)

    # Create a single shared kibble pellet mesh (flattened slightly irregular disc/triangle ~9mm)
    kibble_mesh = bpy.data.meshes.new("Kibble_Pellet_Mesh")
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.0052)
    bmesh.ops.scale(bm, vec=(1.05, 0.95, 0.56), verts=bm.verts)
    bm.to_mesh(kibble_mesh)
    bm.free()
    for p in kibble_mesh.polygons:
        p.use_smooth = True
    kibble_mesh.materials.append(mats["kibble"])

    kibble_objs = []

    def spawn_kibble(pos, tag):
        o = bpy.data.objects.new(f"Kibble_{tag}_{len(kibble_objs)}", kibble_mesh)
        o.location = pos
        o.rotation_euler = (rng.uniform(0, 6.28), rng.uniform(0, 6.28), rng.uniform(0, 6.28))
        sc = rng.uniform(0.88, 1.12)
        o.scale = (sc, sc, sc)
        col_kibble.objects.link(o)
        kibble_objs.append(o)

    # Kibble inside clear 2L hopper (Z = 0.200 .. 0.305) — layered concentric packing for rich realistic look
    z_layers = [0.204 + i * 0.0078 for i in range(13)]
    for zi, z in enumerate(z_layers):
        # Outer dense ring (visible through clear hopper wall) + inner fill
        for r_ring, count in [(0.060, 32), (0.048, 24), (0.035, 16), (0.022, 10), (0.010, 4)]:
            for j in range(count):
                a = 2.0 * math.pi * (j + rng.uniform(-0.3, 0.3)) / count + zi * 0.4
                r = r_ring + rng.uniform(-0.003, 0.003)
                # Gentle conical depression at top layer
                z_off = rng.uniform(-0.0022, 0.0022)
                if zi >= 11:
                    z_off -= (0.062 - r) * 0.14
                spawn_kibble((r * math.cos(a), VALVE_Y + r * math.sin(a), z + z_off), "hop")

    # Kibble inside steep funnel (Z = 0.148 .. 0.198)
    for zi in range(6):
        z = 0.150 + zi * 0.0085
        r_max = 0.020 + (z - 0.142) * 0.72
        for _ in range(int(12 + zi * 5)):
            a = rng.uniform(0, 2.0 * math.pi)
            r = rng.uniform(0.0, r_max)
            spawn_kibble((r * math.cos(a), VALVE_Y + r * math.sin(a), z + rng.uniform(-0.002, 0.002)), "fun")

    # Kibble nestled inside top/front pockets of the TPU rotary star valve!
    for pocket_deg in (45, 105, 165):
        ang = math.radians(pocket_deg)
        for _ in range(9):
            x = rng.uniform(-0.024, 0.024)
            rr = rng.uniform(0.017, 0.030)
            aa = ang + rng.uniform(-0.28, 0.28)
            spawn_kibble((x, VALVE_Y + rr * math.cos(aa), VALVE_Z + rr * math.sin(aa)), "val")

    # A few kibble pellets sliding down the chute (cleanly inside chute, before the flap)
    for k in range(5):
        t = k / 4.0
        spawn_kibble((rng.uniform(0.004, 0.016), 0.002 + t * 0.040, 0.074 - t * 0.013), "chu")

    # Serving of kibble inside the stainless steel bowl (centered at 0, 0.072, Z = 0.023..0.034)
    for layer, (r_max, cnt, z_base) in enumerate([(0.040, 32, 0.024), (0.030, 22, 0.030), (0.016, 10, 0.035)]):
        for j in range(cnt):
            a = rng.uniform(0, 2.0 * math.pi)
            r = math.sqrt(rng.uniform(0.0, 1.0)) * r_max
            spawn_kibble((r * math.cos(a), 0.072 + r * math.sin(a), z_base + rng.uniform(-0.0015, 0.0015)), "bwl")

    parts["kibble"] = kibble_objs

    return parts


# ---------------------------------------------------------------------------
# Studio Lighting, Floor & Camera Setup
# ---------------------------------------------------------------------------

def setup_studio(mats):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 42
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 8
    scene.cycles.transmission_bounces = 8
    scene.cycles.transparent_max_bounces = 8

    scene.render.resolution_x = 1280
    scene.render.resolution_y = 960
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

    # Clean neutral light studio world
    world = bpy.data.worlds.new("Studio_World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.86, 0.89, 0.93, 1.0)
    bg.inputs["Strength"].default_value = 0.48

    # View transform for crisp product visualization
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = -0.35

    col_studio = get_or_create_collection("99_Studio")

    # Studio seamless ground plane
    mesh = bpy.data.meshes.new("Studio_Floor")
    floor = bpy.data.objects.new("Studio_Floor", mesh)
    col_studio.objects.link(floor)
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=3.5)
    bm.to_mesh(mesh)
    bm.free()
    floor.location = (0, 0, -0.0005)
    assign_mat(floor, mats["floor"])

    # 3-point softbox lighting (balanced contrast so dark ASA & bright TPU pop!)
    def add_area_light(name, loc, target, energy, size, color=(1.0, 1.0, 1.0)):
        ldata = bpy.data.lights.new(name, type="AREA")
        ldata.energy = energy
        ldata.size = size
        ldata.color = color
        lobj = bpy.data.objects.new(name, ldata)
        lobj.location = loc
        direction = Vector(target) - Vector(loc)
        lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        col_studio.objects.link(lobj)
        return lobj

    add_area_light("Key_Light", (0.90, 0.95, 1.10), (0.0, 0.02, 0.17), energy=48.0, size=0.70, color=(1.0, 0.98, 0.95))
    add_area_light("Fill_Light", (-1.10, 0.65, 0.70), (0.0, 0.02, 0.17), energy=20.0, size=0.95, color=(0.90, 0.95, 1.0))
    add_area_light("Rim_Light", (-0.30, -1.05, 0.90), (0.0, 0.0, 0.18), energy=32.0, size=0.65, color=(1.0, 1.0, 1.0))

    # Camera
    cam_data = bpy.data.cameras.new("Main_Camera")
    cam_data.lens = 50
    cam = bpy.data.objects.new("Main_Camera", cam_data)
    col_studio.objects.link(cam)
    scene.camera = cam
    return cam


def aim_camera(cam, loc, target, lens=55):
    cam.data.lens = lens
    cam.location = Vector(loc)
    direction = Vector(target) - Vector(loc)
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def render_to(filename):
    path = os.path.join(RENDER_DIR, filename)
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print(f"Rendered: {path}")


# ---------------------------------------------------------------------------
# View Generators (Hero, Cutaway Cross-Section, Mechanism Close-Up, Exploded)
# ---------------------------------------------------------------------------

def main():
    clear_scene()
    mats = create_materials()
    parts = build_feeder(mats)
    cam = setup_studio(mats)

    # Save clean assembled .blend file FIRST so user gets the pristine CAD assembly!
    blend_path = os.path.join(OUT_DIR, "cat_feeder.blend")
    aim_camera(cam, (0.62, 0.70, 0.42), (0.01, 0.015, 0.180), lens=50)
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"Saved Blender CAD file: {blend_path}")

    # 1) HERO 3/4 FRONT-RIGHT PERSPECTIVE RENDER (full unit framed with lid & ant moat!)
    render_to("01_hero_assembled.png")

    # 2) REAR 3/4 VIEW (showing N20 motor pod + electronics bay + rain hood overhang)
    aim_camera(cam, (0.62, -0.60, 0.40), (0.01, -0.005, 0.180), lens=50)
    render_to("02_rear_drive_electronics.png")

    # 3) MECHANISM CLOSE-UP (open motor pod & rear electronics lid so N20, 3:1 gears, Hall sensor & PCBs shine!)
    bpy.data.objects["Motor_Pod_Cover"].hide_render = True
    bpy.data.objects["Electronics_Bay_Lid"].hide_render = True
    aim_camera(cam, (0.34, -0.36, 0.19), (0.025, -0.032, 0.122), lens=52)
    render_to("03_closeup_n20_drive_and_electronics.png")

    # Restore visibility before cutaway
    bpy.data.objects["Motor_Pod_Cover"].hide_render = False
    bpy.data.objects["Electronics_Bay_Lid"].hide_render = False

    # 4) EXPLODED ASSEMBLY VIEW (every Bambu P1S printable part cleanly separated and framed!)
    orig_locs = {}
    for obj in bpy.data.objects:
        orig_locs[obj.name] = obj.location.copy()

    def shift_group(objs, delta):
        d = Vector(delta)
        for o in objs:
            o.location += d

    # Hide kibble for super clean exploded mechanical parts view
    for k in parts["kibble"]:
        k.hide_render = True

    shift_group(parts["base"], (0.0, 0.0, -0.065))
    shift_group(parts["bowl"], (0.0, 0.105, -0.020))
    shift_group(parts["hood"], (0.0, 0.065, 0.065))
    # Pull paddle wheel out clearly to -X and rotor cap further -X
    bpy.data.objects["TPU_Rotary_Paddle_Wheel"].location += Vector((-0.115, 0.0, 0.0))
    bpy.data.objects["Rotor_Drive_Shaft_8mm"].location += Vector((-0.045, 0.0, 0.0))
    bpy.data.objects["Rotor_Access_Cap"].location += Vector((-0.165, 0.0, 0.0))
    # Pull N20 motor + gear train out to +X, and motor cover further +X
    shift_group([o for o in parts["drive"] if o.name != "Motor_Pod_Cover"], (0.055, 0.0, 0.0))
    bpy.data.objects["Motor_Pod_Cover"].location += Vector((0.125, 0.0, 0.0))
    # Pull electronics lid & gasket back to -Y
    bpy.data.objects["TPU_Electronics_Gasket"].location += Vector((0.0, -0.042, 0.0))
    bpy.data.objects["Electronics_Bay_Lid"].location += Vector((0.0, -0.080, 0.0))
    # Lift hopper, lid, and desiccant upward
    bpy.data.objects["Hopper_2L_Clear_Container"].location += Vector((0.0, 0.0, 0.105))
    bpy.data.objects["TPU_Lid_O_Ring_Gasket"].location += Vector((0.0, 0.0, 0.155))
    bpy.data.objects["Hopper_Weatherproof_Lid"].location += Vector((0.0, 0.0, 0.185))
    bpy.data.objects["Lid_Grip_Bar"].location += Vector((0.0, 0.0, 0.185))
    bpy.data.objects["Desiccant_Holder_Cage"].location += Vector((0.0, 0.0, 0.145))
    bpy.data.objects["Silica_Gel_Desiccant_Pack"].location += Vector((0.0, 0.0, 0.145))

    # Move studio floor down so exploded base sits above it
    bpy.data.objects["Studio_Floor"].location.z = -0.070

    # Front-left-ish camera so the orange TPU paddle wheel AND N20 gear drive are both visible!
    aim_camera(cam, (-0.78, 0.94, 0.54), (0.00, 0.01, 0.220), lens=44)
    render_to("04_exploded_assembly.png")

    # Restore exact assembled positions & kibble for Section Cutaway
    for name, loc in orig_locs.items():
        bpy.data.objects[name].location = loc
    bpy.data.objects["Studio_Floor"].location.z = -0.0005
    for k in parts["kibble"]:
        k.hide_render = False

    # 5) CENTERLINE CROSS-SECTION / CUTAWAY VIEW (slice X < 0.000 on shells, keep TPU paddle wheel & internals intact!)
    col_cut = get_or_create_collection("98_Cutaway")
    cutter = make_box("Section_Cutter", (0.50, 0.80, 0.80), (-0.2505, 0.0, 0.20), col_cut, mats["cut_face"], bevel=0.0)
    cutter.hide_render = True
    cutter.hide_viewport = True

    cut_targets = [
        "Base_AntMoat_Outer", "Base_Weighted_Island", "AntMoat_Water_Ring",
        "Stainless_Food_Bowl",
        "Main_Body_Housing", "Upper_Funnel_Cone", "AntiPaw_Chute_Spout", "Hopper_Adapter_Collar", "TPU_Hopper_Seal",
        "Rain_Hood_Roof",
        "Hopper_2L_Clear_Container", "TPU_Lid_O_Ring_Gasket", "Hopper_Weatherproof_Lid",
        "Desiccant_Holder_Cage", "Electronics_Bay_Housing", "TPU_Electronics_Gasket", "Electronics_Bay_Lid",
    ]
    # Hide left cheek & left rotor cap completely so cutaway side is open
    bpy.data.objects["Rain_Hood_Shield_Left"].hide_render = True
    bpy.data.objects["Rotor_Access_Cap"].hide_render = True
    # Hide kibble on X < -0.001 side so cutaway doesn't have floating pellets sticking out
    for k in parts["kibble"]:
        if k.location.x < 0.001:
            k.hide_render = True

    # Apply section boolean cleanly with contrasting cut-face material
    for tname in cut_targets:
        obj = bpy.data.objects.get(tname)
        if obj is None:
            continue
        if mats["cut_face"].name not in [m.name for m in obj.data.materials]:
            obj.data.materials.append(mats["cut_face"])
        mod = obj.modifiers.new("SectionCut", "BOOLEAN")
        mod.operation = "DIFFERENCE"
        mod.solver = "FLOAT"
        mod.object = cutter

    # Also slice the TPU paddle wheel cleanly at X = -0.015 so its full star-valve profile faces the camera!
    cutter_rotor = make_box("Rotor_Cutter", (0.50, 0.80, 0.80), (-0.268, 0.0, 0.20), col_cut, mats["tpu_orange"], bevel=0.0)
    cutter_rotor.hide_render = True
    mod_r = bpy.data.objects["TPU_Rotary_Paddle_Wheel"].modifiers.new("RotorCut", "BOOLEAN")
    mod_r.operation = "DIFFERENCE"
    mod_r.solver = "FLOAT"
    mod_r.object = cutter_rotor

    # Camera framing the ENTIRE height from ant moat base to domed lid + desiccant pack!
    aim_camera(cam, (-0.82, 0.16, 0.21), (0.01, 0.018, 0.180), lens=50)
    render_to("05_cutaway_cross_section.png")

    print("ALL RENDERS COMPLETE!")


if __name__ == "__main__":
    main()
