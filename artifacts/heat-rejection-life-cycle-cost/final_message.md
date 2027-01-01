The package is at `/filesystem/final_batch4__mechanical_task3_ct_heat_lcc__blind/output/submission.zip`. In my own model all three designs meet the limits I checked. No grader or independent check was available, and the savings are the best my search found, not a proven optimum.

**Files in the zip**
- `CT_SCHEDULE_CUP.dxf`, `CT_SCHEDULE_ANNEX.dxf`, `CT_SCHEDULE_LAB.dxf`: schedules and roof layouts, with 4, 4 and 3 cell outlines.
- `CT_CALC_CUP.xlsx`, `CT_CALC_ANNEX.xlsx`, `CT_CALC_LAB.xlsx`: five sheets each, with 180 off-design scenario rows covering the year.
- `constraint_register.csv`: 475 rows.
- `design_basis.md`: governing documents, conflict resolutions, methods, margins and open items.

**Selected designs**

| Plant | Cells | Total gpm | Reset floor / offset (°F) | Scheduled supply (°F) | Cycles of concentration | Net savings | Governing constraint (margin) |
|---|---|---|---|---|---|---|---|
| CUP | 4 × CTX-0600-S | 1,801 | 65.5 / 11.45 | 85.4 | 4.14 | $245,597 | tower capability (0.0068) |
| ANNEX | 4 × CTX-0600-S | 1,801 | 79.5 / 11.45 | 85.8 | 4.00 | $261,138 | water allocation (0.0013) |
| LAB | 3 × CTX-0900-H | 2,028 | 57.4 / 8.75 | 86.1 | 3.88 | $295,209 | electrical capacity (0.0109) |

All three use SS-304 casings, 0.002 % drift eliminators, 20 hp premium-efficiency motors on variable frequency drives, and the saturated-exit evaporation method. None needs a basin heater, because the 99.6 % dry bulb is 41 °F. The tower sizing wet bulb is 80 °F and the one-cell-out wet bulb is 81 °F.

**Risks to act on**
- **ANNEX water:** makeup is 12,583 of the 12,600 thousand gallons allowed a year. Trend the meter from start-up. An 81.0 °F reset floor would cut makeup to 12,428 and cost about $18k of net savings.
- **Evaporation method:** with the other permitted formula (loss-factor), ANNEX would need 13,296 thousand gallons and fail its allocation. CUP and LAB would still pass.
- **LAB power:** peak demand is 634.2 kW against 641.14 kW spare, after allowing for the three new exhaust fans on that motor control centre. Any further load there reduces the 6.97 kW left.
- **Water analysis:** the lab marked the dissolved-solids result as past its holding time. It is still the analysis the treatment memo selects, so I used it. A fresh complete analysis before setting the blowdown controllers would settle it.
- **Commissioning flow:** CUP and ANNEX must not be balanced below 450 gpm per cell, or the towers fall outside the performance model's valid range.

**Not in the project files, so still open**
- Structural design of the steel dunnage under the cells.
- Confirmation of roof access by stairs or freight elevator, which the GSA facilities standard requires.
- The campus water management plan that covers Legionella control.