The final roof deck design deliverable for **DC-2 Helena Data Centre — Building A** has been packaged and verified at:

- [submission.zip](file:///filesystem/final_batch4__structural_task7_roof_deck_design__blind/output/submission.zip)

### Contents of `submission.zip` (at root)
1. **`deck_design.xlsx`** — Complete design workbook with exact required sheet names and headers (`Zones`, `DesignBasis`, `Drifts`, `CalcSummary`, `Diaphragm`, `BOM`).
2. **`roof_deck_plan.dxf`** — Roof deck zoning and framing plan in project grid feet (`x = 0..240 ft`, `y = 0..180 ft`), with 14 closed `LWPOLYLINE` zone rectangles on `S-DECK-ZONE`, 4 `TEXT` zone labels inside their zone rectangles on `S-DECK-TEXT`, roof framing on `S-FRAMING`, and framed roof openings `RO-1`, `RO-2`, `RO-3` on `S-OPENING`.
3. **`constraint_register.xlsx`** — `Register` sheet containing **148 single-requirement rows** (`<= 150` limit) citing exclusively governing project documents, clauses, tables, and coefficients behind tables, ordered with all binding design requirements first.
4. **`design_basis.md`** — Engineering narrative detailing governing document precedence and conflict impacts (including `DC2-A-STR Rev C` with `SCR-N` and `SCR-E`, `EOR-DC-RD-01 Rev 2`, `UFC 3-301-01`, `SNOW-2026-014 Rev 0`, `USGS ASCE 7-22 RC-III SiteClass-D`, `LAT-2026-003 Rev 1` governing splice limits, and `16 ga` procurement exclusion), gravity/snow/drift calculations, wind uplift, 2D in-plane FE diaphragm modelling and `semi-rigid` classification, zoning optimization, and open/missing project items (including missing drawing `A-202 Rev B`, unreserved Pocatello stock, fabrication release approval, temporary opening covers per `29 CFR 1926.754(e)(3)`, and `T-118` receipt acknowledgement).

---

### Key Design Basis & Analysis Results

- **Governing Design Basis (`DesignBasis`):**
  - **Snow:** `PG_PSF = 63`, `CE = 0.9`, `CT = 1.0`, `IS = 1.1`, `PF_PSF = 43.66`, `GAMMA_PCF = 22.19` (`hb = 1.968 ft`)
  - **Roof Live Load:** `LR_PSF = 20` (unreduced per `UFC 3-301-01` Table E-1 Item 51 and `EOR-DC-RD-01 Rev 2` cl. 4.2, `At = 18 sf <= 200 sf`)
  - **Wind:** `QH_PSF = 29.93`, `A_ZONE_FT = 12.8`, `WIND_X_KIP = 118.0`, `WIND_Y_KIP = 152.0`
  - **Seismic:** `SDS = 0.44`, `IE = 1.25`, `R = 3.25`, `W_SEISMIC_PSF = 26.73` (`18.0 psf` dead + `0.20 × 43.66 = 8.73 psf` snow), `FPX_KIP = 195.43`
  - **Diaphragm Classification:** **`semi-rigid`** (`Delta_MDD / Delta_ADVE = 0.52` to `1.11 <= 2.0` across `S05`–`S08`, `S10`)

- **Scheduled Snow Drifts (`Drifts`):**
  - `MEP-PH-1` face `W`: `104.28 psf`, `x = 60.00` to `41.20 ft`
  - `SCR-N` face `S`: `89.46 psf`, `y = 163.67` to `147.54 ft`
  - `PARAPET` face `N`: `34.01 psf`, `y = 179.33` to `167.07 ft`
  - `RTU-1` face `E`: `98.17 psf`, `x = 36.00` to `53.70 ft`

- **Deck Zoning & Performance (`Zones`, `CalcSummary`):**
  - **4 zones, 14 rectangles** on the 6 ft × 6 ft module, **2 ex-stock gages (`18 ga`, `22 ga`)**, **3 attachment patterns**, **42,192 sf** net decked area (excluding all 28 `6 ft × 6 ft` cells touched by `RO-1`, `RO-2`, `RO-3`), zero hard-constraint violations across `S01`–`S10`:
    - **`Z1`** (`18 ga`, `36/9`, `SCREW-10`, `ns=5`, 2 rects, `8,640 sf`): gov **`S04`**, shear `1,017.4 / 1,225.7 plf`, gravity `160.94 / 177.00 psf`, net uplift `94.86 / 119.75 psf`
    - **`Z2`** (`22 ga`, `36/9`, `BP`, `ns=4`, 2 rects, `6,912 sf`): gov **`S07`**, shear `489.2 / 521.5 plf`, gravity `98.18 / 106.00 psf`, net uplift `68.73 / 74.50 psf`
    - **`Z3`** (`18 ga`, `36/7`, `SCREW-10`, `ns=3`, 8 rects, `17,784 sf`): gov **`S02`**, shear `648.9 / 742.7 plf`, gravity `160.94 / 177.00 psf`, net uplift `67.92 / 93.14 psf`
    - **`Z4`** (`22 ga`, `36/7`, `SCREW-10`, `ns=3`, 2 rects, `8,856 sf`): gov **`S04`**, shear `464.7 / 496.3 plf`, gravity `103.51 / 106.00 psf`, net uplift `41.80 / 57.94 psf`

- **Diaphragm Lateral Envelopes (`Diaphragm`):**
  - Peak in-plane deflection: **`1.364 in`** (`S08`, `<= 1.60 in`)
  - Peak chord force: **`30.68 kip`** (`S08`, `<= 38.0 kip` governing splice capacity)
  - Peak amplified collector force: **`56.51 kip`** (`S10`, `Omega_0 = 2.0`, `<= 58.0 kip` governing splice capacity)
  - Regularization spring load share: `< 0.035%` (`<< 2%` limit)

- **BOM & Installed Cost (`BOM`, `CP-RD-2026`):**
  - `deck area 18 gage`: `26,424 sf` (`$116,794.08`)
  - `deck area 22 gage`: `15,768 sf` (`$48,092.40`)
  - `support fasteners`: `18,136 ea` (`$24,483.60`)
  - `sidelap connectors`: `8,376 ea` (`6,840 SCREW-10` + `1,536 BP` = `$8,357.52`)
  - Indirects (4 zones, 14 rects, 2 gages, 3 patterns): `$21,040.00`
  - **Total Installed Cost: `$218,767.60`**