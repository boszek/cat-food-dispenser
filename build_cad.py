"""
Build, verify, and export the Outdoor 1-Week Automatic Cat Food Dispenser (v2).

Exports:
  - exports/cat_feeder_assembly.step       (full colored multi-part STEP assembly)
  - exports/cat_feeder_printable.3mf       (all printable parts for Bambu Studio)
  - exports/parts/<part_name>.step         (individual printable STEP files)
  - exports/parts/<part_name>.3mf          (individual printable 3MF files)
  - exports/meshes/<part_name>.stl         (STL meshes for every printable & reference part)
  - exports/manifest.json                  (metadata for Blender rendering & verification)

Run with:
  .venv/bin/python build_cad.py
"""

from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

from build123d import (
    Compound,
    Cylinder,
    Location,
    Mesher,
    Rotation,
    Unit,
    export_step,
    export_stl,
)

from cad import params as P
from cad.base_and_bowl import build_base_and_bowl
from cad.body_and_valve import build_body_and_valve
from cad.drivetrain import build_drivetrain
from cad.electronics_bay import build_electronics_bay
from cad.funnel_hood_hopper import build_funnel_hood_hopper

ROOT = Path(__file__).resolve().parent
EXPORTS_DIR = ROOT / "exports"
PARTS_DIR = EXPORTS_DIR / "parts"
MESHES_DIR = EXPORTS_DIR / "meshes"

COLLISION_LIMIT_MM3 = 1.0
MESH_LINEAR_TOL = 0.05
MESH_ANGULAR_TOL = 0.1


def _rgba_from_shape(shape) -> list[float]:
    c = getattr(shape, "color", None)
    if c is None:
        return [0.7, 0.7, 0.7, 1.0]
    rgba = tuple(c)
    return [round(float(v), 4) for v in rgba]


def _bboxes_overlap(bb1, bb2, eps: float = 1e-4) -> bool:
    return (
        bb1.max.X > bb2.min.X + eps
        and bb2.max.X > bb1.min.X + eps
        and bb1.max.Y > bb2.min.Y + eps
        and bb2.max.Y > bb1.min.Y + eps
        and bb1.max.Z > bb2.min.Z + eps
        and bb2.max.Z > bb1.min.Z + eps
    )


def _shape_is_valid(shape) -> bool:
    v = shape.is_valid
    return v() if callable(v) else bool(v)


def build_all_parts():
    printable: dict = {}
    reference: dict = {}
    builders = [
        ("base_and_bowl", build_base_and_bowl),
        ("body_and_valve", build_body_and_valve),
        ("drivetrain", build_drivetrain),
        ("electronics_bay", build_electronics_bay),
        ("funnel_hood_hopper", build_funnel_hood_hopper),
    ]
    for name, fn in builders:
        t0 = time.perf_counter()
        p_dict, r_dict = fn()
        printable.update(p_dict)
        reference.update(r_dict)
        print(
            f"  built {name:<20s}: {len(p_dict):2d} printable, "
            f"{len(r_dict):2d} reference ({time.perf_counter() - t0:.2f}s)"
        )
    return printable, reference


def run_validity_and_bbox_checks(printable: dict, reference: dict):
    errors: list[str] = []
    warnings: list[str] = []
    part_info: dict[str, dict] = {}

    print("\n=== B-Rep Validity & Bambu P1S (256x256x256 mm) Bounding-Box Audit ===")
    header = (
        f"{'Part Name':<30s} {'Cat':<9s} {'Solids':>6s} {'Valid':>5s} "
        f"{'Size X x Y x Z (mm)':<26s} {'Vol (cm3)':>10s} {'P1S':>4s}"
    )
    print(header)
    print("-" * len(header))

    all_items = [(k, v, "printable") for k, v in printable.items()] + [
        (k, v, "reference") for k, v in reference.items()
    ]

    for name, shape, cat in all_items:
        valid = _shape_is_valid(shape)
        solids = shape.solids()
        n_solids = len(solids)
        vol = float(shape.volume)
        bb = shape.bounding_box()
        dx, dy, dz = float(bb.size.X), float(bb.size.Y), float(bb.size.Z)
        fits_p1s = max(dx, dy, dz) <= P.PRINT_BED_MAX + 1e-6

        if not valid:
            errors.append(f"Invalid B-Rep solid: {name}")
        if n_solids == 0 or vol <= 0.0:
            errors.append(f"Empty/zero-volume solid: {name} (solids={n_solids}, vol={vol:.3f})")
        if n_solids > 1:
            warnings.append(f"Part {name} has {n_solids} disconnected solids")
        if cat == "printable" and not fits_p1s:
            errors.append(
                f"Printable part {name} exceeds P1S 256 mm bed: {dx:.2f} x {dy:.2f} x {dz:.2f} mm"
            )

        p1s_str = ("OK" if fits_p1s else "FAIL") if cat == "printable" else "-"
        size_str = f"{dx:6.1f} x {dy:6.1f} x {dz:6.1f}"
        print(
            f"{name:<30s} {cat:<9s} {n_solids:>6d} {str(valid):>5s} "
            f"{size_str:<26s} {vol / 1000.0:>10.2f} {p1s_str:>4s}"
        )

        part_info[name] = {
            "name": name,
            "category": cat,
            "valid": valid,
            "solids": n_solids,
            "volume_mm3": round(vol, 3),
            "bbox": {
                "min": [round(float(bb.min.X), 3), round(float(bb.min.Y), 3), round(float(bb.min.Z), 3)],
                "max": [round(float(bb.max.X), 3), round(float(bb.max.Y), 3), round(float(bb.max.Z), 3)],
                "size": [round(dx, 3), round(dy, 3), round(dz, 3)],
            },
            "color": _rgba_from_shape(shape),
            "fits_p1s": fits_p1s,
        }

    return part_info, errors, warnings


