# Outdoor 1-Week Automatic Cat Food Dispenser (v2) — Complete Assembly & Electronics Guide

![Hero Assembled Cat Food Dispenser](renders_v2/01_hero_assembled.png)

> **Build Summary**
> - **3D-Printed Parts:** 22 core printable parts (including `09b_GM16_050_Motor_Mount`, extended 72 mm `10_Motor_Pod_Cover`, support-free split `20_Hopper_Weatherproof_Lid` + `20b_Hopper_Lid_Handle`, and optional printed `22_Printed_D_Shaft_8mm_3mmCore`; all ≤ 248 mm for Bambu Lab P1S, zero B-Rep collisions across all 45 printable + reference parts)
> - **Controller & Drive:** Seeed Studio XIAO ESP32C3 · **IRLU7843** Logic-Level N-MOSFET (low-side switch, `< 1 µA` idle drain) · **Chihai GM16-050** High-Torque Gearmotor (4:1 involute gears) · **A3144** Bare TO-92 Hall Sensor (6 magnets, high-side `5 V` power-gated via `D7` + `Q1`/`Q2`) · **SW2** Manual Feed / BLE Microswitch
> - **Power & Standby:** 2× 18650 Li-Ion Cells in 2S (7.4 V nom / 8.4 V max) · 2S BMS · 5V Buck · `300 kΩ / 100 kΩ` battery ADC (`D2`) · **`0.3 mA` measured deep sleep** (~5–6+ months on 2S 18650 cells)
> - **Control & Configuration:** Native Android BLE app (`android-app/`) + Web Bluetooth fallback (`app/index.html`) · Zero-crossing `40 × 60 mm` socketed perfboard carrier with pluggable JST-XH harnesses

---

## 1. Safety & Pre-Build Checklist

> [!CAUTION]
> **Lithium-Ion (2S 18650), XIAO ESP32C3 & MOSFET Safety Warnings — Read Before Soldering**
> 1. **NEVER connect 2S battery voltage (6.0–8.4 V) directly to the Seeed XIAO ESP32C3 `BAT+` or `5V` pins.** The XIAO `BAT+` pad is strictly for a single 1S LiPo/Li-Ion cell (3.7–4.2 V). Feeding 8.4 V into `BAT+` or `5V` will permanently destroy the board. Always step 2S down to **5.00 V** through the 5V buck converter first.
> 2. **Verify your 5V buck output with a multimeter BEFORE inserting the XIAO.** Adjustable buck modules (like Mini360) often ship preset to 12 V or pass-through.
> 3. **Flyback diode `D2` (`1N5819` or `1N4007`) across the GM16-050 motor is MANDATORY.** Install its **cathode (silver/white stripe) toward `VBAT` (`M+`)** and **anode toward IRLU7843 Drain (`M-`)**. Running a DC motor on a MOSFET without a flyback diode sends inductive voltage spikes that reset the ESP32-C3 or destroy the MOSFET.
> 4. **Switched 5 V A3144 rule:** Power A3144 Pin 1 (`VCC`) from **switched 5.0 V** via the `D7` → `Q1` (NPN) + `Q2` (PNP) high-side gate (classic A3144 requires ≥ 4.5 V; switching it off in deep sleep eliminates its ~4 mA quiescent draw!), and pull open-collector Pin 3 (`OUT`) up **strictly to `D7` (`3.3 V` awake / `0 V` asleep)** via `R3 (10 kΩ)`—NEVER pull `OUT` up to 5 V!
> 5. **Snap the external U.FL antenna onto the XIAO ESP32C3 BEFORE powering it on.** Running Wi-Fi/BLE without the antenna attached can damage its RF stage.
> 6. **Use matched 18650 cells** (same model, age, and resting voltage within 0.05 V), and **flip `SW1` OFF before plugging USB-C into a PC** (with inline `D1: 1N5819` on XIAO `5V` so USB cannot back-feed the buck regulator).

---

## 2. Bill of Materials (BOM)

### 2.1 3D-Printed Parts (`exports/parts/` or `exports/cat_feeder_printable.3mf`)

