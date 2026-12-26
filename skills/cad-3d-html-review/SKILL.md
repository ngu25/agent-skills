---
name: cad-3d-html-review
description: >-
  End-to-end FreeCAD 3D mechanical CAD generation, automated 3D interference
  verification (0.00 mm³), high-res multi-angle rendering, and standalone
  Adobe-3D-PDF-style interactive HTML engineering drawing export with exact 1:1
  unsmoothed STEP B-Rep fidelity (per-face hard-split normals, crisp CAD edge
  lines, neutral matte studio lighting, click-to-inspect characteristics, BOM
  mass rollup, 3D explode slider, X-Ray, STEP Grey, Flat Facets, and standard
  CAD views). Activate whenever the user asks to build/update a 3D mechanical
  enclosure or assembly in FreeCAD, or asks for an interactive 3D HTML
  drawing/viewer for any .FCStd or .step model.
---

# FreeCAD 3D CAD Generation & Exact-STEP Interactive HTML 3D Drawing Review

Produces consistent, CDR-ready 3D mechanical assemblies in FreeCAD along with a single self-contained **Exact-STEP 1:1 Interactive HTML 3D Engineering Drawing** (`.html`) that opens directly in any browser via `file:///` and renders identically to the real `.step` file — with **zero cross-corner smoothing, crisp B-Rep CAD edges, and neutral white matte CAD studio shading**.

---

## Workflow Overview

### Phase 1 — Measure Real ECAD / Imported STEP Ground Truth
Before writing or editing FreeCAD geometry:
1. Inspect every imported `.step` file (PCBs, SoMs, circular connectors, switches, LEDs, hinges, latches, displays) headlessly (`freecad:execute_code_headless` or `freecadcmd.exe`) to measure exact `BoundBox`, individual solid Z-bounds, board thickness, mounting hole coordinates, connector barrel axes, and tallest `F.Cu` / `B.Cu` components.
2. Classify STEP `SubShapes` / `Solids` by bounding box, volume, or solid count — never rely on fragile assumptions about vendor STEP origins or panel-mount nut positions.

### Phase 2 — Build & Verify FreeCAD Assembly (`.FCStd` + `.step`)
1. Write/update the parametric FreeCAD generator script and execute it headlessly (via `freecad:execute_code_headless`, or via Windows PowerShell `freecadcmd.exe` using `runpy` because `freecadcmd.exe script.py` does **not** set `__name__ == '__main__'`):
   ```powershell
   & "C:\Program Files\FreeCAD 1.0\bin\freecadcmd.exe" -c "import runpy; runpy.run_path(r'<path-to-build.py>', run_name='__main__')"
   ```
2. Run an **automated OpenCascade 3D boolean audit**:
   - **Monolithic solid checks** (`len(shape.Solids) == 1`) on every CNC housing/plate/clamp,
   - **Blind-wall / sealing land checks** using `Part.makeBox` boolean `common().Volume` (100% solid verification),
   - **3D interference suite** (`s1.common(s2).Volume < 0.25 mm³`, target **`0.00 mm³`**) across every mechanical/ECAD pair, connector flange/D-hole, panel-mount nut/washer, gasket-to-fastener/Helicoil land, and assembly tool envelope.
3. Compute a complete **assembled unit BOM weight rollup** from exact CAD volumes × material densities (see [manifest_schema.md](./references/manifest_schema.md)).
4. Export `.FCStd` and manufacturing `.step` deliverables (individual parts + full assembly `.step`).

### Phase 3 — Generate Standalone Interactive 3D HTML Drawing (Real Exact-STEP 1:1 Fidelity)
Always generate the HTML viewer **directly from the exported `.step` assembly** using the bundled skill scripts so every corner, chamfer, groove, fin, and engraving renders **1:1 as in the STEP file** — never altered, merged, glossed, or smoothed across edges:

- **Why per-B-Rep-face hard-split tessellation is mandatory:** Whole-solid `shape.tessellate()` shares vertices across sharp 90° edges and 45° chamfers, causing WebGL normal averaging to pillow/smooth flat CNC faces. `tessellate_fcstd.py` tessellates **each B-Rep face independently** (`for f in shape.Faces: f.tessellate(defl)`), honors `f.Orientation == "Reversed"` for outward normals, and never shares vertices across different B-Rep faces — keeping planar faces 100% flat and edges razor-sharp while curved fillets still shade smoothly within their own face.
- **Exact STEP CAD look in `viewer_template.html`:** Pure neutral white CAD studio lighting (zero color tint, zero specular gloss, `MeshLambertMaterial` + `polygonOffset`), light neutral studio canvas (with **Dark BG** toggle), and crisp **`THREE.EdgesGeometry(geom, 22)`** B-Rep CAD edges enabled by default (FreeCAD *Flat Lines* / SolidWorks *Shaded with Edges* style).

