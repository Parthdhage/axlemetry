"""E01 steady DC power and E02 constant-load energy. Inputs use V, A, W and h.

Use simultaneous voltage and discharge-current magnitudes at one DC boundary.
E02 assumes constant power over the supplied duration. See OpenStax,
University Physics Volume 2, section 9.5 and docs/model-assumptions.md.
"""

import argparse
import csv
import io
from decimal import Decimal, DecimalException, Inexact, localcontext
from math import pi
from pint import UnitRegistry

import guardrails

UNITS = UnitRegistry(non_int_type=Decimal)
PI = Decimal(str(pi))
VERSION = "0.5.1-rc1"
REFERENCES = {
    "R01": "https://openstax.org/books/university-physics-volume-2/pages/9-5-electrical-energy-and-power",
    "R02": "https://openstax.org/books/university-physics-volume-2/pages/9-3-resistivity-and-resistance",
    "R03": "https://www.ti.com/lit/ml/slyp812/slyp812.pdf",
    "R04": "https://openstax.org/books/university-physics-volume-1/pages/10-1-rotational-variables",
    "R05": "https://openstax.org/books/university-physics-volume-1/pages/10-8-work-and-power-for-rotational-motion",
    "R06": "https://www.orientalmotor.co.th/th/tech/reference/gear-head06",
    "R07": "https://www1.grc.nasa.gov/beginners-guide-to-aeronautics/drag-equation/",
    "R08": "https://www.mathworks.com/help/sdl/ref/rollingresistance.html",
    "R09": "https://www.mathworks.com/help/sdl/ref/vehiclebody.html",
    "R10": "https://openstax.org/books/college-physics-2e/pages/7-6-conservation-of-energy",
    "R16": "https://www.mdpi.com/1996-1073/15/21/7902",
}


def _product(left, right):
    """Keep the input digits when multiplying, including near a rule threshold."""
    with localcontext() as context:
        context.prec = max(context.prec, len(left.as_tuple().digits) + len(right.as_tuple().digits))
        context.traps[Inexact] = True
        try:
            return left * right
        except DecimalException as error:
            raise ValueError("product exceeds the supported decimal range") from error


def dc_power_w(voltage_v, current_a):
    """E01: P [W] = V [V] × I [A], same-point DC magnitudes. OpenStax §9.5."""
    voltage = guardrails.magnitude(voltage_v, "voltage_v")
    current = guardrails.magnitude(current_a, "current_a")
    return _product(voltage, current)


def constant_energy_wh(power_w, duration_h):
    """E02: E [Wh] = P [W] × t [h], constant load. OpenStax §9.5."""
    power = guardrails.magnitude(power_w, "power_w")
    duration = guardrails.magnitude(duration_h, "duration_h")
    return _product(power, duration)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--voltage-v", help="DC voltage at the measurement point")
    parser.add_argument("--current-a", help="simultaneous DC discharge current")
    parser.add_argument("--hours", help="duration assuming constant power")
    parser.add_argument("--profile", choices=[guardrails.PROFILE])
    parser.add_argument("--list-rules", action="store_true")
    parser.add_argument("--category", choices=guardrails.CATEGORY_MAX_V)
    parser.add_argument("--pack-max-v", help="maximum tractive system design voltage")
    parser.add_argument("--pack-nominal-v")
    parser.add_argument("--main-source", choices=guardrails.MAIN_SOURCES)
    parser.add_argument("--lv-max-v", help="maximum LV voltage across all conditions")
    parser.add_argument("--boundary", choices=[*guardrails.INSTANT_BOUNDARIES, "other"])
    parser.add_argument("--basis", choices=["instantaneous", "average"])
    args = parser.parse_args()
    if args.list_rules:
        print(guardrails.PROFILE, guardrails.RULEBOOK)
        for rule, (clause, scope, status) in guardrails.RULES.items():
            print(f"{rule} | {status} | {scope} | {clause}")
        return
    has_dc = args.voltage_v is not None or args.current_a is not None
    if has_dc and (args.voltage_v is None or args.current_a is None):
        parser.error("provide both --voltage-v and --current-a")
    if args.hours is not None and not has_dc:
        parser.error("--hours needs DC voltage and current")
    if not args.profile and any(value is not None for value in (
        args.category, args.pack_max_v, args.pack_nominal_v, args.main_source,
        args.lv_max_v, args.boundary, args.basis,
    )):
        parser.error("select --profile to evaluate rule inputs")
    if not has_dc and not args.profile:
        parser.error("supply a DC operating point, select --profile, or use --list-rules")
    try:
        power = None
        if has_dc:
            power = dc_power_w(args.voltage_v, args.current_a)
            print(f"E01 | {args.voltage_v} V × {args.current_a} A = {power} W | same-point DC")
            if args.hours is not None:
                energy = constant_energy_wh(power, args.hours)
                print(f"E02 | {power} W × {args.hours} h = {energy} Wh | constant load")
            print("Source: OpenStax, University Physics Vol. 2, §9.5")
        if args.profile:
            findings = guardrails.assess_2026_rev01(
                power_w=power, boundary=args.boundary, basis=args.basis,
                category=args.category, pack_max_v=args.pack_max_v,
                pack_nominal_v=args.pack_nominal_v, main_source=args.main_source,
                lv_max_v=args.lv_max_v,
            )
            print(f"{args.profile} | selected predicates only")
            for name, finding in findings.items():
                rule = name.split(".")[0]
                print(f"{name} | {finding} | {guardrails.RULES[rule][0]}")
    except ValueError as error:
        parser.error(str(error))