| # | Part Filename | Qty | Recommended Material | Suggested Print Settings | Notes |
|---:|---|---:|---|---|---|
| 01 | `01_Base_AntMoat` | 1 | ASA (Charcoal) | 0.20 mm, 4 walls, 20% gyroid | Watertight moat: use ≥ 4 walls & 5 bottom layers |
| 02 | `02_Base_Ballast_Plug` | 1 | ASA (Slate) | 0.20 mm, 3 walls, 20% | Seals bottom ballast cavity flush |
| 03 | `03_Main_Pedestal_Valve_Body` | 1 | PETG (Light Grey) | 0.20 mm, 4 walls, 20% | Food-contact; prints upright, check chute ceiling |
| 04 | `04_Rotor_Access_Cap` | 1 | ASA (Charcoal) | 0.20 mm, 4 walls, 25% | Holds `-X` 608ZZ bearing on interior `+X` pocket |
| 05 | `05_TPU_Rotary_Star_Valve` | 1 | TPU 95A (Orange) | 0.20 mm, 3 walls, 25% | **5-vane split-finger comb rotor** (11 mm kibble jam-free) |
| 06 | `06_PETG_AntiPaw_Flap` | 1 | PETG (Orange/Grey) | 0.16 mm, 3 walls, 100% | Ultra-light 0.9 mm blade; hinges on raw 1.75 mm filament pin |
| 07 | `07_Gear_Driven_48T` | 1 | PETG or ASA (Teal) | 0.16 mm, 4 walls, 35% | Print flat on face; 6 magnet pockets facing up |
| 08 | `08_Gear_Pinion_12T` | 1 | PETG or ASA (Teal) | 0.12–0.16 mm, 4 walls, 100% | Print flat; keyed 3 mm D-bore (fits GM16-050 & N20) |
| 09b | `09b_GM16_050_Motor_Mount` | 1 | ASA or PETG (Slate) | 0.20 mm, 4 walls, 40% | Drop-in mount for **Chihai GM16-050** (reuses existing M3 inserts) |
| 10 | `10_Motor_Pod_Cover` | 1 | ASA (Charcoal) | 0.20 mm, 3 walls, 20% | Extended **72 mm** bay (`68.5 mm` clear for 65 mm GM16-050); deep bolt wells + Hall boss |
| 11 | `11_TPU_Motor_Pod_Gasket` | 1 | TPU 95A (Orange) | 0.20 mm, 100% infill | 2.0 mm perimeter weather seal |
| 12 | `12_Electronics_Bay_Housing` | 1 | ASA (Slate) | 0.20 mm, 4 walls, 20% | Internal 96 × 104 × 36 mm bay |
| 13 | `13_TPU_Electronics_Gasket` | 1 | TPU 95A (Orange) | 0.20 mm, 100% infill | 2.5 mm rear lid weather seal |
| 14 | `14_Electronics_Bay_Lid` | 1 | ASA (Charcoal) | 0.20 mm, 4 walls, 20% | 4-bolt rear service cover |
| 15 | `15_Upper_Funnel_Bayonet` | 1 | PETG (Light Grey) | 0.20 mm, 3 walls, 20% | 51° cone + 3-lug twist-lock collar |
| 16 | `16_Sloped_Rain_Hood` | 1 | ASA (Charcoal) | 0.20 mm, 4 walls, 20% | 9.2° continuous slope, 248 mm length |
| 17 | `17_TPU_Hopper_Seal` | 1 | TPU 95A (Orange) | 0.20 mm, 100% infill | Lower bayonet collar O-ring (2.4 mm) |
| 18 | `18_Hopper_2L_Clear` | 1 | Clear PETG | 0.20 mm, 3–4 walls, slow speed | 2.06 L hopper with 3 bottom & 3 top bayonet pins |
| 19 | `19_TPU_Lid_Gasket` | 1 | TPU 95A (Orange) | 0.20 mm, 100% infill | Upper lid rim O-ring (2.4 mm) |
| 20 | `20_Hopper_Weatherproof_Lid` | 1 | ASA (Charcoal) | 0.20 mm, 4 walls, 20% | **Print upside-down (0% supports!)** — flat top + 45° bevel + handle glue pocket |
| 20b | `20b_Hopper_Lid_Handle` | 1 | ASA (Slate/Charcoal) | 0.20 mm, 4 walls, 25% | **Print upside-down (0% supports!)** — glue into lid alignment pocket |
| 21 | `21_Desiccant_Basket` | 1 | PETG (Light Grey) | 0.20 mm, 3 walls, 20% | Snaps into underside ring of lid |
| 22 | `22_Printed_D_Shaft_8mm_3mmCore` *(opt.)* | 0–1 | PETG or ASA | 0.16 mm, 100%, flat on D-flat | Optional 3D-printed 8 mm D-shaft reinforced with Ø3 mm steel rod |

> [!TIP]
> **Outdoor & Food-Safety Filament Choice:** Use **ASA** for outer UV-exposed shells (base, hood, lid, covers, electronics bay) and **natural/light PETG** for food-contact surfaces (pedestal/chute, funnel, flap, clear hopper, desiccant basket). Dry TPU 95A before printing so the split-finger comb rotor vanes and gaskets remain clean and string-free.

### 2.2 Mechanical Hardware & Fasteners (Stainless Steel A2/304 Recommended)

| Item | Specification | Qty | Where Used |
|---|---|---:|---|
| Brass Heat-Set Inserts (M4) | M4 × 8 mm (for Ø5.6 mm bore) | 4 | `01_Base_AntMoat` top deck |
| Brass Heat-Set Inserts (M3) | M3 × 5–6 mm (for Ø4.6 mm bore) | 26 | Base ballast (4), Pedestal (18), Electronics Bay (4) |
| M4 × 12 mm SHCS Bolts | Socket head cap screw, stainless | 4 | Pedestal base flange → Base island |
| M3 × 8 mm SHCS Bolts | Socket head cap screw, stainless | 6 | Ballast plug (4), GM16-050 motor mount (2) |
| M2 × 5–6 mm Screws | Pan/socket head | 2 | Fastens Chihai GM16-050 faceplate to `09b_GM16_050_Motor_Mount` |
| M3 × 10 mm SHCS Bolts | Socket head cap screw, stainless | 4 | Electronics bay housing → Pedestal rear |
| M3 × 12 mm SHCS Bolts | Socket head cap screw, stainless | 8 | Upper funnel flange (4), Electronics bay lid (4) |
| M3 × 16–20 mm SHCS Bolts | Socket head cap screw, stainless | 8 | Rotor access cap (4) + extended `10_Motor_Pod_Cover` recessed corner wells (4) |
| 608ZZ Ball Bearings | 8 mm ID × 22 mm OD × 7 mm W | 2 | Pedestal `+X` drive wall & Rotor Access Cap `-X` |
| 8 mm D-Shaft *(or Ø3×100 mm steel rod)* | Ø8×100 mm D-shaft (or `22_Printed_D_Shaft` + Ø3 mm rod) | 1 | Connects 5-vane Comb Rotor → 48T Driven Gear |
| Raw 1.75 mm Filament Pin | ~56 mm length of straight PETG/ASA filament | 1 | Hinge pin for `06_PETG_AntiPaw_Flap` |
| Neodymium Disc Magnets | Ø5 mm × 2 mm thick (N35–N52) | 6 | Pressed/glued into `07_Gear_Driven_48T` pockets |
| Stainless Steel Cat Bowl | Ø132 mm body, Ø140 mm rolled rim, 30 mm tall | 1 | Drops into front base cradle (whisker-friendly) |
| PG7 Waterproof Cable Gland | Fits Ø12.5 mm hole (or PG7 blind plug) | 1 | Bottom of `12_Electronics_Bay_Housing` |
| Ballast Material & Silica Gel | ~1–1.5 kg sand/washers + 2–3× 10 g silica packets | 1 lot | Base ballast cavity & lid desiccant basket |

