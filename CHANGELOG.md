# Changelog

All notable changes to this project will be documented in this file.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

Fixes from the December 2026 audit (SHOULD FIX S1-S7, NICE TO HAVE N1-N7 and MUST FIX). The
MUST FIX items M1-M4 are fixed too; M5 (GitHub Pages) is a repo setting.

### Changed
- **Kick tolerance:** shoe case and bottom (BHA) case, the smaller governs; the inverse
  shoe LOT solves both cases; MAASP at the shoe rounds down.
- **Casing design:** API 5C3 collapse with its four regimes, tension derating with the
  reduced yield Ypa, and a von Mises check.
- **Influx:** Standing pseudo-criticals named correctly, a warning when Tpr is clamped,
  and kick height through the annulus sections.
- **Buckling:** the sinusoidal limit no longer falls to zero in a vertical well.
- **SI:** native metric rounding instead of rounding converted oilfield values.
- **Tripping:** unfilled-hole level drop uses casing capacity less pipe displacement.
- **Hydraulics:** warns when the annular flow is turbulent (Bingham model invalid).
- **Gas migration (audit M2):** the Harmathy rise velocity was missing g_c and was
  2.38 times too slow (878 instead of 2,090 ft/hr in 12 ppg mud); the made-up
  "Zukoski" inclination factor is replaced by Hasan & Kabir, applied as a vertical rate;
  a horizontal hole gives no arrival time instead of a fake one.
- **Rig simulator (audit M4):** rebuilt on the kill sheet: targets from the kill plot
  for the chosen method (it was a W&W straight line for both), BHP = Pf + SF + choke error
  (it used to flag a correct kill as underbalanced), and the shoe column changes as the
  kill mud front passes it. `killsheet simulate --well examples/<well>.py`.
- **Cement plug (audit M3):** the mud displacement subtracts the spacer behind the
  cement (126.4 bbl, not 135.3, on the test plug), as the Excel sheet already did.
- **Excel suite (audit M1):** MAASP and other maximum allowable pressures round down,
  kill mud weight to the next 0.1, strokes to the nearest, as in the engine.
- **Code:** the long sheet builders in `kill_sheet.py` split into helpers (outputs
  unchanged); ruff and mypy clean and run in CI.

### Added
- Workbook spot checks compare values (two MAASP checks tracked as expected failures
  until M1 is fixed); hand-worked hydraulics tests; notebooks run in CI.
- `uv.lock` for the dev tools; `check_workbook.py` fails CI if the committed workbook
  differs from `build.py`.

## [1.6.0] - 2026-10-22

### Added
- **Gas Migration Dynamics (`killsheet.gas_migration`):** Hydrodynamic Harmathy single-bubble slip velocity, Zukoski inclination acceleration factor, shut-in casing pressure rise rate ($dP/dt$), and arrival timelines to shoe and surface BOP.
- **Casing Integrity & Biaxial Collapse Derating (`killsheet.casing_design`):** API Barlow internal yield burst rating (with 87.5% wall tolerance), API 5C3 / ISO 10400 tension-derated collapse resistance envelope, and well control safety factor checks.
- **Balanced Cement Plugs (`killsheet.cementing`):** Slurry volume sizing with excess, balanced plug height with pipe in hole, spacer balancing for U-tube equilibrium, displacement volume, and dry cement sack/water yields.
- **Influx Characterization & Real Gas Dynamics (`killsheet.influx`):** Influx pressure gradient and density, automated fluid classification (Gas, Oil, Saltwater), Beggs-Brill & Sutton pseudocritical gas deviation factor ($Z$), and formation volume factor ($B_g$).
- **Tubular Buckling Limits (`killsheet.buckling`):** Paslay-Dawson sinusoidal waving and Lubinski / Wu & Juvkam-Wold helical lockup limits for drill pipe and coiled tubing in high-angle laterals.
- **Wellbore Hydraulics & Jet Impact (`killsheet.hydraulics`):** Total Flow Area (TFA), nozzle exit velocity, bit pressure drop, Hydraulic Horsepower (HHP/HSI), Jet Impact Force (JIF), and Bingham Plastic annular ECD profiling.
- **Interactive Rig-Floor Simulator (`killsheet simulate`):** Dynamic step-by-step well kill execution simulator with real-time ASCII console tracking mud fronts, target DPP step-downs, dynamic shoe pressure against MAASP, and bottomhole pore pressure balance.
- **Web UI Upgrades:** One-click CSV and Markdown download buttons, plus an interactive 7-tab Quick Rig Tools modal (Subsea, Tripping, Kick Tolerance, Influx, Gas Migration, Casing, Cementing).
- **Material Documentation Site:** Configured `mkdocs.yml` with MathJax LaTeX equation rendering, Mermaid architecture diagrams, and GitHub Pages support.
- **Jupyter Field Case Studies:** Added Case Study 04 (Casing Seat Selection) and Case Study 05 (Tubular Buckling & Hydraulics), expanding the notebook suite to 5 interactive studies.
- **Automated Verification:** Added `tests/test_standalone_examples.py`, expanding the unit test suite to 726 tests.