def terminal_mission(text, allow_recovery):
    """D01. Piecewise-constant traction-terminal power, contiguous from zero."""
    columns = ["source_id", "start_s", "end_s", "power_W", "ground_speed_m_s"]
    rows = csv.DictReader(io.StringIO(text.strip()))
    if rows.fieldnames != columns:
        raise ValueError("Required mission header: " + ",".join(columns))
    elapsed = discharge = recovered = distance = Decimal(0)
    for line, row in enumerate(rows, 2):
        if None in row or row["source_id"] != "traction":
            raise ValueError(f"Mission row {line}: expected one traction-terminal interval")
        start, end, speed = [guardrails.read_field(row[k], f"row {line} {k}", "nonnegative")
                             for k in ("start_s", "end_s", "ground_speed_m_s")]
        try:
            power = Decimal(row["power_W"])
        except (TypeError, DecimalException) as error:
            raise ValueError(f"Mission row {line}: invalid power_W") from error
        guardrails.read_field(power.copy_abs(), f"row {line} power_W magnitude", "nonnegative")
        if start != elapsed or end <= start:
            raise ValueError(f"Mission row {line}: intervals must be consecutive from zero with positive duration")
        if power < 0 and not allow_recovery:
            raise ValueError(f"Mission row {line}: confirm the basis for recovered terminal energy")
        dt = end - start
        discharge += max(power, 0) * dt / 3600
        recovered += max(-power, 0) * dt / 3600
        distance += speed * dt / 1000
        elapsed = end
    if not elapsed:
        raise ValueError("Enter at least one mission interval")
    return discharge, recovered, distance, elapsed


