---
name: schematic-review
description: >-
  End-to-end hardware schematic design review for KiCad projects (.kicad_sch
  hierarchies) or PDF schematics when source files are unavailable. Audits
  connectivity, power trees, regulator sequencing, PGOOD/reset logic, chip I/O
  voltage domains, level translation, high-speed and serial interfaces, net
  naming, straps, and component values, concluding with actionable architecture
  and design improvement nuggets. Activate when the user asks to review, audit,
  or check a schematic, or invokes the /schematic-review slash command. Also
  triggered by the /schematic-review slash command.
---

# End-to-End KiCad & PDF Schematic Design Review (`/schematic-review`)

Perform a rigorous, ERC-grade + hardware-engineering design review across an entire schematic hierarchy (`.kicad_sch` + subsheets) or a schematic `.pdf` when source files are unavailable.

> **Read-Only Contract**: `/schematic-review` is **strictly read-only** on project files. Never edit `.kicad_sch`, `.kicad_pcb`, or project `.md` documents during a review — report findings and improvement nuggets only, and wait for explicit user approval before modifying any project file.

---

## Step-by-Step Review Workflow

### Step 1 — Locate Target & Gather Design Authority
1. Identify the root `.kicad_sch` (matching `*.kicad_pro`) and all child `.kicad_sch` subsheets. If **no** `.kicad_sch` files exist in the target path, fall back to the schematic `.pdf`.
2. Check the project and sibling folders (`Documents/`, `design_document.md`, `power_budget.md`, XML pinouts, datasheets) for target SoM/FPGA/MCU pinouts, display datasheets, and rail budgets.