### 2.3 Electronics & Perfboard Carrier BOM

| Component | Exact Specification | Qty | Purpose / Notes |
|---|---|---:|---|
| **Seeed Studio XIAO ESP32C3** | Includes external **U.FL antenna** & male headers | 1 | Main microcontroller (Wi-Fi/BLE + deep sleep) |
| **IRLU7843 N-Channel MOSFET** | **TO-251 (IPAK)** Logic-Level (`30 V`, `Vgs(th) 1.5–2.3 V`, `≤ 3.3 mΩ`) | 1 | Low-side motor switch (`< 1 µA` idle drain, zero 2.4 V H-bridge drop!) |
| **Chihai GM16-050 Gearmotor** | High-torque 16 mm geared motor, 3 mm D-shaft | 1 | Drives 12T/48T 4:1 spur gears smoothly through 11 mm kibble |
| **A3144 Hall Effect Sensor** | **Bare 3-pin TO-92** unipolar open-collector sensor | 1 | Powered at switched **5.0 V** via `Q1/Q2`, `OUT` pulled up to **`D7`** (`6` pulses/rev) |
| **Hall Power Gate (`Q1` & `Q2`)** | **`Q1`**: NPN (`BC547`/`2N2222`/`S8050`) · **`Q2`**: PNP (`BC556`/`BC557`/`BC558`/`2N3906`) | 2 | High-side `5.0 V` A3144 switch driven by `D7` (`0 µA` off → **`0.3 mA` total deep sleep!**) |
| **Microswitch (`SW2`)** | Momentary SPDT/SPST microswitch (`NO` + `COM`) | 1 | Short press = 1 feed round · **Hold 3 s = BLE config mode (5 min)** |
| **18650 Li-Ion Cells + 2S Holder** | Matched pair (2600–3500 mAh) + series holder with `BM` tap | 1 set | **2S** pack (`6.0–8.4 V`, nominal `7.4 V`) |
| **2S Li-Ion BMS Board** | 2S 3A–10A protection (`B+`, `BM`, `B-`, `P+`, `P-`) | 1 | Over-charge, over-discharge, & short protection |
| **8.4 V 2S Li-Ion Charger** | Dedicated 8.4 V CC/CV charger | 1 | Charges pack via BMS `P+`/`P-` |
| **5V DC-DC Buck Converter** | Compact step-down (`Pololu D24V5F5` or `Mini360/MP1584`) | 1 | Steps 6.0–8.4 V → regulated **5.00 V** for XIAO & A3144 `VCC` |
| **Diodes (`D1` & `D2`)** | **2× `1N5819`** Schottky (or `1× 1N5819` for `D1` + `1× 1N4007` for `D2`) | 2 | `D1`: USB back-feed blocker on XIAO `5V`; **`D2`: Mandatory motor flyback** |
| **SPST Mini Power Switch (`SW1`)** | Slide or rocker switch (≥ 2 A) | 1 | Cuts battery power during USB flashing & maintenance |
| **FR4 Perfboard (2.54 mm)** | **`40 × 60 mm`** double-sided plated-through protoboard | 1 | Modular carrier board (replaces custom PCB!) |
| **2.54 mm Female Headers** | 7-pin female header strips | 2 | Socketed mount for XIAO ESP32C3 |
| **JST-XH 2.54 mm Sets** | 2-pin (×3: BMS, Motor, Microswitch) + 3-pin (×1: A3144) | 4 sets | Clean pluggable off-board wire harnesses (`J1`–`J4`) |
| **Capacitors** | 1× `100 µF 16V` electrolytic (`C1`) · 2× `0.1 µF` ceramic (`C2` ADC filter + motor EMI) | 3 | Bulk motor decoupling (`VBAT`), ADC noise filter (`D2→GND`), motor brush EMI |
| **Resistors (¼ W)** | **`1× 220 Ω` (`R1`)** · **`4× 10 kΩ` (`R2`, `R3`, `R6`, `R8`)** · **`1× 4.7 kΩ` (`R7`)** · **`1× 300 kΩ` (`R4`)** · **`1× 100 kΩ` (`R5`)** | 8 | `R1` gate, `R2` `D3` pull-down, `R3` A3144 `D7` pull-up, `R4/R5` 4:1 battery ADC divider, `R6/R7/R8` `Q1/Q2` 5V Hall gate |
| **Optional DS3231 Mini RTC** | I2C RTC module + CR2032 coin cell | 0–1 | Optional offline schedule timekeeping (`D4`/`D5`) |
| **Consumables** | 22 AWG silicone wire, 26 AWG hookup wire, heat-shrink, CA glue, 3M VHB | — | Assembly & weather-resistant routing |

