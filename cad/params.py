"""
Parametric dimensions & tolerances (all units in millimeters) for the
Outdoor 1-Week Automatic Cat Food Dispenser (v2 — build123d B-Rep CAD).

Designed for:
  - Bambu Lab P1S build volume (256 x 256 x 256 mm) — every printable part fits with margin
  - Support-free modular bolt-together assembly (M3/M4 heat-set inserts)
  - Zero part collisions (mathematically verified via B-Rep intersection checks)
  - Outdoor weatherproofing, steep 39-deg anti-clog chute, dual 608ZZ bearings,
    keyed D-shaft drive, 4:1 true involute spur gears, and whisker-friendly bowl.

Coordinate convention:
  X: Left (-X, rotor access cap) to Right (+X, motor & gear pod)
  Y: Rear (-Y, electronics bay) to Front (+Y, food bowl)
  Z: Ground (Z = 0) upward (+Z)
"""

import math

# ---------------------------------------------------------------------------
# Printer & Fit Tolerances (Bambu Lab P1S — ASA / PETG / TPU 95A)
# ---------------------------------------------------------------------------
PRINT_BED_MAX = 256.0
FIT_LOOSE = 0.40        # Easy sliding/removable parts (bowl, hopper bayonet, plug)
FIT_SLIP = 0.25         # Slip fit for shafts, covers, gaskets
FIT_CLOSE = 0.15        # Close fit for bearings / magnets / gear backlash
M3_CLEAR = 3.4          # M3 bolt clearance hole diameter
M3_INSERT = 4.6         # M3 brass heat-set insert bore
M4_CLEAR = 4.5          # M4 bolt clearance hole diameter
M4_INSERT = 5.6         # M4 brass heat-set insert bore
DECK_SCREW_D = 5.2      # Anchor hole for deck/patio screws

# ---------------------------------------------------------------------------
# 1. Weighted Base + Sheltered Ant Moat + Ballast Cavity
# ---------------------------------------------------------------------------
BASE_W = 224.0          # X: -112 .. +112 mm
BASE_D = 248.0          # Y: -108 .. +140 mm (<= 256 mm P1S bed!)
BASE_Y_MIN = -108.0
BASE_Y_MAX = BASE_Y_MIN + BASE_D   # +140.0 mm
BASE_Y_MID = (BASE_Y_MIN + BASE_Y_MAX) / 2.0  # +16.0 mm

MOAT_WALL_T = 4.0
MOAT_FLOOR_T = 4.0
MOAT_RIM_H = 24.0       # Outer rim Z = 0..24 mm
MOAT_CHANNEL_W = 16.0   # Wide 16 mm x 20 mm deep water channel

ISLAND_W = BASE_W - 2 * (MOAT_WALL_T + MOAT_CHANNEL_W)  # 184 mm (X: -92..+92)
ISLAND_D = BASE_D - 2 * (MOAT_WALL_T + MOAT_CHANNEL_W)  # 208 mm (Y: -88..+120)
ISLAND_H = 34.0         # Top deck Z = 34 mm
ISLAND_SKIRT_OVERHANG = 8.0   # Overhangs moat by 8 mm at Z=29..34 to shade water
ISLAND_SKIRT_T = 5.0

BALLAST_W = 120.0       # X: -60 .. +60 mm
BALLAST_D = 68.0        # Y: -78 .. -10 mm
BALLAST_H = 20.0        # Z: 4 .. 24 mm (leaves 10 mm top deck for M4 inserts!)
BALLAST_Y = -44.0

# Pedestal-to-Base M4 bolt pattern (symmetric in X, inside pedestal base)
BASE_BOLT_XS = (-44.0, 44.0)
BASE_BOLT_YS = (-74.0, -34.0)

