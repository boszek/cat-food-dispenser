# Outdoor 1-Week Automatic Cat Food Dispenser (v2)

![Assembled Cat Food Dispenser](renders_v2/01_hero_assembled.png)

A parametric, B-Rep-verified, battery-powered **outdoor automatic cat food dispenser** engineered for the **Bambu Lab P1S (256 × 256 × 256 mm)** build volume — complete with **build123d CAD**, **0.3 mA deep-sleep ESP32-C3 BLE firmware**, a **native Android BLE configuration app**, a **zero-crossing perfboard carrier**, a **full illustrated assembly manual**, and a **baked Blender Cycles rigid-body dispensing simulation**.

---

## Highlights & Verified Specs

### Mechanical & 3D-Printed CAD (`build123d`)
- **22 printable parts** (+ optional printed 8 mm D-shaft `22_Printed_D_Shaft_8mm_3mmCore.stl` reinforced with a Ø3 mm steel rod), all ≤ 248 mm, **0 B-Rep collisions** across all 45 printable + reference parts.
- **Jam-Free Rotary Valve & High-Torque Drivetrain:** Physically tested **5-vane split-finger TPU 95A comb rotor** (30° trailing sweep, 5 independent axial fingers/vane tuned for 11 mm kibble pellets), **4:1 true 20° involute spur gears** (48T/12T), dual **608ZZ** bearings, keyed 8 mm D-shaft, **6× Ø5 × 2 mm index magnets**, and a **Chihai GM16-050** high-torque gearmotor inside an **extended 72 mm weatherproof motor pod** (`68.5 mm` clear internal depth + deep recessed corner bolt wells for standard `M3 × 16–20 mm` bolts).
- **Anti-Clog / Anti-Paw Chute:** 38.78° inner slope, ceiling-fused anti-paw baffle, ultra-light **0.9 mm rigid PETG pin-hinge flap** (`1.75 mm` raw filament hinge pin), 17 mm clearance above the whisker-friendly Ø140 mm stainless bowl.
- **Outdoor Weatherproofing & Support-Free Top Lid:** 2.06 L clear bayonet-lock hopper with TPU gaskets & snap-in desiccant basket, **2-piece support-free lid (`20_Hopper_Weatherproof_Lid` + glue-on `20b_Hopper_Lid_Handle`)**, continuous 9.2° sloped rain hood, rear elevated electronics bay, and weighted ant-moat base with bottom ballast cavity.

### Ultra-Low-Power Electronics (`0.3 mA` Measured Deep Sleep)
- **Controller:** Seeed Studio **XIAO ESP32C3** (with external U.FL antenna).
- **Motor Drive:** Single logic-level **`IRLU7843`** low-side N-MOSFET (`< 1 µA` idle drain, `< 0.01 V` drop — full 2S battery torque to the GM16-050!) + mandatory `1N5819`/`1N4007` flyback diode.
- **Switched 5.0 V Hall Power Gate:** Bare TO-92 **A3144** Hall sensor (`D4`) powered via a **`D7` → `Q1` (NPN) + `Q2` (PNP: `BC556`/`BC557`/`BC558`)** high-side `5.0 V` switch (`0 µA` off in deep sleep) + `R3 (10 kΩ)` pull-up to `D7`.
- **2S Li-Ion Power & Battery Telemetry:** 2× 18650 cells (2S + BMS) + 5 V buck + **`300 kΩ / 100 kΩ` + `0.1 µF`** voltage divider on non-strapping **`D2 (GPIO4)`** (`21 µA` drain, multimeter-calibrated in NVS). Measured **`0.3 mA` total deep-sleep draw** → **~5–6+ months standby** on standard 2S 18650 cells (e.g. Murata US18650VTC4).
- **No Custom PCB Needed:** 100% planar, **zero-crossing `40 × 60 mm` (`14 × 20` hole)** universal perfboard layout with top & mirrored solder-side views and pluggable JST-XH harnesses (`J1`–`J4`).

![Perfboard Wiring Grid](docs/diagrams/perfboard_wiring_grid.png)