def evaluate(draft):
    """Rebuild all available outputs from this draft. Never reuse an earlier answer."""
    v, units, results, issues = {}, {}, [], []
    for group in guardrails.GROUPS.values():
        for key, label, unit, domain in group:
            raw = draft.get(key, "")
            if str(raw).strip():
                try:
                    v[key] = guardrails.read_field(raw, label, domain)
                    units[key] = unit
                except ValueError as error:
                    issues.append(str(error))
    if {"cell_nom", "cell_max"} <= v.keys() and v["cell_max"] < v["cell_nom"]:
        issues.append("Cell design maximum is below nominal voltage. Resolve the cell data.")
        del v["cell_max"]

    def add(key, label, unit, parents, formula, fn, assumption, refs):
        keys = parents.split()
        if any(k not in v for k in keys):
            return
        value = fn(*(v[k] for k in keys))
        v[key], units[key] = value, unit
        results.append({"Quantity": label, "Value": str(value), "Unit": unit,
                        "Equation": formula, "Inputs": ", ".join(f"{k}={v[k]} {units[k]}" for k in keys),
                        "Assumptions": assumption, "Reference": refs})

    cell = "Matched cells at the specified rating conditions."
    gear = "Fixed ratio, forward motoring, constant efficiency and no tire slip."
    road = "Forward motion on level or uphill ground, still air, scalar Crr, no sinkage or rotating inertia."
    budget = "Usable energy window includes reserve. Retention applies to energy at the stated conditions."
    same = "Voltage and discharge current at one DC boundary and instant."
    add("dc", "DC electrical power", "W", "voltage current", "P = V × I", dc_power_w, same, "R01")
    add("wh", "Constant-load energy", "Wh", "dc hours", "E = P × t", constant_energy_wh, "Power remains constant during the interval.", "R01")
    add("nom_v", "Pack nominal voltage", "V", "ns cell_nom", "Ns × Vcell,nom", _product, cell, "R03")
    add("max_v", "Pack design maximum", "V", "ns cell_max", "Ns × Vcell,max", _product, cell, "R03")
    add("cells", "Cell count", "cells", "ns np", "Ns × Np", _product, cell, "R03")
    add("capacity", "Pack charge capacity", "Ah", "np cell_ah", "Np × Qcell", _product, cell, "R03")
    add("nom_wh", "Nominal pack energy", "Wh", "nom_v capacity", "Vnom × Ah", _product, cell, "R01 R03")
    add("usable", "Usable energy budget", "Wh", "nom_wh window retention", "Enom × window × retention",
        lambda e,w,r:e*w*r, budget, "R03")
    if draft.get("boundary") == "battery-terminals":
        add("rate", "Battery discharge rate", "1/h", "current capacity", "Ipack / Ah",
            lambda i,q:i/q, "Current measured at the pack.", "R03")
    add("shaft", "Available shaft power", "W", "motor_nm motor_rpm", "T × 2π × rpm / 60",
        lambda t,n:t*2*PI*n/60, gear, "R04 R05")
    add("wheel_rpm", "Wheel speed", "rpm", "motor_rpm ratio", "motor rpm / G", lambda n,g:n/g, gear, "R06")
    add("wheel_t", "Total driven wheel torque", "N·m", "motor_nm ratio drive_eta", "Tmotor × G × η",
        lambda t,g,e:t*g*e, gear, "R05 R06")
    add("kin_v", "Kinematic ground speed", "m/s", "wheel_rpm radius", "2π × wheel rpm × r / 60",
        lambda n,r:2*PI*n*r/60, gear, "R04")
    add("wheel_force", "Torque-equivalent wheel force", "N", "wheel_t radius", "Twheel / r", lambda t,r:t/r, gear, "R05")
    add("roll", "Rolling resistance", "N", "crr mass gravity grade", "Crr × m × g / √(1 + (grade/100)²)",
        lambda c,m,g,s:c*m*g/(1+(s/100)**2).sqrt(), road, "R08 R09")
    add("hill", "Grade resistance", "N", "mass gravity grade", "m × g × (grade/100) / √(1 + (grade/100)²)",
        lambda m,g,s:m*g*(s/100)/(1+(s/100)**2).sqrt(), road, "R09")
    add("drag", "Aerodynamic drag", "N", "rho_air cd area speed", "ρ × Cd × A × v² / 2",
        lambda rho,c,a,s:rho*c*a*s*s/2, road, "R07")
    add("force", "Required tractive force", "N", "mass accel roll hill drag", "m × a + Froll + Fgrade + Fdrag",
        lambda m,a,r,h,d:m*a+r+h+d, road, "R07 R08 R09")
    add("req_nm", "Required motor torque", "N·m", "force radius ratio drive_eta", "F × r / (G × ηdrive)",
        lambda f,r,g,e:f*r/(g*e), gear, "R05 R06")
    add("req_rpm", "Required motor speed", "rpm", "speed ratio radius", "v × G × 60 / (2πr)",
        lambda s,g,r:s*g*60/(2*PI*r), gear, "R04")
    add("req_shaft", "Required shaft power", "W", "force speed drive_eta", "F × v / ηdrive",
        lambda f,s,e:f*s/e, gear, "R05 R06")
    add("propulsion", "Electrical propulsion demand", "W", "req_shaft motor_eta controller_eta",
        "Pshaft / (ηmotor × ηcontroller)", lambda p,m,c:p/(m*c), "Efficiencies at this operating point.", "R10")
    source = draft.get("main_source")
    add("controller_a", "Controller DC input demand", "A", "propulsion loaded", "Ppropulsion / Vloaded",
        lambda p,v:p/v, "DC voltage at controller assumed equal to loaded pack voltage.", "R01")
    if source == "aux-battery":
        add("aux_w", "Independent auxiliary battery load", "W", "bus", "Paux = Pbus", lambda p:p,
            "Direct path, additional losses omitted.", "R01")
        add("traction", "Traction pack demand", "W", "propulsion", "Ppack = Ppropulsion", lambda p:p,
            "Main LV supplied separately. Only modeled loads included.", "R01")
    elif source in ("isolated-dc-dc", "nonisolated-dc-dc"):
        add("upstream", "Converter input", "W", "bus converter", "Pbus / ηconverter", lambda p,e:p/e,
            "Converter losses included once.", "R10")
        add("traction", "Traction pack demand", "W", "propulsion upstream", "Ppropulsion + Pconverter",
            lambda p,u:p+u, "One traction-fed main converter. Only modeled loads included.", "R01")
    add("pack_a", "Required battery current", "A", "traction loaded", "Ppack / Vloaded",
        lambda p,v:p/v, "Loaded voltage at this demand point.", "R01")
    add("loop", "Circuit loop resistance", "Ω", "rho_wire length cross contacts",
        "ρ × Lloop / Across + Rcontacts", lambda p,l,a,c:p*l/UNITS.Quantity(a,"mm**2").to("m**2").magnitude+c,
        "Temperature-specific resistivity and complete return path.", "R02")
    add("drop", "Circuit voltage drop", "V", "wire_a loop", "I × Rloop", _product, "Steady Ohmic circuit.", "R02")
    add("loss", "Circuit heat loss", "W", "wire_a drop", "I × Vdrop", _product, "Steady Ohmic circuit.", "R01 R02")
    add("drop_pct", "Supply voltage lost", "%", "drop supply", "100 × Vdrop / Vsupply",
        lambda d,s:100*d/s, "Same circuit supply and load.", "R02")
    mission = draft.get("mission", "").strip()
    if mission:
        try:
            dis, rec, km, sec = terminal_mission(mission, draft.get("recovery", False))
            for key, value, unit, formula in (
                ("discharge", dis, "Wh", "Σ max(P,0) × Δt / 3600"),
                ("recovered", rec, "Wh", "Σ max(−P,0) × Δt / 3600"),
                ("distance", km, "km", "Σ v × Δt / 1000"),
                ("elapsed", sec, "s", "Σ Δt"),
            ):
                v[key], units[key] = value, unit
                results.append({"Quantity": "Mission " + key, "Value": str(value), "Unit": unit,
                                "Equation": formula, "Inputs": "Saved traction-terminal interval table",
                                "Assumptions": "Constant values per interval. Includes all pack loads.", "Reference": "R01"})
            add("net", "Mission net energy", "Wh", "discharge recovered", "Eout − Ein", lambda d,r:d-r,
                "Measured or explicitly modeled terminal power.", "R01")
            if v["net"] > 0:
                add("target", "Required nominal pack energy", "Wh", "net window retention", "Enet / (window × retention)",
                    lambda n,w,r:n/(w*r), budget, "R01 R03")
                add("target_ah", "Required nominal pack capacity", "Ah", "target nom_v", "Erequired / Vnom",
                    lambda e,v:e/v, budget, "R01 R03")
                add("endurance", "Traction energy-limited endurance", "h", "usable elapsed net", "Eusable × t / (3600 × Enet)",
                    lambda u,t,n:u*t/(3600*n), "Repeating mission, constant conditions, traction budget only.", "R01")
                add("range", "Traction energy-limited distance", "km", "usable distance net", "Eusable × d / Enet",
                    lambda u,d,n:u*d/n, "Repeating mission under matching conditions.", "R01")
            else:
                issues.append("Net mission consumption must be positive for sizing or endurance.")
        except (ValueError, csv.Error) as error:
            issues.append(str(error))
    return v, results, issues


