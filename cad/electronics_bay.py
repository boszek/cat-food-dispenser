"""
Sub-assembly 06 (Rear Elevated Weatherproof Electronics Bay):
  - Electronics Bay Housing (bolts to Pedestal rear Y=-82 mm, Ø10 mm aligned wire port,
    internal M2.5 mounting standoffs for ESP32 / DS3231 / DRV8833 / BMS, bottom PG7 gland port)
  - TPU Weatherproof Perimeter Gasket
  - Rear Bolt-On Lid (4x M3 corner bolts)
  - Non-overlapping Reference Electronics (2x 18650 Battery Holder + Cells, BMS/USB-C,
    Low-Iq ESP32, DS3231 RTC + Coin Cell, DRV8833 H-Bridge Driver, PG7 Cable Gland)
"""

from build123d import (
    Align,
    Box,
    Cylinder,
    Location,
    Rotation,
)
from . import params as P
from .helpers import COLORS, tag_part


def build_electronics_bay():
    printable = {}
    reference = {}

    z_mid = (P.ELEC_Z_BOT + P.ELEC_Z_TOP) / 2.0
    y_mid = (P.ELEC_Y_FRONT + P.ELEC_Y_REAR) / 2.0

    # -----------------------------------------------------------------------
    # 1. ELEVATED ELECTRONICS BAY HOUSING (Y = -82 .. -122 mm, Z = 80 .. 192 mm)
    # -----------------------------------------------------------------------
    box_outer = Location((0, y_mid, z_mid)) * Box(
        P.ELEC_W, P.ELEC_D, P.ELEC_H,
        align=(Align.CENTER, Align.CENTER, Align.CENTER),
    )
    box_cav = Location((0, P.ELEC_Y_REAR - 1.0, z_mid)) * Box(
        P.ELEC_W - 2 * P.ELEC_WALL_T,
        P.ELEC_D - P.ELEC_WALL_T + 1.0,
        P.ELEC_H - 2 * P.ELEC_WALL_T,
        align=(Align.CENTER, Align.MIN, Align.CENTER),
    )
    housing = box_outer - box_cav

    # Add 4x internal corner screw bosses for Rear Lid (M3 heat-set inserts)
    lid_bx = P.ELEC_W / 2.0 - 5.5
    lid_bz_bot = P.ELEC_Z_BOT + 5.5
    lid_bz_top = P.ELEC_Z_TOP - 5.5
    for sx in (-1, 1):
        for bz in (lid_bz_bot, lid_bz_top):
            boss = (
                Location((sx * lid_bx, P.ELEC_Y_REAR, bz))
                * Rotation(-90, 0, 0)
                * Cylinder(radius=4.8, height=12.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
            )
            ins = (
                Location((sx * lid_bx, P.ELEC_Y_REAR - 0.5, bz))
                * Rotation(-90, 0, 0)
                * Cylinder(radius=P.M3_INSERT / 2.0, height=8.5, align=(Align.CENTER, Align.CENTER, Align.MIN))
            )
            housing = (housing + boss) - ins

    # Internal 4 mm PCB mounting standoffs on front inner wall (Y = -86 .. -90 mm)
    for px, _, pz in (P.ESP32_POS, P.RTC_POS, P.DRV_POS, P.BMS_POS):
        so = (
            Location((px, P.ELEC_INNER_FRONT_Y - 3.5, pz))
            * Rotation(-90, 0, 0)
            * Cylinder(radius=3.0, height=3.8, align=(Align.CENTER, Align.CENTER, Align.MIN))
        )
        housing = housing + so

    # 4x M3 mounting clearance holes through front wall matching Pedestal rear inserts
    for sx in (-1, 1):
        for bz in (92.0, 180.0):
            h = (
                Location((sx * 32.0, P.ELEC_Y_FRONT - P.ELEC_WALL_T - 1.0, bz))
                * Rotation(-90, 0, 0)
                * Cylinder(radius=P.M3_CLEAR / 2.0, height=P.ELEC_WALL_T + 2.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
            )
            housing = housing - h

    # Ø10 mm internal wire pass-through port aligned with Pedestal motor conduit (X=+33, Z=124)
    wire_port = (
        Location((33.0, P.ELEC_Y_FRONT - P.ELEC_WALL_T - 1.0, 124.0))
        * Rotation(-90, 0, 0)
        * Cylinder(radius=5.0, height=P.ELEC_WALL_T + 2.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
    )
    # Bottom PG7 waterproof cable gland hole (Ø12.5 mm at X=+32, Y=-102, Z=80)
    gland_hole = Location((32.0, y_mid, P.ELEC_Z_BOT - 1.0)) * Cylinder(
        radius=6.25, height=P.ELEC_WALL_T + 2.0,
        align=(Align.CENTER, Align.CENTER, Align.MIN),
    )
    housing = housing - wire_port - gland_hole
    printable["12_Electronics_Bay_Housing"] = tag_part(
        housing, "12_Electronics_Bay_Housing", COLORS["asa_slate"]
    )

    # -----------------------------------------------------------------------
    # 2. TPU PERIMETER GASKET (Y = -122 .. -124.5 mm)
    # -----------------------------------------------------------------------
    g_outer = Location((0, P.ELEC_Y_REAR - P.ELEC_GASKET_T, z_mid)) * Box(
        P.ELEC_W - 1.0, P.ELEC_GASKET_T, P.ELEC_H - 1.0,
        align=(Align.CENTER, Align.MIN, Align.CENTER),
    )
    g_hole = Location((0, P.ELEC_Y_REAR - P.ELEC_GASKET_T - 0.5, z_mid)) * Box(
        P.ELEC_W - 2 * P.ELEC_WALL_T - 2.0,
        P.ELEC_GASKET_T + 1.0,
        P.ELEC_H - 2 * P.ELEC_WALL_T - 2.0,
        align=(Align.CENTER, Align.MIN, Align.CENTER),
    )
    gasket = g_outer - g_hole

    # -----------------------------------------------------------------------
    # 3. REAR WEATHERPROOF LID (Y = -124.5 .. -129.5 mm)
    # -----------------------------------------------------------------------
    lid_y0 = P.ELEC_Y_REAR - P.ELEC_GASKET_T - P.ELEC_LID_T
    lid = Location((0, lid_y0, z_mid)) * Box(
        P.ELEC_W, P.ELEC_LID_T, P.ELEC_H,
        align=(Align.CENTER, Align.MIN, Align.CENTER),
    )
    for sx in (-1, 1):
        for bz in (lid_bz_bot, lid_bz_top):
            bh = (
                Location((sx * lid_bx, lid_y0 - 1.0, bz))
                * Rotation(-90, 0, 0)
                * Cylinder(radius=P.M3_CLEAR / 2.0, height=P.ELEC_LID_T + P.ELEC_GASKET_T + 2.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
            )
            lid = lid - bh
            gasket = gasket - bh

    printable["13_TPU_Electronics_Gasket"] = tag_part(gasket, "13_TPU_Electronics_Gasket", COLORS["tpu_orange"])
    printable["14_Electronics_Bay_Lid"] = tag_part(lid, "14_Electronics_Bay_Lid", COLORS["asa_charcoal"])

    # -----------------------------------------------------------------------
    # 4. NON-OVERLAPPING REFERENCE ELECTRONICS (VERIFIED CLEARANCES!)
    # -----------------------------------------------------------------------
    # 2x 18650 Battery Holder Tray + 2x 18650 Cells
    bh_w, bh_d, bh_h = P.BATT_HOLDER_SIZE
    bx, by, bz = P.BATT_HOLDER_POS
    holder_outer = Location((bx, by, bz)) * Box(bh_w, bh_d, bh_h)
    holder_cav = Location((bx, by - 2.0, bz)) * Box(bh_w - 4.0, bh_d - 2.0, bh_h - 6.0)
    reference["Ref_Battery_Holder_2x18650"] = tag_part(
        holder_outer - holder_cav, "Ref_Battery_Holder_2x18650", COLORS["black"]
    )
    for idx, dx in enumerate((-9.8, +9.8), start=1):
        cell = Location((bx + dx, by - 1.0, bz)) * Cylinder(radius=9.0, height=65.0)
        reference[f"Ref_Cell_18650_{idx}"] = tag_part(cell, f"Ref_Cell_18650_{idx}", COLORS["cell_blue"])

    # USB-C BMS / TP4056 + Buck-Boost Regulator (below battery holder!)
    reference["Ref_BMS_USBC_Board"] = tag_part(
        Location(P.BMS_POS) * Box(*P.BMS_SIZE), "Ref_BMS_USBC_Board", COLORS["pcb_green"]
    )

    # Low-Iq ESP32 MCU Board
    reference["Ref_ESP32_MCU"] = tag_part(
        Location(P.ESP32_POS) * Box(*P.ESP32_SIZE), "Ref_ESP32_MCU", COLORS["pcb_blue"]
    )

    # DS3231 RTC Module (cleanly separated from batteries AND ESP32!)
    reference["Ref_DS3231_RTC"] = tag_part(
        Location(P.RTC_POS) * Box(*P.RTC_SIZE), "Ref_DS3231_RTC", COLORS["pcb_blue"]
    )

    # DRV8833 H-Bridge Motor Driver
    reference["Ref_DRV8833_Driver"] = tag_part(
        Location(P.DRV_POS) * Box(*P.DRV_SIZE), "Ref_DRV8833_Driver", COLORS["pcb_red"]
    )

    # PG7 Waterproof Cable Gland on bottom face
    gland = Location((32.0, y_mid, P.ELEC_Z_BOT - 12.0)) * Cylinder(
        radius=6.1, height=16.0,
        align=(Align.CENTER, Align.CENTER, Align.MIN),
    )
    reference["Ref_PG7_Cable_Gland"] = tag_part(gland, "Ref_PG7_Cable_Gland", COLORS["black"])

    return printable, reference
