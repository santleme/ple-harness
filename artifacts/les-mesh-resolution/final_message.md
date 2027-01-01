I have prepared and saved the internal peer-review technical note as a 5-page formatted Word document at [CFDME-2025-041_resolution_note_revA.docx](file:///filesystem/CFDME-2025-041_resolution_note_revA.docx).

### Summary of Key Results

1. **Plume resolution index (`D*/dx`), cell size, plume length scale, and band status**
   - **Reported vs. actual fire-zone `dx`:** Phase 1 Report rev B (§6.3, App. C) relies on the fine fluid-only grid (11,196,000 cells) and reports `D*/dx = 7.5` using the **0.500 m background cell size**. Inside `fireRefinementZone` (computed volume ~2,454 m³ from `1,256,640 × 0.125³ m³`), two additional refinement levels give **`dx = 0.125 m`** (confirmed by `checkMesh` min face area `0.01547 m²` and min volume `0.001936 m³`).
   - **Plume length scale (`D*`) arithmetic error:** With `Q_dot = 30.1 MW` (`3.01 × 10⁷ W`), sea-level 20.0 °C air (`ρ_∞ = 1.204 kg/m³`, `c_p = 1,005 J/(kg·K)`, `T_∞ = 293.15 K`, `g = 9.81 m/s²`), the quotient is **`Q/(ρ_∞·c_p·T_∞·√g) = 27.09 m^(5/2)`**, giving **`D* = 3.742 m` (`3.74 m`)**, not the `3.76 m` carried across the scoping memo, study outputs, mesh log, and report (even the memo's printed `27.08^(2/5)` evaluates to `3.742 m`).
   - **Resulting `D*/dx` and band verdict:** Inside the `dx = 0.125 m` fire zone, **`D*/dx = 29.9` (exact SL 3.74 m) / `30.1` (reported 3.76 m) / `31.0` (Avra Valley 750 m, 3.88 m)** — **NOT inside the `5–10` band** (QA Std rev 3 §5.1). All three study grids and the separate production conjugate mesh's L4 (`0.250 m` → `15.0` SL / `15.5` Avra) and L5 (`0.125 m` → `29.9` SL / `31.0` Avra) plume zones exceed 10, representing over-resolution / compute-cost exceedance rather than under-resolution. Meeting `5–10` across the plume region would require `dx ≈ 0.37–0.75 m` (SL) or `0.39–0.78 m` (Avra Valley 750 m).
   - **Production mesh discrepancies:** `log.snappyHexMesh_20251009.txt` (11,214,862 cells, `120 × 120 × 40 m`) starts from `L0 = 4.0 m` (not `0.500 m`), labels L3 (`0.500 m`) as `"fine grid target, plume core"` in contradiction to its L4/L5 rules, and omits bounding-box coordinates for `refinementBox_plume`, `refinementBox_wallAssembly`, and `refinementBox_ties`.

2. **What resolution acceptance rests on — settled items vs. decisions for Marguerite**
   - Because `D*/dx > 10` in the fire zone, acceptance on current files rests solely on the single reported **Pope resolved-TKE figure (`k_res/(k_res+k_sgs) = 84% ≥ 80%`)**.
   - **Already settled by active documents (no PE decision needed):** the `D*` arithmetic correction (`3.76 → 3.74 m` SL), moving Verification ahead of Results/Validation and removing the RANS-style three-grid table from the Verification body (QA Std rev 3 §§3–4), the non-monotonicity rule (no GCI for LES), and the active revisions (`QA Std rev 3`, `Modeling Std rev 4`, `Units SOP rev 2`).
   - **Only genuinely unsettled items referred to Marguerite (Table 2 & §6 sign-off block):**
     - **D1:** Approve a §5.1 upper-bound exception (`D*/dx > 10`, compute-cost only) vs. require re-meshing to `dx ≈ 0.39–0.78 m`.
     - **D2:** Confirm whether residential WUI fire-resistance marketing (not an AHJ submittal per SOW §1) triggers QA Std §5's *"life-safety end use"* dual-criterion bar (`D*/dx` **and** Pope ≥ 80%) or allows Pope ≥ 80% alone once substantiated.
     - **D3:** Select site-altitude Avra Valley 750 m ambient basis (`3.88 m`) vs. nominal SL 20.0 °C (`3.74 m`) for `D*`.

3. **Pope probe region and missing records**
   - **Against the physical zone QA Std §5.2 describes:** **Provisionally YES** — the `0.75·D*` height (`2.81 m` SL / `2.91 m` Avra above the `z = 0.100 m` source top on the production mesh, still inside the `3.00 m` L5 shell) places the probe in the near-source refined zone, though exact probe `(x, y, z)` coordinates and `fireRefinementZone` cylinder bounds are missing from the file server.
   - **Against the `0.500 m` background behind `D*/dx = 7.5`:** **NO** — the probe sits in `0.125 m` cells (4× finer edge, 64× smaller volume).
   - **Missing evidentiary records:** SGS closure name (Dynamic Smagorinsky or WALE), exact probe `(x, y, z)` and cylinder bounds, separate time-averaged `k_res` and `k_sgs` with raw time series, **fine-grid averaging window `[t_start, t_end]`** (the `"initial transient cleared by t ~ 8 s; 20+ puffing cycles sampled"` note appears only under the COARSE block in `three_grid_study_outputs.txt`, not FINE), and inlet wind speed/direction.

4. **Site ambient values, impact on `D*`, and what is unaffected**
   - `Data/site_met_avra_valley_2015-2024.csv` (75 hot hours `T ≥ 35.0 °C`) gives `T = 35.1–41.8 °C` (mean `39.0 °C`), `RH = 10–24%` (mean `12.6%`), and **`wind_20ft_ms = 5.2–11.7 m/s` (mean `9.4 m/s`)**. The assumed SL `20.0 °C` / `1.204 kg/m³` air does not represent the ~750 m site (`P = 92.63 kPa`).
   - By the ideal-gas law, **temperature cancels identically at constant pressure** (`0.0%` shift). Lower barometric pressure at 750 m raises **`Q/(denom)` from `27.09` to `29.63 m^(5/2)`** and **`D*` by `+3.7%` to `3.879 m` (`3.88 m`)**; moist-air checks yield `3.878 m` (`+3.6%` at `35 °C, 10% RH`) and `3.874 m` (`+3.5%` at `42 °C, 25% RH`). An invalid frozen-density test (`ρ = 1.204`, `42 °C`) shifts `D*` the wrong way (`3.636 m`, `-2.8%`). Site conditions push `D*/dx` slightly higher (`29.9 → 31.0` at `0.125 m`) and do **not** restore the `5–10` band.
   - **Unaffected (Table 5):** `Q_dot = 30.1 MW`, Froude numbers (`0.92 / 1.48 / 2.21`), puffing frequency (`0.87 Hz`, `T_puff = 1.15 s`, 20-cycle window `≈ 23.1 s`), non-monotonic `T_peak`/`U_z,peak` rule, SOW §3.2 ASCE 7-22 wind-load calculation, Red Butte ASTM E119 test, and closed Checklist Items 1 & 8.

5. **Closure verdict and actions required**
   - **Verdict: `NO` — Checklist Item 4 cannot close on what is currently on the file server.**
   - Closing Item 4 requires (Table 6): **A1–A4** (Report rev B → rev C edits: Verification placement, full mandatory §3/§6 content inline, remove RANS-style table from §6, correct `D*` and reconcile `log.snappyHexMesh`), **B1** (Marguerite's written rulings on D1–D3), **C1** (retrieve archived fluid-only fine-grid LES records substantiating 84% Pope — or rerun if purged), and **C2** (post-solve Pope confirmation on the production conjugate mesh during Sprint 2 transient `fireFoam` runs). Other open checklist items (`2, 3, 5, 6, 7, 9, 10`) are noted separately in the Scope Note; Items 1 and 8 are closed.

### Deliverable Contents Overview
- **Page 1:** Branded header banner, metadata grid, Executive Summary, §1 (`D*/dx`, `dx`, `D*`, production mesh discrepancies), and Band Verdict box.
- **Page 2:** Table 1 (`D*/dx` across all study grids and production mesh with `0.75·D*` footnote), embedded `dstar_dx_comparison.png` chart, §2 Acceptance Basis (settled vs. Table 2 D1–D3).
- **Page 3:** §3 Pope probe region verdict and missing records, plus Table 3 (15-row clause-by-clause audit against active revisions only).
- **Page 4:** §4 Site ambient conditions and ideal-gas cancellation, Table 4 (9 individual ambient sensitivity rows), Table 5 (affected done/planned vs. unaffected items), and cross-case separation note.
- **Page 5:** §5 Closure verdict, Table 6 (actions A/B/C), Scope Note, Referenced File-Server Records (active revisions only), and §6 Reviewing Engineer Decision & Sign-Off Block (unstamped internal review note).