# Each entry declares the independent inputs and the answer being verified.
# A range describes this equation's domain. Design limits belong to the user.
CHECKERS = {
    "Required DC voltage": ("V", "V = P / I", [("Required electrical power","W","nonnegative"),("Available DC current","A","positive")],
        lambda p,i:p/i, "Ideal DC operating point at the same terminals. More available current lowers the voltage required for a fixed power.", "V ≥ 0", "R01"),
    "Required DC current": ("A", "I = P / V", [("Required electrical power","W","nonnegative"),("Loaded terminal voltage","V","positive")],
        lambda p,v:p/v, "At fixed demand, a lower loaded voltage requires more current.", "I ≥ 0", "R01"),
    "DC electrical power": ("W", "P = V × I", [("Terminal voltage","V","nonnegative"),("Discharge current","A","nonnegative")],
        dc_power_w, "Use simultaneous DC values at the same terminals.", "P ≥ 0", "R01"),
    "Energy required": ("Wh","E = P × t",[("Average load","W","nonnegative"),("Operating time","h","nonnegative")],
        constant_energy_wh,"A constant or representative mean load is assumed over this interval.","E ≥ 0","R01"),
    "Mass to add or remove": ("kg","Δm = target mass − current mass",[("Target total mass","kg","positive"),("Current total mass","kg","positive")],
        lambda target,current:target-current,"Positive means add mass. Negative means remove mass. Include the same components and driver in both totals.","Any signed difference","Mass balance"),
    "Remaining component mass allowance": ("kg","allowance = mass cap − existing mass",[("Design mass cap","kg","positive"),("Mass already allocated","kg","nonnegative")],
        lambda cap,used:cap-used,"A negative answer is the amount already over budget. The cap is your design input.","Any signed difference; meeting the cap requires allowance ≥ 0","Mass balance"),
    "Maximum mass for a given acceleration": ("kg","m = (tractive force − opposing force) / a",[("Available wheel force","N","positive"),("Opposing force at this point","N","nonnegative"),("Target acceleration","m/s²","positive")],
        lambda thrust,loss,a:(thrust-loss)/a,"Use a known opposing force at the operating point. If grade or rolling resistance changes with the mass being solved for, this fixed-force model does not apply.","m > 0; available force must exceed opposing force","R09"),
    "Wheel torque required": ("N·m","T = F × r",[("Required wheel force","N","nonnegative"),("Effective tire radius","m","positive")],
        _product,"Total driven-wheel torque at the stated radius. Doubling the radius doubles the torque needed for the same force.","T ≥ 0","R05"),
}