### Step 2 — Deterministic Netlist / Schematic Extraction
Run the bundled audit helper script (`scripts/kicad_sch_audit.py`, located inside this skill's directory) **before** analyzing nets by hand:
- **KiCad Source Mode (`.kicad_sch`)**:
  ```powershell
  python "<skill-dir>/scripts/kicad_sch_audit.py" "<path-to-project-or-root.kicad_sch>"
  ```
  Drill into specific sheets or unnamed 2-pin passive nets as needed:
  ```powershell
  python "<skill-dir>/scripts/kicad_sch_audit.py" "<root.kicad_sch>" --sheet power --dump-all
  python "<skill-dir>/scripts/kicad_sch_audit.py" "<root.kicad_sch>" --net SPI
  ```
- **PDF Fallback Mode (`.pdf` only)**:
  Extract per-page text/nets and render high-DPI page PNGs into `<artifactDir>/scratch/pdf_pages` so you can visually inspect every sheet with `read_file`:
  ```powershell
  python "<skill-dir>/scripts/kicad_sch_audit.py" "<schematic.pdf>" --render-dir "<artifactDir>/scratch/pdf_pages" --dpi 220
  ```

### Step 3 — Audit Across All 5 Essential Review Pillars
Walk every sheet systematically against [checklist.md](./references/checklist.md) and verify IC-specific parameters (feedback/`ILIM` equations, pin polarities, `V_GS(th)`, strap tables, SoM sequencing) against local datasheets first, then `search_web` for authoritative manufacturer datasheets:

1. **Hierarchy, Annotation & Net Naming Hygiene**
   - Unannotated references (`?`), duplicate `(Reference, unit)` designators, or unreferenced legacy `.kicad_sch` files.
   - Parent `sheet` pin ↔ child `hierarchical_label` parity, bus breakouts, and singleton `global_label`s.
   - Signal swap traps across sheet boundaries (`MOSI`/`MISO` vs `SDO`/`SDI`, `TX`/`RX`, `BL_EN` vs `BL_PWM`).
   - Net typos (`RS323` vs `RS232`), TestPoint (`TP`) `Value` vs actual connected net name, and dual pull-up/pull-down strap pairs where **both** or **neither** are `DNP`.
2. **Power Tree, Sequencing, `PGOOD` & Reset Architecture**
   - Regulator output feedback divider math ($V_{\text{OUT}}$), current ratings, and `+85 °C` thermal derating (especially LDO $P_{\text{DISS}} = (V_{\text{IN}} - V_{\text{OUT}}) \times I_{\text{MAX}}$ vs package $R_{\theta\text{JA}}$).
   - Enable (`EN`) cascade, UVLO divider isolation (never load a `VEN_DIV` node with open-drain `PGOOD` pull-ups!), and `EN` pulldowns on high-Z regulator enables driven by switches.
   - `PGOOD` pull-up rail assignment (each `PG` pulled up to its own regulated rail or downstream `V_IO` — never over-voltaging `1.8 V` logic).
   - SoM/FPGA startup deadlocks & back-powering: primary SoM rail first → `CARRIER_PWR_EN` gates peripheral rails → `RESET_OUT#` releases peripherals; never gate `RESET_IN#` from a rail that waits for `CARRIER_PWR_EN`, and never pull always-on SoM pins (`RESET_IN#`, `PWR_BTN#`) to switched rails (`0 V` when off!).
   - Discrete MOSFET gate drive (`V_GS(th)` max vs `1.0 V` / `1.2 V` / `1.8 V` drive).
3. **Chip I/O Voltage Domains & Level Translation**
   - Every multi-supply pin connected & decoupled (`VDD`, `VDDA`, `VDDIO`, `VDD_2`, `VIO`, `ETH_IOPWR`).
   - Translator rules (`TXS010x` / `TXB010x` / `SN74AXC`): `VCCA ≤ VCCB`, `OE` referenced to `VCCA`, internal pull-up/series-impedance effects on I2C speed or external pull-downs, and open-drain vs push-pull compatibility.
4. **High-Speed, Serial, Display & Clock Interfaces**
   - **Ethernet**: RGMII `VDDIO` match, `MDIO` pull-up rail, unique PHY addresses, `RBIAS`, `RESET_N` timing, magnetics center-tap termination.
   - **USB 2.0 / 3.x / Type-C**: Independent `5.1 kΩ` pulldowns on **both** `CC1` and `CC2` (never shorted together or one left floating), VBUS switch `OUT` wired to connector `VBUS`, verified `R_ILIM`, hub `RBIAS`/`VBUS_DET`/`CFG_SEL`, ESD & CMC routing.
   - **SPI / I2C / UART / RS-232 / RS-422 / CAN**: Master/slave directionality, unique `CS#`, dual-mode select pins (`I2C/~SPI`), I2C address collisions, RS-422 `120 Ω` termination & `DE`/`~RE` control.
   - **Display & Touch**: Panel datasheet pinout match, `BL_EN` (GPIO) vs `BL_PWM` (hardware PWM capable pin), `R/L` & `U/D` default DNP straps, `VDD` → `LVDS` → `VLED` power sequence, touch `VCC` (`3.3 V` vs `5 V` jumper).
   - **Crystals**: 4-pad crystal case/lid ground pins (`2 & 4`) tied to `GND` — never shorted onto `XTAL_P`/`XTAL_N`.
5. **EMC, Protection & Bringup/DFT**
   - Input reverse-polarity/TVS/fusing, external connector ESD clamps, `CHASSIS` vs `GND` isolation, boot/recovery jumpers, JTAG/console access, and rail test points.

---

## Agent Guardrails: What TO DO vs. What NOT TO DO

### What TO DO
- **Always check `.kicad_sch` vs `.kicad_pcb` timestamps first** — if `.kicad_sch` was edited more recently, resolve connectivity strictly from `.kicad_sch` (via `kicad_sch_audit.py`), never from a stale `.kicad_pcb` netlist.
- **Verify exact IC equations and curves** (local docs → `search_web` manufacturer datasheet) before flagging resistor values such as `R_ILIM`, `R_FB`, `RBIAS`, or PHY straps.
- **Respect `DNP` (`(dnp yes)`) attributes** on strap, pull-up, and `0 Ω` option resistors.
- **Trace nets across the entire hierarchy** (SoM pad → sheet pin → root wire/bus → child sheet pin → translator → transceiver → connector pin).
- **Link every referenced schematic file** using clickable `[sheet.kicad_sch](file:///...)` Markdown links.

### What NOT TO DO
- **Do NOT guess IC pin numbers, `ILIM` formulas, or `V_REF` values from memory** — verify against the symbol and datasheet.
- **Do NOT use naive regex coordinate matching** on `.kicad_sch` files without accounting for KiCad's symbol rotation-before-mirror transform, `power:` symbol pin offsets, and mid-segment wire T-junctions (use `kicad_sch_audit.py`).
- **Do NOT modify `.kicad_sch` or project documents** during `/schematic-review` unless the user explicitly asks to apply fixes.
- **Do NOT put unescaped pipe characters (`|` or `||`) inside Markdown table cells** (even inside backticks, `||` breaks Markdown table column rendering — write `in parallel with` instead).

---

## Required Output Structure (Inline in Chat by Default)

Deliver every `/schematic-review` response in three crisp sections inline in chat (do not create a separate `.md` report file unless requested):

1. **Scope & Verified-Clean Highlights** (3–5 bullets): Sheets/pages audited, ERC/annotation/hierarchy health, and major subsystems verified clean.
2. **Schematic Review Findings Table** (ordered `Critical` → `Major` → `Minor` → `Info`):

   | Severity | Sheet / Page | Component / Net | Issue Observed | Recommended Fix |
   |---|---|---|---|---|
   | **Critical** | [sheet.kicad_sch](file:///...) | `Ref` / `NET` | Exact electrical/connectivity fault and impact | Concrete, drop-in fix |

3. **Architecture & Design Improvement Nuggets** (2–5 concise, high-leverage bullets at the end):
   - Practical improvements beyond bug-fixes — e.g., LDO parent-rail shifts to cut thermal dissipation by 3×, power-sequencing simplifications, BOM consolidation across buck/translator families, EMI/ESD hardening, DFT/bringup hooks, or ready-to-paste schematic text notes.
