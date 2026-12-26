"""
Exact-STEP / FreeCAD Headless Per-B-Rep-Face Tessellator for Interactive 3D HTML Drawings.

Extracts 1-to-1 unmodified STEP product geometry (or .FCStd shapes) using per-B-Rep-face
hard-split tessellation:
  - NEVER shares vertices across adjacent B-Rep faces -> 100% razor-sharp 90 deg corners,
    45 deg chamfers/bevels, pockets, gasket grooves, cooling fins, and CNC-engraved text!
  - Curved fillets/cylinders still shade smoothly strictly within each curved B-Rep face.
  - Respects face.Orientation == "Reversed" for exact outward geometric normals.
  - Emits pure matte non-glossy CAD finish with crisp Three.js EdgesGeometry CAD lines.

Usage (inside freecad:execute_code_headless or freecadcmd.exe):
    import sys
    sys.path.insert(0, r"<skill-dir>\\scripts")
    import tessellate_fcstd
    tessellate_fcstd.export_model_json(
        input_path=r"C:\\path\\to\\assembly.step",     # exact .step/.stp OR .FCStd
        output_json=r"C:\\path\\to\\model_data.json",
        manifest_path=r"C:\\path\\to\\parts_manifest.json",  # optional metadata / partNotes
        default_deflection=0.08,                       # precision B-Rep deflection (mm)
        matte_original=True,                           # matte CAD finish, zero added gloss
        edge_angle=22,                                 # crisp CAD dihedral edge threshold (deg)
    )
"""

import os
import sys
import json
import time
import base64
import struct
import FreeCAD
import Part
import Import

PALETTE = [
    "#607080", "#4d6b57", "#8a7558", "#6d5d7a", "#7a5860",
    "#4f7572", "#87624b", "#5c6482", "#687a52", "#4e7382",
]


def _guess_material_and_density(name):
    n = name.lower()
    if any(k in n for k in ("housing", "chassis", "clamp", "plate", "tub", "frame", "heatsink", "bracket", "hatch")):
        return "Al 6061-T6 (CNC Milled, Matte)", 2.70e-3, "#586044"
    if any(k in n for k in ("cfrp", "carbon")):
        return "CFRP Composite Sheet", 1.55e-3, "#26292e"
    if any(k in n for k in ("radome", "ptfe")):
        return "PTFE / RF Radome Dielectric", 2.15e-3, "#eaece6"
    if any(k in n for k in ("screw", "bolt", "fastener", "steel", "latch", "keeper")):
        return "316 Stainless Steel", 7.90e-3, "#c8d0d8"
    if any(k in n for k in ("helicoil", "insert")):
        return "304 Stainless Steel (STI Helicoil)", 7.90e-3, "#d4af37"
    if any(k in n for k in ("pcb", "board", "patch", "sbc", "bms", "som")):
        return "FR4 Multi-Layer PCB", 1.95e-3, "#266b41"
    if any(k in n for k in ("gasket", "oring", "o_ring", "seal")):
        return "IP67/IP68 Elastomer Seal", 2.20e-3, "#cf6b32"
    if any(k in n for k in ("rubber", "armor", "boot", "bumper", "tpu", "poron", "foot", "feet", "handle")):
        return "Fluorosilicone / TPU / Elastomer", 1.20e-3, "#22262b"
    if any(k in n for k in ("tim", "thermal", "pad")):
        return "Silicone Thermal Gap Pad (TIM)", 3.00e-3, "#3c9be0"
    if any(k in n for k in ("glass", "screen", "active")):
        return "Chemically Strengthened Cover Glass", 2.50e-3, "#265173"
    if any(k in n for k in ("lcd", "display")):
        return "TFT LCD Display Module", 2.50e-3, "#9ca4ac"
    if any(k in n for k in ("engrav", "paint", "legend", "label")):
        return "CNC Engraved Paint Fill", 1.50e-3, "#f6f8f4"
    if any(k in n for k in ("led",)):
        return "Panel-Mount Status LED", 2.00e-3, "#38d45e"
    if any(k in n for k in ("hinge", "button", "switch")):
        return "Electromechanical / Structural Hardware", 5.00e-3, "#3d424a"
    if any(k in n for k in ("d38999", "rjftv", "2m801", "sma", "hdf", "conn", "samtec", "erm8", "erf8")):
        return "MIL-STD / IP67 Connector", 3.50e-3, "#5e634c"
    return "Original STEP Solid", 2.70e-3, None


