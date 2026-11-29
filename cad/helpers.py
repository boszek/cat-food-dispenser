"""
Geometry helpers for build123d B-Rep CAD:
  - Exact mathematical 20-deg involute spur gear tooth profiles (FDM backlash-adjusted)
  - Keyed D-shaft & D-bore profiles (positive torque transmission)
  - Part metadata helper (label + color)
"""

import math
from build123d import (
    Align,
    Axis,
    Color,
    Cylinder,
    Location,
    Part,
    Plane,
    Polygon,
    Polyline,
    Sketch,
    Vector,
    Wire,
    extrude,
    make_face,
)


def tag_part(shape, label: str, rgba: tuple[float, float, float, float]):
    """Attach CAD assembly name and RGBA color to a build123d Shape/Part/Compound."""
    shape.label = label
    shape.color = Color(*rgba)
    return shape


# Consistent material color palette (RGBA 0..1)
COLORS = {
    "asa_charcoal": (0.14, 0.16, 0.19, 1.0),
    "asa_slate": (0.26, 0.30, 0.35, 1.0),
    "petg_light": (0.78, 0.81, 0.84, 1.0),
    "gear_teal": (0.06, 0.52, 0.60, 1.0),
    "tpu_orange": (0.95, 0.34, 0.05, 1.0),
    "clear_pet": (0.85, 0.93, 0.98, 0.35),
    "steel": (0.75, 0.78, 0.81, 1.0),
    "brass": (0.82, 0.62, 0.20, 1.0),
    "pcb_blue": (0.06, 0.24, 0.58, 1.0),
    "pcb_red": (0.68, 0.10, 0.12, 1.0),
    "pcb_green": (0.08, 0.45, 0.22, 1.0),
    "cell_blue": (0.12, 0.48, 0.86, 1.0),
    "black": (0.10, 0.10, 0.12, 1.0),
    "water": (0.12, 0.68, 0.88, 0.55),
}


def make_d_shaft_face(diameter: float, flat_depth: float, segments: int = 32):
    """Create a 2D XY Face of a circular D-shaft (flat on +Y side)."""
    r = diameter / 2.0
    y_flat = r - flat_depth
    # Angle where circle intersects y = y_flat
    a_flat = math.asin(max(-1.0, min(1.0, y_flat / r)))
    # Arc goes from a_flat (on +X side) -> bottom -> pi - a_flat (on -X side)
    # Wait: positive Y is top, so arc goes clockwise or CCW around bottom:
    # CCW from (pi - a_flat) through pi, 3*pi/2, 2*pi to (2*pi + a_flat)
    a_start = math.pi - a_flat
    a_end = 2.0 * math.pi + a_flat
    pts = []
    for i in range(segments + 1):
        a = a_start + (a_end - a_start) * i / segments
        pts.append((r * math.cos(a), r * math.sin(a)))
    pts.append(pts[0])
    return make_face(Wire.make_polygon(pts))


def make_d_shaft_solid(diameter: float, flat_depth: float, length: float):
    """Extrude a D-shaft centered in Z from -length/2 to +length/2."""
    face = make_d_shaft_face(diameter, flat_depth)
    return extrude(face, amount=length / 2.0, both=True)


def make_involute_spur_gear(
    teeth: int,
    module: float,
    thickness: float,
    pressure_angle_deg: float = 20.0,
    backlash: float = 0.15,
    bore_d: float = 8.0,
    bore_flat: float = 0.0,
    involute_steps: int = 6,
) -> Part:
    """
    Generate a true mathematical 20-deg involute spur gear solid centered on Z=0
    (spanning Z = -thickness/2 .. +thickness/2), with optional D-bore.
    """
    alpha = math.radians(pressure_angle_deg)
    pitch_r = module * teeth / 2.0
    base_r = pitch_r * math.cos(alpha)
    addendum = module * 0.95
    dedendum = module * 1.25
    tip_r = pitch_r + addendum
    root_r = max(bore_d / 2.0 + 1.4, pitch_r - dedendum)

    # Half angular tooth thickness at pitch circle (reduced by backlash)
    pitch_tooth_angle = (math.pi / (2.0 * teeth)) - (backlash / (2.0 * pitch_r))
    # Involute function inv(alpha) = tan(alpha) - alpha
    inv_alpha = math.tan(alpha) - alpha
    half_base_angle = pitch_tooth_angle + inv_alpha

    # Parameter t_max where involute radius equals tip_r: r(t) = base_r * sqrt(1 + t^2)
    t_max = math.sqrt(max(0.0, (tip_r / base_r) ** 2 - 1.0))
    t_min = math.sqrt(max(0.0, (max(root_r, base_r) / base_r) ** 2 - 1.0))

    # Build one tooth symmetric around angle = 0
    right_flank = []
    left_flank = []
    for k in range(involute_steps + 1):
        t = t_min + (t_max - t_min) * k / involute_steps
        r = base_r * math.sqrt(1.0 + t * t)
        phi = t - math.atan(t)  # involute polar angle
        # Right flank (negative angle side of tooth)
        ang_r = -(half_base_angle - phi)
        right_flank.append((r * math.cos(ang_r), r * math.sin(ang_r)))
        # Left flank (positive angle side of tooth)
        ang_l = +(half_base_angle - phi)
        left_flank.append((r * math.cos(ang_l), r * math.sin(ang_l)))

    # Add root point if root_r < base_r
    if root_r < base_r:
        ang_root_r = -half_base_angle
        ang_root_l = +half_base_angle
        right_flank.insert(0, (root_r * math.cos(ang_root_r), root_r * math.sin(ang_root_r)))
        left_flank.insert(0, (root_r * math.cos(ang_root_l), root_r * math.sin(ang_root_l)))

    # Assemble single tooth contour from right root -> right tip -> left tip -> left root
    tooth_pts = right_flank + list(reversed(left_flank))

    # Rotate around full circle to build closed gear polygon
    all_pts = []
    step_ang = 2.0 * math.pi / teeth
    for i in range(teeth):
        a = i * step_ang
        ca, sa = math.cos(a), math.sin(a)
        for x, y in tooth_pts:
            all_pts.append((x * ca - y * sa, x * sa + y * ca))
    all_pts.append(all_pts[0])

    gear_face = make_face(Wire.make_polygon(all_pts))
    gear = extrude(gear_face, amount=thickness / 2.0, both=True)

    # Subtract bore (D-bore or round bore)
    if bore_d > 0:
        if bore_flat > 0:
            cutter = make_d_shaft_solid(bore_d, bore_flat, thickness + 2.0)
        else:
            cutter = Cylinder(radius=bore_d / 2.0, height=thickness + 2.0)
        gear = gear - cutter

    return gear