def solve_check(name, entries, linked_fields=()):
    unit, formula, fields, operation, assumption, domain, ref = CHECKERS[name]
    numbers = [guardrails.read_field(entries[label], label, kind, calculated=label in linked_fields)
               for label, _, kind in fields]
    value = operation(*numbers)
    if name == "Maximum mass for a given acceleration" and value <= 0:
        raise ValueError("Available force must exceed opposing force to achieve positive acceleration.")
    return value


INPUT_UNITS = {
    "V": ("V", "mV"), "A": ("A", "mA"), "W": ("W", "kW"),
    "Wh": ("Wh", "kWh"), "h": ("h", "min", "s"),
    "kg": ("kg", "g", "lb"), "N": ("N", "kN"),
    "m": ("m", "mm", "cm", "in"), "m/s": ("m/s", "km/h", "mph"),
    "N·m": ("N·m", "lbf·ft"), "mm²": ("mm²", "m²"),
    "fraction": ("fraction", "%"),
}
PINT_NAMES = {"N·m": "newton*meter", "lbf·ft": "force_pound*foot",
              "mm²": "mm**2", "m²": "m**2", "fraction": "dimensionless"}


def convert_input(value, from_unit, to_unit):
    """Convert a field within its declared unit choices, preserving Decimal values."""
    choices = INPUT_UNITS.get(to_unit, (to_unit,))
    if from_unit not in choices:
        raise ValueError(f"{from_unit} is unsupported for a {to_unit} input")
    number = guardrails.read_field(value, "Input", "nonnegative")
    if from_unit == to_unit:
        return str(number)
    return str(UNITS.Quantity(number, PINT_NAMES.get(from_unit, from_unit)).to(
        PINT_NAMES.get(to_unit, to_unit)).magnitude)


def road_force(mass, gravity, grade, crr, speed, density, drag, area, acceleration):
    slope = grade / 100
    normal = mass * gravity / (1 + slope**2).sqrt()
    return mass * acceleration + normal * (slope + crr) + density * drag * area * speed**2 / 2