def _auto_deflection_and_edges(shape, default_deflection):
    """
    Adaptive per-face precision schedule so primary CNC housings/plates/engravings
    (even with 1,000+ engraved/finned faces) keep razor-sharp 0.08 mm B-Rep geometry,
    while ultra-dense ECAD boards and large fastener arrays stay fast in WebGL.
    """
    n_faces = len(shape.Faces)
    n_solids = len(shape.Solids)
    if n_faces > 5000 or n_solids > 200:
        return max(default_deflection, 0.45), True
    if n_faces > 2000 or n_solids > 80:
        return max(default_deflection, 0.18), False
    return default_deflection, False


def _pack_exact_brep_shape(shape, deflection):
    """
    Per-B-Rep-face hard-split tessellation:
      - NEVER shares vertices across different B-Rep faces -> zero normal smoothing
        across sharp corners, bevels, pockets, grooves, fins, or CNC-engraved letters!
      - Respects face.Orientation == "Reversed" so outward normals stay exact.
    """
    v_bytes = bytearray()
    i_bytes = bytearray()
    v_count = 0
    t_count = 0
    pack_v = struct.Struct("<fff").pack
    pack_i = struct.Struct("<III").pack

    for f in shape.Faces:
        f_verts, f_tris = f.tessellate(deflection)
        if not f_verts or not f_tris:
            continue
        base = v_count
        for v in f_verts:
            v_bytes += pack_v(float(v.x), float(v.y), float(v.z))
        v_count += len(f_verts)
        if f.Orientation == "Reversed":
            for a, b, c in f_tris:
                i_bytes += pack_i(base + int(a), base + int(c), base + int(b))
        else:
            for a, b, c in f_tris:
                i_bytes += pack_i(base + int(a), base + int(b), base + int(c))
        t_count += len(f_tris)

    return (
        v_count,
        t_count,
        base64.b64encode(bytes(v_bytes)).decode("ascii"),
        base64.b64encode(bytes(i_bytes)).decode("ascii"),
    )


def _extract_shape(obj):
    """Extract positioned shape (honoring App::Part placements) safely in FreeCAD 0.21/1.0."""
    try:
        sh = Part.getShape(obj)
        if sh is not None and not sh.isNull() and len(sh.Faces) > 0:
            return sh
    except Exception:
        pass
    if hasattr(obj, "Shape") and obj.Shape and not obj.Shape.isNull() and len(obj.Shape.Faces) > 0:
        return obj.Shape
    return None


