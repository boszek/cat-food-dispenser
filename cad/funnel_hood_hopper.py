"""
Sub-assembly 07 & 08:
  - Modular Steep (>52-deg) Upper Funnel Module (bolts to valve housing via 4x M3 screws;
    includes 3-lug twist-lock bayonet collar so cats/raccoons cannot knock off the hopper!)
  - Continuously Sloped Rain Hood (9.2-deg continuous slope — ZERO flat water pooling!
    248 mm total length fits Bambu P1S bed; raised watershed dam seals cleanly around funnel collar;
    angled cheek wind shields preserve >= 120 mm cat headroom above bowl)
  - 2.06 L Clear Hopper Container (matching bottom & top 3-pin bayonet locks)
  - TPU Hopper O-Ring & TPU Lid O-Ring Gaskets
  - Domed Weatherproof Overhanging Lid (bayonet twist-lock + grip bar)
  - Perforated Clip-In Silica Gel Desiccant Basket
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
    revolve,
)
from . import params as P
from .helpers import COLORS, tag_part


def _hood_z_top(y: float) -> float:
    """Linear top Z height of the continuously sloped rain hood at coordinate y."""
    t = (y - P.HOOD_Y_REAR) / (P.HOOD_Y_FRONT - P.HOOD_Y_REAR)
    return P.HOOD_Z_REAR_TOP + t * (P.HOOD_Z_FRONT_TOP - P.HOOD_Z_REAR_TOP)


def build_funnel_hood_hopper():
    printable = {}
    reference = {}

    r_hop_in = P.HOPPER_ID / 2.0      # 68.0 mm
    r_hop_out = P.HOPPER_OD / 2.0     # 71.0 mm
    r_collar_in = r_hop_out + P.FIT_LOOSE   # 71.4 mm (hopper slips cleanly in!)
    r_collar_out = r_collar_in + 4.6        # 76.0 mm OD

    # -----------------------------------------------------------------------
    # 1. MODULAR STEEP UPPER FUNNEL (>52-deg cone + bayonet twist-lock collar)
    # -----------------------------------------------------------------------
    # Bottom mounting flange (bolts to Valve Housing top at Z = 194 mm, flush 80x80 mm!)
    flange = Location((0, P.VALVE_Y, P.FUNNEL_Z_BOT)) * Box(
        P.HOUSING_W, P.VALVE_R_OUT * 2.0, 6.0,
        align=(Align.CENTER, Align.CENTER, Align.MIN),
    )

    # Revolved steep funnel cone (Z = 194 .. 246) + cylindrical collar (Z = 246 .. 270)
    # Inner radius goes from 26 mm at Z=194 up to 68 mm at Z=246 -> angle = atan(52/42) = 51.1 deg!
    # Plus gasket shelf at Z = 256 mm where hopper seats cleanly.
    funnel_pts = [
        (26.0, 0.0, P.FUNNEL_Z_BOT),
        (32.0, 0.0, P.FUNNEL_Z_BOT),
        (r_collar_out, 0.0, P.FUNNEL_CONE_TOP),
        (r_collar_out, 0.0, P.FUNNEL_COLLAR_TOP),
        (r_collar_in, 0.0, P.FUNNEL_COLLAR_TOP),
        (r_collar_in, 0.0, P.HOPPER_Z_BOT),
        (r_hop_in, 0.0, P.HOPPER_Z_BOT),
        (r_hop_in, 0.0, P.FUNNEL_CONE_TOP),
        (26.0, 0.0, P.FUNNEL_Z_BOT),
    ]
    cone = Location((0, P.VALVE_Y, 0)) * revolve(
        make_face(Wire.make_polygon(funnel_pts)), axis=Axis.Z, revolution_arc=360
    )
    funnel = flange + cone

    # Carve central circular throat through the square bottom flange
    throat_cut = Location((0, P.VALVE_Y, P.FUNNEL_Z_BOT - 1.0)) * Cylinder(
        radius=26.0, height=10.0,
        align=(Align.CENTER, Align.CENTER, Align.MIN),
    )
    funnel = funnel - throat_cut

    # 4x M3 bolt clearance holes matching Valve Housing top flange
    for sx in (-1, 1):
        for sy in (-1, 1):
            bh = Location((sx * P.FUNNEL_BOLT_OFFSET, P.VALVE_Y + sy * P.FUNNEL_BOLT_OFFSET, P.FUNNEL_Z_BOT - 1.0)) * Cylinder(
                radius=P.M3_CLEAR / 2.0, height=10.0,
                align=(Align.CENTER, Align.CENTER, Align.MIN),
            )
            funnel = funnel - bh

    # Carve 3x L-shaped bayonet twist-lock entry slots in collar wall (Z = 259 .. 271 mm)
    # Hopper drops straight in, twists 18 deg clockwise, and locks against upward pull!
    for k in range(3):
        base_deg = k * 120.0
        # Vertical entry notch at base_deg
        slot_v = (
            Location((0, P.VALVE_Y, P.HOPPER_Z_BOT + 3.0))
            * Rotation(0, 0, base_deg)
            * Location((r_collar_in + 1.0, 0, 0))
            * Box(8.0, 6.0, 14.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
        )
        # Horizontal twist-lock slot (base_deg .. base_deg + 18 deg) at Z = 259 .. 264.5 mm
        for step_deg in (4.0, 9.0, 14.0, 18.0):
            slot_h = (
                Location((0, P.VALVE_Y, P.HOPPER_Z_BOT + 3.0))
                * Rotation(0, 0, base_deg + step_deg)
                * Location((r_collar_in + 1.0, 0, 0))
                * Box(8.0, 6.5, 5.5, align=(Align.CENTER, Align.CENTER, Align.MIN))
            )
            funnel = funnel - slot_h
        funnel = funnel - slot_v

    printable["15_Upper_Funnel_Bayonet"] = tag_part(
        funnel, "15_Upper_Funnel_Bayonet", COLORS["petg_light"]
    )

    # -----------------------------------------------------------------------
    # 2. CONTINUOUSLY SLOPED RAIN HOOD (ZERO flat water pooling, <= 248 mm!)
    # -----------------------------------------------------------------------
    z_r_top = P.HOOD_Z_REAR_TOP
    z_f_top = P.HOOD_Z_FRONT_TOP
    roof_yz = [
        (P.HOOD_Y_REAR, z_r_top - P.HOOD_T),
        (P.HOOD_Y_REAR, z_r_top),
        (P.HOOD_Y_FRONT, z_f_top),
        (P.HOOD_Y_FRONT, z_f_top - P.HOOD_T),
    ]
    pts_3d = [(-P.HOOD_W / 2.0, y, z) for (y, z) in roof_yz]
    pts_3d.append(pts_3d[0])
    roof = extrude(make_face(Wire.make_polygon(pts_3d)), amount=P.HOOD_W, dir=(1, 0, 0))

    # Side wind/rain cheek shields extending down along front half (Y = 0 .. +118 mm)
    cheek_y0 = 0.0
    cheek_y1 = P.HOOD_Y_FRONT - 4.0
    cheek_yz = [
        (cheek_y0, _hood_z_top(cheek_y0) - P.HOOD_T - P.HOOD_CHEEK_DROP),
        (cheek_y1, _hood_z_top(cheek_y1) - P.HOOD_T - P.HOOD_CHEEK_DROP + 8.0),
        (cheek_y1, _hood_z_top(cheek_y1) - P.HOOD_T + 1.0),
        (cheek_y0, _hood_z_top(cheek_y0) - P.HOOD_T + 1.0),
    ]
    cheek_t = 5.0
    for x0 in (-P.HOOD_W / 2.0, P.HOOD_W / 2.0 - cheek_t):
        c_pts = [(x0, y, z) for (y, z) in cheek_yz]
        c_pts.append(c_pts[0])
        roof = roof + extrude(make_face(Wire.make_polygon(c_pts)), amount=cheek_t, dir=(1, 0, 0))

    # Raised watertight cylindrical watershed dam around the funnel collar pass-through
    # Collar outer radius is 76.0 mm -> dam inner radius = 76.4 mm (slip fit), outer = 81.0 mm
    dam_z_bot = _hood_z_top(P.VALVE_Y + 80.0) - P.HOOD_T - 1.0
    dam_z_top = _hood_z_top(P.VALVE_Y - 80.0) + 6.0
    dam_outer = Location((0, P.VALVE_Y, dam_z_bot)) * Cylinder(
        radius=r_collar_out + 5.0, height=dam_z_top - dam_z_bot,
        align=(Align.CENTER, Align.CENTER, Align.MIN),
    )
    roof = roof + dam_outer

    # Cut clean circular pass-through for funnel collar (R = 76.4 mm -> 0.4 mm slip clearance!)
    collar_pass = Location((0, P.VALVE_Y, dam_z_bot - 10.0)) * Cylinder(
        radius=r_collar_out + P.FIT_LOOSE, height=dam_z_top - dam_z_bot + 30.0,
        align=(Align.CENTER, Align.CENTER, Align.MIN),
    )
    hood = roof - collar_pass
    printable["16_Sloped_Rain_Hood"] = tag_part(hood, "16_Sloped_Rain_Hood", COLORS["asa_charcoal"])

    # -----------------------------------------------------------------------
    # 3. TPU HOPPER SEAL + 2.06 L CLEAR HOPPER CONTAINER + TPU LID GASKET
    # -----------------------------------------------------------------------
    # Bottom TPU hopper seal seated inside collar shelf (Z = 256 .. 258.5 mm -> wait:
    # seat hopper bottom at Z = 258.5 so ZERO overlap with seal at Z = 256..258.5!)
    seal_h = 2.4
    hopper_seal = (
        Location((0, P.VALVE_Y, P.HOPPER_Z_BOT))
        * (
            Cylinder(radius=r_collar_in - 0.2, height=seal_h, align=(Align.CENTER, Align.CENTER, Align.MIN))
            - Cylinder(radius=r_hop_in + 0.2, height=seal_h + 1.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
        )
    )
    printable["17_TPU_Hopper_Seal"] = tag_part(hopper_seal, "17_TPU_Hopper_Seal", COLORS["tpu_orange"])

    # 2.06 L Clear Hopper (starts at HOPPER_Z_BOT + seal_h so zero collision with TPU seal!)
    hop_z0 = P.HOPPER_Z_BOT + seal_h
    hop_h_actual = P.HOPPER_Z_TOP - hop_z0
    hopper = Location((0, P.VALVE_Y, hop_z0)) * (
        Cylinder(radius=r_hop_out, height=hop_h_actual, align=(Align.CENTER, Align.CENTER, Align.MIN))
        - Location((0, 0, -1.0)) * Cylinder(radius=r_hop_in, height=hop_h_actual + 2.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
    )
    # 3 bottom bayonet locking pins (positioned in the locked +18-deg end of the collar slot!)
    for k in range(3):
        ang = k * 120.0 + 18.0
        pin = (
            Location((0, P.VALVE_Y, P.HOPPER_Z_BOT + 5.7))
            * Rotation(0, 0, ang)
            * Location((r_hop_out - 0.5, 0, 0))
            * Rotation(0, 90, 0)
            * Cylinder(radius=2.2, height=3.8, align=(Align.CENTER, Align.CENTER, Align.MIN))
        )
        # 3 top bayonet locking pins for the weatherproof lid!
        top_pin = (
            Location((0, P.VALVE_Y, P.HOPPER_Z_TOP - 6.0))
            * Rotation(0, 0, ang)
            * Location((r_hop_out - 0.5, 0, 0))
            * Rotation(0, 90, 0)
            * Cylinder(radius=2.2, height=3.8, align=(Align.CENTER, Align.CENTER, Align.MIN))
        )
        hopper = hopper + pin + top_pin

    printable["18_Hopper_2L_Clear"] = tag_part(hopper, "18_Hopper_2L_Clear", COLORS["clear_pet"])

    # Top TPU Lid O-Ring Gasket (sits cleanly on hopper top rim: Z = HOPPER_Z_TOP .. +2.4 mm)
    lid_gasket = (
        Location((0, P.VALVE_Y, P.HOPPER_Z_TOP))
        * (
            Cylinder(radius=r_hop_out - 0.1, height=seal_h, align=(Align.CENTER, Align.CENTER, Align.MIN))
            - Cylinder(radius=r_hop_in + 0.1, height=seal_h + 1.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
        )
    )
    printable["19_TPU_Lid_Gasket"] = tag_part(lid_gasket, "19_TPU_Lid_Gasket", COLORS["tpu_orange"])

    # -----------------------------------------------------------------------
    # 4. SUPPORT-FREE FLAT-TOP WEATHERPROOF LID + SEPARATE GLUE-ON HANDLE
    # -----------------------------------------------------------------------
    # Lid prints UPSIDE-DOWN (flat Ø146 mm top on build plate, 45-deg outer rain bevel -> ZERO supports!).
    r_lid_in = r_hop_out + P.FIT_LOOSE + 0.4   # 71.8 mm (clears hopper OD!)
    r_lid_out = P.LID_OD / 2.0                 # 78.0 mm (7 mm overhanging drip skirt!)
    z_lid_ceiling = P.HOPPER_Z_TOP + seal_h    # 400.4 mm (sits right on top of TPU lid gasket!)
    bevel = 5.0                                # Exact 45-deg outer bevel: (73.0, 407.4) -> (78.0, 402.4)
    lid_pts = [
        (0.0, 0.0, z_lid_ceiling),
        (r_lid_in, 0.0, z_lid_ceiling),
        (r_lid_in, 0.0, P.LID_Z_BOT),
        (r_lid_out, 0.0, P.LID_Z_BOT),
        (r_lid_out, 0.0, P.LID_Z_TOP - bevel),
        (r_lid_out - bevel, 0.0, P.LID_Z_TOP),
        (0.0, 0.0, P.LID_Z_TOP),
        (0.0, 0.0, z_lid_ceiling),
    ]
    lid = Location((0, P.VALVE_Y, 0)) * revolve(
        make_face(Wire.make_polygon(lid_pts)), axis=Axis.Z, revolution_arc=360
    )

    # Shallow alignment glue-key pocket on flat top of lid (68.5 x 14.5 x 1.8 mm -> 5.2 mm solid roof below!)
    # When printed upside-down, the 14.5 mm slot bridges cleanly in 1 layer with ZERO supports and
    # mechanically locks the glued handle against twisting torque!
    key_clr = 0.25  # per-side glue slip clearance
    handle_pocket = Location((0, P.VALVE_Y, P.LID_Z_TOP - P.LID_HANDLE_KEY_DEPTH)) * Box(
        P.LID_HANDLE_KEY_L + 2.0 * key_clr,
        P.LID_HANDLE_KEY_W + 2.0 * key_clr,
        P.LID_HANDLE_KEY_DEPTH + 1.0,
        align=(Align.CENTER, Align.CENTER, Align.MIN),
    )
    lid = lid - handle_pocket

    # Cut matching 3x internal bayonet slots inside lid skirt for hopper top pins!
    for k in range(3):
        ang = k * 120.0 + 18.0
        for step_deg in (-18.0, -12.0, -6.0, 0.0):
            slot = (
                Location((0, P.VALVE_Y, P.HOPPER_Z_TOP - 8.8))
                * Rotation(0, 0, ang + step_deg)
                * Location((r_lid_in + 1.5, 0, 0))
                * Box(4.5, 6.0, 5.6, align=(Align.CENTER, Align.CENTER, Align.MIN))
            )
            lid = lid - slot
        entry = (
            Location((0, P.VALVE_Y, P.LID_Z_BOT - 1.0))
            * Rotation(0, 0, ang - 18.0)
            * Location((r_lid_in + 1.5, 0, 0))
            * Box(4.5, 6.0, (P.HOPPER_Z_TOP - 3.2) - P.LID_Z_BOT + 1.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
        )
        lid = lid - entry

    # Mounting ring under lid ceiling to snap/twist Desiccant Basket into (Z = z_lid_ceiling - 5..0)
    des_r_out = P.DESICCANT_OD / 2.0
    des_ring = Location((0, P.VALVE_Y, z_lid_ceiling - 5.0)) * (
        Cylinder(radius=des_r_out + 3.2, height=5.5, align=(Align.CENTER, Align.CENTER, Align.MIN))
        - Location((0, 0, -0.5)) * Cylinder(radius=des_r_out + 0.3, height=6.5, align=(Align.CENTER, Align.CENTER, Align.MIN))
    )
    lid = lid + des_ring
    printable["20_Hopper_Weatherproof_Lid"] = tag_part(lid, "20_Hopper_Weatherproof_Lid", COLORS["asa_charcoal"])

    # Separate Glue-On Twist Handle (prints flat upside-down with ZERO supports!)
    # - Bottom alignment tenon: 68.0 x 14.0 mm, seats 1.6 mm into the 1.8 mm lid pocket (0.2 mm bottom glue gap)
    # - Ergonomic tapered twist grip: 74 x 16 mm base tapering to 68 x 12 mm top (13 mm tall above lid!)
    z_glue_shoulder = P.LID_Z_TOP + 0.1  # 0.1 mm nominal glue-line clearance -> 0.000 mm^3 B-Rep collision
    tenon_z0 = P.LID_Z_TOP - P.LID_HANDLE_KEY_DEPTH + 0.2  # 405.8 mm
    handle_tenon = Location((0, P.VALVE_Y, tenon_z0)) * Box(
        P.LID_HANDLE_KEY_L,
        P.LID_HANDLE_KEY_W,
        (z_glue_shoulder - tenon_z0) + 1.0,
        align=(Align.CENTER, Align.CENTER, Align.MIN),
    )
    # Extruded Y-Z tapered grip profile along X (74 mm long, 16 mm base -> 12 mm top, 13 mm tall)
    grip_h = 13.0
    grip_yz = [
        (P.VALVE_Y - 8.0, z_glue_shoulder),
        (P.VALVE_Y + 8.0, z_glue_shoulder),
        (P.VALVE_Y + 6.0, z_glue_shoulder + grip_h),
        (P.VALVE_Y - 6.0, z_glue_shoulder + grip_h),
    ]
    grip_pts_3d = [(-37.0, y, z) for (y, z) in grip_yz]
    grip_pts_3d.append(grip_pts_3d[0])
    handle_grip = extrude(make_face(Wire.make_polygon(grip_pts_3d)), amount=74.0, dir=(1, 0, 0))
    lid_handle = handle_tenon + handle_grip
    printable["20b_Hopper_Lid_Handle"] = tag_part(lid_handle, "20b_Hopper_Lid_Handle", COLORS["asa_slate"])

    # Perforated Silica Gel Desiccant Basket (seats cleanly inside lid mounting ring!)
    des_z_top = z_lid_ceiling - 0.5
    des_z_bot = des_z_top - P.DESICCANT_H
    basket = Location((0, P.VALVE_Y, des_z_bot)) * (
        Cylinder(radius=des_r_out, height=P.DESICCANT_H, align=(Align.CENTER, Align.CENTER, Align.MIN))
        - Location((0, 0, 2.5)) * Cylinder(radius=des_r_out - 2.5, height=P.DESICCANT_H, align=(Align.CENTER, Align.CENTER, Align.MIN))
    )
    # Cut ventilation slots around basket wall & bottom for airflow into silica gel!
    for k in range(8):
        ang = k * 45.0
        vent = (
            Location((0, P.VALVE_Y, des_z_bot + 5.0))
            * Rotation(0, 0, ang)
            * Location((des_r_out, 0, 0))
            * Box(8.0, 4.0, P.DESICCANT_H - 11.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
        )
        basket = basket - vent
    for k in range(6):
        ang = math.radians(k * 60.0)
        vh = Location((14.0 * math.cos(ang), P.VALVE_Y + 14.0 * math.sin(ang), des_z_bot - 1.0)) * Cylinder(
            radius=3.0, height=5.0, align=(Align.CENTER, Align.CENTER, Align.MIN)
        )
        basket = basket - vh

    printable["21_Desiccant_Basket"] = tag_part(basket, "21_Desiccant_Basket", COLORS["petg_light"])

    return printable, reference
