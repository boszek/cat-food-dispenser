"""
Sub-assembly 03 & 04:
  - Main Pedestal & Rotary Valve Housing (clears bowl rim by 4 mm, open -X service face,
    +X 608ZZ bearing seat, steep 39-deg anti-clog chute 21 mm above bowl rim,
    internal anti-paw baffle, 4x M4 base flange, 4x M3 funnel flange,
    motor/Hall mounting bosses, and Ø10 mm internal wire pass-through to electronics bay)
  - Removable -X Rotor Access Cap (with integrated 608ZZ bearing pocket + 4x M3 bolts)
  - TPU Cap O-Ring Seal & TPU Hinged Anti-Paw Flap
  - 6-Vane Flexible TPU 95A Rotary Star Valve (keyed 8 mm D-bore — zero slipping!)
  - Reference hardware: 8 mm Stainless D-Shaft + 2x 608ZZ Ball Bearings
"""

import math
from build123d import (
    Align,
    Axis,
    Box,
    Cylinder,
    Location,
    Rotation,
    Wire,
    extrude,
    make_face,
)
from . import params as P
from .helpers import COLORS, make_d_shaft_solid, tag_part


def _extrude_yz_polygon(pts_yz: list[tuple[float, float]], x_min: float, x_max: float):
    """Extrude a closed 2D (y, z) polygon along +X from x_min to x_max."""
    pts_3d = [(x_min, y, z) for (y, z) in pts_yz]
    if pts_3d[0] != pts_3d[-1]:
        pts_3d.append(pts_3d[0])
    face = make_face(Wire.make_polygon(pts_3d))
    return extrude(face, amount=x_max - x_min, dir=(1, 0, 0))