def run_collision_audit(printable: dict, reference: dict):
    all_parts = list(printable.items()) + list(reference.items())
    bboxes = {name: shape.bounding_box() for name, shape in all_parts}

    overlaps_fail: list[tuple[str, str, float, tuple[float, float, float]]] = []
    overlaps_minor: list[tuple[str, str, float]] = []

    print("\n=== Pairwise B-Rep Collision Audit (limit <= 1.0 mm^3) ===")
    checked = 0
    for i in range(len(all_parts)):
        name_a, shape_a = all_parts[i]
        bb_a = bboxes[name_a]
        for j in range(i + 1, len(all_parts)):
            name_b, shape_b = all_parts[j]
            bb_b = bboxes[name_b]
            if not _bboxes_overlap(bb_a, bb_b):
                continue
            checked += 1
            try:
                inter = shape_a & shape_b
                vol = float(inter.volume) if inter is not None else 0.0
            except Exception as exc:
                overlaps_fail.append((name_a, name_b, float("nan"), (0.0, 0.0, 0.0)))
                print(f"  [ERROR] Intersection failed for {name_a} vs {name_b}: {exc}")
                continue

            if vol > COLLISION_LIMIT_MM3:
                ibb = inter.bounding_box()
                center = (
                    round(float((ibb.min.X + ibb.max.X) / 2.0), 2),
                    round(float((ibb.min.Y + ibb.max.Y) / 2.0), 2),
                    round(float((ibb.min.Z + ibb.max.Z) / 2.0), 2),
                )
                overlaps_fail.append((name_a, name_b, vol, center))
                print(
                    f"  [COLLISION] {name_a} <-> {name_b}: "
                    f"{vol:.3f} mm^3 at ~({center[0]}, {center[1]}, {center[2]})"
                )
            elif vol > 0.01:
                overlaps_minor.append((name_a, name_b, vol))

    print(
        f"  Checked {checked} AABB-overlapping pairs: "
        f"{len(overlaps_fail)} collisions (> {COLLISION_LIMIT_MM3} mm^3), "
        f"{len(overlaps_minor)} tiny touches (0.01..{COLLISION_LIMIT_MM3} mm^3)."
    )
    for a, b, v in overlaps_minor:
        print(f"    [touch] {a} <-> {b}: {v:.4f} mm^3")

    return overlaps_fail, overlaps_minor