### 2.4 Tools Needed
- Soldering iron with heat-set insert tip (M3 & M4) + rosin-core solder
- Digital multimeter (mandatory for verifying **5.00 V** buck output & magnet polarity)
- Hex drivers (1.5 / 2.5 / 3.0 mm) · Wire strippers · Flush cutters · Small pliers · JST crimper (or pre-crimped JST-XH pigtails)
- USB-C **data** cable (not charge-only) for programming the XIAO ESP32C3

---

## 3. Exploded Assembly Overview

![Exploded Assembly](renders_v2/05_exploded_assembly.png)

Use the exploded view above to identify how the five modular sub-assemblies bolt together around `03_Main_Pedestal_Valve_Body`:
1. **Bottom:** `01_Base_AntMoat` + `02_Base_Ballast_Plug` + removable `Ref_Stainless_Bowl`
2. **Center (`-X` side):** `05_TPU_Rotary_Star_Valve` (5-vane comb) + 8 mm D-shaft + 2× 608ZZ bearings + `04_Rotor_Access_Cap` + `06_PETG_AntiPaw_Flap`
3. **Right (`+X` side):** `07_Gear_Driven_48T` (with 6 magnets) + `08_Gear_Pinion_12T` + `09b_GM16_050_Motor_Mount` + Chihai GM16-050 motor + A3144 Hall sensor + `11_TPU_Motor_Pod_Gasket` + `10_Motor_Pod_Cover`
4. **Rear (`-Y` side):** `12_Electronics_Bay_Housing` + 2S battery/BMS + perfboard carrier + `SW2` microswitch + `13_TPU_Electronics_Gasket` + `14_Electronics_Bay_Lid`
5. **Top:** `15_Upper_Funnel_Bayonet` + `16_Sloped_Rain_Hood` + `17_TPU_Hopper_Seal` + `18_Hopper_2L_Clear` + `19_TPU_Lid_Gasket` + `21_Desiccant_Basket` + `20_Hopper_Weatherproof_Lid` + `20b_Hopper_Lid_Handle`

---

## 4. Mechanical Assembly (Step-by-Step)

### Step 1 — Install All 30 Brass Heat-Set Inserts
Set your soldering iron to **~210–225 °C** for PETG or **~235–250 °C** for ASA. Press each insert straight and flush with the surface:

| Part | Insert Size | Qty | Exact Locations |
|---|---:|---:|---|
| `01_Base_AntMoat` (top island) | **M4** | 4 | 4× pedestal mounting holes on upper island deck |
| `01_Base_AntMoat` (underside) | **M3** | 4 | 4× corners of the recessed bottom ballast lip |
| `03_Main_Pedestal_Valve_Body` (top) | **M3** | 4 | 4× corners of the top square funnel flange |
| `03_Main_Pedestal_Valve_Body` (`-X` side) | **M3** | 4 | 4× circular mounting ears around the open valve bore |
| `03_Main_Pedestal_Valve_Body` (`+X` side) | **M3** | 2 | 2× lower-center holes for `09b_GM16_050_Motor_Mount` |
| `03_Main_Pedestal_Valve_Body` (`+X` side) | **M3** | 4 | 4× outer corners of the flat motor-pod backing plate |
| `03_Main_Pedestal_Valve_Body` (rear `-Y`) | **M3** | 4 | 4× holes on rear pedestal wall for the electronics bay |
| `12_Electronics_Bay_Housing` (rear rim) | **M3** | 4 | 4× internal corner screw bosses for the rear lid |

### Step 2 — Weighted Base, Ballast Cavity & Pedestal Mount
1. Flip `01_Base_AntMoat` upside down, fill the `100 × 48 × 20 mm` ballast cavity with dry sand/gravel/steel washers (~1–1.5 kg), and bolt on `02_Base_Ballast_Plug` with **4× M3 × 8 mm** bolts.
2. Flip upright and fasten `03_Main_Pedestal_Valve_Body` onto the rear island deck (chute pointing forward `+Y`) with **4× M4 × 12 mm** bolts.

### Step 3 — 5-Vane Split-Finger Comb Rotor, Dual 608ZZ Bearings & PETG Anti-Paw Flap

![Cutaway Cross Section](renders_v2/04_cutaway_cross_section.png)

1. **Install `06_PETG_AntiPaw_Flap`:** Align the flap's hinge barrel inside the upper exit of the chute and slide a ~56 mm straight piece of raw **1.75 mm filament** through the chute side hinge holes and the flap barrel. Dab a tiny drop of CA glue or melt the outer tips slightly so the pin cannot walk out. Confirm the featherweight PETG flap swings outward effortlessly on 11 mm pellets.
2. **Press both 608ZZ Bearings:**
   - Seat one **608ZZ bearing** flush into the `+X` bearing pocket of `03_Main_Pedestal_Valve_Body`.
   - Seat the second **608ZZ bearing** into the **interior `+X` face pocket** of `04_Rotor_Access_Cap`.