# ---------------------------------------------------------------------------
# 2. Whisker-Friendly Removable Stainless Steel Bowl
# ---------------------------------------------------------------------------
BOWL_Y = 48.0           # Centered cleanly in front half of base island
BOWL_OD = 132.0         # Outer body diameter (whisker-friendly shallow dish)
BOWL_RIM_OD = 140.0     # Rolled lip OD (Y = -22 .. +118 mm -> 2 mm inside island front!)
BOWL_WALL_T = 1.5
BOWL_H = 30.0           # Shallow 30 mm height
BOWL_Z_BASE = 24.0      # Sits in a 10 mm deep cradle pocket in base island (Z=24..34)
BOWL_Z_RIM = BOWL_Z_BASE + BOWL_H  # Z = 54.0 mm
BOWL_CRADLE_R = BOWL_OD / 2.0 + 1.5  # 67.5 mm (easy lift-out clearance)

# ---------------------------------------------------------------------------
# 3. Pedestal, Rotary Star Valve Chamber & Steep 39-deg Anti-Paw Chute
# ---------------------------------------------------------------------------
VALVE_Y = -42.0         # Centered safely behind bowl (bowl rear rim = -22 mm)
VALVE_Z = 152.0         # Elevated for steep 39-deg chute & easy bowl lift-out
VALVE_R_IN = 34.0       # 68 mm ID chamber
VALVE_R_OUT = 40.0      # 80 mm OD (6 mm structural wall)
VALVE_LEN_X = 60.0      # Internal width X = -30 .. +30 mm

HOUSING_W = 80.0        # Outer width X = -40 .. +40 mm (+X wall = 10 mm for 608ZZ)
PEDESTAL_Y_REAR = -82.0
PEDESTAL_Y_FRONT = -26.0  # 4 mm clear gap behind bowl rim (-22 mm)!
PEDESTAL_Z_BASE = ISLAND_H  # 34.0 mm
HOUSING_Z_TOP = 194.0   # Mating flange for modular upper funnel

# Chute geometry (steep >= 38 deg so dry kibble never clogs!)
CHUTE_IN_Y = VALVE_Y + 6.0             # -36 mm (under valve bottom)
CHUTE_IN_Z = VALVE_Z - VALVE_R_IN + 2.0  # 120 mm
CHUTE_OUT_Y = 20.0                     # Overhangs rear third of bowl (bowl center = 48 mm)
CHUTE_OUT_Z = 75.0                     # Bottom inner floor at exit -> 21 mm above bowl rim!
CHUTE_INNER_W = 48.0                   # X = -24 .. +24 mm
CHUTE_INNER_H = 26.0                   # Vertical opening height
CHUTE_WALL_T = 4.0
CHUTE_ANGLE_DEG = math.degrees(math.atan2(CHUTE_IN_Z - CHUTE_OUT_Z, CHUTE_OUT_Y - CHUTE_IN_Y))

# 608ZZ Bearings (both ends of 8 mm drive shaft!)
BEARING_OD = 22.0
BEARING_ID = 8.0
BEARING_W = 7.0
BEARING_SEAT_D = BEARING_OD + FIT_CLOSE  # 22.15 mm

# 8 mm D-Shaft (positive torque transmission — no slipping!)
SHAFT_D = 8.0
SHAFT_FLAT_DEPTH = 1.0        # 7.0 mm across flat
SHAFT_X_MIN = -44.0           # Seated inside -X cap 608ZZ bearing (X=-45..-38)
SHAFT_X_MAX = 56.0            # Extends through +X 608ZZ bearing & 48T driven gear

# TPU 95A 6-Vane Rotary Star Valve Rotor
ROTOR_HUB_R = 13.0
ROTOR_TIP_R = VALVE_R_IN - 0.35  # 33.65 mm (0.35 mm wipe clearance)
ROTOR_LEN_X = VALVE_LEN_X - 1.4  # 58.6 mm (0.7 mm axial clearance per side)
ROTOR_VANES = 6
ROTOR_VANE_T = 3.2

# Rotor Access Cap (-X removable cleaning cover, stays strictly Y > -82 mm!)
CAP_X_FACE = -HOUSING_W / 2.0  # -40.0 mm
CAP_T = 10.0                   # X = -50 .. -40 mm
CAP_BOLT_OFFSET = 30.0         # 4x M3 bolts at (VALVE_Y +- 30, VALVE_Z +- 30) -> Y=-72..-12!