def run_engineering_checks(printable: dict, reference: dict) -> list[str]:
    errors: list[str] = []
    print("\n=== Engineering & Printability Checks ===")

    # 1. Actual B-Rep chute inner floor slope angle >= 35 deg
    body = printable["03_Main_Pedestal_Valve_Body"]
    chute_floor_faces = []
    for f in body.faces():
        n = f.normal_at()
        c = f.center()
        # Inner chute floor faces upward (+Z) and forward (+Y) near X=0, Y in [-35, +20], Z in [74, 125]
        if abs(n.X) < 0.05 and n.Y > 0.2 and n.Z > 0.2 and abs(c.X) < 5.0 and -35.0 < c.Y < 20.0 and 74.0 < c.Z < 125.0:
            chute_floor_faces.append((f.area, math.degrees(math.atan2(n.Y, n.Z)), c, n))
    chute_floor_faces.sort(reverse=True)
    if chute_floor_faces:
        area, angle, _, _ = chute_floor_faces[0]
        ok_angle = angle >= 35.0
        print(
            f"  Chute inner floor B-Rep slope:{angle:6.2f} deg (area={area:.0f} mm^2, >= 35 deg) -> "
            f"{'OK' if ok_angle else 'FAIL'}"
        )
        if not ok_angle:
            errors.append(f"Actual B-Rep chute floor slope too shallow: {angle:.2f} deg < 35 deg")
    else:
        errors.append("Could not locate B-Rep chute inner floor face!")

    # 2. Chute underside clears bowl rim by >= 15 mm
    chute_out_bot_z = P.CHUTE_OUT_Z - P.CHUTE_WALL_T
    bowl_bb = reference["Ref_Stainless_Bowl"].bounding_box()
    chute_bowl_clr = chute_out_bot_z - float(bowl_bb.max.Z)
    ok_chute_clr = chute_bowl_clr >= 15.0
    print(
        f"  Chute underside -> bowl rim:  {chute_bowl_clr:.2f} mm (>= 15 mm) -> "
        f"{'OK' if ok_chute_clr else 'FAIL'}"
    )
    if not ok_chute_clr:
        errors.append(f"Chute-to-bowl-rim clearance too small: {chute_bowl_clr:.2f} mm < 15 mm")

    # 3. Bowl rear rim clears pedestal front wall by >= 3 mm
    bowl_rear_y = float(bowl_bb.min.Y)
    bowl_ped_clr = bowl_rear_y - P.PEDESTAL_Y_FRONT
    ok_bowl_ped = bowl_ped_clr >= 3.0
    print(
        f"  Bowl rear -> pedestal front:  {bowl_ped_clr:.2f} mm (>= 3 mm) -> "
        f"{'OK' if ok_bowl_ped else 'FAIL'}"
    )
    if not ok_bowl_ped:
        errors.append(f"Bowl-to-pedestal clearance too small: {bowl_ped_clr:.2f} mm < 3 mm")

    # 4. Hopper internal volume >= 2.0 L
    hop_bb = printable["18_Hopper_2L_Clear"].bounding_box()
    hop_h = float(hop_bb.size.Z)
    hop_vol_l = math.pi * ((P.HOPPER_ID / 2.0) ** 2) * hop_h / 1e6
    ok_hop = hop_vol_l >= 2.0
    print(f"  Hopper internal volume:       {hop_vol_l:.3f} L (>= 2.0 L) -> {'OK' if ok_hop else 'FAIL'}")
    if not ok_hop:
        errors.append(f"Hopper internal volume too small: {hop_vol_l:.3f} L < 2.0 L")

    # 5. -X valve chamber open for rotor removal
    body = printable["03_Main_Pedestal_Valve_Body"]
    slide_probe = (
        Location((-100.0, P.VALVE_Y, P.VALVE_Z))
        * Rotation(0, 90, 0)
        * Cylinder(radius=P.ROTOR_TIP_R, height=129.0)
    )
    # Center the probe from X=-90 to X=+29 (length 119, center X=-30.5)
    slide_probe = (
        Location((-30.5, P.VALVE_Y, P.VALVE_Z))
        * Rotation(0, 90, 0)
        * Cylinder(radius=P.ROTOR_TIP_R, height=119.0)
    )
    probe_inter = body & slide_probe
    probe_vol = float(probe_inter.volume) if probe_inter is not None else 0.0
    ok_slide = probe_vol < 0.01
    print(
        f"  -X rotor slide-out clearance: {probe_vol:.4f} mm^3 obstruction -> "
        f"{'OK' if ok_slide else 'FAIL'}"
    )
    if not ok_slide:
        errors.append(f"-X valve chamber obstructs rotor slide-out by {probe_vol:.2f} mm^3")

    # 6. Rain hood continuous slope (no flat deck)
    hood_slope_deg = math.degrees(
        math.atan2(P.HOOD_Z_REAR_TOP - P.HOOD_Z_FRONT_TOP, P.HOOD_Y_FRONT - P.HOOD_Y_REAR)
    )
    ok_hood = hood_slope_deg >= 5.0
    print(
        f"  Rain hood continuous slope:   {hood_slope_deg:.2f} deg (>= 5 deg) -> "
        f"{'OK' if ok_hood else 'FAIL'}"
    )
    if not ok_hood:
        errors.append(f"Rain hood slope too flat: {hood_slope_deg:.2f} deg")

    return errors