3. **Assemble the 8 mm D-Shaft & `05_TPU_Rotary_Star_Valve`:**
   - If using `22_Printed_D_Shaft_8mm_3mmCore`, press a Ø3 × 100 mm steel rod inside its core bore first (epoxy/CA optional).
   - Slide `05_TPU_Rotary_Star_Valve` onto the 8 mm D-shaft (aligned on the flat; note the 30° swept comb fingers trail backward relative to forward `+Y` top rotation), insert from `-X` through the `+X` 608ZZ bearing, and bolt on `04_Rotor_Access_Cap` with **4× M3 × 16 mm** bolts.
4. **Free-spin test:** Spin the protruding `+X` D-shaft by hand—the 5-vane comb rotor should spin freely with ~1.0 mm radial tip clearance and zero binding.

### Step 4 — `+X` Drivetrain: 48T/12T Gears, Index Magnets & Chihai GM16-050 Motor

![Drivetrain Closeup](renders_v2/03_drivetrain_closeup.png)

> [!IMPORTANT]
> **Magnet Polarity Rule (Critical for Unipolar A3144 Hall Sensors):**
> The **A3144** only triggers when a **South magnetic pole** faces its **flat/beveled marked front face**! Before gluing the 6× Ø5 × 2 mm magnets into `07_Gear_Driven_48T`, test one magnet in front of your powered A3144 (see Section 7.4) to find the triggering face, stack all 6 magnets together, mark the matching face on all 6, and glue **all 6 magnets with that SAME face pointing outward (`+X`)**!

1. **Glue the 6 Index Magnets** flush into the 6 pockets on the `+X` face of `07_Gear_Driven_48T` (identical pole outward) and slide the gear onto the `+X` 8 mm D-shaft (`X = 44..54 mm`).
2. **Prepare the Chihai GM16-050 Motor:**
   - Solder a **`0.1 µF` ceramic capacitor** directly across the two motor terminals to suppress brush EMI.
   - Solder two **~200 mm lengths of 22 AWG silicone wire** to the motor terminals, insulate with heat-shrink, and crimp a 2-pin JST-XH plug (`J2`).
3. **Mount the GM16-050 & 12T Pinion:**
   - Fasten the GM16-050 front gearbox face to `09b_GM16_050_Motor_Mount` with **2× M2 × 5–6 mm screws** (the mount has 4 counterbored M2 holes so either horizontal or vertical gearbox clocking fits), and loop a small zip-tie through the underside slot around the 050 can if desired.
   - Slide `08_Gear_Pinion_12T` onto the 3 mm D-shaft and bolt `09b_GM16_050_Motor_Mount` to the `+X` pedestal wall with **2× M3 × 8 mm** bolts. Confirm smooth gear mesh.
4. **Mount the Bare TO-92 A3144 Hall Sensor:**
   - Solder three **~220 mm lengths of 26 AWG wire** (`5V`, `GND`, `OUT`) onto the A3144 legs with heat-shrink on each leg so they cannot short.
   - Position the A3144 in the internal Hall boss of the extended **`10_Motor_Pod_Cover`** (`72 mm` depth, `68.5 mm` clear for the 65 mm GM16-050 + leads) with its **flat/beveled marked face pointing `-X` directly toward the 48T gear's magnet ring** (~3–5 mm air gap, `R = 23 mm` from the 8 mm shaft center). After confirming Hall pulses in Section 7.4, install `11_TPU_Motor_Pod_Gasket` and bolt `10_Motor_Pod_Cover` down using **4× M3 × 16–20 mm** bolts seated inside the deep recessed corner bolt wells.
5. **Route Wires Through the Ø10 mm Conduit:** Pass the GM16-050 (`J2`) and A3144 (`J3`) leads through the internal conduit (`Y = -71, Z = 124 mm`) into the rear electronics bay.

### Step 5 — Mount the Rear Electronics Bay Housing
1. Pass the motor and A3144 leads into `12_Electronics_Bay_Housing` and bolt the housing to the rear `-Y` pedestal wall with **4× M3 × 10 mm** bolts.
2. Install the PG7 cable gland (or blind plug) in the bottom Ø12.5 mm hole.

---

## 5. Electronics Assembly (IRLU7843 N-MOSFET Drive — No Custom PCB!)

![Rear Electronics Bay Open](renders_v2/02_rear_electronics_open.png)

### 5.1 Why the Single IRLU7843 N-MOSFET Beats the L293D Here
Because the promoted **Option 1B split-finger comb rotor** + **Chihai GM16-050** feeds 11 mm pellets smoothly without jamming, replacing the L293D H-bridge with a single logic-level **`IRLU7843`** N-MOSFET low-side switch solves three problems at once:
1. **Zero motor-driver standby drain:** `< 1 µA` idle leakage vs. the L293D's `~35–60 mA` continuous quiescent drain!
2. **Full battery voltage & torque to the GM16-050:** The IRLU7843 drops `< 0.01 V` (`Rds(on) ≈ 3–8 mΩ`) instead of the L293D's `~2.0–2.6 V` bipolar Darlington drop—and handles tens of amps effortlessly without getting warm.
3. **Half the wiring on a `40 × 60 mm` perfboard:** Leaves generous room for the XIAO female sockets, 5V buck, JST plugs `J1`–`J4`, and future upgrades (like an RTC or battery-voltage divider).

![Perfboard Carrier and Bay Layout](docs/diagrams/perfboard_layout.svg)

