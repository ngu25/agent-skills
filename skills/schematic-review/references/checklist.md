# Detailed Hardware & Interface Schematic Review Checklist

Consult the sections relevant to the target board during `/schematic-review`.

---

## 1. Power Tree, Sequencing, `PGOOD` & Reset Architecture
- **Regulator Feedback & Output Voltage**: Verify $V_{\text{OUT}} = V_{\text{REF}} \times (1 + R_{\text{TOP}} / R_{\text{BOT}})$ against the exact IC $V_{\text{REF}}$ (`0.55 V`, `0.60 V`, `0.80 V`, `1.0 V`).
- **Current Rating & High-Temp Derating**: Check peak simultaneous rail current against buck/LDO rating and `+85 °C` derating.
- **LDO Thermal Dissipation**: Compute $P_{\text{DISS}} = (V_{\text{IN}} - V_{\text{OUT}}) \times I_{\text{MAX}}$ and $\Delta T = P_{\text{DISS}} \times R_{\theta\text{JA}}$ (`SOT-23-5` $\approx 180\text{ °C/W}$, `WSON-6` $\approx 75\text{ °C/W}$). Flag LDOs fed from `5 V` or `12 V` that could instead be fed from `3.3 V` or `1.8 V` with sufficient dropout margin.
- **UVLO & `EN` Thresholds**:
  - Verify `EN` rising/falling voltage thresholds (`V_EN_HI` / `V_EN_LO`) match the driving logic domain.
  - Ensure high-Z `EN` pins driven through PMOS/open-drain switches have a deterministic `47 kΩ–100 kΩ` pulldown to `GND` so off-state leakage (`I_DSS`) cannot charge decoupling caps and falsely enable rails.
  - Never share a high-impedance `V_IN` UVLO resistor divider (`VEN_DIV`) with open-drain `PGOOD` pull-ups! At `T = 0`, active-low open-drain `PG` pins pull to `GND` in parallel with the bottom UVLO resistor, collapsing `VEN_DIV` and coupling switching steps into `EN`.