def export_all(printable: dict, reference: dict, part_info: dict[str, dict]):
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    PARTS_DIR.mkdir(parents=True, exist_ok=True)
    MESHES_DIR.mkdir(parents=True, exist_ok=True)

    # Remove stale generated CAD files from previous runs if any
    # (preserve standalone optional parts such as 22_Printed_D_Shaft_8mm_3mmCore.stl)
    preserved_prefixes = ("22_Printed_D_Shaft",)
    for f in PARTS_DIR.iterdir():
        if f.is_file() and not f.stem.startswith(preserved_prefixes):
            f.unlink()
    for f in MESHES_DIR.iterdir():
        if f.is_file():
            f.unlink()

    print("\n=== Exporting STEP, 3MF, STL & manifest.json ===")
    t0 = time.perf_counter()

    # 1. Individual printable STEP + 3MF (export BEFORE attaching shapes to parent Compound!)
    for name, shape in printable.items():
        p_step = PARTS_DIR / f"{name}.step"
        export_step(shape, str(p_step))
        m = Mesher(unit=Unit.MM)
        m.add_shape(
            shape,
            linear_deflection=MESH_LINEAR_TOL,
            angular_deflection=MESH_ANGULAR_TOL,
        )
        p_3mf = PARTS_DIR / f"{name}.3mf"
        m.write(str(p_3mf))
    print(f"  wrote {len(printable)} individual STEP + 3MF files in exports/parts/")

    # 2. Combined printable 3MF for Bambu Studio
    mesher_all = Mesher(unit=Unit.MM)
    for name, shape in printable.items():
        mesher_all.add_shape(
            shape,
            linear_deflection=MESH_LINEAR_TOL,
            angular_deflection=MESH_ANGULAR_TOL,
        )
    all_3mf_path = EXPORTS_DIR / "cat_feeder_printable.3mf"
    mesher_all.write(str(all_3mf_path))
    print(f"  wrote {all_3mf_path.relative_to(ROOT)} ({all_3mf_path.stat().st_size / 1e6:.2f} MB)")

    # 3. STL meshes for EVERY printable AND reference part + manifest.json
    manifest_parts = []
    all_items = [(k, v, "printable") for k, v in printable.items()] + [
        (k, v, "reference") for k, v in reference.items()
    ]
    for name, shape, cat in all_items:
        stl_path = MESHES_DIR / f"{name}.stl"
        export_stl(
            shape,
            str(stl_path),
            tolerance=MESH_LINEAR_TOL,
            angular_tolerance=MESH_ANGULAR_TOL,
        )
        entry = dict(part_info[name])
        entry["stl"] = str(stl_path.relative_to(ROOT))
        manifest_parts.append(entry)

    manifest = {
        "name": "Outdoor 1-Week Automatic Cat Food Dispenser v2",
        "units": "mm",
        "blender_scale_to_m": 0.001,
        "parts": manifest_parts,
    }
    manifest_path = EXPORTS_DIR / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    print(
        f"  wrote {len(all_items)} STL meshes in exports/meshes/ and "
        f"{manifest_path.relative_to(ROOT)}"
    )

    # 4. Full colored multi-part STEP assembly (attaches children to Compound)
    printable_grp = Compound(label="Printable_Parts", children=list(printable.values()))
    reference_grp = Compound(label="Reference_Hardware", children=list(reference.values()))
    assembly = Compound(
        label="Cat_Food_Dispenser_v2",
        children=[printable_grp, reference_grp],
    )
    step_path = EXPORTS_DIR / "cat_feeder_assembly.step"
    export_step(assembly, str(step_path))
    print(
        f"  wrote {step_path.relative_to(ROOT)} ({step_path.stat().st_size / 1e6:.2f} MB) "
        f"in {time.perf_counter() - t0:.2f}s total"
    )


def main() -> int:
    print("Building Outdoor 1-Week Automatic Cat Food Dispenser v2...")
    printable, reference = build_all_parts()

    part_info, val_errors, val_warnings = run_validity_and_bbox_checks(printable, reference)
    overlaps_fail, _ = run_collision_audit(printable, reference)
    eng_errors = run_engineering_checks(printable, reference)

    for w in val_warnings:
        print(f"  [WARN] {w}")

    all_errors = list(val_errors) + list(eng_errors)
    for a, b, v, c in overlaps_fail:
        all_errors.append(f"Collision > {COLLISION_LIMIT_MM3} mm^3: {a} <-> {b} ({v:.3f} mm^3 at {c})")

    if all_errors:
        print(f"\nFAILED with {len(all_errors)} error(s):")
        for e in all_errors:
            print(f"  - {e}")
        return 1

    export_all(printable, reference, part_info)
    print("\nALL CHECKS PASSED AND EXPORTS COMPLETE.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