def build_body_and_valve():
    printable = {}
    reference = {}

    # -----------------------------------------------------------------------
    # 1. MAIN PEDESTAL + ROTARY VALVE CHAMBER + STEEP 39-DEG CHUTE
    # -----------------------------------------------------------------------
    # Base mounting flange (Z = 34 .. 40 mm, X = -52..+52, Y = -82..-26 -> 4 mm behind bowl!)
    base_flange = Location((0, (P.PEDESTAL_Y_REAR + P.PEDESTAL_Y_FRONT) / 2.0, P.PEDESTAL_Z_BASE)) * Box(
        104.0,
        P.PEDESTAL_Y_FRONT - P.PEDESTAL_Y_REAR,
        6.0,
        align=(Align.CENTER, Align.CENTER, Align.MIN),
    )

    # Lower pedestal column (Z = 34 .. 152 mm, stays strictly Y = -82 .. -26 mm!)
    pedestal = Location((0, (P.PEDESTAL_Y_REAR + P.PEDESTAL_Y_FRONT) / 2.0, P.PEDESTAL_Z_BASE)) * Box(
        P.HOUSING_W,
        P.PEDESTAL_Y_FRONT - P.PEDESTAL_Y_REAR,
        P.VALVE_Z - P.PEDESTAL_Z_BASE,
        align=(Align.CENTER, Align.CENTER, Align.MIN),
    )

    # Horizontal cylindrical valve housing barrel (X = -40..+40, center (Y=-42, Z=152), R_out=40)
    # Note: extends Y = -82 .. -2 mm (safely above bowl rim Z=54 mm since Z_min=112 mm!)
    valve_barrel = (
        Location((0, P.VALVE_Y, P.VALVE_Z))
        * Rotation(0, 90, 0)
        * Cylinder(radius=P.VALVE_R_OUT, height=P.HOUSING_W)
    )

    # Upper square transition collar & funnel mating flange (Z = 152 .. 194 mm)
    upper_block = Location((0, P.VALVE_Y, P.VALVE_Z)) * Box(
        P.HOUSING_W,
        P.VALVE_R_OUT * 2.0,
        P.HOUSING_Z_TOP - P.VALVE_Z,
        align=(Align.CENTER, Align.CENTER, Align.MIN),
    )
    top_flange = Location((0, P.VALVE_Y, P.HOUSING_Z_TOP - 6.0)) * Box(
        P.HOUSING_W, P.VALVE_R_OUT * 2.0, 6.0,
        align=(Align.CENTER, Align.CENTER, Align.MIN),
    )

    # 4 corner mounting ears on -X face (for Rotor Access Cap bolts at VALVE_Y+-30, VALVE_Z+-30)
    # Kept strictly within Y >= -78 mm (4 mm clear of rear Electronics Bay!)
    cap_ears = None
    for sy in (-1, 1):
        for sz in (-1, 1):
            ear = (
                Location((-P.HOUSING_W / 2.0, P.VALVE_Y + sy * P.CAP_BOLT_OFFSET, P.VALVE_Z + sz * P.CAP_BOLT_OFFSET))
                * Rotation(0, 90, 0)
                * Cylinder(radius=6.0, height=12.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
            )
            cap_ears = ear if cap_ears is None else (cap_ears + ear)

    # Steep 38.8-degree projecting anti-paw kibble chute shell
    # Both inner floor and outer underside follow exact slope m = tan(CHUTE_ANGLE_DEG) = 45/56,
    # passing through (CHUTE_OUT_Y=20, CHUTE_OUT_Z=75) inner and (20, 71) outer -> 17 mm clear above bowl rim (54)!
    chute_m = (P.CHUTE_IN_Z - P.CHUTE_OUT_Z) / (P.CHUTE_OUT_Y - P.CHUTE_IN_Y)

    def _z_in_floor(y: float) -> float:
        return P.CHUTE_OUT_Z + chute_m * (P.CHUTE_OUT_Y - y)

    def _z_in_ceil(y: float) -> float:
        return (P.CHUTE_OUT_Z + P.CHUTE_INNER_H) + chute_m * (P.CHUTE_OUT_Y - y)

    chute_outer_yz = [
        (P.CHUTE_IN_Y - 12.0, min(P.VALVE_Z - 4.0, _z_in_ceil(P.CHUTE_IN_Y - 12.0) + P.CHUTE_WALL_T)),
        (P.CHUTE_IN_Y + 16.0, _z_in_ceil(P.CHUTE_IN_Y + 16.0) + P.CHUTE_WALL_T),
        (P.CHUTE_OUT_Y, _z_in_ceil(P.CHUTE_OUT_Y) + P.CHUTE_WALL_T),
        (P.CHUTE_OUT_Y, _z_in_floor(P.CHUTE_OUT_Y) - P.CHUTE_WALL_T),
        (P.CHUTE_IN_Y - 12.0, _z_in_floor(P.CHUTE_IN_Y - 12.0) - P.CHUTE_WALL_T),
    ]
    chute_outer = _extrude_yz_polygon(
        chute_outer_yz,
        -(P.CHUTE_INNER_W / 2.0 + P.CHUTE_WALL_T),
        +(P.CHUTE_INNER_W / 2.0 + P.CHUTE_WALL_T),
    )

    # +X weatherproof motor-pod sealing backing plate (X = 31.5..40.0, Y = -81.5..-2.0, Z = 88.0..190.0)
    # Gives 11_TPU_Motor_Pod_Gasket 100% continuous perimeter backing (strictly outside valve_cav X<=30
    # and chute_outer X<=28, and 34 mm above bowl rim Z=54!).
    pod_backing = Location((P.HOUSING_W / 2.0 - 8.5, (P.POD_Y_MIN + P.POD_Y_MAX) / 2.0, P.POD_Z_MIN)) * Box(
        8.5,
        P.POD_Y_MAX - P.POD_Y_MIN,
        P.POD_Z_MAX - P.POD_Z_MIN,
        align=(Align.MIN, Align.CENTER, Align.MIN),
    )

    # Combine all positive structural bodies
    body = base_flange + pedestal + valve_barrel + upper_block + top_flange + cap_ears + chute_outer + pod_backing

    # --- SUBTRACT INTERNAL CAVITIES & PRECISION FEATURES ---

    # A) Main rotary valve chamber bore (COMPLETELY OPEN through -X face for easy rotor removal!)
    # Runs from X = -41 mm all the way to X = +30 mm (leaves 10 mm solid +X drive wall!)
    valve_cav = (
        Location((-5.5, P.VALVE_Y, P.VALVE_Z))
        * Rotation(0, 90, 0)
        * Cylinder(radius=P.VALVE_R_IN, height=71.0)  # X: -41 .. +30 mm
    )
    # Rabbeted alignment shoulder on -X face (R = 36.2 mm, 3 mm deep: X = -40.5 .. -37 mm)
    cap_rabbet = (
        Location((-38.75, P.VALVE_Y, P.VALVE_Z))
        * Rotation(0, 90, 0)
        * Cylinder(radius=P.VALVE_R_IN + 2.2, height=3.5)
    )
    body = body - valve_cav - cap_rabbet

    # B) +X Drive Wall: precision 608ZZ bearing pocket (X = +33 .. +40.5 mm) + Ø12 mm shaft clearance
    bearing_pocket_r = (
        Location((P.HOUSING_W / 2.0 - P.BEARING_W, P.VALVE_Y, P.VALVE_Z))
        * Rotation(0, 90, 0)
        * Cylinder(radius=P.BEARING_SEAT_D / 2.0, height=P.BEARING_W + 1.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
    )
    shaft_pass_r = (
        Location((28.0, P.VALVE_Y, P.VALVE_Z))
        * Rotation(0, 90, 0)
        * Cylinder(radius=6.0, height=14.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
    )
    body = body - bearing_pocket_r - shaft_pass_r

    # C) Upper feed throat (connects funnel bottom Z=194 smoothly into valve top Z=182)
    throat = Location((0, P.VALVE_Y, P.VALVE_Z + 22.0)) * Box(
        54.0, 42.0, 32.0,
        align=(Align.CENTER, Align.CENTER, Align.MIN),
    )
    body = body - throat

    # D) Steep 38.8-degree internal chute channel (exact CHUTE_ANGLE_DEG slope from valve to exit!)
    chute_inner_yz = [
        (P.CHUTE_IN_Y - 10.0, P.VALVE_Z - 4.0),
        (P.CHUTE_IN_Y + 16.0, _z_in_ceil(P.CHUTE_IN_Y + 16.0)),
        (P.CHUTE_OUT_Y + 2.0, _z_in_ceil(P.CHUTE_OUT_Y + 2.0)),
        (P.CHUTE_OUT_Y + 2.0, _z_in_floor(P.CHUTE_OUT_Y + 2.0)),
        (P.CHUTE_IN_Y - 10.0, _z_in_floor(P.CHUTE_IN_Y - 10.0)),
    ]
    chute_inner = _extrude_yz_polygon(chute_inner_yz, -P.CHUTE_INNER_W / 2.0, +P.CHUTE_INNER_W / 2.0)
    body = body - chute_inner

    # Add internal upper anti-paw baffle fused cleanly into the chute ceiling (zero gap!)
    # Hangs 8 mm below ceiling, leaving ~18 mm vertical kibble passage above the sloped floor.
    baf_y0 = P.CHUTE_OUT_Y - 22.0
    baf_y1 = P.CHUTE_OUT_Y - 17.0
    baffle_yz = [
        (baf_y0, _z_in_ceil(baf_y0) + 2.2),
        (baf_y1, _z_in_ceil(baf_y1) + 2.2),
        (baf_y1, _z_in_ceil(baf_y1) - 8.0),
        (baf_y0, _z_in_ceil(baf_y0) - 8.0),
    ]
    body = body + _extrude_yz_polygon(baffle_yz, -P.CHUTE_INNER_W / 2.0 - 1.0, +P.CHUTE_INNER_W / 2.0 + 1.0)

    # Flap hinge pin holes (Ø3.4 mm) near top of chute exit for TPU anti-paw flap
    flap_pin_y = P.CHUTE_OUT_Y - 5.0
    flap_pin_z = P.CHUTE_OUT_Z + P.CHUTE_INNER_H - 3.5
    flap_pin_hole = (
        Location((0, flap_pin_y, flap_pin_z))
        * Rotation(0, 90, 0)
        * Cylinder(radius=1.8, height=P.CHUTE_INNER_W + 6.0)
    )
    body = body - flap_pin_hole

    # E) All M3 / M4 fastener holes
    # 1. Base M4 through-holes (matches Base Island M4 inserts!)
    for bx in P.BASE_BOLT_XS:
        for by in P.BASE_BOLT_YS:
            h = Location((bx, by, P.PEDESTAL_Z_BASE - 1.0)) * Cylinder(
                radius=P.M4_CLEAR / 2.0, height=10.0,
                align=(Align.CENTER, Align.CENTER, Align.MIN),
            )
            body = body - h

    # 2. Top flange 4x M3 heat-set inserts (for Upper Funnel!)
    for sx in (-1, 1):
        for sy in (-1, 1):
            h = Location((sx * P.FUNNEL_BOLT_OFFSET, P.VALVE_Y + sy * P.FUNNEL_BOLT_OFFSET, P.HOUSING_Z_TOP - 8.0)) * Cylinder(
                radius=P.M3_INSERT / 2.0, height=9.0,
                align=(Align.CENTER, Align.CENTER, Align.MIN),
            )
            body = body - h

    # 3. -X Rotor Access Cap 4x M3 heat-set inserts
    for sy in (-1, 1):
        for sz in (-1, 1):
            h = (
                Location((-P.HOUSING_W / 2.0 - 0.5, P.VALVE_Y + sy * P.CAP_BOLT_OFFSET, P.VALVE_Z + sz * P.CAP_BOLT_OFFSET))
                * Rotation(0, 90, 0)
                * Cylinder(radius=P.M3_INSERT / 2.0, height=8.5, align=(Align.CENTER, Align.CENTER, Align.MIN))
            )
            body = body - h

    # 4. +X N20 Motor Bracket 2x M3 heat-set inserts (below pinion, clear of wire conduit!)
    for by in (-61.0, -51.0):
        h = (
            Location((P.HOUSING_W / 2.0 - 7.5, by, 105.0))
            * Rotation(0, 90, 0)
            * Cylinder(radius=P.M3_INSERT / 2.0, height=8.5, align=(Align.CENTER, Align.CENTER, Align.MIN))
        )
        body = body - h

    # 5. +X Motor Pod Cover 4x M3 heat-set inserts (all 4 corners seated in solid +X backing plate!)
    pod_bolt_coords = [
        (P.POD_Y_MIN + 3.0, P.POD_Z_MIN + 3.5),
        (P.POD_Y_MIN + 3.0, P.POD_Z_MAX - 3.5),
        (P.POD_Y_MAX - 3.5, P.POD_Z_MAX - 3.5),
        (P.POD_Y_MAX - 3.5, P.POD_Z_MIN + 3.5),
    ]
    for by, bz in pod_bolt_coords:
        h = (
            Location((P.HOUSING_W / 2.0 - 7.5, by, bz))
            * Rotation(0, 90, 0)
            * Cylinder(radius=P.M3_INSERT / 2.0, height=8.5, align=(Align.CENTER, Align.CENTER, Align.MIN))
        )
        body = body - h

    # 6. Rear Electronics Bay 4x M3 heat-set inserts on Y = PEDESTAL_Y_REAR (-82 mm)
    for sx in (-1, 1):
        for bz in (92.0, 180.0):
            h = (
                Location((sx * 32.0, P.PEDESTAL_Y_REAR - 0.5, bz))
                * Rotation(-90, 0, 0)
                * Cylinder(radius=P.M3_INSERT / 2.0, height=8.5, align=(Align.CENTER, Align.CENTER, Align.MIN))
            )
            body = body - h

    # 7. Internal Ø10 mm wire conduit routing from +X Motor Pod straight into rear Electronics Bay!
    # Enters +X wall at (X=+40, Y=-71, Z=124) -> turns -Y through rear wall at (X=+33, Y=-82, Z=124)
    wire_x = (
        Location((28.0, -71.0, 124.0))
        * Rotation(0, 90, 0)
        * Cylinder(radius=5.0, height=14.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
    )
    wire_y = (
        Location((33.0, -83.0, 124.0))
        * Rotation(-90, 0, 0)
        * Cylinder(radius=5.0, height=17.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
    )
    body = body - wire_x - wire_y

    printable["03_Main_Pedestal_Valve_Body"] = tag_part(
        body, "03_Main_Pedestal_Valve_Body", COLORS["petg_light"]
    )

    # -----------------------------------------------------------------------
    # 2. REMOVABLE -X ROTOR ACCESS CAP (with 608ZZ bearing seat & 4x M3 bolts)
    # -----------------------------------------------------------------------
    cap_disc = (
        Location((P.CAP_X_FACE - P.CAP_T, P.VALVE_Y, P.VALVE_Z))
        * Rotation(0, 90, 0)
        * Cylinder(radius=P.VALVE_R_OUT, height=P.CAP_T, align=(Align.CENTER, Align.CENTER, Align.MIN))
    )
    # Alignment pilot boss that seats into -X rabbet (R = 36.0 mm -> 0.2 mm slip fit!)
    cap_pilot = (
        Location((P.CAP_X_FACE, P.VALVE_Y, P.VALVE_Z))
        * Rotation(0, 90, 0)
        * Cylinder(radius=P.VALVE_R_IN + 2.0, height=2.6, align=(Align.CENTER, Align.CENTER, Align.MIN))
    )
    # Inner plug face flush with valve chamber wall (X = -30.2 mm)
    cap_plug = (
        Location((P.CAP_X_FACE, P.VALVE_Y, P.VALVE_Z))
        * Rotation(0, 90, 0)
        * Cylinder(radius=P.VALVE_R_IN - P.FIT_SLIP, height=9.6, align=(Align.CENTER, Align.CENTER, Align.MIN))
    )
    cap = cap_disc + cap_pilot + cap_plug

    for sy in (-1, 1):
        for sz in (-1, 1):
            ear = (
                Location((P.CAP_X_FACE - P.CAP_T, P.VALVE_Y + sy * P.CAP_BOLT_OFFSET, P.VALVE_Z + sz * P.CAP_BOLT_OFFSET))
                * Rotation(0, 90, 0)
                * Cylinder(radius=6.0, height=P.CAP_T, align=(Align.CENTER, Align.CENTER, Align.MIN))
            )
            bolt = (
                Location((P.CAP_X_FACE - P.CAP_T - 1.0, P.VALVE_Y + sy * P.CAP_BOLT_OFFSET, P.VALVE_Z + sz * P.CAP_BOLT_OFFSET))
                * Rotation(0, 90, 0)
                * Cylinder(radius=P.M3_CLEAR / 2.0, height=P.CAP_T + 2.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
            )
            cap = (cap + ear) - bolt

    # Precision 608ZZ bearing pocket on inside of cap (X = -45 .. -37.5 mm, leaves 5 mm outer wall!)
    cap_bearing_seat = (
        Location((-45.0, P.VALVE_Y, P.VALVE_Z))
        * Rotation(0, 90, 0)
        * Cylinder(radius=P.BEARING_SEAT_D / 2.0, height=P.BEARING_W + 0.5, align=(Align.CENTER, Align.CENTER, Align.MIN))
    )
    # Shaft clearance bore through cap inner plug (X = -38 .. -29 mm)
    cap_shaft_clr = (
        Location((-38.5, P.VALVE_Y, P.VALVE_Z))
        * Rotation(0, 90, 0)
        * Cylinder(radius=6.0, height=10.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
    )
    cap = cap - cap_bearing_seat - cap_shaft_clr
    printable["04_Rotor_Access_Cap"] = tag_part(cap, "04_Rotor_Access_Cap", COLORS["asa_charcoal"])

    # -----------------------------------------------------------------------
    # 3. TPU 95A 6-VANE ROTARY STAR VALVE (Keyed 8 mm D-Bore — Zero Slipping!)
    # -----------------------------------------------------------------------
    pts_yz = []
    step = 2.0 * math.pi / P.ROTOR_VANES
    r_hub = P.ROTOR_HUB_R
    r_tip = P.ROTOR_TIP_R
    r_mid = (r_hub + r_tip) * 0.56
    for i in range(P.ROTOR_VANES):
        a0 = i * step
        # Hub arc
        for s in range(4):
            a = a0 + step * (0.08 + 0.16 * s / 3.0)
            pts_yz.append((r_hub * math.cos(a), r_hub * math.sin(a)))
        # Curved flexible wiper vane
        a_r1 = a0 + step * 0.28
        a_m1 = a0 + step * 0.30
        a_t1 = a0 + step * 0.37
        a_t2 = a0 + step * 0.44
        a_m2 = a0 + step * 0.38
        a_r2 = a0 + step * 0.40
        pts_yz.append((r_hub * math.cos(a_r1), r_hub * math.sin(a_r1)))
        pts_yz.append((r_mid * math.cos(a_m1), r_mid * math.sin(a_m1)))
        pts_yz.append((r_tip * math.cos(a_t1), r_tip * math.sin(a_t1)))
        pts_yz.append((r_tip * math.cos(a_t2), r_tip * math.sin(a_t2)))
        pts_yz.append((r_mid * math.cos(a_m2), r_mid * math.sin(a_m2)))
        pts_yz.append((r_hub * math.cos(a_r2), r_hub * math.sin(a_r2)))

    # Extrude centered on X=0, then subtract keyed 8.2 mm D-bore!
    rotor_pts_3d = [(-P.ROTOR_LEN_X / 2.0, P.VALVE_Y + y, P.VALVE_Z + z) for (y, z) in pts_yz]
    rotor_pts_3d.append(rotor_pts_3d[0])
    rotor = extrude(make_face(Wire.make_polygon(rotor_pts_3d)), amount=P.ROTOR_LEN_X, dir=(1, 0, 0))

    d_bore = (
        Location((0, P.VALVE_Y, P.VALVE_Z))
        * Rotation(0, 90, 0)
        * make_d_shaft_solid(P.SHAFT_D + P.FIT_SLIP, P.SHAFT_FLAT_DEPTH, P.ROTOR_LEN_X + 4.0)
    )
    rotor = rotor - d_bore
    printable["05_TPU_Rotary_Star_Valve"] = tag_part(rotor, "05_TPU_Rotary_Star_Valve", COLORS["tpu_orange"])

    # -----------------------------------------------------------------------
    # 4. TPU HINGED ANTI-PAW FLAP (tucked cleanly inside chute exit)
    # -----------------------------------------------------------------------
    flap_w = P.CHUTE_INNER_W - 2.4  # 45.6 mm (1.2 mm side clearance)
    flap_h = 17.5                   # Bottom at Z=81.5 mm -> 1.3 mm clear above sloped chute floor!
    flap = Location((0, flap_pin_y, flap_pin_z - flap_h / 2.0 + 1.5)) * Box(
        flap_w, 2.5, flap_h,
        align=(Align.CENTER, Align.CENTER, Align.CENTER),
    )
    # Integral hinge pins extending into chute side walls
    flap_pins = (
        Location((0, flap_pin_y, flap_pin_z))
        * Rotation(0, 90, 0)
        * Cylinder(radius=1.5, height=P.CHUTE_INNER_W + 4.0)
    )
    flap = flap + flap_pins
    printable["06_TPU_AntiPaw_Flap"] = tag_part(flap, "06_TPU_AntiPaw_Flap", COLORS["tpu_orange"])

    # -----------------------------------------------------------------------
    # 5. REFERENCE HARDWARE: 8 mm D-SHAFT + 2x 608ZZ BALL BEARINGS
    # -----------------------------------------------------------------------
    shaft_len = P.SHAFT_X_MAX - P.SHAFT_X_MIN
    shaft_x_mid = (P.SHAFT_X_MIN + P.SHAFT_X_MAX) / 2.0
    shaft = (
        Location((shaft_x_mid, P.VALVE_Y, P.VALVE_Z))
        * Rotation(0, 90, 0)
        * make_d_shaft_solid(P.SHAFT_D, P.SHAFT_FLAT_DEPTH, shaft_len)
    )
    reference["Ref_Shaft_8mm_D"] = tag_part(shaft, "Ref_Shaft_8mm_D", COLORS["steel"])

    for label, bx in [("Ref_Bearing_608ZZ_Left", -44.8), ("Ref_Bearing_608ZZ_Right", P.HOUSING_W / 2.0 - P.BEARING_W + 0.2)]:
        outer = (
            Location((bx, P.VALVE_Y, P.VALVE_Z))
            * Rotation(0, 90, 0)
            * Cylinder(radius=P.BEARING_OD / 2.0, height=P.BEARING_W, align=(Align.CENTER, Align.CENTER, Align.MIN))
        )
        inner = (
            Location((bx - 0.5, P.VALVE_Y, P.VALVE_Z))
            * Rotation(0, 90, 0)
            * Cylinder(radius=P.BEARING_ID / 2.0 + 0.1, height=P.BEARING_W + 1.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
        )
        reference[label] = tag_part(outer - inner, label, COLORS["steel"])

    return printable, reference