### 5.1.1 Hole-by-Hole Universal Perfboard Layout & Mirrored Solder-Side Wiring (`40 × 60 mm`, `14 × 20` Grid)

Use the hole-by-hole diagram below to build the carrier on a standard **`40 × 60 mm` (14 × 20 hole, 2.54 mm pitch)** double-sided FR4 universal perfboard. Every component gets its own dedicated hole (one lead per hole), the high-current motor/battery loop (`VBAT`, `GND`, `Drain`) stays tightly grouped on the right, and **zero bottom-side wires cross anywhere on the board**:

![Optimal 14x20 Perfboard Layout and Mirrored Solder-Side Wiring](docs/diagrams/perfboard_wiring_grid.svg)

---

### 5.2 Complete Wiring Schematic & `D7` High-Side 5 V Hall Power Gate

![Complete Electronics Wiring Schematic](docs/diagrams/wiring_schematic.svg)

To eliminate the A3144 Hall sensor's continuous ~4 mA quiescent draw during sleep while still feeding it the full **5.0 V** required by its datasheet (≥ 4.5 V), **`D7 (GPIO20)`** drives a 2-transistor high-side `5.0 V` power switch (`Q1` NPN + `Q2` PNP) and also supplies the `3.3 V` top of `R3 (10 kΩ)`:
- **Awake (`D7 = HIGH`, 3.3 V):** `Q1` saturates → pulls `Q2` base low through `R7 (4.7 kΩ)` → `Q2` switches **5.0 V** cleanly to `J3 Pin 1` (`A3144 VCC`), and `R3` pulls `A3144 OUT` up to `3.3 V`.
- **Deep Sleep (`D7 = LOW` + `gpio_hold_en`):** `Q1` is OFF → `R8 (10 kΩ)` holds `Q2` base at `5.0 V` (`Q2` OFF, `0 µA`) → `A3144 VCC = 0 V` and `R3 = 0 V` → **verified total system deep-sleep draw = `0.3 mA`** (~5–6+ months standby on 2S 18650 cells!).

![D7 High-Side 5V Power Gate for A3144 Hall Sensor](docs/diagrams/a3144_d7_power_gate.svg)

---

### 5.3 Master Pin-to-Pin Connection Tables

#### A. Power Distribution (2S 18650 → 2S BMS → 5V Buck → XIAO, A3144 & Motor)

| From | Pin / Pad | To | Pin / Pad | Wire / Notes |
|---|---|---|---|---|
| 2S Battery Holder | Cell 1 `+` (Pack Pos) | 2S BMS | `B+` | 22 AWG Red |
| 2S Battery Holder | Center Tap (Cell 1 `−` / Cell 2 `+`) | 2S BMS | `BM` (or `B1`) | 24 AWG Violet/Yellow |
| 2S Battery Holder | Cell 2 `−` (Pack Neg) | 2S BMS | `B-` | 22 AWG Black |
| 2S BMS | `P+` | `SW1` → `J1` Pin 1 (`VBAT`) | `VBAT` Bus | 22 AWG Red (`6.0–8.4 V`) |
| 2S BMS | `P-` | `J1` Pin 2 → Star `GND` | `GND` Bus | 22 AWG Black |
| `VBAT` Bus | `VBAT` | 5V Buck `IN+` **AND** `J2` Pin 1 (`M+`) | Motor `+` & Buck | Add **`C1: 100 µF 16V`** across `VBAT` & `GND`! |
| **5V Buck `OUT`** | **5.00 V** *(verify first!)* | **`D1 (1N5819)` Anode → Cathode → XIAO `5V`** | XIAO `5V` (`VBUS`) | Stripe (cathode) faces **XIAO `5V`**! |
| **5V Buck `OUT`** | **5.00 V** *(before `D1`)* | **`Q2` (PNP) Emitter & `R8 (10 kΩ)` → `Q2` Collector → `J3` Pin 1 (`A3144 VCC`)** | Switched A3144 `5.0 V` | Driven by `D7` → `R6` → `Q1` → `R7` → `Q2` (`0 µA` in deep sleep!) |

#### B. Seeed Studio XIAO ESP32C3 GPIO Assignment (Zero Strapping Conflicts)

| XIAO Pin | ESP32-C3 GPIO | Connected To | Function & Passive Components |
|---|---|---|---|
| **`5V`** | Power In | 5V Buck `OUT` via `D1 (1N5819)` | Regulated 5.0 V supply (cathode toward XIAO) |
| **`GND`** | Ground | Perfboard Star `GND` | Common ground for BMS, Buck, MOSFET, `Q1`, A3144, SW2 |
| **`3V3`** | 3.3 V Out | *(Unconnected / spare)* | Not used for `R3` (switched via `D7` to prevent sleep leakage) |
| **`D1`** | `GPIO3` | **Microswitch `SW2` (`NO`)** (`J4` Pin 1) | `INPUT_PULLUP` (deep-sleep wake!); short press = feed, **hold 3 s = BLE config (5 min)** |
| **`D2`** | `GPIO4` (`ADC1_CH4`) | **2S Battery Voltage Divider** (`R4/R5/C2`) | **`R4 = 300 kΩ` (`VBAT → D2`)**, **`R5 = 100 kΩ` + `C2 = 0.1 µF` (`D2 → GND`)** (`4.000:1`, non-strapping!) |
| **`D3`** | `GPIO5` | **`R1 (220 Ω)` → IRLU7843 Pin 1 (`Gate`)** | Motor ON/OFF, PWM speed & 2-stage unclog pulses; **`R2: 10 kΩ` (`D3 → GND`)** |
| **`D4`** | `GPIO6` | **A3144 Pin 3 (`OUT`)** (`J3` Pin 2) | Active-LOW Hall interrupt (`6` pulses = `1` rev = `5` pockets); **`R3: 10 kΩ` pull-up to `D7`** |
| **`D7`** | `GPIO20` | **`R6 (10 kΩ)` → `Q1` Base** & **`R3 (10 kΩ)` top** | **Hall 5 V Power Gate** (`HIGH` awake → `5.0 V` to A3144; `LOW` + held in deep sleep → `0.3 mA` total!) |
| `D5` / `D10` | `GPIO7` / `10` | Spare GPIOs | Available for optional status LED or future expansion |
| `D0`, `D8`, `D9` | `GPIO2`, `8`, `9` | **LEAVE UNCONNECTED** | ESP32-C3 boot strapping pins (`D9` = onboard `BOOT`) |
| `D6` | `GPIO21` | **LEAVE UNCONNECTED** | Emits ROM UART0 boot log at startup |

