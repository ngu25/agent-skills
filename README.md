# Agent Skills

A collection of reusable skills for AI coding and engineering agents (such as Antigravity and other [Agent Skills](https://agentskills.io)-compatible tools).

## Available Skills

### [`cad-3d-html-review`](skills/cad-3d-html-review/SKILL.md)

End-to-end **FreeCAD 3D mechanical CAD generation**, automated **3D interference verification (`0.00 mm³`)**, and **standalone Adobe-3D-PDF-style interactive HTML engineering drawing export** with **exact 1:1 unsmoothed STEP B-Rep fidelity** directly from `.step` or `.FCStd` models.

- **Exact-STEP 1:1 Per-Face B-Rep Fidelity (`scripts/tessellate_fcstd.py`)**:
  - Extracts 1-to-1 unmodified STEP product geometry via FreeCAD headless (`Import.insert`) using **per-B-Rep-face hard-split tessellation** (`0.08 mm` default on CNC housings/plates/engravings, adaptive `0.18–0.45 mm` on dense ECAD/hardware) and outward face-orientation winding — **zero normal smoothing across sharp corners, chamfers, grooves, fins, or engravings**.
  - Supports both rich custom metadata (`partNotes` / `groups` per `references/manifest_schema.md`) and zero-config automatic part discovery with mass/bounding-box/face-count extraction.
- **Self-Contained Exact-STEP 3D HTML Viewer (`scripts/build_3d_html_viewer.py` + `resources/viewer_template.html`)**:
  - Gzip-compresses binary Float32/Uint32 meshes into a single `.html` file that opens directly in any browser via `file:///` (no local server required) and validates zero unreplaced placeholders.
  - Renders with **pure neutral white matte CAD studio lighting** (`MeshLambertMaterial`, zero artificial gloss or tint) and **crisp B-Rep CAD edge lines (`EdgesGeometry`, 22° threshold, ON by default)** — matching real STEP / FreeCAD Flat Lines output.
  - Features **Edges**, **STEP Grey**, **Flat Facets**, **Dark BG**, **X-Ray** (with click-through to internal parts), **Wire**, **Spin**, **Live 3D Explode Slider (`0%–100%`)**, click-to-inspect **STEP Entity & Characteristics** (STEP ID, material, mass, envelope, B-Rep face/triangle count), left **Exact STEP Tree & BOM mass rollup**, and one-click standard views (`Iso`, `Front`, `Rear`, `Internal`, `Top`, `Right`, `Reset`).

### [`schematic-review`](skills/schematic-review/SKILL.md) (`/schematic-review`)

End-to-end hardware schematic design review for **KiCad 6/7/8/9+ (`.kicad_sch` hierarchies)** with a **PDF fallback mode** when KiCad source files are unavailable.

- **Read-only by contract**: Audits schematics and reports findings + architecture improvement nuggets without modifying project files.
- **Deterministic extraction (`scripts/kicad_sch_audit.py`)**:
  - Auto-detects `kicad-cli` (when installed) to run native ERC in JSON mode.
  - Parses S-expression `.kicad_sch` hierarchies directly — checks `.kicad_sch` vs `.kicad_pcb` timestamps, parent sheet pins vs child `hierarchical_label`s, annotation/duplicates, exact pin-to-net connectivity (rotation-before-mirror transforms, power symbol pin offsets, mid-segment T-junctions, `no_connect`, and `DNP`), floating pins, power/PG/EN trees, straps, crystals, and USB-C CC/VBUS nets.
  - PDF fallback mode extracts per-page text/nets and renders high-DPI page PNGs for visual inspection (requires `pymupdf` / `fitz` when rendering PDFs).
- **5-pillar hardware engineering checklist (`references/checklist.md`)**:
  1. Hierarchy, annotation & net naming hygiene
  2. Power tree, sequencing, `PGOOD` & reset architecture
  3. Chip I/O voltage domains & level translation
  4. High-speed, serial, display & clock interfaces (Ethernet, USB-C, SPI/I2C/UART/RS-422/CAN, LVDS/LCD, crystals)
  5. EMC, protection & bring-up/DFT

## Installation

Clone this repository and copy (or symlink/junction) the desired skill folder into your agent's skills directory.

### Antigravity

**Windows (PowerShell — directory junction, stays auto-synced):**
```powershell
git clone https://github.com/ngu25/agent-skills.git C:\Projects\agent-skills
cmd /c mklink /J "$env:USERPROFILE\.gemini\config\skills\schematic-review" "C:\Projects\agent-skills\skills\schematic-review"
cmd /c mklink /J "$env:USERPROFILE\.gemini\config\skills\cad-3d-html-review" "C:\Projects\agent-skills\skills\cad-3d-html-review"
```

**macOS / Linux (symlink):**
```bash
git clone https://github.com/ngu25/agent-skills.git ~/agent-skills
mkdir -p ~/.gemini/config/skills
ln -s ~/agent-skills/skills/schematic-review ~/.gemini/config/skills/schematic-review
ln -s ~/agent-skills/skills/cad-3d-html-review ~/.gemini/config/skills/cad-3d-html-review
```

## Usage

Once installed, ask your agent to review a schematic or invoke `/schematic-review` directly, pointing it at a KiCad project folder, root `.kicad_sch`, or `.pdf` schematic.

You can also run the audit helper standalone:
```bash
python skills/schematic-review/scripts/kicad_sch_audit.py path/to/project_or_root.kicad_sch
```

## License

[MIT](LICENSE)
