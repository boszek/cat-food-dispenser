"""
Headless Blender 5.3 Cycles studio renderer for the build123d Cat Food Dispenser (v2).

Usage:
    /Applications/Blender.app/Contents/MacOS/Blender --background --python render_cad.py

Optional arguments after `--`:
    --views 1,2,3,4,5   Render a subset of views (default: all 5)
    --samples 48        Cycles samples per pixel (default: 48)
"""

import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

# ---------------------------------------------------------------------------
# Paths & CLI Options
# ---------------------------------------------------------------------------

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
EXPORTS_DIR = os.path.join(PROJECT_DIR, "exports")
MANIFEST_PATH = os.path.join(EXPORTS_DIR, "manifest.json")
RENDER_DIR = os.path.join(PROJECT_DIR, "renders_v2")


def parse_cli_args():
    argv = sys.argv
    if "--" in argv:
        extra = argv[argv.index("--") + 1 :]
    else:
        extra = []

    views = {1, 2, 3, 4, 5}
    samples = 48

    i = 0
    while i < len(extra):
        if extra[i] == "--views" and i + 1 < len(extra):
            views = {int(v.strip()) for v in extra[i + 1].split(",") if v.strip()}
            i += 2
        elif extra[i] == "--samples" and i + 1 < len(extra):
            samples = int(extra[i + 1])
            i += 2
        else:
            i += 1
    return views, samples


# ---------------------------------------------------------------------------
# Scene & Collection Helpers
# ---------------------------------------------------------------------------

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def get_or_create_collection(name):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col


def srgb_to_linear_channel(c):
    c = max(0.0, min(1.0, float(c)))
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def cad_color_to_linear(rgba):
    """Convert CAD RGBA (0..1) into balanced linear RGB for Cycles + AgX."""
    r = srgb_to_linear_channel(rgba[0])
    g = srgb_to_linear_channel(rgba[1])
    b = srgb_to_linear_channel(rgba[2])
    a = float(rgba[3]) if len(rgba) > 3 else 1.0
    return (r, g, b, a)


# ---------------------------------------------------------------------------
# Cycles Materials (Matched to Manifest Colors & Part Roles)
# ---------------------------------------------------------------------------