#### C. Component Pinouts — Check Orientation Twice!

1. **IRLU7843 N-MOSFET (TO-251 / IPAK)** — *holding the package with the printed front facing you and legs pointing down:*
   - **Pin 1 (Left) = `Gate (G)`** ← from `R1 (220 Ω)` ← XIAO `D3 (GPIO5)` (with `R2: 10 kΩ` from `D3` to `GND`)
   - **Pin 2 (Center / Metal Tab) = `Drain (D)`** → `J2` Pin 2 (`GM16-050 Motor M-`) **AND** `D2` Flyback Diode **Anode**
   - **Pin 3 (Right) = `Source (S)`** → Star `GND` (22 AWG)
   - **Flyback Diode `D2` (`1N5819` or `1N4007`):** **Cathode (striped end) → `VBAT` (`J2` Pin 1 / `M+`)**, **Anode → `Drain` (`J2` Pin 2 / `M-`)**.
   - *(Note: The metal back tab is electrically connected to `Drain`! Make sure the tab cannot touch `GND`, `VBAT`, or any other component.)*

2. **Bare TO-92 A3144 Hall Sensor** — *holding the sensor with the beveled/marked flat face pointing toward you and legs pointing down:*
   - **Pin 1 (Left) = `VCC`** → **Switched `5.0 V`** (`Q2` Collector via `J3` Pin 1)
   - **Pin 2 (Center) = `GND`** → **Star `GND`**
   - **Pin 3 (Right) = `OUT` (open-collector)** → **XIAO `D4 (GPIO6)`** + **`R3 (10 kΩ)` pull-up to XIAO `D7`**