CHECKERS.update({
    "Road force required": ("N", "F = ma + mg(sin θ + Crr cos θ) + ½ρCdAv²",
        [("Running mass","kg","positive"),("Gravity","m/s²","positive"),("Uphill grade","%","nonnegative"),
         ("Rolling coefficient","ratio","nonnegative"),("Ground speed","m/s","positive"),
         ("Air density","kg/m³","positive"),("Drag coefficient","ratio","nonnegative"),
         ("Reference area","m²","positive"),("Acceleration","m/s²","nonnegative")],
        road_force, "Forward uphill or level motion in still air. Use tire/surface evidence for Crr. Omits slip, sinkage and rotating inertia. θ = atan(grade/100).", "F ≥ 0", "R09 R08 R07"),
    "Motor torque required": ("N·m", "T = F × r / (G × η)",
        [("Required wheel force","N","nonnegative"),("Effective tire radius","m","positive"),
         ("Motor-to-wheel ratio","ratio","positive"),("Drivetrain efficiency","fraction","efficiency")],
        lambda f,r,g,e:f*r/(g*e), "Fixed gearing and motoring efficiency at this point. Check available torque at the required speed separately.", "T ≥ 0", "R05 R06"),
    "Wheel speed": ("rpm", "nwheel = nmotor / G",
        [("Motor speed","rpm","nonnegative"),("Motor-to-wheel ratio","ratio","positive")],
        lambda n,g:n/g, "Fixed motor-to-wheel speed ratio in forward operation.", "n ≥ 0", "R04 R06"),
    "Motor speed required": ("rpm", "nmotor = v × 60 × G / (2πr)",
        [("Ground speed","m/s","nonnegative"),("Motor-to-wheel ratio","ratio","positive"),("Effective tire radius","m","positive")],
        lambda v,g,r:v*60*g/(2*PI*r), "Use the effective rolling radius and a fixed ratio. Assumes rolling without slip.", "n ≥ 0", "R04 R06"),
    "Shaft power required": ("W", "Pshaft = T × 2π × n / 60",
        [("Motor torque","N·m","nonnegative"),("Motor speed","rpm","nonnegative")],
        lambda t,n:t*2*PI*n/60, "Use torque and rotational speed at the same point. Shaft power describes mechanical output.", "P ≥ 0", "R04 R05"),
    "Battery power required": ("W", "Ppack = Pshaft / (ηmotor × ηcontroller) + Paux",
        [("Shaft power","W","nonnegative"),("Motor efficiency","fraction","efficiency"),
         ("Controller efficiency","fraction","efficiency"),("Pack-fed auxiliary power","W","nonnegative")],
        lambda p,m,c,a:p/(m*c)+a, "Motoring at a known point. Enter auxiliary demand at the pack terminals, including any converter losses. Use efficiencies at this torque and speed.", "P ≥ 0", "R01 R10"),
    "Pack nominal voltage": ("V", "Vpack = Ns × Vcell",
        [("Series count","cells","count"),("Cell nominal voltage","V","positive")],
        _product, "Identical cell ratings summed in series. Nominal voltage is a rating. Use loaded terminal voltage for operating current.", "V > 0", "R03"),
    "Pack charge capacity": ("Ah", "Qpack = Np × Qcell",
        [("Parallel count","cells","count"),("Cell capacity","Ah","positive")],
        _product, "Matched parallel cells with capacity rated at corresponding current, temperature and cutoff.", "Q > 0", "R03"),
    "Nominal pack energy": ("Wh", "Enom = Vnom × Qpack",
        [("Pack nominal voltage","V","positive"),("Pack charge capacity","Ah","positive")],
        _product, "Rating estimate using nominal voltage. Delivered energy depends on load, voltage profile and cutoff.", "E > 0", "R03"),
    "Wiring voltage drop": ("V", "ΔV = I × (ρL/A + Rcontacts)",
        [("Circuit current","A","nonnegative"),("Resistivity at operating temperature","Ω·m","positive"),
         ("Complete loop length","m","positive"),("Conductor cross-section","mm²","positive"),
         ("Connection resistance","Ω","nonnegative")],
        lambda i,r,l,a,c:i*(r*l/(a*Decimal("0.000001"))+c),
        "Uniform conductor at the entered temperature. Include the return path. Ampacity needs separate evidence.", "ΔV ≥ 0", "R01 R02"),
})

# Links match engineering meaning and unit. Voltage rating, voltage drop and
# loaded terminal voltage remain distinct even though each is measured in volts.
LINKS = {
    ("Required DC voltage", "Required electrical power"): ("DC electrical power", "Battery power required"),
    ("Required DC current", "Required electrical power"): ("DC electrical power", "Battery power required"),
    ("Energy required", "Average load"): ("DC electrical power", "Battery power required"),
    ("Motor torque required", "Required wheel force"): ("Road force required",),
    ("Wheel torque required", "Required wheel force"): ("Road force required",),
    ("Nominal pack energy", "Pack nominal voltage"): ("Pack nominal voltage",),
    ("Nominal pack energy", "Pack charge capacity"): ("Pack charge capacity",),
    ("Shaft power required", "Motor torque"): ("Motor torque required",),
    ("Shaft power required", "Motor speed"): ("Motor speed required",),
    ("Battery power required", "Shaft power"): ("Shaft power required",),
    ("Wheel speed", "Motor speed"): ("Motor speed required",),
}


BATTERY_ASSUMPTION = ("Pack-level OCV and resistance are linearly interpolated between supplied SOC points. "
    "Charge counting uses the entered effective capacity. Each integration interval holds its initial current "
    "and power. Start with a short step and halve it to check time-step sensitivity. Temperature, imbalance, "
    "aging during the run, polarization and regeneration are outside this model.")