def build_transmissive_material(name, base_rgba, roughness=0.05, ior=1.49, transmission=0.88, coat=0.35):
    """Glass / clear PET / water shader with clean light-path shadow transparency."""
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

    # Subtle tinted shadow so clear parts cast soft realistic shadows without going black
    transp.inputs["Color"].default_value = (
        0.70 + 0.30 * base_rgba[0],
        0.70 + 0.30 * base_rgba[1],
        0.70 + 0.30 * base_rgba[2],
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
    """Create a physically plausible Cycles material matching the part's role and manifest RGBA."""
    lname = part_name.lower()
    lin = cad_color_to_linear(rgba)
    alpha = float(rgba[3]) if len(rgba) > 3 else 1.0

    # 1. Clear PET 2L Hopper
    if "hopper" in lname and "clear" in lname or ("hopper" in lname and alpha < 0.7):
        return build_transmissive_material(
            f"Mat_{part_name}",
            base_rgba=(0.90, 0.96, 1.0, 1.0),
            roughness=0.035,
            ior=1.49,
            transmission=0.92,
            coat=0.45,
        )

    # 2. Ant Moat Water
    if "water" in lname:
        return build_transmissive_material(
            f"Mat_{part_name}",
            base_rgba=(0.08, 0.60, 0.85, 1.0),
            roughness=0.02,
            ior=1.333,
            transmission=0.84,
            coat=0.30,
        )

    # 3. Brass N20 Gearbox
    if "gearbox" in lname or "brass" in lname:
        return build_principled_material(
            f"Mat_{part_name}",
            base_rgba=(0.82, 0.54, 0.10, 1.0),
            metallic=0.97,
            roughness=0.18,
            specular=0.65,
        )

    # 4. Stainless Steel (Bowl, Shaft, Bearings, N20 Can/Shaft, Neodymium Magnets)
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

    # 5. Bright Orange TPU Parts (Star Valve, Flap, Gaskets, Seals)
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

    # 6. Teal Involute Gears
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

    # 7. PCBs (ESP32, DS3231, DRV8833, BMS, Hall Sensor)
    if any(k in lname for k in ("pcb", "esp32", "rtc", "drv8833", "bms", "hall")):
        # Deepen linear PCB colors slightly for crisp solder-mask contrast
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

    # 8. 18650 Lithium Cells (glossy blue PVC sleeve)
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

    # 9. Matte Black Reference Parts (Battery holder, N20 endcap, PG7 gland)
    if any(k in lname for k in ("holder", "endcap", "gland")):
        return build_principled_material(
            f"Mat_{part_name}",
            base_rgba=(0.015, 0.016, 0.020, 1.0),
            metallic=0.0,
            roughness=0.46,
            specular=0.40,
        )

    # 10. Light Grey PETG (Pedestal/Valve Body, Upper Funnel, Desiccant Basket)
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

    # 11. Dark Charcoal & Slate ASA (Base, Hood, Lid, Covers, Housing, Bracket, Plug)
    # Preserve clear visual distinction between darker charcoal (0.14) and lighter slate (0.26)
    if luma < 0.20:
        asa_col = (0.022, 0.026, 0.033, 1.0)
    else:
        asa_col = (0.068, 0.085, 0.112, 1.0)
    return build_principled_material(
        f"Mat_{part_name}",
        base_rgba=asa_col,
        metallic=0.0,
        roughness=0.36,
        specular=0.48,
        coat=0.12,
        coat_roughness=0.18,
    )


def create_studio_floor_material():
    return build_principled_material(
        "Mat_Studio_Floor",
        base_rgba=(0.76, 0.79, 0.83, 1.0),
        metallic=0.0,
        roughness=0.68,
        specular=0.25,
    )


# ---------------------------------------------------------------------------
# Manifest Loading & STL Import
# ---------------------------------------------------------------------------

def load_manifest(path):
    if not os.path.exists(path):
        raise FileNotFoundError(f"Manifest not found: {path}")
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    if isinstance(data, list):
        entries = data
    elif isinstance(data, dict) and "parts" in data and isinstance(data["parts"], list):
        entries = data["parts"]
    elif isinstance(data, dict):
        entries = []
        for k, v in data.items():
            if isinstance(v, dict):
                entry = dict(v)
                entry.setdefault("name", k)
                entries.append(entry)
    else:
        raise ValueError("Unsupported manifest.json structure")
    return entries


def resolve_stl_path(stl_field):
    if os.path.isabs(stl_field) and os.path.exists(stl_field):
        return stl_field
    candidates = [
        os.path.join(PROJECT_DIR, stl_field),
        os.path.join(EXPORTS_DIR, stl_field),
        os.path.join(EXPORTS_DIR, "meshes", os.path.basename(stl_field)),
    ]
    for p in candidates:
        if os.path.exists(p):
            return p
    raise FileNotFoundError(f"STL file not found for manifest entry: {stl_field}")


def configure_mesh_shading(obj, split_angle_deg=32.0):
    mesh = obj.data
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()
    mod = obj.modifiers.new("EdgeSplit", "EDGE_SPLIT")
    mod.use_edge_angle = True
    mod.split_angle = math.radians(split_angle_deg)
    mod.use_edge_sharp = True


def import_cad_parts(entries):
    col_print = get_or_create_collection("01_Printable_Parts")
    col_ref = get_or_create_collection("02_Reference_Hardware")

    parts = {}
    for entry in entries:
        name = entry["name"]
        category = entry.get("category", "printable")
        stl_path = resolve_stl_path(entry["stl"])
        rgba = entry.get("color", [0.6, 0.6, 0.6, 1.0])

        # Import STL scaled from mm -> meters (0.001)
        before = set(bpy.data.objects)
        bpy.ops.wm.stl_import(
            filepath=stl_path,
            global_scale=0.001,
            forward_axis="Y",
            up_axis="Z",
            use_mesh_validate=True,
        )
        imported = list(set(bpy.data.objects) - before)
        if not imported:
            raise RuntimeError(f"Failed to import STL: {stl_path}")

        obj = imported[0]
        obj.name = name
        obj.data.name = f"Mesh_{name}"

        # Move to appropriate collection
        target_col = col_ref if category == "reference" else col_print
        for c in list(obj.users_collection):
            c.objects.unlink(obj)
        target_col.objects.link(obj)

        # Assign Cycles material & crisp CAD shading
        mat = make_material_for_part(name, rgba)
        obj.data.materials.clear()
        obj.data.materials.append(mat)
        configure_mesh_shading(obj, split_angle_deg=32.0)

        parts[name] = {
            "obj": obj,
            "category": category,
            "color": rgba,
            "bbox": entry.get("bbox"),
        }

    print(f"Imported {len(parts)} CAD STL parts from {MANIFEST_PATH}")
    return parts


# ---------------------------------------------------------------------------
# Studio Lighting, Cyclorama Floor & Camera
# ---------------------------------------------------------------------------

def configure_cycles(samples=48):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.015
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 10
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 6
    scene.cycles.transmission_bounces = 10
    scene.cycles.transparent_max_bounces = 10
    scene.cycles.sample_clamp_indirect = 8.0

    # Try Metal GPU if exposed, otherwise fall back cleanly to CPU
    use_gpu = False
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "METAL"
        prefs.get_devices()
        gpu_devs = [d for d in prefs.devices if d.type == "METAL"]
        if gpu_devs:
            for d in prefs.devices:
                d.use = d.type == "METAL"
            scene.cycles.device = "GPU"
            use_gpu = True
    except Exception:
        use_gpu = False

    if not use_gpu:
        scene.cycles.device = "CPU"
    print(f"Cycles render device: {scene.cycles.device}, samples: {samples}")

    scene.render.resolution_x = 1280
    scene.render.resolution_y = 960
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"

    # Crisp AgX product-render color management
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = -0.55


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


def setup_studio(samples=48):
    configure_cycles(samples=samples)
    scene = bpy.context.scene
    col_studio = get_or_create_collection("99_Studio")

    # Neutral bright studio environment
    world = bpy.data.worlds.new("Studio_World")
    scene.world = world
    bg = world.node_tree.nodes.get("Background")
    if bg is not None:
        bg.inputs["Color"].default_value = (0.86, 0.89, 0.93, 1.0)
        bg.inputs["Strength"].default_value = 0.42

    # Seamless studio floor plane (wide so horizon sits clean and soft)
    floor_mesh = bpy.data.meshes.new("Studio_Floor_Mesh")
    floor = bpy.data.objects.new("Studio_Floor", floor_mesh)
    col_studio.objects.link(floor)
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=14.0)
    bm.to_mesh(floor_mesh)
    bm.free()
    floor.location = (0.0, 0.0, -0.0004)
    floor_mesh.materials.append(create_studio_floor_material())

    # Balanced 4-light studio rig (soft key, cool fill, crisp rim, gentle top bounce)
    lights = {
        "key_front_right": add_area_light(
            "Light_Key_FR", (0.95, 1.00, 1.15), (0.0, 0.01, 0.19),
            energy=42.0, size_x=0.80, size_y=0.65, color=(1.0, 0.985, 0.96), col=col_studio,
        ),
        "fill_front_left": add_area_light(
            "Light_Fill_FL", (-1.15, 0.70, 0.75), (0.0, 0.01, 0.19),
            energy=18.0, size_x=1.00, size_y=0.80, color=(0.90, 0.95, 1.0), col=col_studio,
        ),
        "rim_rear": add_area_light(
            "Light_Rim_Rear", (-0.25, -1.10, 0.95), (0.0, -0.02, 0.19),
            energy=28.0, size_x=0.85, size_y=0.55, color=(1.0, 1.0, 1.0), col=col_studio,
        ),
        "top_overhead": add_area_light(
            "Light_Top", (0.0, 0.05, 1.45), (0.0, 0.0, 0.20),
            energy=16.0, size_x=0.90, size_y=0.90, color=(0.98, 0.99, 1.0), col=col_studio,
        ),
        # Dedicated task fill lights toggled on for specific close-up/cutaway views
        "rear_bay_fill": add_area_light(
            "Light_Rear_Bay_Fill", (0.28, -0.70, 0.24), (0.0, -0.10, 0.14),
            energy=12.0, size_x=0.45, size_y=0.45, color=(1.0, 0.99, 0.97), col=col_studio,
        ),
        "side_drive_fill": add_area_light(
            "Light_Drive_Fill", (0.72, 0.24, 0.30), (0.05, -0.045, 0.145),
            energy=12.0, size_x=0.45, size_y=0.45, color=(1.0, 0.99, 0.96), col=col_studio,
        ),
        "cutaway_fill": add_area_light(
            "Light_Cutaway_Fill", (-0.85, 0.22, 0.34), (0.0, 0.01, 0.19),
            energy=20.0, size_x=0.65, size_y=0.75, color=(1.0, 0.99, 0.97), col=col_studio,
        ),
    }

    # Disable view-specific lights by default
    for k in ("rear_bay_fill", "side_drive_fill", "cutaway_fill"):
        lights[k].hide_render = True

    cam_data = bpy.data.cameras.new("Studio_Camera")
    cam_data.lens = 50.0
    cam_data.clip_start = 0.005
    cam_data.clip_end = 50.0
    cam = bpy.data.objects.new("Studio_Camera", cam_data)
    col_studio.objects.link(cam)
    scene.camera = cam

    return cam, floor, lights


