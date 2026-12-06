# Agent Skills

A collection of reusable skills for AI coding and engineering agents (such as Antigravity and other [Agent Skills](https://agentskills.io)-compatible tools).

## Available Skills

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
```

**macOS / Linux (symlink):**
```bash
git clone https://github.com/ngu25/agent-skills.git ~/agent-skills
mkdir -p ~/.gemini/config/skills
ln -s ~/agent-skills/skills/schematic-review ~/.gemini/config/skills/schematic-review
```

## Usage

Once installed, ask your agent to review a schematic or invoke `/schematic-review` directly, pointing it at a KiCad project folder, root `.kicad_sch`, or `.pdf` schematic.

You can also run the audit helper standalone:
```bash
python skills/schematic-review/scripts/kicad_sch_audit.py path/to/project_or_root.kicad_sch
```

## License

[MIT](LICENSE)