3. **Hall 5 V Power Gate Transistors (`Q1` NPN & `Q2` PNP, TO-92)** — *flat face toward you, legs down (verify your exact part's datasheet!):*
   - **`Q1` (`BC547` / `BC548` = `C-B-E`; `2N2222` / `S8050` = `E-B-C`):** Base ← `R6 (10 kΩ)` ← `D7` · Emitter → `GND` · Collector → `R7 (4.7 kΩ)` → `Q2` Base
   - **`Q2` (`BC556` / `BC557` / `BC558` = `C-B-E`; `2N3906` / `S8550` = `E-B-C`):** Emitter → `5.0 V` (before `D1`) · Base ← `R7 (4.7 kΩ)` + `R8 (10 kΩ)` pull-up to `5.0 V` · Collector → `J3` Pin 1 (`A3144 VCC`)

4. **Microswitch `SW2` (Feed & BLE Config Button — `J4`):**
   - **`COM`** → **`GND`**
   - **`NO` (Normally Open)** → **XIAO `D1 (GPIO3)`** *(leave `NC` unconnected)*

---

## 6. Upper Funnel, Rain Hood, 2 L Hopper & Final Assembly

*(Complete mechanical bring-up & electronics testing in Section 7 before locking the hopper on top!)*
1. Bolt `15_Upper_Funnel_Bayonet` onto the top of `03_Main_Pedestal_Valve_Body` (**4× M3 × 12 mm**).
2. Lower `16_Sloped_Rain_Hood` over the funnel collar (long overhang forward `+Y` over the bowl).
3. Seat `17_TPU_Hopper_Seal`, press `18_Hopper_2L_Clear` down, and twist **18° clockwise** to lock.
4. Glue **`20b_Hopper_Lid_Handle`** into the stepped alignment pocket on top of **`20_Hopper_Weatherproof_Lid`** (CA glue or acetone/ASA weld; both parts print upside-down with 0% supports). Load silica gel packets into `21_Desiccant_Basket`, snap it under the lid, seat `19_TPU_Lid_Gasket`, and twist **18° clockwise** to seal.
5. Drop the Ø140 mm stainless bowl into the front cradle and fill the perimeter ant moat with water.

---

## 7. Programming the XIAO ESP32C3 & Android BLE App

Production firmware lives at **`firmware/cat_feeder_v2/cat_feeder_v2.ino`** (an optional bench-test sketch is kept at `firmware/cat_feeder_test/cat_feeder_test.ino`), paired with the **native Android BLE app (`android-app/`)** and a zero-install Web Bluetooth fallback (**`app/index.html`**):
- **Hold `SW2` for `3.0 s`:** Emits **2× `25 ms` motor micro-chirps** and advertises Bluetooth (**`CatFeeder-v2`**) for **5 minutes** (also opens a 5-minute window on cold power-up).
- **Short-press `SW2`:** Wakes from deep sleep, dispenses 1 configured feed round, and returns to **`0.3 mA` deep sleep** while preserving the RTC feeding timer.
- **Native Android BLE App (`android-app/`):** Build and install with `./android-app/build_apk.sh` (or open `app/index.html` in Android Chrome). Configure single feed size (rotations / Hall pulses), feeding interval (hours + minutes), live 2S battery % & voltage with **multimeter calibration**, anti-jam/PWM duty, Feed Now / STOP / Sleep Now / Reset Timer, and view live status logs.
- **1.0 s Stall Guard & 2-Stage Vibration Unclogging:** Calibrated for the GM16-050 (`~0.9 s` per full 6-magnet revolution). If no Hall edge occurs within `1.0 s`, runs Stage 1 vibration chatter (`10× 50 ms ON / 60 ms OFF`) → `600 ms` cooldown → Stage 2 impact pulses (`6× 120 ms ON / 120 ms OFF`). If still stuck, hard-stops the motor and schedules backoff retries (`15 min → 30 min → 60 min`).

### 7.1 Hardware Preparation Before Connecting USB-C
1. **Flip `SW1` (Main Battery Switch) to OFF** (or unplug `J1`) before plugging USB-C into your PC.
2. **Confirm the U.FL antenna is snapped onto the XIAO ESP32C3.**
3. Connect USB-C to your computer with a **USB-C data cable** (`/dev/ttyACM0` on Linux, `/dev/cu.usbmodem*` on macOS, `COMx` on Windows).

### 7.2 Flashing with Arduino IDE 2.x
1. Install **Arduino IDE 2.x** and add the Espressif board index URL in **File → Preferences → Additional Boards Manager URLs**:
   ```text
   https://raw.githubusercontent.com/espressif/arduino-esp32/gh-pages/package_esp32_index.json
   ```
2. Install **`esp32`** by **Espressif Systems** in **Tools → Board → Boards Manager**.
3. Select **Tools → Board → esp32 → `XIAO_ESP32C3`** and select your port under **Tools → Port**.
4. **CRITICAL:** Set **Tools → USB CDC On Boot → `Enabled`** (default in `esp32:esp32:XIAO_ESP32C3`) so Serial Monitor output works over USB-C!
5. Open **`firmware/cat_feeder_v2/cat_feeder_v2.ino`**, click **Upload (→)** (or via CLI: `arduino-cli compile --fqbn esp32:esp32:XIAO_ESP32C3 -u -p /dev/ttyACM0 firmware/cat_feeder_v2`), and open Serial Monitor at **`115200` baud** (with `dtr=on`, `rts=off`).

### 7.3 Manual Bootloader Mode (If Upload Fails)
1. Hold **`B` (BOOT)** on the XIAO.
2. Briefly press and release **`R` (RESET)** while holding `B`.
3. Release **`B` (BOOT)** → select port → click **Upload**, then press **`R`** once when done.

### 7.4 Step-by-Step Powered Bring-Up Checklist (Do In Order!)

- [ ] **1. Buck & Rail Smoke Test (XIAO unplugged, `J2` motor unplugged):** Switch `SW1` ON. Measure **4.95–5.05 V** at 5V Buck `OUT`, **6.0–8.4 V** at `VBAT`, **0.0 V** at IRLU7843 `Gate` (`R2` pull-down), **0.0 V** at `J3 Pin 1` (`Q2` OFF while `D7` is floating/low), and **~1.5–2.1 V** at XIAO `D2` (`VBAT / 4`). Switch `SW1` OFF.
- [ ] **2. Flash XIAO & Connect Android App (`SW1` OFF, USB-C plugged in):** Insert XIAO into its sockets, upload **`cat_feeder_v2.ino`**, then unplug USB-C and flip `SW1` ON. On cold boot, `CatFeeder-v2` advertises BLE for 5 minutes—connect from the native Android app (`android-app/`).
- [ ] **3. A3144 Hall Power Gate & 6-Magnet Test (`SW1` ON, `J2` motor STILL UNPLUGGED):** While awake in BLE mode, confirm `J3 Pin 1` (`A3144 VCC`) measures **~4.9–5.0 V**. Slowly turn `07_Gear_Driven_48T` one full turn by hand and confirm `D4` toggles cleanly between **~3.3 V** (no magnet) and **~0.0 V** (magnet present) **exactly 6 times per revolution**—NEVER > 3.3 V!
- [ ] **4. Calibrate Battery Voltage & Verify `0.3 mA` Deep Sleep:** Measure your real 2S pack voltage at `VBAT`/`GND` with a multimeter, enter it in the Android app's **Calibrate Battery** field, and tap **Sleep Now**. Verify BLE disconnects, `J3 Pin 1` drops to **0.0 V**, and total battery current drops to **~0.3 mA**.
- [ ] **5. Motor Direction & First Live Feed Round (Plug in `J2`):** Short-press **`SW2`** (or tap **Feed Now** in the app). Looking from the `-X` side, the **top of the orange comb rotor must sweep forward (`+Y`) toward the chute**; if backward, flip `SW1` OFF and swap the two wires at `J2`. Test with 11 mm kibble, weigh output on a kitchen scale, and dial in your target pulses/round and feeding interval via the Android app!
