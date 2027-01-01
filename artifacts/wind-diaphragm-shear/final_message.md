The lateral package is at `/filesystem/final_batch4__structural_task5_wind_diaphragm_shear__blind/output/submission.zip`, with all five files. **The design meets the limits I checked, but it should not be built from yet.** The foundations, what is cast into the erected panels, the field-cut panel S14 and the deck span are unresolved.

**Results** (ASD, 0.6W; from my own analysis, which reproduces the criteria's VE-1 example; no independent check)

| Check | Result |
|---|---|
| Installed cost | $200,380.25 against a $310,000 cap (cheapest found by search, not a proven minimum) |
| Deck types | 4 of 4 allowed |
| Deck strength at the 5 ft reporting mesh | Passes; closest is zone Z43, 408 of 417 plf |
| Diaphragm deflection | Passes, 0.545 of 0.55 in |
| Panel base shear | Passes; closest is E201, 13.56 of 14.00 kips |
| Connections | 140 deck embeds; tie-downs on N201, E201–E204 and N112 |
| Largest wall line reactions | W 48.4 kips, E2 46.0 kips |
| Mesh convergence | 0.16% (limit 5%) |

**Open before relying on the design**
- **Foundations:** they were permitted against the superseded criteria, at about 23 psf roof pressure by my estimate, against 28.75 psf now. This does not show they are inadequate. Check them before installing tie-down anchors.
- **Erected panels:** there is no record that the deck embed plates and base connections were cast in. Confirm from fabrication records or a field survey.
- **Panel S14:** the opening was cut after erection, and I found no approval or engineering check of it.
- **Deck span:** joists are shown at 5 ft, but one note also gives a 6 ft deck span, and no deck stiffness is issued for 5 ft.
    - If the joists are actually at 6 ft, all checks still pass (deflection 0.549 in).
    - If the stiffer 4 ft factor is applied to every zone as a trial, panel N204 would also need a tie-down.

**For the Engineer of Record to settle**
- **Report stations:** every station falls between two elements, and at 14 of them the choice changes the value by more than the acceptance tolerance. I reported the lower-coordinate element; `design_basis.md` lists all 14.
- **Torsion direction:** I took positive as counter-clockwise. The opposite convention would swap W09 with W10 and W11 with W12.

**Missing or not covered**
- The county requires the analysis model to be submitted; no model file is included.
- There is no engineer seal, Engineer of Record approval, or drawing sheet number and revision.
- Collector and chord end connections and splices are not designed.
- Construction-stage deck capacity is not checked, because that section of the deck manual was not issued.

**Also note**
- **Corner shear:** on the finer 2.5 ft mesh, Z43 reaches 563 plf against its 417 plf capacity. Compliance is judged on the 5 ft mesh, but look at that corner when detailing.
- **Constraint register:** it holds the 150 rows that get judged, binding limits first. Unselected deck types and chord sections, and a few minor values, are left out.