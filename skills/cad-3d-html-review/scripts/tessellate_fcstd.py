"""
Generic FreeCAD Headless Tessellator for Interactive 3D HTML Engineering Drawings.
Supports EXACT-STEP extraction (preserving every original STEP product unmodified with
matte non-glossy CAD fidelity) as well as .FCStd extraction.

Usage (inside freecad:execute_code_headless):
    import sys
    sys.path.insert(0, r"<skill-dir>\scripts")
    import tessellate_fcstd
    tessellate_fcstd.export_model_json(
        input_path=r"C:\\path\\to\\assembly.step",     # exact .step/.stp OR .FCStd
        output_json=r"C:\\path\\to\\model_data.json",
        manifest_path=r"C:\\path\\to\\parts_manifest.json",  # optional metadata / partNotes
        matte_original=True,                           # keep original matte CAD finish (no added gloss)
    )
"""

import os
import json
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
    if any(k in n for k in ("housing", "chassis", "clamp", "plate", "heatsink", "bracket")):
        return "Al 6061-T6 (CNC Milled, As-Machined / Matte)", 2.70e-3, "#8b929a"
    if any(k in n for k in ("screw", "bolt", "fastener", "steel")):
        return "316 Stainless Steel (ISO 7045)", 7.90e-3, "#b5bcc4"
    if any(k in n for k in ("helicoil", "insert")):
        return "304 Stainless Steel (M3x0.5 1.5D STI Helicoil)", 7.90e-3, "#c4aa58"
    if any(k in n for k in ("pcb", "board", "patch", "sbc")):
        return "FR4 Multi-Layer PCB", 1.95e-3, "#2d6a42"
    if any(k in n for k in ("gasket", "oring", "o_ring", "seal")):
        return "Merged IP68 + EMI Combo Elastomer", 2.20e-3, "#b56334"
    if any(k in n for k in ("rubber", "armor", "boot", "bumper", "poron")):
        return "Fluorosilicone / TPU / PORON", 1.20e-3, "#363b42"
    if any(k in n for k in ("tim", "thermal", "pad")):
        return "1.00 mm Silicone Thermal Pad", 3.00e-3, "#4c8cb5"
    if any(k in n for k in ("glass", "lens", "screen", "active")):
        return "Chemically Strengthened Cover Glass", 2.50e-3, "#2e465e"
    if any(k in n for k in ("lcd", "display")):
        return "7.0\" TFT LCD Module", 2.50e-3, "#a8aeb5"
    if any(k in n for k in ("2m801", "conn", "samtec", "erm8", "erf8", "switch", "pva")):
        return "Connector / Electromechanical Part", 2.80e-3, "#687364"
    return "Original STEP Solid", 2.70e-3, None


def _pack_shape(shape, deflection):
    verts, faces = shape.tessellate(deflection)
    v_bytes = bytearray()
    for v in verts:
        v_bytes += struct.pack("<fff", float(v.x), float(v.y), float(v.z))
    i_bytes = bytearray()
    for f in faces:
        i_bytes += struct.pack("<III", int(f[0]), int(f[1]), int(f[2]))
    return (
        len(verts),
        len(faces),
        base64.b64encode(bytes(v_bytes)).decode("ascii"),
        base64.b64encode(bytes(i_bytes)).decode("ascii"),
    )