### Firmware & Native Android BLE App
- **Smart Button (`SW2` on `D1`):** Short press dispenses 1 configured feed round and returns to deep sleep preserving the RTC schedule; **hold 3 s** emits 2× `25 ms` motor micro-chirps and enables BLE (**`CatFeeder-v2`**) for **5 minutes**.
- **Anti-Jam Protection:** `1.0 s` Hall stall watchdog (calibrated to the GM16-050's ~0.9 s/rev) triggers 2-stage vibration/impact unclogging (`10× 50/60 ms` chatter → `600 ms` pause → `6× 120/120 ms` impact pulses), then hard-stops and schedules exponential backoff retries (`15 → 30 → 60 min`).
- **Native Android BLE App (`android-app/`):** Dark-themed native Android app (zero Gradle/external dependencies; builds in seconds with `android-app/build_apk.sh`) for setting feed size (rotations/pulses), feeding interval (hours/minutes), multimeter battery voltage calibration, anti-jam/PWM tuning, Feed Now / STOP / Sleep Now / Reset Timer, and live event logs. A single-file Web Bluetooth fallback is also provided at `app/index.html`.

---

## Documentation & Build Manual

- **Complete Step-by-Step Assembly, Wiring & Bring-Up Guide:**
  - Markdown: [`ASSEMBLY_INSTRUCTIONS.md`](ASSEMBLY_INSTRUCTIONS.md)
  - Print-Ready A4 PDF: [`ASSEMBLY_INSTRUCTIONS.pdf`](ASSEMBLY_INSTRUCTIONS.pdf)
- **Standalone Electrical Diagrams (`docs/diagrams/`):**
  - [`perfboard_wiring_grid.png`](docs/diagrams/perfboard_wiring_grid.png) / [`.svg`](docs/diagrams/perfboard_wiring_grid.svg) — Hole-by-hole `14 × 20` top + mirrored solder-side wiring map
  - [`wiring_schematic.svg`](docs/diagrams/wiring_schematic.svg) — Complete power, MOSFET, ADC, and Hall gate schematic
  - [`a3144_d7_power_gate.png`](docs/diagrams/a3144_d7_power_gate.png) / [`.svg`](docs/diagrams/a3144_d7_power_gate.svg) — `D7` high-side 5 V A3144 power gate detail

---

## Quick Start

### 1. 3D Printing & CAD
- **Slice & Print:** Open [`exports/cat_feeder_printable.3mf`](exports/cat_feeder_printable.3mf) for all 22 printable parts, or pick individual parts from `exports/parts/*.3mf` / `.step`.
  - Recommended materials: **ASA** (weatherproof shell, base, hood, extended motor pod, split lid + handle), **PETG** (food-contact pedestal, funnel, 0.9 mm flap, desiccant basket), **Clear PETG** (2 L hopper), **PETG/ASA** (48T & 12T gears), **TPU 95A** (5-vane comb rotor and perimeter gaskets).
  - Print `20_Hopper_Weatherproof_Lid` and `20b_Hopper_Lid_Handle` **upside-down with 0% supports** and glue the handle into the stepped alignment pocket.
- **Inspect Full Assembly:** Open [`exports/cat_feeder_assembly.step`](exports/cat_feeder_assembly.step) in FreeCAD, Fusion 360, Onshape, SolidWorks, or Bambu Studio.
- **Rebuild CAD from Source** (Python 3.10–3.13):
  ```bash
  python3 -m venv .venv
  .venv/bin/pip install -r requirements.txt
  .venv/bin/python build_cad.py
  ```

### 2. Flash XIAO ESP32C3 Firmware
Install the Espressif `esp32` board package (`arduino-cli` or Arduino IDE 2.x, board **`XIAO_ESP32C3`**, USB CDC On Boot = `Enabled`), flip `SW1` OFF, connect USB-C, and flash:

```bash
arduino-cli compile --fqbn esp32:esp32:XIAO_ESP32C3 --upload -p /dev/ttyACM0 firmware/cat_feeder_v2
```

*(For Serial Monitor on ESP32-C3 via CLI, keep RTS low so the board does not stay in reset: `arduino-cli monitor -p /dev/ttyACM0 -c baudrate=115200 -c dtr=on -c rts=off`.)*

### 3. Build & Install Native Android BLE App
Requires an Android SDK (`ANDROID_HOME`) + JDK 11+:

```bash
./android-app/build_apk.sh
adb install -r android-app/build/CatFeeder-v2-debug.apk
```

*(Alternatively, open [`app/index.html`](app/index.html) over HTTPS/localhost in Android Chrome for the zero-install Web Bluetooth UI.)*

### 4. Blender Cycles Physics Simulation (`cat_feeder_sim.blend`)
The rigid-body physics cache (360 kibble pellets, coupled 4:1 gears & star valve, active hinged flap) is **already baked for frames 1–540 (60 fps, 1920 × 1080)** inside `cat_feeder_sim.blend`:
1. Open `cat_feeder_sim.blend` in **Blender 4.x or 5.x**.
2. Enable **GPU Compute** (OptiX / CUDA / HIP / Metal) under Preferences & Render Properties.
3. Press **Render → Render Animation** (`Ctrl+F12`).

*(CLI rebuild: `blender --background --python animate_feeder.py`, or `blender --background --python render_cad.py` for the 5 studio stills.)*

---

## Repository Structure

```text
├── cad/                          # Parametric build123d sub-assemblies (params, body, drivetrain, electronics, hopper)
├── build_cad.py                  # Full CAD build, B-Rep collision/clearance verifier & STEP/3MF/STL exporter
├── exports/                      # Assembly STEP, combined 3MF, per-part STEP/3MF, STL meshes & manifest.json
├── firmware/
│   ├── cat_feeder_v2/            # Production BLE + 0.3 mA deep-sleep + anti-jam ESP32-C3 firmware
│   └── cat_feeder_test/          # Minimal bench-bringup test sketch (microswitch + Hall + motor jog)
├── android-app/                  # Native Android BLE app (Java + build_apk.sh, zero Gradle overhead)
├── app/                          # Single-file Web Bluetooth PWA fallback (index.html)
├── docs/
│   ├── diagrams/                 # Schematic, D7 5V Hall gate, perfboard overview & 14x20 wiring grid (SVG/PNG)
│   └── build_pdf.py              # Rebuilds ASSEMBLY_INSTRUCTIONS.pdf via headless Chrome
├── ASSEMBLY_INSTRUCTIONS.md      # Complete mechanical, electronics & flashing guide (Markdown)
├── ASSEMBLY_INSTRUCTIONS.pdf     # Print-ready A4 build manual (PDF)
├── render_cad.py                 # Headless Blender Cycles studio still renderer
├── animate_feeder.py             # Headless Blender rigid-body kibble simulation & animation script
├── cat_feeder_sim.blend          # Baked 60 fps 1080p Blender simulation scene
└── renders_v2/                   # Studio stills, animation keyframes & physics preview MP4
```