def export_model_json(
    input_path,
    output_json,
    manifest_path=None,
    default_deflection=0.08,
    matte_original=True,
    edge_angle=22,
):
    t0 = time.time()
    ext = os.path.splitext(input_path)[1].lower()
    doc = None

    if ext == ".fcstd":
        doc = FreeCAD.openDocument(input_path)
    elif ext in (".step", ".stp"):
        # Load STEP via Import.insert into a fresh headless document to preserve EVERY exact STEP product & label!
        doc = FreeCAD.newDocument("STEP_Extract_Temp")
        Import.insert(input_path, doc.Name)
    else:
        raise ValueError(f"Unsupported CAD format: {ext} (expected .step/.stp or .FCStd)")

    manifest = {}
    if manifest_path and os.path.exists(manifest_path):
        with open(manifest_path, "r", encoding="utf-8") as f:
            manifest = json.load(f)

    part_notes = manifest.get("partNotes", {})
    no_edges_set = set(manifest.get("noEdgesIds", []))
    edge_angle = float(manifest.get("edgeAngle", edge_angle))
    default_deflection = float(manifest.get("defaultDeflection", default_deflection))

    out_parts = []
    total_verts = 0
    total_tris = 0
    skipped_groups = 0

    # When extracting an exact STEP file (or when no custom groups are provided),
    # NEVER merge or modify parts — preserve 1-to-1 exact STEP products!
    use_custom_groups = bool(manifest.get("groups")) and (ext == ".fcstd")

    if use_custom_groups:
        for grp in manifest["groups"]:
            shapes = []
            for nm in grp.get("fcNames", []):
                o = doc.getObject(nm)
                if o:
                    sh = _extract_shape(o)
                    if sh is not None:
                        shapes.append(sh)
            if not shapes:
                skipped_groups += 1
                print(f"  WARNING: Skipping empty manifest group {grp.get('id')}", flush=True)
                continue
            comp = shapes[0] if len(shapes) == 1 else Part.makeCompound(shapes)
            bb = comp.BoundBox
            auto_defl, auto_no_edges = _auto_deflection_and_edges(comp, default_deflection)
            defl = float(grp.get("deflection", auto_defl))
            no_edges = bool(grp.get("noEdges", (grp["id"] in no_edges_set) or auto_no_edges))
            vc, tc, pos_b64, idx_b64 = _pack_exact_brep_shape(comp, defl)
            total_verts += vc
            total_tris += tc
            meta = dict(grp.get("meta", {}))
            meta.setdefault("faces", len(comp.Faces))
            out_parts.append({
                "id": grp["id"],
                "label": grp.get("label", grp["id"]),
                "color": grp.get("color", "#7a828c"),
                "opacity": float(grp.get("opacity", 1.0)),
                "explodeVec": grp.get("explodeVec", [0.0, 0.0, float(grp.get("explodeZ", 0.0))]),
                "noEdges": no_edges,
                "bbox": [round(bb.XLength, 2), round(bb.YLength, 2), round(bb.ZLength, 2)],
                "center": [round(bb.Center.x, 2), round(bb.Center.y, 2), round(bb.Center.z, 2)],
                "meta": meta,
                "vCount": vc,
                "tCount": tc,
                "posB64": pos_b64,
                "idxB64": idx_b64,
            })
    else:
        # Exact 1-to-1 unmodified part extraction from STEP / FCStd!
        items = []
        if ext in (".step", ".stp"):
            roots = [
                o for o in doc.Objects
                if not o.InList and not o.TypeId.startswith(("App::Origin", "App::Plane", "App::Line"))
            ]
            # If STEP has a single top-level wrapper App::Part, step one level into its direct STEP products
            if len(roots) == 1 and roots[0].TypeId == "App::Part":
                roots = [
                    ch for ch in roots[0].Group
                    if not ch.TypeId.startswith(("App::Origin", "App::Plane", "App::Line"))
                ]
            for r in roots:
                sh = _extract_shape(r)
                if sh is None:
                    continue
                lbl = r.Label or r.Name
                clean_id = lbl if r.Name.startswith("Part__Feature") else r.Name
                items.append((clean_id, lbl, sh))
        else:
            for o in doc.Objects:
                if o.TypeId in ("App::Part", "App::DocumentObjectGroup") or o.TypeId.startswith(("App::Origin", "App::Plane", "App::Line")):
                    continue
                sh = _extract_shape(o)
                if sh is not None:
                    items.append((o.Name, o.Label or o.Name, sh))

        z_centers = [sh.BoundBox.Center.z for _, _, sh in items]
        z_mid = (min(z_centers) + max(z_centers)) / 2.0 if z_centers else 0.0

        for idx, (oid, label, sh) in enumerate(items):
            bb = sh.BoundBox
            note = part_notes.get(label) or part_notes.get(oid) or {}
            mat_guess, rho, col_guess = _guess_material_and_density(oid + " " + label)
            color = note.get("color") or col_guess or PALETTE[idx % len(PALETTE)]
            auto_defl, auto_no_edges = _auto_deflection_and_edges(sh, default_deflection)
            defl = float(note.get("deflection", auto_defl))
            no_edges = bool(note.get("noEdges", (oid in no_edges_set) or (label in no_edges_set) or auto_no_edges))

            vc, tc, pos_b64, idx_b64 = _pack_exact_brep_shape(sh, defl)
            total_verts += vc
            total_tris += tc
            mass_g = note.get("mass_g", round(sh.Volume * rho, 1) if sh.Volume > 0 else 0.0)
            ez = note.get("explodeZ", round((bb.Center.z - z_mid) * 2.0, 1))
            meta = {
                "subsystem": note.get("subsystem", "Exact STEP Product"),
                "material": note.get("material", mat_guess),
                "mass_g": mass_g,
                "faces": len(sh.Faces),
                "features": note.get("features") or [
                    f"Exact STEP Entity: {label} ({len(sh.Solids)} solid(s), {len(sh.Faces)} B-Rep faces)",
                    f"Tessellation: {defl:.2f} mm per-face hard-split (zero cross-corner smoothing)",
                    f"Volume: {sh.Volume/1000.0:.2f} cm³ | Surface Area: {sh.Area/100.0:.1f} cm²",
                    f"Centroid: ({bb.Center.x:.2f}, {bb.Center.y:.2f}, {bb.Center.z:.2f}) mm",
                ],
            }
            out_parts.append({
                "id": oid,
                "label": note.get("label", label),
                "color": color,
                "opacity": float(note.get("opacity", 1.0)),
                "explodeVec": note.get("explodeVec", [0.0, 0.0, float(ez)]),
                "noEdges": no_edges,
                "bbox": [round(bb.XLength, 2), round(bb.YLength, 2), round(bb.ZLength, 2)],
                "center": [round(bb.Center.x, 2), round(bb.Center.y, 2), round(bb.Center.z, 2)],
                "meta": meta,
                "vCount": vc,
                "tCount": tc,
                "posB64": pos_b64,
                "idxB64": idx_b64,
            })
            print(
                f"  [{idx+1:2d}/{len(items)}] {oid:36s} defl={defl:.2f} faces={len(sh.Faces):5d} "
                f"verts={vc:6d} tris={tc:6d} mass={mass_g:6.1f}g",
                flush=True,
            )

    src_name = os.path.basename(input_path)
    payload = {
        "title": manifest.get("title", f"{os.path.splitext(src_name)[0]} — Exact STEP 1:1"),
        "subtitle": manifest.get("subtitle", f"Exact STEP B-Rep Review ({len(out_parts)} Unmodified Parts | Per-Face Hard-Split Normals)"),
        "badge": manifest.get("badge", "EXACT STEP 1:1 | MATTE CAD"),
        "footerPills": manifest.get("footerPills", [
            f"Source: {src_name}",
            "Per-Face Unsmoothed B-Rep",
            f"{len(out_parts)} Exact STEP Parts ({total_tris:,} tris)",
        ]),
        "sourceFile": src_name,
        "matteOriginal": bool(matte_original),
        "edgeAngle": edge_angle,
        "stepGreyDefault": bool(manifest.get("stepGreyDefault", False)),
        "xrayIds": manifest.get("xrayIds"),
        "internalHideIds": manifest.get("internalHideIds"),
        "massSummary": manifest.get("massSummary"),
        "parts": out_parts,
    }

    os.makedirs(os.path.dirname(os.path.abspath(output_json)), exist_ok=True)
    with open(output_json, "w", encoding="utf-8") as f:
        json.dump(payload, f, separators=(",", ":"))

    FreeCAD.closeDocument(doc.Name)
    sz_mb = os.path.getsize(output_json) / (1024 * 1024)
    print(
        f"Exported {len(out_parts)} exact parts (skipped={skipped_groups}, verts={total_verts:,}, "
        f"tris={total_tris:,}) -> {output_json} ({sz_mb:.2f} MB) in {time.time()-t0:.1f}s",
        flush=True,
    )
    return output_json


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: freecadcmd -c \"...\" or tessellate_fcstd.py <input.step|.FCStd> <output.json> [manifest.json]")
        sys.exit(1)
    export_model_json(
        input_path=sys.argv[1],
        output_json=sys.argv[2],
        manifest_path=sys.argv[3] if len(sys.argv) > 3 else None,
    )