## [1.5.0] - 2026-10-22

(Committed together with 1.6.0 in one commit; there was no separate 1.5.0 release.)

### Added
- **Subsea Well Control (`killsheet.subsea`):** Choke line friction (CLF), dynamic MAASP derating, choke pressure ramp-up management ($SICP - CLF$), and riser disconnect overbalance / margin.
- **Dual-Unit SI Metric API (`killsheet.si`):** Full SI metric wrapper ($\text{kg/m}^3$, $\text{kPa}$, $\text{bar}$, $\text{m}$, $\text{m}^3$) applying standard IADC safety factor rounding.
- **Rig-Floor Tripping & Slugs (`killsheet.tripping`):** Heavy slug volumes for target dry-pipe height, U-tube pit gain, dry vs. wet pipe displacement, and unfilled fluid level drop.
- **Kick Tolerance & Drilling Window (`killsheet.kick_tolerance`):** Boyle's Law gas bubble expansion at casing shoe, kick intensity, and bottomhole kick tolerance volume.
- **Serialization & Reporting (`killsheet.export`):** Formatted JSON, CSV step-down schedules, and Markdown Daily Drilling Reports.
- **PEP 561 Compliance:** Added `py.typed` marker for static type checkers.
- **Initial Case Studies:** Added Deepwater Subsea Well Control, Extended-Reach Horizontal Lateral Step-Down, and Volumetric Gas Migration notebooks.

## Excel suite - 2026-10-20

### Added
- The 45-sheet Excel workbook builder (`suite/`, `build.py`) with `verify.py`,
  `spot_check.py` and `stress_test.py`.

## [1.4.0] - 2026-10-11

### Added
- Bullheading and reverse circulation on the web page: every surface-stack method is on the page.

## [1.3.0] - 2026-10-10

### Added
- Volumetric forecast (gas position, bleed at the gas, hold to use, shoe check), the
  volumetric plot and a schematic for volumetric sheets.

## [1.2.0] - 2026-10-10

### Added
- Kill plot for deviated and horizontal wells.

## [1.1.0] - 2026-10-10

### Added
- **Safety margin (SF):** carried from start-up to shut-in in Driller's and Wait and
  Weight, with the trapped-pressure check, bleed-off and flow check.
- **Web page:** the kill sheet in the browser, running the tested Python through Pyodide.

## [1.0.0] - 2026-10-09

Surface BOP stack complete: all five methods for vertical, deviated and horizontal
wells with untapered and tapered strings. (The Excel suite came later, on 2026-10-20.)

## [0.1] to [0.19] - 2026-10-07 to 2026-10-09

One complication at a time, each with hand-worked tests confirmed before the code:

- **Driller's method:** v0.1 vertical untapered (v0.1.1 start-up, shut-down and shut-in
  checks), v0.2 tapered, v0.3 deviated and horizontal, v0.4 deviated and horizontal tapered.
- **Wait and Weight:** v0.5 (v0.5.1 schedule by depth of the kill mud), v0.6 tapered,
  v0.7 deviated and horizontal, v0.8 deviated and horizontal tapered.
- **Volumetric method and lubricate and bleed:** v0.9 (pipe on bottom, above the influx,
  out of the hole), v0.10 tapered, v0.11 deviated and horizontal, v0.12 deviated and
  horizontal tapered.
- **Bullheading:** v0.13 (v0.13.1 kill fluid reaches the bit when strokes round down),
  v0.14 tapered, v0.15 deviated and horizontal, v0.16 deviated and horizontal tapered.
- **Reverse circulation (CWI wells):** v0.17, v0.18 tapered tubing, v0.19 deviated and
  horizontal; v1.0 deviated and horizontal with tapered tubing.
