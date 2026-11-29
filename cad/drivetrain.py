"""
Sub-assembly 05 (+X Side Drivetrain):
  - 48T Driven True Involute Spur Gear (m=1.25, 20-deg PA, 8 mm D-bore, 6x 5x2 mm magnet pockets)
  - 12T Pinion True Involute Spur Gear (m=1.25, 20-deg PA, 3 mm N20 D-bore -> 4:1 reduction!)
  - Rigid Bolt-On N20 Motor Saddle Bracket (bolts to +X pedestal wall — zero floating!)
  - Hall Sensor Standoff Bracket (holds Hall PCB 5 mm from 6 index magnets)
  - Weatherproof Motor Pod Cover + TPU Perimeter Gasket (stays Y >= -81.5 mm, zero clash!)
  - Reference hardware: N20 Geared Motor, 6x Neodymium Index Magnets, Hall Sensor PCB
"""

import math
from build123d import (
    Align,
    Box,
    Cylinder,
    Location,
    Rotation,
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
    # 2. 12T PINION INVOLUTE SPUR GEAR (Keyed 3 mm N20 D-Bore)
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
    # At 225-deg center line, 48T driven gear has a tooth at 225 deg and 12T pinion
    # (unrotated) already has a tooth valley at 45 deg -> mesh_rot = 0 deg!
    pinion = (
        Location((P.GEAR_X_CENTER, P.PINION_Y, P.PINION_Z))
        * Rotation(0, 90, 0)
        * pinion
    )
    printable["08_Gear_Pinion_12T"] = tag_part(pinion, "08_Gear_Pinion_12T", COLORS["gear_teal"])

    # -----------------------------------------------------------------------
    # 3. RIGID BOLT-ON N20 MOTOR SADDLE BRACKET (anchors N20 to +X wall!)
    # -----------------------------------------------------------------------
    # Lower-cantilevered L-bracket + N20 gearbox saddle:
    #   - Base flange sits on +X pedestal wall at X = 40.2..43.8, Y = -74.5..-46.5, Z = 100.5..115.0
    #     (clears 6 mm pod gasket at Y=-75.5 & Z=94.0, and clears 48T gear & 12T pinion!)
    #   - Cantilever beam spans X = 43.5..69.5 strictly BELOW 12T pinion (Z = 109.5..115.0 -> 1.6 mm clear!)
    #   - Saddle rises at X = 57.5..69.5 (3.5 mm past both gears!) to clamp N20 gearbox cleanly!
    base_plate = Location((P.POD_X_START + 0.2, -60.5, 100.5)) * Box(
        3.6, 28.0, 14.5,
        align=(Align.MIN, Align.CENTER, Align.MIN),
    )

    rail_len = (P.N20_X_FACE + P.N20_GEARBOX_L + 2.0) - (P.POD_X_START + 3.2)
    beam = Location((P.POD_X_START + 3.2, -67.5, 109.5)) * Box(
        rail_len, 14.0, 5.5,
        align=(Align.MIN, Align.CENTER, Align.MIN),
    )

    # N20 gearbox saddle block at X = 57.5 .. 69.5 mm
    saddle_z_bot = 109.5
    saddle_z_top = P.PINION_Z + P.N20_H_Z / 2.0 + 3.0  # 133.31 mm
    saddle = Location((P.N20_X_FACE, P.PINION_Y, saddle_z_bot)) * Box(
        P.N20_GEARBOX_L + 2.0,
        P.N20_W_Y + 4.0,
        saddle_z_top - saddle_z_bot,
        align=(Align.MIN, Align.CENTER, Align.MIN),
    )
    n20_pocket = Location((P.N20_X_FACE - 0.5, P.PINION_Y, P.PINION_Z)) * Box(
        P.N20_GEARBOX_L + 3.0,
        P.N20_W_Y + P.FIT_SLIP,
        P.N20_H_Z + P.FIT_SLIP,
        align=(Align.MIN, Align.CENTER, Align.CENTER),
    )

    bracket = (base_plate + beam + saddle) - n20_pocket
    # 2x M3 mounting bolt clearance holes matching +X pedestal inserts at (Y=-61, -51; Z=105)
    for by in (-61.0, -51.0):
        bh = (
            Location((P.POD_X_START - 0.5, by, 105.0))
            * Rotation(0, 90, 0)
            * Cylinder(radius=P.M3_CLEAR / 2.0, height=8.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
        )
        bracket = bracket - bh

    printable["09_N20_Motor_Mount_Bracket"] = tag_part(
        bracket, "09_N20_Motor_Mount_Bracket", COLORS["asa_slate"]
    )

    # -----------------------------------------------------------------------
    # 4. WEATHERPROOF MOTOR POD COVER (+X Side) + TPU GASKET
    # -----------------------------------------------------------------------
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

    # Cover starts right after gasket at X = 42.0 .. 92.0 mm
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
    pod = pod_outer - pod_cav

    # Add Hall sensor mounting boss INSIDE the outer +X wall of the Motor Pod Cover!
    # That way the Hall PCB mounts solidly to the cover wall facing the 6 magnets!
    hall_boss = Location((P.HALL_PCB_X + 2.2, P.HALL_PCB_Y, P.HALL_PCB_Z)) * Box(
        (P.POD_X_START + P.POD_DEPTH_X - P.POD_WALL_T) - (P.HALL_PCB_X + 2.0),
        14.0, 12.0,
        align=(Align.MIN, Align.CENTER, Align.CENTER),
    )
    pod = pod + hall_boss

    # 4x M3 internal bolt bosses & clearance holes matching Pedestal +X inserts (all 4 corners!)
    pod_bolt_coords = [
        (P.POD_Y_MIN + 3.0, P.POD_Z_MIN + 3.5),
        (P.POD_Y_MIN + 3.0, P.POD_Z_MAX - 3.5),
        (P.POD_Y_MAX - 3.5, P.POD_Z_MAX - 3.5),
        (P.POD_Y_MAX - 3.5, P.POD_Z_MIN + 3.5),
    ]
    for by, bz in pod_bolt_coords:
        boss = (
            Location((P.POD_X_START + 2.0, by, bz))
            * Rotation(0, 90, 0)
            * Cylinder(radius=3.5, height=P.POD_DEPTH_X - 2.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
        )
        # Keep boss strictly inside outer pod envelope
        boss = boss & pod_outer
        bh = (
            Location((P.POD_X_START - 1.0, by, bz))
            * Rotation(0, 90, 0)
            * Cylinder(radius=P.M3_CLEAR / 2.0, height=P.POD_DEPTH_X + 2.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
        )
        pod = (pod + boss) - bh
        pod_gasket = pod_gasket - bh

    printable["10_Motor_Pod_Cover"] = tag_part(pod, "10_Motor_Pod_Cover", COLORS["asa_charcoal"])
    printable["11_TPU_Motor_Pod_Gasket"] = tag_part(pod_gasket, "11_TPU_Motor_Pod_Gasket", COLORS["tpu_orange"])

    # -----------------------------------------------------------------------
    # 5. REFERENCE HARDWARE: N20 MOTOR, 6x MAGNETS, HALL SENSOR PCB
    # -----------------------------------------------------------------------
    # N20 keyed D-shaft extending into 12T pinion (X = 44.5 .. 57.5 mm)
    n20_shaft = (
        Location((P.GEAR_X_CENTER - P.GEAR_T / 2.0 + 0.5 + 6.5, P.PINION_Y, P.PINION_Z))
        * Rotation(0, 90, 0)
        * make_d_shaft_solid(P.N20_SHAFT_D, P.N20_SHAFT_FLAT, 13.0)
    )
    n20_gb = Location((P.N20_X_FACE, P.PINION_Y, P.PINION_Z)) * Box(
        P.N20_GEARBOX_L, P.N20_W_Y, P.N20_H_Z,
        align=(Align.MIN, Align.CENTER, Align.CENTER),
    )
    n20_can = Location((P.N20_X_FACE + P.N20_GEARBOX_L, P.PINION_Y, P.PINION_Z)) * Box(
        P.N20_CAN_L, P.N20_W_Y, P.N20_H_Z,
        align=(Align.MIN, Align.CENTER, Align.CENTER),
    )
    n20_cap = Location((P.N20_X_FACE + P.N20_GEARBOX_L + P.N20_CAN_L, P.PINION_Y, P.PINION_Z)) * Box(
        2.5, P.N20_W_Y - 1.0, P.N20_H_Z - 1.0,
        align=(Align.MIN, Align.CENTER, Align.CENTER),
    )
    reference["Ref_N20_Shaft"] = tag_part(n20_shaft, "Ref_N20_Shaft", COLORS["steel"])
    reference["Ref_N20_Gearbox"] = tag_part(n20_gb, "Ref_N20_Gearbox", COLORS["brass"])
    reference["Ref_N20_MotorCan"] = tag_part(n20_can, "Ref_N20_MotorCan", COLORS["steel"])
    reference["Ref_N20_Endcap"] = tag_part(n20_cap, "Ref_N20_Endcap", COLORS["black"])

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
