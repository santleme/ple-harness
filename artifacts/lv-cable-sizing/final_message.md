I've written the package to `/filesystem/electrical__lv_cable_sizing__blind/output/submission.zip`, but **it isn't ready for construction** until the items below are closed. It holds `wire_schedule.csv` (32 circuits), `E-621_wire_schedule.dxf`, `calc_book.xlsx`, `design_basis.md` and `constraint_register.xlsx` (119 rows).

## Key results
| Item | Result |
|---|---|
| Installed cost | $150,510.38 (material $96,833.29, labour $53,677.09), after the 6 % quantity break on 40,888 ft |
| Service entrance SE-1 | 6 × 500 kcmil copper, sized to the 2000 A main bus (UFC 3-501-01 3-2.3.3) |
| Duct banks | SE-1 in D1, D2, D5, D6, D9, D10; F-10 in D4, D8; F-05 in E1, E2, E3 |
| F-10 margin | 302.2 A per set against 300 A required, so moving any set in that bank means recalculating |
| F-05 | 3 × 600 kcmil aluminium. The 5 % total voltage drop limit at B-17 sets it; the 3 % feeder limit alone would allow 500 kcmil |
| Five-size limit (EDS-26 3.4.2) | Removing it would change only F-02 (to 2 × 3/0 copper) and save $81.72 |

These come from my own calculations, with no independent verifier. I haven't viewed the drawing as a rendered image.

## Open before construction
NFPA 70 isn't in the project files, so values from its tables and articles are from my knowledge of the code and need checking.

- **Service neutral:** none is scheduled or priced. It could change SE-1, duct fill, heating and cost.
- **Underground thermal run:** UFC 3-501-01 requires commercial software and I used my own script. This affects SE-1 and F-10, and F-05 under the project's own standard.
- **CMP-1 current:** the scheduled 34.6 A looks too low for a 15 hp motor. At the code table's 46.2 A, B-17 fails voltage drop and its terminals are too small; F-05 depends on B-17 too. Nameplate data settles it. KEF-1 is also below the table value, but its circuit still passes.
- **Roof tray spacing:** spacing the cables one diameter apart needs about 20 in, and the tray is 18 in. This affects F-04, F-08, F-12 and F-13 and needs a ruling on the required spacing.
- **F-07 protective device:** its location isn't given, and F-06's protection also needs checking.
- **Connected loads:** the circuits on DP-2 total 682 A against 296 A for its feeder F-02 (411 A even leaving out the transformer feeder). Loads on the main switchboard total 2038 A against SE-1's 1732 A and a 1600 A main. A load analysis is needed.
- **Not done or not available:**
  - Short-circuit, coordination and arc-flash studies.
  - Per-circuit ampacity worksheets for the submittal.
  - Checks against the fire protection and energy criteria, which aren't in the files.

**One choice the schedule depends on:** SE-1 voltage drop is taken at the 1600 A main rating. The design standard also accepts 2000 A, but on that basis F-07, F-10 and some branch circuits would exceed their limits with these sizes.

Section 11 of `design_basis.md` sets out what each open item affects and what closes it. The E-621 title block is marked **HOLD** and points to a note listing the main items.