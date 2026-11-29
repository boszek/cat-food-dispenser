# Outdoor 1-Week Automatic Cat Food Dispenser (v2 — build123d + Blender Sim)

Parametric, B-Rep-verified outdoor automatic cat food dispenser engineered for the **Bambu Lab P1S (256 × 256 × 256 mm)** build volume, with a baked Blender Cycles rigid-body dispensing simulation.

## Key Engineering Specs (Verified)
- **21 printable parts** (all ≤ 248 mm, 0 B-Rep collisions across all 45 printable + reference parts)
- **Drivetrain:** N20 geared motor + 4:1 true 20° involute spur gears (48T/12T), dual 608ZZ bearings, keyed 8 mm D-shaft, 6 index magnets + Hall sensor
- **Anti-clog / Anti-paw chute:** 38.78° inner slope, ceiling-fused anti-paw baffle, hinged TPU flap, 17 mm clearance above whisker-friendly stainless bowl rim (4 mm rear clearance for bowl lift-out)
- **Weatherproofing & Storage:** 2.028 L clear bayonet-lock hopper with TPU gaskets & desiccant basket, continuous 9.16° sloped rain hood, rear elevated electronics bay (2×18650, BMS, ESP32, DS3231, DRV8833), weighted ant-moat base with ballast cavity

---

## 1. Quickest GPU Re-Render (Blender 4.x / 5.x)
Clone this repository on your GPU machine — the rigid-body physics cache (360 kibble pellets, coupled 4:1 gears & star valve, active hinged TPU flap) is **already baked for frames 1–216** inside `cat_feeder_sim.blend`:

```bash
git clone https://github.com/boszek/cat-food-dispenser.git
cd cat-food-dispenser
```

1. Open `cat_feeder_sim.blend` in **Blender 4.x or 5.x** (self-contained; no Python environment or rebuild required).
2. In **Edit → Preferences → System → Cycles Render Devices**, enable **OptiX** / **CUDA** (NVIDIA), **HIP** (AMD), or **Metal** (Apple Silicon).
3. In **Render Properties → Cycles → Device**, switch from `CPU` to **`GPU Compute`**.
4. Adjust **Output Properties → Resolution** (e.g., `1920 × 1080`) and **Render Properties → Sampling → Max Samples** (e.g., `128`–`256` with Denoise enabled).
5. Press **Render → Render Animation** (`Ctrl+F12` / `Cmd+F12`) to render frames `1–216` directly from the baked physics cache.

*(To re-simulate or re-build the `.blend` from scratch via CLI: `blender --background --python animate_feeder.py`, or `blender --background --python render_cad.py` for the 5 studio stills.)*

---

## 2. Opening CAD & Slicing for 3D Printing
- **Full colored multi-part CAD assembly:** Open `exports/cat_feeder_assembly.step` in **FreeCAD**, **Fusion 360**, **Onshape**, **SolidWorks**, or **Bambu Studio**.
- **3D Printing (Bambu Studio / OrcaSlicer / PrusaSlicer):**
  - Open `exports/cat_feeder_printable.3mf` for all 21 printable parts together, or open individual parts from `exports/parts/<part_name>.3mf` / `.step`.
  - Suggested materials: dark charcoal/slate **ASA** (outdoor weatherproof shell/base/hood/covers), light grey **PETG** (food-contact pedestal/funnel/basket), **Clear PET/PETG** (2 L hopper), **Teal PETG/ASA** (48T & 12T involute gears), **TPU 95A** (star valve, hinged flap, and perimeter gaskets).

---

## 3. Rebuilding CAD from Source
Requires Python 3.10–3.13:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python build_cad.py
```

`build_cad.py` builds all 45 B-Rep parts from `cad/*.py`, runs automated solid-validity, P1S bed-fit, pairwise B-Rep collision, and engineering clearance checks, and regenerates `exports/` (`cat_feeder_assembly.step`, `cat_feeder_printable.3mf`, `exports/parts/*`, `exports/meshes/*.stl`, and `exports/manifest.json`).

---

## Project Layout
- `cad/` — Parametric `build123d` sub-assemblies (`params.py`, `helpers.py`, `base_and_bowl.py`, `body_and_valve.py`, `drivetrain.py`, `electronics_bay.py`, `funnel_hood_hopper.py`)
- `build_cad.py` — Full build, B-Rep collision & engineering verifier, and STEP/3MF/STL exporter
- `render_cad.py` — Headless Blender Cycles script for the 5 studio views in `renders_v2/`
- `animate_feeder.py` — Headless Blender rigid-body kibble simulation builder & animation renderer
- `cat_feeder_sim.blend` — Ready-to-render Blender scene with baked frames 1–216 physics cache
- `exports/` — STEP assembly, 3MF printables, individual part files, STL meshes, and `manifest.json`
- `renders_v2/` — 5 studio renders (`01`–`05`), 5 animation diagnostic keyframes, and `cat_feeder_physics.mp4`
