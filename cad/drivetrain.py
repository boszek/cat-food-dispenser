"""
Sub-assembly 05 (+X Side Drivetrain):
  - 48T Driven True Involute Spur Gear (m=1.25, 20-deg PA, 8 mm D-bore, 6x 5x2 mm magnet pockets)
  - 12T Pinion True Involute Spur Gear (m=1.25, 20-deg PA, 3 mm D-bore -> 4:1 reduction!)
  - Rigid Gusseted Chihai GM16-050 Motor Mount (bolts to existing +X M3 wall inserts!)
  - Extended Weatherproof Motor Pod Cover (72 mm deep -> 68.5 mm clear internal depth for 65 mm motor!)
    with deep recessed corner bolt wells (uses standard M3 x 16-20 mm bolts!) & integral A3144 Hall boss
  - TPU Perimeter Sealing Gasket
  - Reference hardware: Chihai GM16-050 Gearmotor, 6x Neodymium Index Magnets, Hall Sensor
"""

import math
from build123d import (
    Align,
    Box,
    Cylinder,
    Location,
    Rotation,
    Wire,
    extrude,
    make_face,
)
from . import params as P
from .helpers import COLORS, make_d_shaft_solid, make_involute_spur_gear, tag_part


def build_drivetrain():
    printable = {}
    reference = {}

    # -----------------------------------------------------------------------
    # 1. 48T DRIVEN INVOLUTE SPUR GEAR (Keyed 8 mm D-Bore + 6 Magnet Pockets)
    # -----------------------------------------------------------------------
    driven = make_involute_spur_gear(
        teeth=P.GEAR_DRIVEN_TEETH,
        module=P.GEAR_MODULE,
        thickness=P.GEAR_T,
        pressure_angle_deg=P.GEAR_PRESSURE_ANGLE,
        backlash=P.GEAR_BACKLASH,
        bore_d=P.SHAFT_D + P.FIT_SLIP,
        bore_flat=P.SHAFT_FLAT_DEPTH,
    )
    driven = Location((P.GEAR_X_CENTER, P.VALVE_Y, P.VALVE_Z)) * Rotation(0, 90, 0) * driven

    # Cut 6x 5.15 x 2.2 mm neodymium magnet pockets on +X face at R = 20 mm
    for k in range(6):
        ang = math.radians(k * 60.0)
        my = P.VALVE_Y + P.MAGNET_RING_R * math.cos(ang)
        mz = P.VALVE_Z + P.MAGNET_RING_R * math.sin(ang)
        pocket = (
            Location((P.GEAR_X_CENTER + P.GEAR_T / 2.0 - P.MAGNET_H - 0.1, my, mz))
            * Rotation(0, 90, 0)
            * Cylinder(radius=(P.MAGNET_D + P.FIT_CLOSE) / 2.0, height=P.MAGNET_H + 0.5, align=(Align.CENTER, Align.CENTER, Align.MIN))
        )
        driven = driven - pocket

    printable["07_Gear_Driven_48T"] = tag_part(driven, "07_Gear_Driven_48T", COLORS["gear_teal"])

    # -----------------------------------------------------------------------
    # 2. 12T PINION INVOLUTE SPUR GEAR (Keyed 3 mm D-Bore for GM16-050)
    # -----------------------------------------------------------------------
    pinion = make_involute_spur_gear(
        teeth=P.GEAR_PINION_TEETH,
        module=P.GEAR_MODULE,
        thickness=P.GEAR_T,
        pressure_angle_deg=P.GEAR_PRESSURE_ANGLE,
        backlash=P.GEAR_BACKLASH,
        bore_d=P.N20_SHAFT_D + 0.15,
        bore_flat=P.N20_SHAFT_FLAT,
    )
    pinion = (
        Location((P.GEAR_X_CENTER, P.PINION_Y, P.PINION_Z))
        * Rotation(0, 90, 0)
        * pinion
    )
    printable["08_Gear_Pinion_12T"] = tag_part(pinion, "08_Gear_Pinion_12T", COLORS["gear_teal"])

    # -----------------------------------------------------------------------
    # 3. RIGID GUSSETED CHIHAI GM16-050 MOTOR MOUNT (reuses existing +X M3 inserts!)
    # -----------------------------------------------------------------------
    py, pz = P.PINION_Y, P.PINION_Z
    wall_x0 = P.POD_X_START + 0.2  # 40.2 mm
    base_plate = Location((wall_x0, -60.0, 98.5)) * Box(
        4.0, 29.0, 16.5,
        align=(Align.MIN, Align.CENTER, Align.MIN),
    )

    beam_rear = Location((wall_x0 + 3.0, -69.5, 109.5)) * Box(
        (P.GM16_X_FACE + P.GM16_GB_LEN + 20.0) - (wall_x0 + 3.0),
        10.0,
        5.5,
        align=(Align.MIN, Align.CENTER, Align.MIN),
    )

    keel_pts = [
        (wall_x0 + 3.0, 98.5),
        (wall_x0 + 3.0, 110.0),
        (P.GM16_X_FACE + P.GM16_GB_LEN + 20.0, 110.0),
        (P.GM16_X_FACE + P.GM16_GB_LEN + 20.0, 106.5),
        (wall_x0 + 14.0, 98.5),
    ]
    keel_pts.append(keel_pts[0])
    keel_3d = [(x, -74.5, z) for (x, z) in keel_pts]
    keel = extrude(make_face(Wire.make_polygon(keel_3d)), amount=7.0, dir=(0, 1, 0))

    cradle_w_y = 19.6
    faceplate_rect = Location((P.GM16_PLATE_X_MIN, py, 109.5)) * Box(
        P.GM16_PLATE_T, cradle_w_y, (pz - 109.5),
        align=(Align.MIN, Align.CENTER, Align.MIN),
    )
    faceplate_round = (
        Location((P.GM16_PLATE_X_MIN, py, pz))
        * Rotation(0, 90, 0)
        * Cylinder(radius=cradle_w_y / 2.0, height=P.GM16_PLATE_T, align=(Align.CENTER, Align.CENTER, Align.MIN))
    )
    faceplate = faceplate_rect + faceplate_round

    cradle_len_x = (P.GM16_X_FACE + P.GM16_GB_LEN + 20.0) - P.GM16_X_FACE
    cradle_z_top = pz + 3.0
    cradle_outer = Location((P.GM16_X_FACE, py, 109.5)) * Box(
        cradle_len_x, cradle_w_y, cradle_z_top - 109.5,
        align=(Align.MIN, Align.CENTER, Align.MIN),
    )

    mount = base_plate + beam_rear + keel + faceplate + cradle_outer

    # Gearbox cylindrical pocket (Ø15.80 mm) + open top entry
    gb_cut_r = (P.GM16_OD + 0.30) / 2.0
    gb_cyl_cut = (
        Location((P.GM16_X_FACE - 0.1, py, pz))
        * Rotation(0, 90, 0)
        * Cylinder(radius=gb_cut_r, height=P.GM16_GB_LEN + 0.6, align=(Align.CENTER, Align.CENTER, Align.MIN))
    )
    gb_top_slot = Location((P.GM16_X_FACE - 0.1, py, pz)) * Box(
        P.GM16_GB_LEN + 0.6, P.GM16_OD + 0.30, 20.0,
        align=(Align.MIN, Align.CENTER, Align.MIN),
    )
    mount = mount - gb_cyl_cut - gb_top_slot

    # 050 flat-sided anti-rotation can cradle (12.40 mm across flats)
    can_cyl_cut = (
        Location((P.GM16_X_FACE + P.GM16_GB_LEN - 0.2, py, pz))
        * Rotation(0, 90, 0)
        * Cylinder(radius=gb_cut_r, height=22.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
    )
    can_top_slot = Location((P.GM16_X_FACE + P.GM16_GB_LEN - 0.2, py, pz)) * Box(
        22.0, P.GM16_FLAT_W + 0.30, 20.0,
        align=(Align.MIN, Align.CENTER, Align.MIN),
    )
    can_flat_box = Location((P.GM16_X_FACE + P.GM16_GB_LEN - 0.2, py, pz)) * Box(
        22.0, P.GM16_FLAT_W + 0.30, P.GM16_OD + 0.30,
        align=(Align.MIN, Align.CENTER, Align.CENTER),
    )
    mount = mount - (can_cyl_cut & can_flat_box) - can_top_slot

    # Underside zip-tie retention channel
    ziptie_slot = Location((75.5, py, 111.0)) * Box(
        5.0, cradle_w_y + 4.0, 2.8,
        align=(Align.MIN, Align.CENTER, Align.MIN),
    )
    mount = mount - ziptie_slot

    # Faceplate pilot bore + 4x universal counterbored M2 holes + annular screw relief
    pilot_bore = (
        Location((P.GM16_PLATE_X_MIN - 1.0, py, pz))
        * Rotation(0, 90, 0)
        * Cylinder(radius=2.3, height=P.GM16_PLATE_T + 2.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
    )
    mount = mount - pilot_bore

    for dy, dz in (
        (0.0, +P.GM16_M2_SPACING / 2.0),
        (0.0, -P.GM16_M2_SPACING / 2.0),
        (+P.GM16_M2_SPACING / 2.0, 0.0),
        (-P.GM16_M2_SPACING / 2.0, 0.0),
    ):
        m2_hole = (
            Location((P.GM16_PLATE_X_MIN - 1.0, py + dy, pz + dz))
            * Rotation(0, 90, 0)
            * Cylinder(radius=1.15, height=P.GM16_PLATE_T + 2.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
        )
        m2_cbore = (
            Location((P.GM16_PLATE_X_MIN - 0.5, py + dy, pz + dz))
            * Rotation(0, 90, 0)
            * Cylinder(radius=2.1, height=1.9, align=(Align.CENTER, Align.CENTER, Align.MIN))
        )
        mount = mount - m2_hole - m2_cbore

    screw_relief = (
        Location((P.GM16_X_FACE - 0.5, py, pz))
        * Rotation(0, 90, 0)
        * Cylinder(radius=6.7, height=1.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
    )
    mount = mount - screw_relief

    # 2x M3 wall bolt holes matching existing +X pedestal inserts (Y=-61, -51; Z=105)
    for by in (-61.0, -51.0):
        bh = (
            Location((P.POD_X_START - 1.0, by, 105.0))
            * Rotation(0, 90, 0)
            * Cylinder(radius=P.M3_CLEAR / 2.0, height=10.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
        )
        mount = mount - bh

    printable["09b_GM16_050_Motor_Mount"] = tag_part(
        mount, "09b_GM16_050_Motor_Mount", COLORS["asa_slate"]
    )

    # -----------------------------------------------------------------------
    # 4. EXTENDED WEATHERPROOF MOTOR POD COVER (+X Side) + TPU GASKET
    # -----------------------------------------------------------------------
    # Extended from 52 mm -> 72 mm (X = +40..+112 mm, inner end wall X = +108.5 mm)
    # -> 68.5 mm clear internal depth from pedestal wall for the 65 mm deep GM16-050 motor + wires!
    pod_y_mid = (P.POD_Y_MIN + P.POD_Y_MAX) / 2.0
    pod_z_mid = (P.POD_Z_MIN + P.POD_Z_MAX) / 2.0
    pod_len_y = P.POD_Y_MAX - P.POD_Y_MIN
    pod_len_z = P.POD_Z_MAX - P.POD_Z_MIN

    # TPU perimeter gasket (X = 40.0 .. 42.0 mm, 6 mm wide perimeter sealing frame)
    gasket_outer = Location((P.POD_X_START, pod_y_mid, pod_z_mid)) * Box(
        2.0, pod_len_y, pod_len_z,
        align=(Align.MIN, Align.CENTER, Align.CENTER),
    )
    gasket_hole = Location((P.POD_X_START - 0.5, pod_y_mid, pod_z_mid)) * Box(
        3.0, pod_len_y - 12.0, pod_len_z - 12.0,
        align=(Align.MIN, Align.CENTER, Align.CENTER),
    )
    pod_gasket = gasket_outer - gasket_hole

    # Cover starts right after gasket at X = 42.0 .. 112.0 mm (70.0 mm body depth!)
    pod_outer = Location((P.POD_X_START + 2.0, pod_y_mid, pod_z_mid)) * Box(
        P.POD_DEPTH_X - 2.0, pod_len_y, pod_len_z,
        align=(Align.MIN, Align.CENTER, Align.CENTER),
    )
    pod_cav = Location((P.POD_X_START + 1.5, pod_y_mid, pod_z_mid)) * Box(
        P.POD_DEPTH_X - 2.0 - P.POD_WALL_T,
        pod_len_y - 2 * P.POD_WALL_T,
        pod_len_z - 2 * P.POD_WALL_T,
        align=(Align.MIN, Align.CENTER, Align.CENTER),
    )
    # Local 1.3 mm inner -Y wall relief (leaves solid 2.2 mm waterproof ASA outer wall at Y=-81.5..-79.3)
    # Clears the wider GM16-050 faceplate & cradle (Y = -78.49 mm) by 0.8 mm with ZERO mount reprint!
    gm16_wall_relief = Location((P.GM16_PLATE_X_MIN - 1.4, P.POD_Y_MIN + 2.2, 107.0)) * Box(
        (P.POD_X_START + P.POD_DEPTH_X - P.POD_WALL_T) - (P.GM16_PLATE_X_MIN - 1.4),
        3.0,
        32.0,
        align=(Align.MIN, Align.MIN, Align.MIN),
    )
    pod = pod_outer - pod_cav - gm16_wall_relief

    # Internal Hall sensor mounting pillar (extends cleanly from inner back wall X=108.5 to X=61.2 mm)
    # Prints straight UP with ZERO supports when 10_Motor_Pod_Cover is printed flat on its +X face!
    hall_boss = Location((P.HALL_PCB_X + 2.2, P.HALL_PCB_Y, P.HALL_PCB_Z)) * Box(
        (P.POD_X_START + P.POD_DEPTH_X - P.POD_WALL_T) - (P.HALL_PCB_X + 2.0),
        14.0, 12.0,
        align=(Align.MIN, Align.CENTER, Align.CENTER),
    )
    pod = pod + hall_boss

    # 4x M3 Corner Bolt Bosses matching existing Pedestal +X inserts, upgraded with deep
    # Ø6.4 mm hex-key access wells (X = 52 .. 112 mm) + watertight R=5.6 mm internal boss walls!
    # That lets you bolt the 70 mm deep cover using standard M3 x 16-20 mm bolts (no M3 x 80 mm needed!)
    # while preserving a solid 10 mm clamping flange (X = 42 .. 52 mm) on the TPU gasket!
    pod_bolt_coords = [
        (P.POD_Y_MIN + 3.0, P.POD_Z_MIN + 3.5),
        (P.POD_Y_MIN + 3.0, P.POD_Z_MAX - 3.5),
        (P.POD_Y_MAX - 3.5, P.POD_Z_MAX - 3.5),
        (P.POD_Y_MAX - 3.5, P.POD_Z_MIN + 3.5),
    ]
    bolt_flange_t = 10.0  # X = 42 .. 52 mm clamping shoulder -> works cleanly with M3 x 16-20 mm bolts!
    for by, bz in pod_bolt_coords:
        boss = (
            Location((P.POD_X_START + 2.0, by, bz))
            * Rotation(0, 90, 0)
            * Cylinder(radius=5.6, height=P.POD_DEPTH_X - 2.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
        )
        boss = boss & pod_outer
        bh = (
            Location((P.POD_X_START - 1.0, by, bz))
            * Rotation(0, 90, 0)
            * Cylinder(radius=P.M3_CLEAR / 2.0, height=P.POD_DEPTH_X + 2.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
        )
        # Deep outer bolt-head / hex-driver access channel (X = 52.0 .. 113.0 mm)
        cbore = (
            Location((P.POD_X_START + 2.0 + bolt_flange_t, by, bz))
            * Rotation(0, 90, 0)
            * Cylinder(radius=3.2, height=P.POD_DEPTH_X - bolt_flange_t + 2.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
        )
        pod = (pod + boss) - bh - cbore
        pod_gasket = pod_gasket - bh

    printable["10_Motor_Pod_Cover"] = tag_part(pod, "10_Motor_Pod_Cover", COLORS["asa_charcoal"])
    printable["11_TPU_Motor_Pod_Gasket"] = tag_part(pod_gasket, "11_TPU_Motor_Pod_Gasket", COLORS["tpu_orange"])

    # -----------------------------------------------------------------------
    # 5. REFERENCE HARDWARE: CHIHAI GM16-050 MOTOR, 6x MAGNETS, HALL SENSOR
    # -----------------------------------------------------------------------
    gm_shaft = (
        Location((P.GM16_X_FACE - P.GM16_SHAFT_LEN / 2.0, py, pz))
        * Rotation(0, 90, 0)
        * make_d_shaft_solid(P.N20_SHAFT_D, P.N20_SHAFT_FLAT, P.GM16_SHAFT_LEN)
    )
    gm_pilot = (
        Location((P.GM16_X_FACE - P.GM16_PILOT_H, py, pz))
        * Rotation(0, 90, 0)
        * Cylinder(radius=P.GM16_PILOT_D / 2.0, height=P.GM16_PILOT_H, align=(Align.CENTER, Align.CENTER, Align.MIN))
    )
    gm_gb = (
        Location((P.GM16_X_FACE, py, pz))
        * Rotation(0, 90, 0)
        * Cylinder(radius=P.GM16_OD / 2.0, height=P.GM16_GB_LEN, align=(Align.CENTER, Align.CENTER, Align.MIN))
    )
    gm_can_cyl = (
        Location((P.GM16_X_FACE + P.GM16_GB_LEN, py, pz))
        * Rotation(0, 90, 0)
        * Cylinder(radius=P.GM16_OD / 2.0, height=P.GM16_CAN_LEN, align=(Align.CENTER, Align.CENTER, Align.MIN))
    )
    gm_can_flats = Location((P.GM16_X_FACE + P.GM16_GB_LEN, py, pz)) * Box(
        P.GM16_CAN_LEN, P.GM16_FLAT_W, P.GM16_OD + 2.0,
        align=(Align.MIN, Align.CENTER, Align.CENTER),
    )
    gm_can = gm_can_cyl & gm_can_flats

    rear_x0 = P.GM16_X_FACE + P.GM16_GB_LEN + P.GM16_CAN_LEN
    gm_rear_boss = (
        Location((rear_x0, py, pz))
        * Rotation(0, 90, 0)
        * Cylinder(radius=P.GM16_REAR_BOSS_D / 2.0, height=P.GM16_REAR_BOSS_L, align=(Align.CENTER, Align.CENTER, Align.MIN))
    )
    gm_rear_shaft = (
        Location((rear_x0, py, pz))
        * Rotation(0, 90, 0)
        * Cylinder(radius=P.GM16_REAR_SHAFT_D / 2.0, height=P.GM16_REAR_SHAFT_L, align=(Align.CENTER, Align.CENTER, Align.MIN))
    )
    reference["Ref_GM16_Shaft"] = tag_part(gm_shaft + gm_pilot, "Ref_GM16_Shaft", COLORS["steel"])
    reference["Ref_GM16_Gearbox"] = tag_part(gm_gb, "Ref_GM16_Gearbox", COLORS["brass"])
    reference["Ref_GM16_Can"] = tag_part(gm_can + gm_rear_boss + gm_rear_shaft, "Ref_GM16_Can", COLORS["steel"])

    # 6x 5x2 mm Neodymium Index Magnets seated cleanly inside driven gear pockets
    for k in range(6):
        ang = math.radians(k * 60.0)
        my = P.VALVE_Y + P.MAGNET_RING_R * math.cos(ang)
        mz = P.VALVE_Z + P.MAGNET_RING_R * math.sin(ang)
        mag = (
            Location((P.GEAR_X_CENTER + P.GEAR_T / 2.0 - P.MAGNET_H, my, mz))
            * Rotation(0, 90, 0)
            * Cylinder(radius=P.MAGNET_D / 2.0, height=P.MAGNET_H, align=(Align.CENTER, Align.CENTER, Align.MIN))
        )
        reference[f"Ref_Index_Magnet_{k+1}"] = tag_part(mag, f"Ref_Index_Magnet_{k+1}", COLORS["steel"])

    # Hall sensor module mounted on the Motor Pod Cover's internal boss (facing magnet ring)
    hall_pcb = Location((P.HALL_PCB_X, P.HALL_PCB_Y, P.HALL_PCB_Z)) * Box(
        2.0, 14.0, 10.0,
        align=(Align.MIN, Align.CENTER, Align.CENTER),
    )
    reference["Ref_Hall_Sensor_PCB"] = tag_part(hall_pcb, "Ref_Hall_Sensor_PCB", COLORS["pcb_blue"])

    return printable, reference