def battery_timeline(curve, capacity, initial_soc, load, mode, cutoff, current_limit, duration, step):
    """Return a discharge trace using an OCV + series resistance pack model."""
    from math import isfinite, sqrt
    if not all(isfinite(n) and n > 0 for n in (capacity, initial_soc, load, cutoff, current_limit, duration, step)):
        raise ValueError("Battery inputs must be finite and positive.")
    if step < 0.01 or duration / step > 20_000:
        raise ValueError("Use steps of at least 0.01 s and at most 20,000 steps per run.")
    if not 0 < initial_soc <= 100:
        raise ValueError("Starting SOC must be greater than 0% and at most 100%.")
    if mode not in ("Constant power", "Constant current", "Constant resistance"):
        raise ValueError("Select a supported load model.")
    reader = csv.reader(io.StringIO(curve.strip()))
    if next(reader, None) != ["soc_percent", "ocv_v", "resistance_ohm"]:
        raise ValueError("Use the header soc_percent,ocv_v,resistance_ohm.")
    points = []
    for line, row in enumerate(reader, 2):
        if len(row) != 3:
            raise ValueError(f"Curve row {line} needs three numbers.")
        point = tuple(float(guardrails.read_field(value, f"Curve row {line}", domain))
                      for value, domain in zip(row, ("nonnegative", "positive", "nonnegative")))
        if point[0] > 100 or (points and point[0] <= points[-1][0]):
            raise ValueError("SOC points must increase strictly and lie in 0–100%.")
        points.append(point)
    if len(points) < 2 or not points[0][0] < initial_soc <= points[-1][0]:
        raise ValueError("Provide at least two curve points spanning the starting SOC and a lower SOC.")
    from numpy import asarray, interp
    soc_points, ocv_points, resistances = asarray(points).T.copy()
    time, soc, energy = 0.0, initial_soc, 0.0
    trace = []
    while True:
        ocv = float(interp(soc, soc_points, ocv_points))
        resistance = float(interp(soc, soc_points, resistances))
        if mode == "Constant power":
            discriminant = ocv**2 - 4 * resistance * load
            if discriminant < 0:
                return trace, "Requested power exceeds the modeled circuit's operating range."
            current = 2*load / (ocv + sqrt(discriminant))
        elif mode == "Constant current":
            current = load
        else:
            current = ocv / (load + resistance)
        voltage = ocv - current * resistance
        if voltage <= cutoff or current > current_limit or not isfinite(current / capacity):
            return trace, f"Limit reached by t = {time:.3g} s (step resolution). Sample: {voltage:.4g} V, {current:.4g} A."
        power = voltage * current
        trace.append({"Time (s)":time, "SOC (%)":soc, "OCV (V)":ocv, "Terminal voltage (V)":voltage,
                      "Internal resistance (Ω)":resistance, "Current (A)":current,
                      "Discharge rate (C)":current/capacity, "Terminal power (W)":power, "Delivered energy (Wh)":energy})
        if time >= duration:
            return trace, "Reached requested duration."
        floor_time = (soc - soc_points[0]) * 36 * capacity / current
        dt = min(step, duration-time, floor_time)
        if dt <= 0 or time + dt == time:
            return trace, "Reached the lower SOC boundary of the supplied curve."
        time += dt
        soc = max(soc_points[0], soc - current * dt / (36 * capacity))
        energy += power * dt / 3600


ACCELERATION_FIELDS = (
    ("Vehicle mass excluding driver", "kg", "positive"),
    ("Driver mass", "kg", "nonnegative"),
    ("Additional equivalent rotating mass", "kg", "nonnegative"),
    ("Effective rolling radius", "m", "positive"),
    ("Final drive ratio", "ratio", "positive"),
    ("Drivetrain efficiency", "fraction", "efficiency"),
    ("Tire friction coefficient", "ratio", "nonnegative"),
    ("Driven axle normal-load fraction", "fraction", "efficiency"),
    ("Gravity", "m/s²", "positive"),
    ("Uphill grade", "% rise/run", "nonnegative"),
    ("Rolling coefficient", "ratio", "nonnegative"),
    ("Air density", "kg/m³", "positive"),
    ("Drag coefficient", "ratio", "nonnegative"),
    ("Frontal area", "m²", "positive"),
    ("Duration", "s", "positive"),
    ("Time step", "s", "positive"),
)
ACCELERATION_ASSUMPTIONS = (
    "Full-load electric motor torque is interpolated within the entered curve, including zero rpm for launch. "
    "Overall ratio = selected gear × final drive. Upshifts occur at the highest supplied rpm with instantaneous engagement. "
    "Available wheel force is limited by μ × driven normal load. The driven axle load fraction is fixed. "
    "An ideal traction controller reduces transmitted torque when the requested force exceeds grip. "
    "Physical mass sets weight. Added equivalent rotating mass affects acceleration only. "
    "Still air, fixed tire radius and motoring efficiency, no load transfer or tire slip dynamics. "
    "Moving rolling resistance is extended to launch as a screening approximation. "
    "Compare results using a smaller time step."
)


