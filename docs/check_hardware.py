"""Reproduce Steger et al. 2022 Fig. 8 and Pololu 37D p.5 comparisons."""
from pathlib import Path
import csv
import math
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from calculations import battery_timeline, solve_check

# Pixel centres of experimental markers in the publisher's 2814 × 1448 Figure 8.
# y=1187 corresponds to 0 Ws and y=177 to 35000 Ws. Filled shapes only.
cells = {
    "Samsung INR18650-25R": (2.5, 9728, 4327, 3.598, .057, .648, 16.457, -1.318, 4.838,
                             [227,240,252,265,285,310,347,375,539,677,839]),
    "Goldencell HTCFR18650": (1.6, 5933, 41, 3.342, .018, .309, 27.449, -.167, 3.656,
                              [653,679,698,702,715,706,715,731,754,808,1187]),
}
exponents = [0,.25,.5,.75,1,1.2,1.3,1.4,1.5,1.6,1.7]
rows = []
for cell, (rated, qn, b_inv, u, ku, au, r, kr, ar, pixel_y) in cells.items():
    # Use virtual Qn solely as a coordinate for the published fit. Convert the
    # measured discharge current from nominal C-rate using rated nameplate Ah.
    table = ["soc_percent,ocv_v,resistance_ohm"]
    for i in range(20, 1001):
        frac = i / 1000
        decay = math.exp(-qn*(1-frac)/b_inv)
        table.append(f"{100*frac:.6f},{u-ku/frac+au*decay:.10f},{(r-kr/frac+ar*decay)/1000:.10f}")
    for x, pixel in zip(exponents, pixel_y, strict=True):
        amp = rated * .4 * 10**x
        observed = (1187-pixel)*35000/1010/3600
        # Duration exceeds time to complete discharge. Set 0.5 s step.
        duration = qn/amp*1.02
        trace, reason = battery_timeline("\n".join(table),qn/3600,100,amp,"Constant current",2.5,100,duration,.5)
        assert "Limit reached" in reason, reason
        pred = trace[-1]["Delivered energy (Wh)"] if trace else 0
        fine_trace, fine_stop = battery_timeline("\n".join(table),qn/3600,100,amp,"Constant current",2.5,100,duration,.25 if duration <= 5000 else duration/20000)
        assert "Limit reached" in fine_stop
        fine = fine_trace[-1]["Delivered energy (Wh)"] if fine_trace else 0
        error = abs(pred-observed)
        rows.append([cell, round(amp,4), "Wh", round(observed,4),round(pred,4),round(error,4),
                     "pass" if error <= .05*observed+.03 else "fail",round(abs(fine-pred),5)])
for torque_kgf_mm, rpm, measured in [(4.9,1300,6.4),(15,760,12)]:
    power = float(solve_check("Shaft power required",{"Motor torque":str(torque_kgf_mm*.00980665),"Motor speed":rpm}))
    rows.append(["Pololu 4747 output shaft",f"{rpm} rpm","W",measured,round(power,4),round(abs(power-measured),4),
                 "pass" if abs(power-measured)<=.05*measured else "fail",""])
dest = Path(__file__).with_name("hardware-results.csv")
with dest.open("w", newline="", encoding="utf-8") as file:
    writer = csv.writer(file)
    writer.writerow(["hardware","condition_A_or_rpm","unit","published","axlemetry","absolute_error","screen","finer_step_delta_Wh"])
    writer.writerows(rows)
for row in rows:
    print(*row, sep=" | ")
