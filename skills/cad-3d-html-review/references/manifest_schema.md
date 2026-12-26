# Manifest Schema & FreeCAD MCAD Design Standards

## 1. Optional Parts Manifest JSON Schema (`parts_manifest.json`)

Passing a manifest to `tessellate_fcstd.py` attaches rich CDR-grade part callouts, exact BOM masses, display colors, and tuned 3D explode vectors to each **unmodified 1-to-1 STEP product** (via `partNotes`), or grouped `.FCStd` objects (via `groups`). If omitted, `tessellate_fcstd.py` auto-discovers every STEP product / `Part::Feature`, applies adaptive per-face precision tessellation, and computes mass/bounding-box metadata automatically.

### Recommended Exact-STEP Schema (`partNotes` — Preserves 1:1 STEP Entities)

```json
{
  "title": "ACU-PT-01 Rev C — SATCOM Portable Terminal (Exact STEP 1:1)",
  "subtitle": "Lens 400×400×100 mm | Control 400×400×80 mm | Full IP67 CNC Al 6061-T6",
  "badge": "90/90 PASS (0.00 mm³) | FULL IP67",
  "defaultDeflection": 0.08,
  "edgeAngle": 22,
  "stepGreyDefault": false,
  "footerPills": [
    "Lens: 400×400×100 | Control: 400×400×80 mm",
    "Per-Face Unsmoothed B-Rep",
    "61 Exact STEP Parts"
  ],
  "xrayIds": ["SBC_01_Al_Flat_Top_Plate_6mm", "SBC_02_Al_Monolithic_ConductionTub"],
  "internalHideIds": ["SBC_01_Al_Flat_Top_Plate_6mm", "ANT_03_White_RF_Radome_1p5mm"],
  "noEdgesIds": ["SBC_11_SBC_iMX93_OSM_SoM", "SBC_14_SBC_Components"],
  "massSummary": [
    { "label": "Lens Section (400×400×100 mm)", "value": "3,741.5 g (3.74 kg)" },
    { "label": "Control Section (400×400×80 mm)", "value": "8,407.3 g (8.41 kg)" },
    { "label": "Total Integrated Terminal", "value": "12,148.8 g (12.15 kg)", "total": true }
  ],
  "partNotes": {
    "SBC_01_Al_Flat_Top_Plate_6mm": {
      "label": "Control Inset Flush 6.0 mm CNC Top Plate (24× M3)",
      "color": "#586044",
      "opacity": 1.0,
      "explodeVec": [25.0, 0.0, 110.0],
      "deflection": 0.08,
      "noEdges": false,
      "subsystem": "Control Section (400×400×80)",
      "material": "Al 6061-T6 (CNC Milled, Olive Matte)",
      "mass_g": 1402.9,
      "features": [
        "358 × 368 × 6.0 mm inset flush top plate, zero hinge notches",
        "3.00 × 2.90 mm Double-D IP68+EMI perimeter seal clamped by 24× M3"
      ]
    }
  }
}
```

> For `.FCStd`-only inputs where multiple FreeCAD objects should be grouped into a single logical tree entry, `"groups"` (with `"fcNames": [...]`) is also supported. For `.step`/`.stp` inputs, `tessellate_fcstd.py` always preserves 1-to-1 unmodified STEP products and merges metadata from `"partNotes"`.

### Recommended Per-B-Rep-Face Tessellation Deflection Targets
Because `tessellate_fcstd.py` tessellates each B-Rep face independently with hard-split vertices (never smoothing across sharp edges), deflection controls curved fillet/bore/chamfer accuracy without rounding corners:

| Part Category | Deflection (`mm`) | `noEdges` | Rationale |
|---|---:|:---:|---|
| Primary CNC Housings, Plates, Tubs, Brackets, Gaskets, Fins, Engravings | `0.08` | `false` | Exact 1:1 STEP silhouette, crisp grooves, chamfers, bevels, and text |
| Connectors, Latches, Handles, LEDs, Screws, Helicoil Inserts | `0.18 – 0.25` | `false` | Clean threads/knurls/bezels with sharp CAD edges and bounded mesh size |
| Dense KiCad ECAD PCBs, SoMs & SMD Arrays (`> 5,000` faces) | `0.45` | `true` | Keeps single-file HTML fast at 60 FPS without dense SMD edge clutter |

---

## 2. Standard FreeCAD MCAD Verification Checklist

Every 3D mechanical assembly generated under this skill must pass these checks before publishing the HTML viewer:

1. **Real ECAD STEP Ground Truth**: Inspect all imported `.step` files (`BoundBox`, `SubShapes`, individual solid Z-bounds, mounting holes, connector axes, tall `F.Cu`/`B.Cu` parts, SoM package heights) headless before writing geometry. Classify subshapes by bounding box / solid count, never fragile hardcoded indices.
2. **Monolithic & Blind-Wall Integrity Checks**: Verify every milled enclosure shell/plate has `len(shape.Solids) == 1` (`1 solid -> PASS`) and confirm blind hinge/connector pocket rear walls are `100.00% SOLID` via `Part.makeBox` boolean `common().Volume` checks (fast and exact — avoid slow `isInside` point grids).
3. **Automated 3D Boolean Interference Audit**: Run `s1.common(s2).Volume` across all mechanical/ECAD pairs, connector D-holes/flanges, panel-mount nuts/washers, gasket-to-fastener/Helicoil separation, and assembly tool envelopes. Require `< 0.25 mm³` (`0.00 mm³` target) on every check.
4. **Material Densities for BOM Mass Rollup**:
   - `Al 6061-T6`: `2.70 g/cm³` (`2.70e-3 g/mm³`)
   - `304 / 316 Stainless Steel`: `7.90 g/cm³`
   - `CFRP Composite`: `1.55 g/cm³`
   - `PTFE / RF Radome`: `2.15 g/cm³`
   - `Fluorosilicone / TPU`: `1.20 g/cm³`
   - `Conductive Ag-Elastomer / Combo Gasket`: `2.20 g/cm³`
   - `Silicone Thermal Pad (TIM)`: `3.00 g/cm³`
   - `Cover Glass`: `2.50 g/cm³`
   - `FR4 + Cu PCB`: `1.95 g/cm³`
5. **Assembled-State Preservation**: When opening `.FCStd` in FreeCAD GUI to capture JPG renders or exploded views, always snapshot `orig_bases`, restore exact assembled placements + `ViewObject.Visibility = True` on all objects, and call `doc.save()`.
