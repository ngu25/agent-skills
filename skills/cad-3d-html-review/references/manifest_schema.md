# Manifest Schema & FreeCAD MCAD Design Standards

## 1. Optional Parts Manifest JSON Schema (`parts_manifest.json`)

Passing a manifest to `tessellate_fcstd.py` produces rich CDR-grade part callouts, exact BOM masses, grouped multi-object assemblies, and tuned explode offsets. If omitted, `tessellate_fcstd.py` auto-discovers every `Part::Feature` in the `.FCStd` file.

```json
{
  "title": "My Assembly — 3D Drawing Review",
  "subtitle": "Rev 1 | 220 × 150 × 52 mm | CNC Al 6061-T6",
  "badge": "23/23 PASS (0.00 mm³)",
  "footerPills": [
    "DWG: MY-ASM-R1",
    "Units: mm / g",
    "Al 6061-T6 + M3 Helicoils"
  ],
  "xrayIds": ["front_housing", "rear_chassis", "rubber_armor"],
  "internalHideIds": ["rear_chassis", "rubber_armor"],
  "massSummary": [
    { "label": "Milled Al 6061-T6 (3 parts)", "value": "2,236.9 g" },
    { "label": "Display + PCBs + I/O + Armor", "value": "654.6 g" },
    { "label": "Total Assembled Unit", "value": "2,891.5 g (2.89 kg)", "total": true }
  ],
  "groups": [
    {
      "id": "front_housing",
      "label": "Front Housing (Rear-Load)",
      "fcNames": ["IP68_EMI_Front_Housing_RearLoad"],
      "color": "#383e46",
      "opacity": 1.0,
      "explodeVec": [0, 0, 115.0],
      "deflection": 0.25,
      "meta": {
        "subsystem": "Primary CNC Enclosure",
        "material": "Al 6061-T6 (CNC Milled, Hard Black Anodize)",
        "mass_g": 585.3,
        "features": [
          "Monolithic 220.0 × 150.0 × 18.6 mm shell with R10.0 mm outer corners",
          "3.10 × 3.60 mm merged IP68+EMI combo gasket grooves"
        ]
      }
    }
  ]
}
```

### Recommended Tessellation Deflection Targets
| Part Category | Deflection (`mm`) | Rationale |
|---|---:|---|
| CNC Aluminum Housings, Clamping Plates, Gaskets, Armor | `0.25 – 0.30` | Crisp fillets, fins, chamfers, and counterbores |
| Circular Connectors, Switches, Fasteners, Helicoils | `0.35 – 0.45` | Clean threads/knurls without exploding triangle count |
| Dense KiCad ECAD PCBs & SoMs (hundreds of SMDs) | `0.45 – 0.70` | Keeps single-file gzip HTML under ~10 MB and 60 FPS |

---

## 2. Standard FreeCAD MCAD Verification Checklist

Every 3D mechanical assembly generated under this skill must pass these checks before publishing the HTML viewer:

1. **Real ECAD STEP Ground Truth**: Inspect all imported `.step` files (`BoundBox`, `SubShapes`, mounting holes, connector axes, tall `F.Cu`/`B.Cu` parts, SoM package heights) via `execute_code_headless` before writing geometry. Classify subshapes by bounding box / solid count, never fragile hardcoded indices.
2. **Automated 3D Boolean Interference Audit**: Run `s1.common(s2).Volume` across all mechanical/ECAD pairs, connector D-holes, gasket-to-fastener/Helicoil separation, and assembly tool envelopes (e.g., socket wrench cylinders). Require `< 0.25 mm³` (`0.00 mm³` target) on every check.
3. **Material Densities for BOM Mass Rollup**:
   - `Al 6061-T6`: `2.70 g/cm³` (`2.70e-3 g/mm³`)
   - `304 / 316 Stainless Steel`: `7.90 g/cm³`
   - `Fluorosilicone / TPU`: `1.20 g/cm³`
   - `Conductive Ag-Elastomer / Combo Gasket`: `2.20 g/cm³`
   - `Silicone Thermal Pad (TIM)`: `3.00 g/cm³`
   - `Cover Glass`: `2.50 g/cm³`
   - `FR4 + Cu PCB`: `1.95 g/cm³`
4. **Assembled-State Preservation**: When opening `.FCStd` in FreeCAD GUI to capture JPG renders or exploded views, always snapshot `orig_bases`, restore exact assembled placements + `ViewObject.Visibility = True` on all objects, and call `doc.save()`.