# ---------------------------------------------------------------------------
# 4. Drivetrain (+X Side): N20 Geared Motor + 4:1 True Involute Spur Gears
# ---------------------------------------------------------------------------
GEAR_MODULE = 1.25
GEAR_PRESSURE_ANGLE = 20.0
GEAR_BACKLASH = 0.15
GEAR_T = 10.0
GEAR_X_CENTER = 49.0           # X = +44 .. +54 mm (4 mm standoff from housing +X wall)

GEAR_DRIVEN_TEETH = 48         # Pitch R = 30.0 mm, Tip R = 31.25 mm
GEAR_PINION_TEETH = 12         # Pitch R = 7.5 mm, Tip R = 8.75 mm
GEAR_CENTER_DIST = GEAR_MODULE * (GEAR_DRIVEN_TEETH + GEAR_PINION_TEETH) / 2.0 + 0.25  # 37.75 mm

# Position N20 pinion at 225 deg (below-rear of valve center) so pinion & motor
# stay strictly Y > -81.5 mm (zero collision with rear electronics bay at Y=-82!)
PINION_ANGLE_DEG = 225.0
PINION_Y = VALVE_Y + GEAR_CENTER_DIST * math.cos(math.radians(PINION_ANGLE_DEG))  # -68.69 mm
PINION_Z = VALVE_Z + GEAR_CENTER_DIST * math.sin(math.radians(PINION_ANGLE_DEG))  # 125.31 mm

# N20 Motor physical dimensions (12 x 10 mm gearbox + can)
N20_SHAFT_D = 3.0
N20_SHAFT_FLAT = 0.5           # 2.5 mm across flat
N20_W_Y = 12.0
N20_H_Z = 10.0
N20_GEARBOX_L = 10.0
N20_CAN_L = 16.0
N20_X_FACE = GEAR_X_CENTER + GEAR_T / 2.0 + 3.5  # X = +57.5 mm (gearbox front face)

# Hall Sensor & 6 Index Magnets (5x2 mm neodymium discs on driven gear +X face)
MAGNET_D = 5.0
MAGNET_H = 2.0
MAGNET_RING_R = 20.0
HALL_PCB_X = GEAR_X_CENTER + GEAR_T / 2.0 + 5.0  # X = +59 mm (5 mm from gear face)
HALL_PCB_Y = VALVE_Y + MAGNET_RING_R             # Directly over +Y magnet position (-22 mm)
HALL_PCB_Z = VALVE_Z

# Weatherproof Motor Pod Cover (+X side, stays strictly Y >= -81.5 mm!)
POD_X_START = HOUSING_W / 2.0  # +40.0 mm
POD_DEPTH_X = 52.0             # X = +40 .. +92 mm (clears N20 endcap at X=86.5 mm!)
POD_WALL_T = 3.5
POD_Y_MIN = -81.5              # 0.5 mm clear of rear Electronics Bay front (Y=-82.0)!
POD_Y_MAX = -2.0               # Covers driven gear (-10.75) & Hall bracket cleanly
POD_Z_MIN = 88.0               # Clears pinion, N20 bracket, lower bolts & wire conduit
POD_Z_MAX = 190.0              # Clears driven gear top (183.25)

# ---------------------------------------------------------------------------
# 5. Rear Elevated Weatherproof Electronics Bay (ZERO Collisions!)
# ---------------------------------------------------------------------------
ELEC_W = 104.0                 # X = -52 .. +52 mm (internal 96 mm)
ELEC_D = 40.0                  # Y = -82 .. -122 mm (internal 32 mm)
ELEC_H = 112.0                 # Z = 80 .. 192 mm (internal 104 mm)
ELEC_WALL_T = 4.0
ELEC_Y_FRONT = PEDESTAL_Y_REAR # -82.0 mm (bolts directly onto pedestal rear)
ELEC_Y_REAR = ELEC_Y_FRONT - ELEC_D  # -122.0 mm
ELEC_Z_BOT = 80.0
ELEC_Z_TOP = ELEC_Z_BOT + ELEC_H     # 192.0 mm
ELEC_LID_T = 5.0
ELEC_GASKET_T = 2.5