1. **(Recommended for CDR/DFM reviews) Write a `parts_manifest.json`** using `partNotes` keyed by exact STEP entity ID/label (see [manifest_schema.md](./references/manifest_schema.md)) to attach material, mass, DFM notes, colors, `noEdgesIds` (for dense SMD arrays), `xrayIds`, `internalHideIds`, and 3D `explodeVec` offsets to each **unmodified exact STEP product**.
2. **Extract & per-face tessellate directly from the exact `.step` file headlessly**:
   ```python
   import sys
   sys.path.insert(0, r"<skill-dir>\scripts")
   import tessellate_fcstd
   tessellate_fcstd.export_model_json(
       input_path=r"<path-to-exact-assembly.step>",
       output_json=r"<artifactDir>\scratch\model_data.json",
       manifest_path=r"<artifactDir>\scratch\parts_manifest.json",  # optional partNotes
       default_deflection=0.08,                                    # sharp B-Rep precision (mm)
       matte_original=True,                                        # matte CAD finish, zero gloss
       edge_angle=22,                                              # sharp CAD dihedral edge angle
   )
   ```
3. **Compile the self-contained `.html` viewer**:
   ```powershell
   python "<skill-dir>\scripts\build_3d_html_viewer.py" `
     "<artifactDir>\scratch\model_data.json" `
     "<output-dir>\<AssemblyName>_3D_Drawing_Review.html"
   ```
   The script gzip-compresses the binary Float32/Uint32 buffers, asserts zero `__PLACEHOLDER__` tokens remain, and embeds them into [viewer_template.html](./resources/viewer_template.html), producing a single double-clickable `.html` file with:
   - **Exact 1:1 Unsmoothed STEP B-Rep rendering** with crisp **Edges** toggle (ON by default), **STEP Grey** (raw uniform grey STEP finish), **Flat Facets** (per-triangle uninterpolated inspection), and **Dark BG** toggle,
   - Smooth 3D orbit/pan/zoom + live hover part tooltips,
   - Click-to-highlight & right-hand **STEP Entity & Characteristics** inspector (STEP ID, material, mass, envelope, B-Rep face/triangle counts, callouts, Focus/Isolate/Hide),
   - Left-hand **Exact STEP Tree & BOM** with per-part eye toggles & live mass footer,
   - **Live 3D Explode Slider (`0%–100%`)**, **X-Ray** (with click-through to internals), **Wire**, **Spin**, and **One-Click Standard Views** (`Iso`, `Front`, `Rear`, `Internal`, `Top`, `Right`, `Reset`).

### Phase 4 — Visual Verification Renders & Assembled-State Save
1. Visually inspect multi-angle and close-up renders via `read_file` before delivering:
   - If FreeCAD GUI (`freecad:execute_code`) is available: open the `.FCStd`, snapshot `orig_bases`, capture high-res JPGs (`1600 × 1000`), restore exact assembled placements + `ViewObject.Visibility = True`, and call `doc.save()`.
   - If running headless (or to prove the **exact embedded HTML payload** matches the STEP): decode `MODEL_GZ_B64` directly from the compiled `.html`, check `0` NaN vertices and exact envelope dimensions, render targeted close-up PNGs (top, oblique, underside, I/O bay, seam/hinge details) with flat per-face shading + dihedral edges, and inspect every PNG with `read_file`.

---

## Validation & Quality Guardrails
- Confirm `tessellate_fcstd.py` extracts **100% of STEP products** with **0 skipped manifest groups**, uses `0.08 mm` per-face hard-split tessellation on primary CNC parts (adaptive `0.18–0.45 mm` + `noEdges: true` on dense ECAD/SMD subassemblies), and produces clean outward-oriented meshes with `0` NaN vertices.
- Confirm `build_3d_html_viewer.py` exits with code `0` and reports **`Placeholders : 0`**.
- Always provide clickable `[file](file:///...)` links (with forward slashes) for the `.html`, `.FCStd`, `.step` files, and verification renders in the final reply.