def export_model_json(input_path, output_json, manifest_path=None, default_deflection=0.30, matte_original=True):
    ext = os.path.splitext(input_path)[1].lower()
    doc = None

    if ext == ".fcstd":
        doc = FreeCAD.openDocument(input_path)
    elif ext in (".step", ".stp"):
        # Load STEP via Import.insert into a fresh headless document to preserve EVERY exact STEP product & label!
        doc = FreeCAD.newDocument("STEP_Extract_Temp")
        Import.insert(input_path, doc.Name)
        doc.recompute()
    else:
        raise ValueError(f"Unsupported CAD format: {ext} (expected .step/.stp or .FCStd)")

    manifest = {}
    if manifest_path and os.path.exists(manifest_path):
        with open(manifest_path, "r", encoding="utf-8") as f:
            manifest = json.load(f)

    part_notes = manifest.get("partNotes", {})
    out_parts = []
    total_tris = 0

    # When extracting an exact STEP file (or when no custom groups are provided),
    # NEVER merge or modify parts — preserve 1-to-1 exact STEP objects!
    use_custom_groups = bool(manifest.get("groups")) and (ext == ".fcstd")

    if use_custom_groups:
        for grp in manifest["groups"]:
            shapes = []
            for nm in grp.get("fcNames", []):
                o = doc.getObject(nm)
                if o and hasattr(o, "Shape") and o.Shape and not o.Shape.isNull():
                    shapes.append(o.Shape)
            if not shapes:
                continue
            comp = shapes[0] if len(shapes) == 1 else Part.makeCompound(shapes)
            bb = comp.BoundBox
            defl = float(grp.get("deflection", default_deflection))
            vc, tc, pos_b64, idx_b64 = _pack_shape(comp, defl)
            total_tris += tc
            out_parts.append({
                "id": grp["id"],
                "label": grp.get("label", grp["id"]),
                "color": grp.get("color", "#7a828c"),
                "opacity": float(grp.get("opacity", 1.0)),
                "explodeVec": grp.get("explodeVec", [0.0, 0.0, float(grp.get("explodeZ", 0.0))]),
                "bbox": [round(bb.XLength, 2), round(bb.YLength, 2), round(bb.ZLength, 2)],
                "center": [round(bb.Center.x, 2), round(bb.Center.y, 2), round(bb.Center.z, 2)],
                "meta": grp.get("meta", {}),
                "vCount": vc,
                "tCount": tc,
                "posB64": pos_b64,
                "idxB64": idx_b64,
            })
    else:
        # Exact 1-to-1 unmodified part extraction from STEP / FCStd!
        # For STEP assemblies loaded via Import.insert, traverse top-level STEP product nodes
        # (ignoring datum planes/axes/origins) so each STEP assembly product stays 1-to-1 intact
        # without exploding multi-solid ECAD boards into 1000+ unnamed resistor solids.
        def _collect_solids(obj):
            if obj.TypeId.startswith(("App::Origin", "App::Plane", "App::Line")):
                return []
            if obj.TypeId in ("App::Part", "App::DocumentObjectGroup"):
                res = []
                for ch in getattr(obj, "Group", []):
                    res.extend(_collect_solids(ch))
                return res
            if hasattr(obj, "Shape") and obj.Shape and not obj.Shape.isNull() and len(obj.Shape.Faces) > 0:
                return [obj.Shape]
            return []

        items = []
        if ext in (".step", ".stp"):
            roots = [o for o in doc.Objects if not o.InList and not o.TypeId.startswith(("App::Origin", "App::Plane", "App::Line"))]
            # If STEP has a single top-level wrapper App::Part, step one level into its direct STEP products
            if len(roots) == 1 and roots[0].TypeId == "App::Part":
                roots = [ch for ch in roots[0].Group if not ch.TypeId.startswith(("App::Origin", "App::Plane", "App::Line"))]
            for r in roots:
                sols = _collect_solids(r)
                if sols:
                    sh = sols[0] if len(sols) == 1 else Part.makeCompound(sols)
                    lbl = r.Label or r.Name
                    clean_id = lbl if r.Name.startswith("Part__Feature") else r.Name
                    items.append((clean_id, lbl, sh))
        else:
            for o in doc.Objects:
                if hasattr(o, "Shape") and o.Shape and not o.Shape.isNull() and len(o.Shape.Faces) > 0:
                    if o.TypeId in ("App::Part", "App::DocumentObjectGroup") or o.TypeId.startswith(("App::Origin", "App::Plane", "App::Line")):
                        continue
                    items.append((o.Name, o.Label or o.Name, o.Shape))

        z_centers = [sh.BoundBox.Center.z for _, _, sh in items]
        z_mid = (min(z_centers) + max(z_centers)) / 2.0 if z_centers else 0.0

        for idx, (oid, label, sh) in enumerate(items):
            bb = sh.BoundBox
            # Match optional per-part callout metadata by exact Label or Name (without altering geometry!)
            note = part_notes.get(label) or part_notes.get(oid) or {}
            mat_guess, rho, col_guess = _guess_material_and_density(oid + " " + label)
            color = note.get("color") or col_guess or PALETTE[idx % len(PALETTE)]
            defl = float(note.get("deflection", 0.55 if len(sh.Solids) > 40 else default_deflection))
            vc, tc, pos_b64, idx_b64 = _pack_shape(sh, defl)
            total_tris += tc
            mass_g = note.get("mass_g", round(sh.Volume * rho, 1) if sh.Volume > 0 else 0.0)
            ez = note.get("explodeZ", round((bb.Center.z - z_mid) * 2.4, 1))
            meta = {
                "subsystem": note.get("subsystem", "Original STEP Part"),
                "material": note.get("material", mat_guess),
                "mass_g": mass_g,
                "features": note.get("features") or [
                    f"Exact STEP Entity: {label} ({len(sh.Solids)} solid(s), {len(sh.Faces)} faces)",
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
                "bbox": [round(bb.XLength, 2), round(bb.YLength, 2), round(bb.ZLength, 2)],
                "center": [round(bb.Center.x, 2), round(bb.Center.y, 2), round(bb.Center.z, 2)],
                "meta": meta,
                "vCount": vc,
                "tCount": tc,
                "posB64": pos_b64,
                "idxB64": idx_b64,
            })
            print(f"  [{label:36s}] verts={vc:6d} tris={tc:6d} mass={mass_g:6.1f}g", flush=True)

    payload = {
        "title": manifest.get("title", os.path.splitext(os.path.basename(input_path))[0]),
        "subtitle": manifest.get("subtitle", f"Exact STEP 3D Review ({len(out_parts)} Original Unmodified Parts)"),
        "badge": manifest.get("badge", "EXACT STEP — MATTE CAD"),
        "footerPills": manifest.get("footerPills", [f"Source: {os.path.basename(input_path)}", "Finish: Original Matte CAD", f"Parts: {len(out_parts)}"]),
        "matteOriginal": bool(matte_original),
        "xrayIds": manifest.get("xrayIds"),
        "internalHideIds": manifest.get("internalHideIds"),
        "massSummary": manifest.get("massSummary"),
        "parts": out_parts,
    }

    os.makedirs(os.path.dirname(os.path.abspath(output_json)), exist_ok=True)
    with open(output_json, "w", encoding="utf-8") as f:
        json.dump(payload, f)

    FreeCAD.closeDocument(doc.Name)
    sz_mb = os.path.getsize(output_json) / (1024 * 1024)
    print(f"Exported {len(out_parts)} exact parts ({total_tris:,} tris) -> {output_json} ({sz_mb:.2f} MB)", flush=True)
    return output_json