# Non-overlapping internal PCB/Battery layout (X, Y, Z centers; inner front wall Y=-86)
ELEC_INNER_FRONT_Y = ELEC_Y_FRONT - ELEC_WALL_T  # -86.0 mm
BATT_HOLDER_SIZE = (42.0, 22.0, 78.0)   # 2x 18650 holder (Y: -87 .. -109 -> 9 mm lid clearance!)
BATT_HOLDER_POS = (-24.0, ELEC_INNER_FRONT_Y - 12.0, 146.0)   # X: -45..-3, Z: 107..185

BMS_SIZE = (28.0, 5.0, 16.0)            # USB-C TP4056 + protection / boost board
BMS_POS = (-24.0, ELEC_INNER_FRONT_Y - 6.0, 94.0)             # X: -38..-10, Z: 86..102

ESP32_SIZE = (28.0, 6.0, 52.0)          # Low-Iq ESP32 board on 4 mm standoffs
ESP32_POS = (24.0, ELEC_INNER_FRONT_Y - 7.0, 158.0)           # X: +10..+38, Z: 132..184

RTC_SIZE = (22.0, 9.0, 22.0)            # DS3231 + CR2032 coin cell
RTC_POS = (15.0, ELEC_INNER_FRONT_Y - 8.5, 106.0)             # X: +4..+26, Z: 95..117

DRV_SIZE = (18.0, 5.0, 20.0)            # DRV8833 H-bridge driver
DRV_POS = (38.0, ELEC_INNER_FRONT_Y - 6.5, 106.0)             # X: +29..+47, Z: 96..116

# ---------------------------------------------------------------------------
# 6. Modular Upper Funnel (52-deg cone), Sloped Rain Hood & 2.0 L Hopper
# ---------------------------------------------------------------------------
FUNNEL_Z_BOT = HOUSING_Z_TOP   # 194.0 mm
FUNNEL_CONE_TOP = 246.0        # 52 mm rise -> > 52 deg slope from Ø136 to Ø56!
FUNNEL_COLLAR_TOP = 270.0      # Vertical collar cylinder Z = 246..270 mm (24 mm tall)
FUNNEL_BOLT_OFFSET = 33.0      # 4x M3 bolts at (0 +- 33, VALVE_Y +- 33) inside 80x80 flange

HOPPER_ID = 136.0              # R_in = 68 mm
HOPPER_OD = 142.0              # 3 mm wall
HOPPER_H = 142.0               # Internal volume = pi * 6.8^2 * 14.2 = 2.06 L!
HOPPER_Z_BOT = FUNNEL_COLLAR_TOP - 14.0  # 256.0 mm (seats 14 mm deep into bayonet collar!)
HOPPER_Z_TOP = HOPPER_Z_BOT + HOPPER_H   # 398.0 mm

# Continuously sloped rain hood (zero flat water-pooling deck! Total length = 248 mm <= 256 P1S!)
HOOD_W = 168.0                 # X = -84 .. +84 mm
HOOD_Y_REAR = -126.0           # Eave over rear electronics bay (-122)
HOOD_Y_FRONT = 122.0           # 248 mm total Y length (<= 256 P1S!), 4 mm past bowl front (+118)!
HOOD_Z_REAR_TOP = 264.0        # Continuous forward slope (9.2 deg)
HOOD_Z_FRONT_TOP = 224.0       # -> 164 mm underside clearance above bowl rim (54 mm)!
HOOD_T = 6.0
HOOD_CHEEK_DROP = 44.0         # Side wind/rain cheek shields (still >= 120 mm cat headroom!)

# Weatherproof Domed Lid + Desiccant Basket
LID_OD = 156.0                 # Overhangs hopper OD (142 mm) by 7 mm all around
LID_Z_BOT = HOPPER_Z_TOP - 12.0  # 386.0 mm (skirts 12 mm down over hopper rim)
LID_Z_TOP = HOPPER_Z_TOP + 16.0  # 414.0 mm
DESICCANT_OD = 56.0
DESICCANT_H = 22.0
