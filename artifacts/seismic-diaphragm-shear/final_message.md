I've written the package to `/filesystem/final_batch4__structural_task6_seismic_diaphragm_shear__blind/output/submission.zip`. It holds `design_record.json`, `diaphragm_plan.dxf`, `seismic_calculations.xlsx`, `constraint_register.xlsx` (189 rows, one value each) and `design_basis.md`. It is issued for Engineer of Record (EOR) review, not for construction.

**Design (LRFD)**

| Item | Selection |
|---|---|
| Shear wall system | Intermediate precast, R = 4, Ω0 = 2.0, Cd = 4 |
| Deck | Patterns P1, P3, P4 and P5 across the 12 zones |
| Chords, collectors, drag struts | C1 on all 20 lines |
| Panel joints | No connectors |
| Base tie-downs | BA2 on all 81 panels |
| Wall anchors | WA2 at 10 ft on all walls |

**Results**
- **Loads:** weight is 2,270 k and base shear 312 k. Diaphragm loading is 1,105 plf E-W and 947 plf N-S.
- **Wall line forces (with 100/30):** S 162 k, N 166 k, W 165 k, E 168 k.
- **Governing limit:** all four walls are governed by diaphragm deflection, 3.97 in against 4.0 in. It is one plan-wide value from the temporary erection condition, so don't relax any deck pattern.
- **Edge members:** where they also act as collectors they carry the Ω0 factor. The largest is 72.4 k on the south edge, within C1's 92.7 k.
- **Cost:** $336,016, which is $58,984 under the $395,000 cap. I can't show it is the lowest possible.

These come from my own analysis model, which reproduces the protocol's verification example. No independent verifier was available.

**Check this first: the installed deck**

The erection log records deck fastening already under way, with the area east of X = 180 ft not fastened until 29 July. The entry is dated 2 July, and no file says which pattern was installed.
- All 12 zones need inspecting against the new schedule, and any lighter fastening needs adding to. That rework is not priced.
- Braces should stay in any bay not confirmed as fastened to the schedule. If some are already removed, the inspection is urgent.

**Still open because the information is not in the files**

| Missing | What stays unconfirmed |
|---|---|
| Brace capacity and removal status | The 12 k minimum brace requirement |
| Which west-wall panel was trimmed at the widened yard opening | West panel widths and tie-down demands |
| Panel reinforcement | Panel bending between anchors at 10 ft |
| Footing size and weight | Footing resistance to the tie-down forces |
| Splice and connection designs (not done in this package) | The collector, chord, tie and strut load path |
| ASCE 7-22, ACI 318-19 and AISI S310 text | Register rows citing them are only partly checked, against the project criteria and reference copies |
| EOR review and seal | Approval of the package |