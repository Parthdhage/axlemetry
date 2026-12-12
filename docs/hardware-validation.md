# Hardware comparison and release decision

**0.5.1-rc1 · Exploratory model; hold public engineering use of battery predictions.** Seven of 22 constant-current battery energy comparisons missed the screening tolerance. The two gearmotor comparisons passed. The software can be used locally for evaluation.

| Case | Within tolerance | Largest absolute discrepancy |
| --- | ---: | ---: |
| Samsung INR18650-25R, energy to 2.50 V | 8 / 11 | 1.630 Wh at 50.12 A |
| Goldencell HTCFR18650, energy to 2.50 V | 7 / 11 | 0.473 Wh at 2.02 A |
| Pololu 4747, shaft power | 2 / 2 | 0.2928 W at 760 rpm |

## Method

**Battery.** Steger et al. fitted open-circuit voltage and resistance using a separate characterization procedure. We generated lookup curves from their Table 1 and equations 7 and 10, then ran Axlemetry's shipped battery solver. We used the authors' virtual capacity Qn as a coordinate for interpolating the fitted curves and the rated cell capacity to convert their C-rates to amperes. Both cells started full. The experimental procedure preconditioned the cells at 25 °C and allowed temperature to change during the insulated discharge. The baseline holds the supplied parameter curve fixed throughout a run. [Methods, Table 1 and Figure 8](https://www.mdpi.com/1996-1073/15/21/7902)

The comparison targets are the centers of the filled experimental markers digitized from Figure 8. The solid prediction lines and hollow datasheet markers were excluded. Pixel coordinates and axis conversion are in the script. Marker readings are approximate. The project screening tolerance chosen for this exercise was 5% of experimental energy plus 0.03 Wh for graphical reading and near-zero comparisons. This is an engineering screening choice. It carries no organizer or certification authority. The last LFP marker is approximately zero and passes only on the absolute allowance.

The simulation used a 0.5 s integration step. Repeating with 0.25 s or the finest permitted by the 20,000-step budget changed energy by at most 0.006 Wh. That sensitivity is too small to explain the failed points. For the Samsung cell at 50.12 A, the prediction was 4.980 Wh and the measured marker was about 3.350 Wh. For the Goldencell at 2.02 A the corresponding values were 5.180 and 4.707 Wh. These are comparisons with published high-current laboratory observations, not operating recommendations.

**Gearmotor.** At the Pololu 37D output shaft, convert kgf·mm to N·m using 0.00980665, then supply torque and rpm to the shipped shaft-power card. At 4.9 kgf·mm and 1300 rpm, the card returned 6.542 W against 6.4 W. At 15 kgf·mm and 760 rpm it returned 11.707 W against 12 W. Both meet the selected 5% screen for rounded chart values. This checks consistency with equipment operating points. An independent prediction of motor losses or vehicle performance would need additional models and observations. [Pololu test chart, page 5](https://www.pololu.com/file/0J1736/pololu-37d-metal-gearmotors-rev-1-2.pdf) · [Manufacturer's measurement description](https://www.pololu.com/blog/855/37d-gearmotors-helical-pinion-gear-new-150-1-gear-ratio-and-performance-graphs)

## Reproduce

Run `python docs/check_hardware.py` with the project environment. The script calls the production formulas and writes [all hardware observations and deviations](hardware-results.csv). Keep the failed cases in subsequent release comparisons.

## Software and UI coverage

- The committed tests/test_calculations.py checks all 18 scalar cards against reference answers, invalid field domains, unit conversion and linked results, three ideal battery load modes, modeled current/power limits, and analytical acceleration/gear-change behavior. Run `python -m unittest discover -s tests -v`; it prints the actual invalid-input case count. Earlier uncommitted checks are not presented as a runnable suite.
- Browser checks entered voltage and current, pressed Calculate and obtained 800 W at widths of 360, 390, 768 and 1440 CSS pixels with no page-width overflow. The browser reported dark input text and a white editable surface for both single-line entries and the battery CSV editor.
- Scope limits include the two characterized cell types, constant-current energy to cutoff and two gearmotor points. Constant-power and resistive discharge passed numerical behavior checks. Physical time traces for those modes, field measurements of road load and real pack or vehicle predictions remain unvalidated. Browser viewport emulation covers layout and interaction. Physical handset behavior requires device testing.
