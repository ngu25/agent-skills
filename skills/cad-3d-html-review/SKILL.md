---
name: cad-3d-html-review
description: >-
  End-to-end FreeCAD 3D mechanical CAD generation, automated 3D interference
  verification (0.00 mm³), high-res multi-angle rendering, and standalone
  Adobe-3D-PDF-style interactive HTML engineering drawing export (with
  click-to-inspect part characteristics, BOM mass rollup, Z-explode slider,
  X-Ray housing toggle, and standard CAD views). Activate whenever the user
  asks to build/update a 3D mechanical enclosure or assembly in FreeCAD, or
  asks for an interactive 3D HTML drawing/viewer for any .FCStd or .step model.
---

# FreeCAD 3D CAD Generation & Interactive HTML 3D Drawing Review

Produces consistent, CDR-ready 3D mechanical assemblies in FreeCAD along with a single self-contained **Adobe-3D-PDF-style HTML 3D Engineering Drawing** (`.html`) that opens directly in any browser via `file:///`.

---

## Workflow Overview

### Phase 1 — Measure Real ECAD / Imported STEP Ground Truth
Before writing or editing FreeCAD geometry:
1. Inspect every imported `.step` file (PCBs, SoMs, circular connectors, switches, displays) in `freecad:execute_code_headless` to measure exact `BoundBox`, board thickness, mounting hole coordinates, connector barrel axes, and tallest `F.Cu` / `B.Cu` components.
2. Classify STEP `SubShapes` by bounding box, volume, or solid count — never rely on fragile hardcoded indices.

### Phase 2 — Build & Verify FreeCAD Assembly (`.FCStd` + `.step`)
1. Write/update the parametric FreeCAD generator script and execute it via `freecad:execute_code_headless` (never block the GUI thread on heavy booleans/lofts).
2. Run an **automated OpenCascade 3D boolean interference suite** (`s1.common(s2).Volume < 0.25 mm³`, target **`0.00 mm³`**) across every mechanical/ECAD pair, connector D-hole, gasket-to-fastener/Helicoil land, and assembly tool envelope (e.g., socket wrench cylinders).
3. Compute a complete **assembled unit BOM weight rollup** from exact CAD volumes × material densities (see [manifest_schema.md](./references/manifest_schema.md)).
4. Export `.FCStd` and manufacturing `.step` deliverables.

### Phase 3 — Visual Verification Renders & Assembled-State Save
1. Open the `.FCStd` in FreeCAD GUI (`freecad:execute_code`), apply distinct engineering colors, set `ViewObject.Visibility = True`, and render Front, Rear, Internal, and Z-Exploded high-res JPGs (`1600 × 1000`).
2. **Always** snapshot `orig_bases` before exploding, restore exact assembled placements + `Visibility = True` on all objects, and call `doc.save()`.
3. Visually inspect every rendered JPG via `read_file` before delivering.

### Phase 4 — Generate Standalone Interactive 3D HTML Drawing (Exact-STEP Matte Fidelity)
Use the bundled skill scripts so the viewer is extracted **directly from the exact exported `.step` file** without altering/merging parts and with **original matte non-glossy CAD shading (`MeshLambertMaterial`, `matte_original=True`)**:

1. **(Recommended for CDR/DFM reviews) Write a `parts_manifest.json`** using `partNotes` keyed by exact STEP entity label (see [manifest_schema.md](./references/manifest_schema.md)) to attach material, mass, DFM notes, and explode offsets to each **unmodified exact STEP part**.
2. **Extract & tessellate directly from the exact `.step` file via `freecad:execute_code_headless`**:
   ```python
   import sys
   sys.path.insert(0, r"<skill-dir>\scripts")
   import tessellate_fcstd
   tessellate_fcstd.export_model_json(
       input_path=r"<path-to-exact-assembly.step>",
       output_json=r"<artifactDir>\scratch\model_data.json",
       manifest_path=r"<artifactDir>\scratch\parts_manifest.json",  # optional partNotes
       matte_original=True,                                        # matte CAD finish, zero added gloss
   )
   ```
3. **Compile the self-contained `.html` viewer**:
   ```powershell
   python "<skill-dir>\scripts\build_3d_html_viewer.py" `
     "<artifactDir>\scratch\model_data.json" `
     "<output-dir>\<AssemblyName>_3D_Drawing_Review.html"
   ```
   The script gzip-compresses the binary Float32/Uint32 mesh buffers and embeds them into [viewer_template.html](./resources/viewer_template.html), producing a single double-clickable `.html` file with:
   - Smooth 3D orbit/pan/zoom + live hover part tooltips,
   - Click-to-highlight & right-hand **Part Characteristics & Engineering Callouts** inspector (material, mass, bounding box, features, Focus/Isolate/Hide),
   - Left-hand **Assembly Tree & BOM** with per-part eye toggles & live mass footer,
   - **Live Explode Slider (`0%–100%`)**, **X-Ray Housing**, **Wireframe**, **Spin**, and **One-Click Standard Views** (`Iso`, `Front`, `Rear`, `Internal`, `Top`, `Right`, `Reset`).

---

## Validation & Quality Guardrails
- Confirm `tessellate_fcstd.py` logs **0 skipped manifest groups** and outputs a reasonable file size (target `< 12 MB` final `.html`; raise `deflection` to `0.50–0.70 mm` on dense KiCad PCBs/SoMs if needed).
- Confirm `build_3d_html_viewer.py` exits with code `0` and leaves zero `__PLACEHOLDER__` tokens in the output `.html`.
- Always provide clickable `[file](file:///...)` links (with forward slashes) for the `.html`, `.FCStd`, and `.step` files in the final reply.