- **`PGOOD` Pull-Up Domains**: Pull each open-drain `PG` pin up to its own regulated output rail (or the downstream consumer's exact `V_IO` rail) — never to an unregulated divider or higher voltage rail that over-voltages `1.8 V` inputs.
- **Startup Deadlocks & Back-Powering**:
  - On SoM/FPGA systems (e.g., OSM, SMARC, COM Express, phyCORE, Zynq), power only the SoM primary input rail first; gate all carrier peripheral rails with `CARRIER_PWR_EN` / `PWR_GOOD` so peripherals never back-power unpowered SoC I/O banks.
  - **Deadlock trap**: Never gate `SoM RESET_IN#` with a downstream rail `PGOOD` that itself depends on `CARRIER_PWR_EN`.
  - **Switched-rail pull-up trap**: Never pull always-on SoM pins (`RESET_IN#`, `PWR_BTN#`, `CARRIER_PWR_EN`) up to a switched carrier rail (`VCC_1V8` / `VCC_3V3`) or `VCC_OUT_IO` if that rail is `0 V` in Standby/Off state — at `0 V`, the pull-up acts as a pulldown through bus loads, holding reset or power-button asserted!
- **Discrete MOSFET Gate Drive**: Check `V_GS(th)` max (not just typical!) against gate drive voltage. For `1.0 V` or `1.2 V` rails driving status LEDs/switches, `BSS138` (`V_GS(th)` up to `1.5 V`) will fail — require `V_GS(th) ≤ 0.8 V` (e.g., `DMN2058U`, `FDV301N`).
- **Input Protection**: Check reverse-polarity protection (ideal diode / PFET), TVS surge diode voltage rating vs max input, overcurrent fuse, and chassis-to-signal ground isolation (`0 Ω` / RC Bob Smith).

---

## 2. Chip I/O Levels, Multi-Supply Pins & Level Translation
- **Every Power Pin Connected**: Verify every `VDD`, `VDDA`, `VDDIO`, `VDD_2`, `VIO`, `ETH_IOPWR`, and `SDIO_IOPWR` pin on multi-pin ICs (Ethernet PHYs, USB hubs, TPMs, codecs, SoMs). Do not assume stacked or secondary `VDD` pins are internally bridged.
- **Bidirectional Auto-Direction Translators (`TXS0104E`, `TXS0108E`, `TXB010x`)**:
  - Enforce `VCCA ≤ VCCB` (`1.8 V` on A-side, `3.3 V`/`5.0 V` on B-side).
  - Verify `OE` is referenced to **`VCCA`** (never pulled above `VCCA` abs max) and held LOW during rail ramp or tied to `VCCA`/`PG`.
  - Watch `TXS010x` internal `10 kΩ` pull-ups (and `TXB010x` `4 kΩ` series output impedance — `TXB` must **never** be used on I2C or lines with external `< 50 kΩ` pull-ups/pull-downs!).
  - On `TXS010x`, verify external pull-downs on strap/enable lines are strong enough if intentionally overriding internal pull-ups, or use directional buffers (`SN74AXC` / `SN74LVC`).
- **Strap & Configuration Pins**: Check `DNP` flags on dual pull-up / pull-down resistor pairs! If **both** pull-up and pull-down have `dnp=no`, the pin sits at `VCC / 2` (undefined mid-rail CMOS voltage).

---

## 3. High-Speed & Serial Interfaces
- **SPI (`MOSI`/`MISO` vs `SDO`/`SDI`)**:
  - Trace master-to-slave direction across every sheet boundary and level shifter: Master `SDO` / `MOSI` → Slave `SI` / `MOSI` / `SDI`; Master `SDI` / `MISO` ← Slave `SO` / `MISO` / `SDO`.
  - Confirm unique chip-select (`CS#`) per slave (including TPMs and SPI-UART bridges sharing one bus) and pull-ups on `CS#` if required before master init.
  - Check protocol-select pins on dual-mode chips (e.g., `SC16IS762` `I2C/~SPI` pin tied to `GND` for SPI or `VDD` for I2C).
- **UART / RS-232 / RS-422 / RS-485**:
  - Trace `TX` → `DIN`/`TXD` and `RX` ← `ROUT`/`RXD` end-to-end across bridges, translators, and transceivers.
  - Check RS-232 charge-pump flying capacitor values (`0.1 µF` vs `1.0 µF` per datasheet) and `~EN` / `~FORCEOFF` / `FORCEON` polarities.
  - Check RS-422/485 `DE` (active-high) and `~RE` (active-low) control, `120 Ω` differential receiver termination across `A`/`B` (`RX+`/`RX-`), fail-safe biasing, and TVS protection.
- **I2C / SMBus**:
  - Confirm pull-ups exist on both sides of any level translator/isolator, check rise-time (`10 kΩ` internal `TXS` = 100 kHz; add `2.2 kΩ–4.7 kΩ` for 400 kHz), and verify zero 7-bit I2C address collisions per bus.
- **Ethernet (RGMII + 1000BASE-T MDI)**:
  - Check `RGMII` `VDDIO` match between MAC and PHY (`1.8 V` vs `2.5 V` vs `3.3 V`), including `MDIO` pull-up (`1.5 kΩ–2.2 kΩ` to `VDDIO`) and `INT_N`/`RESET_N` levels.
  - Verify unique PHY MDIO addresses (`0x0`–`0x1F`; watch broadcast address `0x0` quirks on some PHYs) and RGMII internal delay (`RGMII-ID`) strap dividers.
  - Confirm `RBIAS` precision resistor value (`1%` tolerance, exact datasheet value e.g. `11.0 kΩ` on `DP83867`).
  - Check magnetics center-tap termination (voltage-mode PHYs like `DP83867` decouple center taps to `GND` via `0.1 µF`, **never** tie center taps together or to `VCC` unless current-mode PHY requires it!).
- **USB 2.0 / USB 3.x / USB Type-C**:
  - **USB Type-C `CC1` / `CC2`**: For a sink/UFP or debug port, `CC1` (`A5`) and `CC2` (`B5`) **must each have their own independent `5.1 kΩ` resistor to `GND`** — never short `CC1` and `CC2` together to one resistor, and never leave one `CC` pin floating (breaks one cable flip orientation).
  - **VBUS Load Switches**: Verify `OUT` pin actually connects to the connector `VBUS` net, check `EN` and `~FAULT`/`OCS_N` polarity, and verify `R_ILIM` against the exact datasheet equation/curve (do not guess across TI `TPS25xx` families!).
  - **USB Hubs (`USB2514B`, etc.)**: Check `RBIAS` (`12.0 kΩ 1%`), `PLLFILT`/`CRFILT` caps, `TEST` pin tied to `GND`, `VBUS_DET` voltage scaling (`3.3 V` vs `5 V` tolerant), and `CFG_SEL` straps.
  - **SuperSpeed (`SSTX±`/`SSRX±`)**: Check `100 nF` AC-coupling caps on `SSTX±` (avoid double-coupling if already on SoM) and ultra-low-capacitance ESD (`< 0.5 pF`).
- **Display (LVDS / MIPI DSI / eDP) & PCAP Touch**:
  - Verify 1-to-1 pinout against the exact LCD panel datasheet (`RxIN0–3±`, `RxCLK±`, `GND` shields, `VDD`, `VLED`, `BL_EN`, `BL_PWM`, `R/L`, `U/D`, PCAP `VCC`/`RST`/`INT`/`SCL`/`SDA`).
  - Confirm `BL_EN` (GPIO) and `BL_PWM` (hardware PWM capable pin) are not swapped!
  - Check `R/L` and `U/D` default populate/DNP choices against normal panel scan table, and verify PCAP `VCC` (`3.3 V` vs `5.0 V` datasheet discrepancies).
- **Crystals & Oscillators**:
  - On 4-pad SMD crystals (e.g., Abracon `ABM8G`), verify pins `1 & 3` connect to `XTAL_IN`/`XTAL_OUT` and **pins `2 & 4` (lid/case ground) connect to `GND`** — never onto the oscillator nets!
  - Check load capacitor values $C_L' \approx 2(C_L - C_{\text{stray}})$.