def acceleration_timeline(entries, curve_csv, ratios_text):
    """Integrate longitudinal electric vehicle motion from rest within supplied data."""
    import math
    from numpy import interp
    values = {name: float(guardrails.read_field(entries[name], name, domain))
              for name, _, domain in ACCELERATION_FIELDS}
    try:
        ratios = [float(guardrails.read_field(x.strip(), "Gear ratio", "positive"))
                  for x in ratios_text.split(",")]
    except ValueError as error:
        raise ValueError("Enter positive gear ratios separated by commas.") from error
    if len(ratios) > 12 or any(a <= b for a, b in zip(ratios, ratios[1:])):
        raise ValueError("Use at most 12 gear ratios in strictly decreasing order.")
    reader = csv.reader(io.StringIO(curve_csv.strip()))
    if next(reader, None) != ["rpm", "torque_nm"]:
        raise ValueError("Torque curve needs the header rpm,torque_nm.")
    points = []
    for row in reader:
        if len(row) != 2:
            raise ValueError("Each torque curve row needs rpm and torque_nm.")
        rpm, torque = [float(guardrails.read_field(x, "Torque curve", "nonnegative")) for x in row]
        if points and rpm <= points[-1][0]:
            raise ValueError("Torque curve rpm must increase strictly.")
        points.append((rpm, torque))
        if len(points) > 1000:
            raise ValueError("Use at most 1000 torque curve points.")
    if len(points) < 2 or points[0][0] != 0:
        raise ValueError("Supply at least two torque curve points, starting at zero rpm for electric launch.")
    v = values
    mass = v["Vehicle mass excluding driver"] + v["Driver mass"]
    inertia = mass + v["Additional equivalent rotating mass"]
    step, duration = v["Time step"], v["Duration"]
    if step < .001 or duration / step > 20_000:
        raise ValueError("Use a step of at least 0.001 s and at most 20,000 time intervals.")
    radius, final = v["Effective rolling radius"], v["Final drive ratio"]
    slope = v["Uphill grade"] / 100
    normal = mass * v["Gravity"] / math.sqrt(1 + slope*slope)
    grip = v["Tire friction coefficient"] * normal * v["Driven axle normal-load fraction"]
    rolling = normal * v["Rolling coefficient"]
    grade = normal * slope
    axis, torques = zip(*points)
    time = speed = distance = 0.
    gear = 0
    trace = []
    while True:
        total_ratio = ratios[gear] * final
        rpm = speed * total_ratio * 60 / (2*math.pi*radius)
        if rpm >= axis[-1] * (1-1e-12) and gear < len(ratios)-1:
            gear += 1
            continue
        torque = float(interp(rpm, axis, torques))
        requested = torque * total_ratio * v["Drivetrain efficiency"] / radius
        drive = min(requested, grip)
        drag = .5 * v["Air density"] * v["Drag coefficient"] * v["Frontal area"] * speed**2
        acceleration = (drive - rolling - grade - drag) / inertia
        trace.append({"Time (s)": time, "Speed (km/h)": speed*3.6, "Distance (m)": distance,
                      "Acceleration (m/s²)": acceleration, "Motor speed (rpm)": rpm,
                      "Motor torque (N·m)": drive * radius / (total_ratio * v["Drivetrain efficiency"]),
                      "Requested motor torque (N·m)": torque, "Gear": gear+1, "Wheel force (N)": drive,
                      "Grip limit (N)": grip, "Rolling resistance (N)": rolling,
                      "Grade resistance (N)": grade, "Drag (N)": drag})
        if time >= duration:
            return trace, "Reached the requested duration."
        if speed == 0 and acceleration <= 0:
            return trace, "Available traction cannot launch the vehicle at these conditions."
        if rpm >= axis[-1] * (1-1e-12) and gear == len(ratios)-1:
            return trace, "Reached the supplied motor rpm limit in the final gear."
        dt = min(step, duration-time)
        if acceleration > 0:
            limit_speed = axis[-1] * 2*math.pi*radius / (60*total_ratio)
            dt = min(dt, (limit_speed-speed)/acceleration)
        elif acceleration < 0:
            dt = min(dt, -speed/acceleration)
        if dt <= 0 or time+dt == time:
            return trace, "Reached integration resolution."
        new_speed = max(0., speed+acceleration*dt)
        distance += (speed+new_speed)*dt/2
        time += dt
        speed = new_speed


if __name__ == "__main__":
    main()