def aim_camera(cam, loc, target, lens=50.0):
    cam.data.lens = lens
    cam.location = Vector(loc)
    direction = Vector(target) - Vector(loc)
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def render_view(filename):
    os.makedirs(RENDER_DIR, exist_ok=True)
    out_path = os.path.join(RENDER_DIR, filename)
    bpy.context.scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)
    print(f"Rendered: {out_path}")


# ---------------------------------------------------------------------------
# Cutaway & Exploded Helpers
# ---------------------------------------------------------------------------

def make_cutter_box(name, size_xyz, center_xyz, col):
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size_xyz), verts=bm.verts)
    bm.to_mesh(mesh)
    bm.free()
    obj.location = Vector(center_xyz)
    obj.hide_render = True
    obj.hide_viewport = True
    return obj


def add_boolean_before_edgesplit(obj, cutter_obj, mod_name="SectionCut", solver="EXACT"):
    """Insert a Boolean DIFFERENCE modifier before EdgeSplit so mesh stays manifold for the cut."""
    mod = obj.modifiers.new(mod_name, "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.solver = solver
    mod.object = cutter_obj
    # Move SectionCut to index 0 (before EdgeSplit)
    bpy.context.view_layer.objects.active = obj
    try:
        bpy.ops.object.modifier_move_to_index(modifier=mod.name, index=0)
    except Exception:
        pass
    return mod


def remove_modifier_if_present(obj, mod_name):
    mod = obj.modifiers.get(mod_name)
    if mod is not None:
        obj.modifiers.remove(mod)


def set_hidden(parts, names, hidden=True):
    for name in names:
        if name in parts:
            parts[name]["obj"].hide_render = hidden


def compute_assembly_bounds(parts):
    """Compute world-space min/max bounds across all imported parts (meters)."""
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for info in parts.values():
        obj = info["obj"]
        for corner in obj.bound_box:
            w = obj.matrix_world @ Vector(corner)
            mins.x = min(mins.x, w.x)
            mins.y = min(mins.y, w.y)
            mins.z = min(mins.z, w.z)
            maxs.x = max(maxs.x, w.x)
            maxs.y = max(maxs.y, w.y)
            maxs.z = max(maxs.z, w.z)
    return mins, maxs


# ---------------------------------------------------------------------------
# Main Render Pipeline (All 5 Required Studio Views)
# ---------------------------------------------------------------------------

def main():
    views_to_render, samples = parse_cli_args()
    clear_scene()

    entries = load_manifest(MANIFEST_PATH)
    parts = import_cad_parts(entries)
    cam, floor, lights = setup_studio(samples=samples)

    bpy.context.view_layer.update()
    bmin, bmax = compute_assembly_bounds(parts)
    bcenter = (bmin + bmax) * 0.5
    print(f"Assembly bounds (m): min={tuple(round(v, 4) for v in bmin)}, max={tuple(round(v, 4) for v in bmax)}")

    # Save pristine original locations for restoring after exploded view
    orig_locs = {name: info["obj"].location.copy() for name, info in parts.items()}

    # -----------------------------------------------------------------------
    # VIEW 1: 01_hero_assembled.png (front-right 3/4 view)
    # -----------------------------------------------------------------------
    if 1 in views_to_render:
        aim_camera(
            cam,
            loc=(0.66, 0.76, 0.44),
            target=(0.005, 0.008, bcenter.z - 0.014),
            lens=50.0,
        )
        render_view("01_hero_assembled.png")

    # -----------------------------------------------------------------------
    # VIEW 2: 02_rear_electronics_open.png
    # Rear view with 14_Electronics_Bay_Lid hidden showing batteries & PCBs
    # -----------------------------------------------------------------------
    if 2 in views_to_render:
        set_hidden(parts, ["14_Electronics_Bay_Lid"], hidden=True)
        lights["rear_bay_fill"].hide_render = False

        aim_camera(
            cam,
            loc=(0.14, -0.44, 0.185),
            target=(0.00, -0.095, 0.138),
            lens=50.0,
        )
        render_view("02_rear_electronics_open.png")

        lights["rear_bay_fill"].hide_render = True
        set_hidden(parts, ["14_Electronics_Bay_Lid"], hidden=False)

    # -----------------------------------------------------------------------
    # VIEW 3: 03_drivetrain_closeup.png
    # +X side close-up with 10_Motor_Pod_Cover hidden showing 4:1 involute
    # gears, N20 bracket, Hall sensor, and 6 magnets
    # -----------------------------------------------------------------------
    if 3 in views_to_render:
        set_hidden(parts, ["10_Motor_Pod_Cover"], hidden=True)
        lights["side_drive_fill"].hide_render = False

        aim_camera(
            cam,
            loc=(0.275, 0.115, 0.168),
            target=(0.056, -0.044, 0.142),
            lens=50.0,
        )
        render_view("03_drivetrain_closeup.png")

        lights["side_drive_fill"].hide_render = True
        set_hidden(parts, ["10_Motor_Pod_Cover"], hidden=False)

    # -----------------------------------------------------------------------
    # VIEW 4: 04_cutaway_cross_section.png
    # X < 0 centerline boolean cutaway showing steep 39-deg chute, bowl
    # clearance, TPU star valve, internal ballast cavity, & hopper/desiccant
    # -----------------------------------------------------------------------
    if 4 in views_to_render:
        col_cut = get_or_create_collection("98_Cutaway")
        # Slight -0.00015 m offset avoids exact coplanar Z-fighting on X=0 symmetry faces
        cutter_main = make_cutter_box(
            "Section_Cutter_Main", (0.60, 0.90, 0.90), (-0.30015, 0.0, 0.25), col_cut
        )
        # Slightly recessed cut on TPU star valve & shaft so full 6-vane profile pops cleanly
        cutter_rotor = make_cutter_box(
            "Section_Cutter_Rotor", (0.60, 0.90, 0.90), (-0.305, 0.0, 0.25), col_cut
        )

        # Hide purely -X parts that would otherwise float in front of the cutaway plane
        cutaway_hide = [
            "04_Rotor_Access_Cap",
            "Ref_Bearing_608ZZ_Left",
            "Ref_Battery_Holder_2x18650",
            "Ref_Cell_18650_1",
            "Ref_Cell_18650_2",
            "Ref_BMS_USBC_Board",
        ]
        set_hidden(parts, cutaway_hide, hidden=True)

        cut_main_targets = [
            "01_Base_AntMoat",
            "02_Base_Ballast_Plug",
            "Ref_AntMoat_Water",
            "Ref_Stainless_Bowl",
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

        lights["cutaway_fill"].hide_render = False
        aim_camera(
            cam,
            loc=(-0.92, 0.14, 0.220),
            target=(0.00, 0.008, bcenter.z - 0.005),
            lens=52.0,
        )
        render_view("04_cutaway_cross_section.png")

        # Clean up cutaway modifiers and restore hidden parts
        lights["cutaway_fill"].hide_render = True
        for name in cut_main_targets + cut_rotor_targets:
            if name in parts:
                remove_modifier_if_present(parts[name]["obj"], "SectionCut")
        set_hidden(parts, cutaway_hide, hidden=False)

    # -----------------------------------------------------------------------
    # VIEW 5: 05_exploded_assembly.png
    # All modular printable parts cleanly separated, including -X rotor cap
    # + TPU rotor pulled out to -X
    # -----------------------------------------------------------------------
    if 5 in views_to_render:
        explode_offsets = {
            # Base & ballast downward
            "01_Base_AntMoat": (0.0, 0.0, -0.060),
            "Ref_AntMoat_Water": (0.0, 0.0, -0.060),
            "02_Base_Ballast_Plug": (0.0, 0.0, -0.100),
            # Bowl & anti-paw flap forward
            "Ref_Stainless_Bowl": (0.0, 0.115, -0.015),
            "06_PETG_AntiPaw_Flap": (0.0, 0.055, -0.012),
            # Pedestal & valve body stays at origin (0, 0, 0)
            "03_Main_Pedestal_Valve_Body": (0.0, 0.0, 0.0),
            # -X rotor access stack pulled clearly to -X
            "Ref_Shaft_8mm_D": (-0.045, 0.0, 0.0),
            "05_TPU_Rotary_Star_Valve": (-0.115, 0.0, 0.0),
            "Ref_Bearing_608ZZ_Left": (-0.165, 0.0, 0.0),
            "04_Rotor_Access_Cap": (-0.195, 0.0, 0.0),
            # +X drivetrain stack pulled cleanly to +X
            "Ref_Bearing_608ZZ_Right": (0.025, 0.0, 0.0),
            "11_TPU_Motor_Pod_Gasket": (0.045, 0.0, 0.0),
            "07_Gear_Driven_48T": (0.072, 0.0, 0.0),
            "08_Gear_Pinion_12T": (0.072, 0.0, 0.0),
            "09b_GM16_050_Motor_Mount": (0.112, 0.0, 0.0),
            "Ref_GM16_Shaft": (0.112, 0.0, 0.0),
            "Ref_GM16_Gearbox": (0.112, 0.0, 0.0),
            "Ref_GM16_Can": (0.112, 0.0, 0.0),
            "Ref_Hall_Sensor_PCB": (0.235, 0.0, 0.0),
            "10_Motor_Pod_Cover": (0.235, 0.0, 0.0),
            # Rear electronics bay pulled cleanly to -Y
            "12_Electronics_Bay_Housing": (0.0, -0.055, 0.0),
            "Ref_PG7_Cable_Gland": (0.0, -0.055, 0.0),
            "Ref_Battery_Holder_2x18650": (0.0, -0.095, 0.0),
            "Ref_Cell_18650_1": (0.0, -0.095, 0.0),
            "Ref_Cell_18650_2": (0.0, -0.095, 0.0),
            "Ref_BMS_USBC_Board": (0.0, -0.095, 0.0),
            "Ref_ESP32_MCU": (0.0, -0.095, 0.0),
            "Ref_DS3231_RTC": (0.0, -0.095, 0.0),
            "Ref_DRV8833_Driver": (0.0, -0.095, 0.0),
            "13_TPU_Electronics_Gasket": (0.0, -0.135, 0.0),
            "14_Electronics_Bay_Lid": (0.0, -0.175, 0.0),
            # Modular upper funnel, rain hood, hopper, desiccant, lid rising +Z
            "15_Upper_Funnel_Bayonet": (0.0, 0.0, 0.052),
            "16_Sloped_Rain_Hood": (0.0, 0.050, 0.132),
            "17_TPU_Hopper_Seal": (0.0, 0.0, 0.172),
            "18_Hopper_2L_Clear": (0.0, 0.0, 0.200),
            "21_Desiccant_Basket": (0.0, 0.0, 0.258),
            "19_TPU_Lid_Gasket": (0.0, 0.0, 0.290),
            "20_Hopper_Weatherproof_Lid": (0.0, 0.0, 0.320),
            "20b_Hopper_Lid_Handle": (0.0, 0.0, 0.355),
        }

        for name, info in parts.items():
            if name in explode_offsets:
                info["obj"].location = orig_locs[name] + Vector(explode_offsets[name])
            elif name.startswith("Ref_Index_Magnet_"):
                # Keep all 6 neodymium index magnets seated on the 48T driven gear
                info["obj"].location = orig_locs[name] + Vector((0.072, 0.0, 0.0))

        floor.location.z = -0.115
        aim_camera(
            cam,
            loc=(-1.04, 1.24, 0.64),
            target=(-0.01, 0.01, 0.305),
            lens=46.0,
        )
        render_view("05_exploded_assembly.png")

        # Restore assembled positions
        for name, loc in orig_locs.items():
            parts[name]["obj"].location = loc
        floor.location.z = -0.0004

    print("ALL REQUESTED RENDERS COMPLETE!")


if __name__ == "__main__":
    main()
