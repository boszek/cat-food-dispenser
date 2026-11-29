"""
Sub-assembly 01 & 02:
  - Weighted Base with Sheltered Ant Moat, Internal Ballast Cavity & Corner Anchor Holes
  - Flush Bolt-On Ballast Plug (fill with sand/pebbles/steel washers for outdoor stability)
  - Removable Whisker-Friendly Shallow Stainless Steel Cat Bowl (Ø140 mm rim)
"""

from build123d import (
    Align,
    Axis,
    Box,
    Cylinder,
    Location,
    Wire,
    extrude,
    make_face,
    revolve,
)
from . import params as P
from .helpers import COLORS, tag_part


def build_base_and_bowl():
    printable = {}
    reference = {}

    # -----------------------------------------------------------------------
    # 1. BASE WITH SHELTERED ANT MOAT + INTERNAL BALLAST CAVITY
    # -----------------------------------------------------------------------
    # Outer moat tray (Z = 0 .. MOAT_RIM_H)
    base = Location((0, P.BASE_Y_MID, 0)) * Box(
        P.BASE_W, P.BASE_D, P.MOAT_RIM_H,
        align=(Align.CENTER, Align.CENTER, Align.MIN),
    )

    # Carve water moat trough around perimeter (Z = MOAT_FLOOR_T .. MOAT_RIM_H + 1)
    moat_cut = Location((0, P.BASE_Y_MID, P.MOAT_FLOOR_T)) * Box(
        P.BASE_W - 2 * P.MOAT_WALL_T,
        P.BASE_D - 2 * P.MOAT_WALL_T,
        P.MOAT_RIM_H,
        align=(Align.CENTER, Align.CENTER, Align.MIN),
    )
    base = base - moat_cut

    # Raised central island (Z = 0 .. ISLAND_H)
    island = Location((0, P.BASE_Y_MID, 0)) * Box(
        P.ISLAND_W, P.ISLAND_D, P.ISLAND_H,
        align=(Align.CENTER, Align.CENTER, Align.MIN),
    )
    base = base + island

    # Sheltered overhanging lip around top of island (shades water from sun & rain,
    # reduces evaporation over 1-week deployment while keeping 10 mm ant gap below!)
    skirt_z0 = P.ISLAND_H - P.ISLAND_SKIRT_T
    skirt = Location((0, P.BASE_Y_MID, skirt_z0)) * Box(
        P.ISLAND_W + 2 * P.ISLAND_SKIRT_OVERHANG,
        P.ISLAND_D + 2 * P.ISLAND_SKIRT_OVERHANG,
        P.ISLAND_SKIRT_T,
        align=(Align.CENTER, Align.CENTER, Align.MIN),
    )
    base = base + skirt

    # 4 integrated corner deck-mount anchor bosses (inside 224 x 248 mm moat corners,
    # elevated slightly above moat floor so screws go straight into a patio/deck!)
    corner_x = P.BASE_W / 2.0 - 9.0
    corner_y_min = P.BASE_Y_MIN + 9.0
    corner_y_max = P.BASE_Y_MAX - 9.0
    for sx in (-1, 1):
        for cy in (corner_y_min, corner_y_max):
            boss = Location((sx * corner_x, cy, 0)) * Cylinder(
                radius=9.0, height=10.0,
                align=(Align.CENTER, Align.CENTER, Align.MIN),
            )
            hole = Location((sx * corner_x, cy, -1.0)) * Cylinder(
                radius=P.DECK_SCREW_D / 2.0, height=14.0,
                align=(Align.CENTER, Align.CENTER, Align.MIN),
            )
            base = (base + boss) - hole

    # Recessed circular cradle on front of island for removable stainless bowl
    bowl_cradle = Location((0, P.BOWL_Y, P.BOWL_Z_BASE)) * Cylinder(
        radius=P.BOWL_CRADLE_R, height=P.ISLAND_H - P.BOWL_Z_BASE + 2.0,
        align=(Align.CENTER, Align.CENTER, Align.MIN),
    )
    base = base - bowl_cradle

    # Finger-lift notch at front edge of bowl cradle so user can easily lift bowl out!
    finger_notch = Location((0, P.BOWL_Y + P.BOWL_CRADLE_R, P.BOWL_Z_BASE + 2.0)) * Cylinder(
        radius=12.0, height=P.ISLAND_H - P.BOWL_Z_BASE,
        align=(Align.CENTER, Align.CENTER, Align.MIN),
    )
    base = base - finger_notch

    # Internal bottom-access ballast cavity (for sand / pebbles / steel plates)
    ballast_cav = Location((0, P.BALLAST_Y, 4.0)) * Box(
        P.BALLAST_W - 8.0, P.BALLAST_D - 8.0, P.BALLAST_H,
        align=(Align.CENTER, Align.CENTER, Align.MIN),
    )
    # Recessed lip for flush bolt-on ballast plug (Z = 0 .. 4.0)
    plug_recess = Location((0, P.BALLAST_Y, -0.5)) * Box(
        P.BALLAST_W, P.BALLAST_D, 4.5,
        align=(Align.CENTER, Align.CENTER, Align.MIN),
    )
    base = base - ballast_cav - plug_recess

    # 4x M3 heat-set insert holes around ballast recess lip (Z = 4 .. 11 mm)
    plug_bx = P.BALLAST_W / 2.0 - 2.0  # Wait: put inserts inside 8 mm shoulder!
    # Wait: plug recess is 120x68, ballast_cav is 112x60 -> shoulder is 4 mm wide!
    # Let's widen shoulder to 10 mm by making ballast_cav = 100x48 so M3 inserts sit cleanly!
    ballast_cav_inner_w = P.BALLAST_W - 20.0  # 100 mm
    ballast_cav_inner_d = P.BALLAST_D - 20.0  # 48 mm
    # Re-do cleanly without leftover cut: rebuild base ballast properly
    # (Rebuild cleanly right below)
    base = Location((0, P.BASE_Y_MID, 0)) * Box(
        P.BASE_W, P.BASE_D, P.MOAT_RIM_H,
        align=(Align.CENTER, Align.CENTER, Align.MIN),
    )
    base = base - moat_cut + island + skirt
    for sx in (-1, 1):
        for cy in (corner_y_min, corner_y_max):
            boss = Location((sx * corner_x, cy, 0)) * Cylinder(
                radius=9.0, height=10.0,
                align=(Align.CENTER, Align.CENTER, Align.MIN),
            )
            hole = Location((sx * corner_x, cy, -1.0)) * Cylinder(
                radius=P.DECK_SCREW_D / 2.0, height=14.0,
                align=(Align.CENTER, Align.CENTER, Align.MIN),
            )
            base = (base + boss) - hole
    base = base - bowl_cradle - finger_notch

    ballast_cav = Location((0, P.BALLAST_Y, 4.0)) * Box(
        ballast_cav_inner_w, ballast_cav_inner_d, P.BALLAST_H,
        align=(Align.CENTER, Align.CENTER, Align.MIN),
    )
    base = base - ballast_cav - plug_recess

    plug_bolt_xs = (-P.BALLAST_W / 2.0 + 5.0, P.BALLAST_W / 2.0 - 5.0)
    plug_bolt_ys = (P.BALLAST_Y - P.BALLAST_D / 2.0 + 5.0, P.BALLAST_Y + P.BALLAST_D / 2.0 - 5.0)
    for bx in plug_bolt_xs:
        for by in plug_bolt_ys:
            ins = Location((bx, by, 3.5)) * Cylinder(
                radius=P.M3_INSERT / 2.0, height=8.0,
                align=(Align.CENTER, Align.CENTER, Align.MIN),
            )
            base = base - ins

    # 4x M4 heat-set insert holes on top of base island for bolting Pedestal
    for bx in P.BASE_BOLT_XS:
        for by in P.BASE_BOLT_YS:
            ins = Location((bx, by, P.ISLAND_H - 9.0)) * Cylinder(
                radius=P.M4_INSERT / 2.0, height=10.0,
                align=(Align.CENTER, Align.CENTER, Align.MIN),
            )
            base = base - ins

    printable["01_Base_AntMoat"] = tag_part(base, "01_Base_AntMoat", COLORS["asa_charcoal"])

    # -----------------------------------------------------------------------
    # 2. FLUSH BOLT-ON BALLAST PLUG (Z = 0 .. 3.6 mm)
    # -----------------------------------------------------------------------
    plug = Location((0, P.BALLAST_Y, 0.2)) * Box(
        P.BALLAST_W - 2 * P.FIT_LOOSE,
        P.BALLAST_D - 2 * P.FIT_LOOSE,
        3.6,
        align=(Align.CENTER, Align.CENTER, Align.MIN),
    )
    for bx in plug_bolt_xs:
        for by in plug_bolt_ys:
            h = Location((bx, by, -1.0)) * Cylinder(
                radius=P.M3_CLEAR / 2.0, height=6.0,
                align=(Align.CENTER, Align.CENTER, Align.MIN),
            )
            plug = plug - h
    printable["02_Base_Ballast_Plug"] = tag_part(plug, "02_Base_Ballast_Plug", COLORS["asa_slate"])

    # -----------------------------------------------------------------------
    # 3. REMOVABLE WHISKER-FRIENDLY STAINLESS STEEL BOWL (Reference Hardware)
    # -----------------------------------------------------------------------
    r_bot = P.BOWL_OD / 2.0 - 12.0       # 54 mm flat bottom radius (108 mm flat!)
    r_body = P.BOWL_OD / 2.0             # 66 mm outer wall
    r_rim = P.BOWL_RIM_OD / 2.0          # 70 mm rolled lip
    t = P.BOWL_WALL_T
    h = P.BOWL_H

    # Revolved profile in XZ plane (r >= 0), shifted to BOWL_Z_BASE
    bowl_pts = [
        (0.0, 0.0, 0.0),
        (r_bot, 0.0, 0.0),
        (r_body, 0.0, 10.0),
        (r_body, 0.0, h - 2.0),
        (r_rim, 0.0, h - 1.0),
        (r_rim, 0.0, h),
        (r_body - t, 0.0, h),
        (r_body - t, 0.0, 11.0),
        (r_bot - t, 0.0, t),
        (0.0, 0.0, t),
        (0.0, 0.0, 0.0),
    ]
    bowl_face = make_face(Wire.make_polygon(bowl_pts))
    bowl = Location((0, P.BOWL_Y, P.BOWL_Z_BASE)) * revolve(bowl_face, axis=Axis.Z, revolution_arc=360)
    reference["Ref_Stainless_Bowl"] = tag_part(bowl, "Ref_Stainless_Bowl", COLORS["steel"])

    # Visual ant-moat water ring (reference only, strictly inside moat trough!)
    water_outer = Location((0, P.BASE_Y_MID, P.MOAT_FLOOR_T + 1.0)) * Box(
        P.BASE_W - 2 * P.MOAT_WALL_T - 1.0,
        P.BASE_D - 2 * P.MOAT_WALL_T - 1.0,
        12.0,
        align=(Align.CENTER, Align.CENTER, Align.MIN),
    )
    water_inner = Location((0, P.BASE_Y_MID, P.MOAT_FLOOR_T)) * Box(
        P.ISLAND_W + 1.0,
        P.ISLAND_D + 1.0,
        15.0,
        align=(Align.CENTER, Align.CENTER, Align.MIN),
    )
    # Subtract corner anchor bosses from water ring too so zero overlap
    water = water_outer - water_inner
    for sx in (-1, 1):
        for cy in (corner_y_min, corner_y_max):
            cb = Location((sx * corner_x, cy, 0)) * Cylinder(
                radius=9.5, height=20.0,
                align=(Align.CENTER, Align.CENTER, Align.MIN),
            )
            water = water - cb
    reference["Ref_AntMoat_Water"] = tag_part(water, "Ref_AntMoat_Water", COLORS["water"])

    return printable, reference
