"""Input limits and the reviewed electrical guardrails for Axlemetry's first lesson.

Competition checks apply only to BAJA SAEINDIA eBAJA 2026 Rev01. Each outcome
describes a specific predicate at the supplied conditions. See the clause
locators below and docs/rulebook-guardrails.md for scope and evidence needs.
"""

from decimal import Decimal, InvalidOperation
import csv
import io


PROFILE = "ebaja-2026-rev01"
RULEBOOK = (
    "https://www.bajasaeindia.org/download/"
    "BAJA%20SAEINDIA%20RULBOOK%202026_Rev01_00_1762695140.pdf"
)
POWER_LIMIT_W = Decimal("9000")
LV_LIMIT_V = Decimal("15")
# Category -> (exclusive lower design maximum, inclusive upper design maximum).
CATEGORY_MAX_V = {"I": (None, 60), "II": (60, 84)}
CATEGORY_II_NOMINAL_V = (70, 74)
MAIN_SOURCES = ("aux-battery", "isolated-dc-dc", "nonisolated-dc-dc", "both", "none")
INSTANT_BOUNDARIES = ("battery-terminals", "controller-junction")

# ID -> (official locator, scope). Pending checks stay visible in --list-rules.
# "review" means an engineering or evidence review remains to be implemented.
RULES = {
    "G01": ("Foreword; C.1.4 p80", "Team eligibility", "review"),
    "G02": ("C.1.4 p80; C.3.2.1 p83", "Category voltage envelope", "implemented"),
    "G03": ("C.3.1.3 p83", "Capacity checked; chemistry and charger need review", "partial"),
    "G04": ("C.3.2.2 p83", "Instantaneous tractive DC power at a supplied point", "implemented"),
    "G05": ("C.3.2.3 p83", "Fuse nominal ceiling and DC voltage", "implemented"),
    "G06": ("C.7.1, .3–.4 p92", "Trip time and interruption checked; load/coordination need review", "partial"),
    "G07": ("C.4.5.2 p85", "Fuse rating relative to AIR peak rating", "implemented"),
    "G08": ("C.1.9 p80; C.2.1–C.2.1.2 pp81–82", "Main LV source and maximum voltage only", "partial"),
    "G09": ("C.4.3.4 p84; C.6.19 p91", "Component voltage ratings", "review"),
    "G10": ("C.2.2.2 p82", "Kill switch count and evidence", "review"),
    "G11": ("C.3.1.4 p83", "IP67 evidence", "review"),
    "G12": ("C.4.2.1–.3 p84", "Accumulator tests, certification and layout", "review"),
    "G13": ("C.4.6 pp85–86", "BMS limits and shutdown", "review"),
    "G14": ("C.4.7 p86", "Isolation monitoring and charging mode", "review"),
    "G15": ("C.5.4 pp87–88; C.6 p91", "Cable construction and installation", "review"),
    "G16": ("C.7.5, .8, .10 p92", "Parallel-string fusing and placement", "review"),
}


def magnitude(value, field):
    """Read one finite, nonnegative decimal in the unit named by the field."""
    if isinstance(value, bool) or not isinstance(value, (str, int, float, Decimal)):
        raise ValueError(f"{field} requires a number")
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError) as error:
        raise ValueError(f"{field} requires a number") from error
    if not number.is_finite() or number < 0:
        raise ValueError(f"{field} must be finite and nonnegative")
    return number


def optional_voltage(value, field):
    if value is None:
        return None
    voltage = magnitude(value, field)
    if voltage == 0:
        raise ValueError(f"{field} must be positive for a design voltage rating")
    return voltage


def verdict(condition):
    return "pass" if condition else "fail"


def assess_2026_rev01(*, power_w=None, boundary=None, basis=None, category=None,
                      pack_max_v=None, pack_nominal_v=None, main_source=None,
                      lv_max_v=None):
    """Evaluate named predicates for this edition. Omitted facts yield unknown."""
    if category is not None and category not in CATEGORY_MAX_V:
        raise ValueError("category must be I or II")
    if main_source is not None and main_source not in MAIN_SOURCES:
        raise ValueError(f"main_source must be one of {MAIN_SOURCES}")
    maximum = optional_voltage(pack_max_v, "pack_max_v")
    nominal = optional_voltage(pack_nominal_v, "pack_nominal_v")
    if maximum is not None and nominal is not None and maximum < nominal:
        raise ValueError("pack_max_v must be at least pack_nominal_v")
    lv = optional_voltage(lv_max_v, "lv_max_v")
    power = None if power_w is None else magnitude(power_w, "power_w")
    findings = {
        "G02.pack_max_v": "unknown",
        "G02.pack_nominal_v": "unknown",
        "G04.instant_power_w": "unknown",
        "G08.main_source": "unknown",
        "G08.lv_max_v": "unknown",
    }
    if category is not None and maximum is not None:
        lower, upper = CATEGORY_MAX_V[category]
        findings["G02.pack_max_v"] = verdict(maximum <= upper and (lower is None or maximum > lower))
    if category == "I":
        findings["G02.pack_nominal_v"] = "not applicable (Category II nominal band)"
    elif category == "II" and nominal is not None:
        low, high = CATEGORY_II_NOMINAL_V
        findings["G02.pack_nominal_v"] = verdict(low <= nominal <= high)
    if power is not None and basis == "instantaneous" and boundary in INSTANT_BOUNDARIES:
        findings["G04.instant_power_w"] = verdict(power <= POWER_LIMIT_W)
    if category is not None and main_source is not None:
        allowed = main_source == "aux-battery" or (category == "I" and main_source == "isolated-dc-dc")
        findings["G08.main_source"] = verdict(allowed)
    if lv is not None:
        findings["G08.lv_max_v"] = verdict(lv <= LV_LIMIT_V)
    return findings


def parameter_findings(values, draft):
    findings = {}
    if "crr" in values:
        bounds = {"crr_min", "crr_max"} <= values.keys()
        if not bounds:
            status = "unknown • evidenced interval incomplete"
        elif values["crr_min"] > values["crr_max"]:
            status = "invalid • lower bound exceeds upper bound"
        elif not values["crr_min"] <= values["crr"] <= values["crr_max"]:
            status = "extrapolated • outside supplied interval"
        elif not draft.get("terrain_match") or not draft.get("note_Terrain", "").strip():
            status = "unknown • tire, conditions or evidence unconfirmed"
        else:
            status = "inside user-supplied interval and declared conditions"
        findings["Terrain / rolling coefficient"] = status
    if "drop" in values and "supply" in values and values["drop"] >= values["supply"]:
        findings["Wiring / supplied operating point"] = "incompatible • drop consumes the supply"
    if "pack_min" in values and "nom_v" in values and values["pack_min"] > values["nom_v"]:
        findings["Battery / voltage envelope"] = "invalid • operating minimum exceeds nominal"
    if "loaded" in values and "max_v" in values and values["loaded"] > values["max_v"]:
        findings["Battery / loaded voltage"] = "incompatible • loaded voltage exceeds design maximum"
    return findings


CATALOG_FIELDS = ["model", "min_v", "max_v", "continuous_dc_a", "mass_kg", "matched_conditions", "source"]


def compare_controllers(text, values):
    """Rank by mass among controllers meeting this DC voltage/current screen only."""
    reader = csv.DictReader(io.StringIO(text.strip()))
    if reader.fieldnames != CATALOG_FIELDS:
        raise ValueError("Required controller header: " + ",".join(CATALOG_FIELDS))
    results = []
    for line, row in enumerate(reader, 2):
        if None in row or None in row.values() or not row["model"].strip():
            raise ValueError(f"Controller row {line}: missing model or incorrect column count")
        ratings = {k: read_field(row[k], f"row {line} {k}", "positive") for k in CATALOG_FIELDS[1:5] if row[k].strip()}
        if {"min_v", "max_v"} <= ratings.keys() and ratings["min_v"] > ratings["max_v"]:
            raise ValueError(f"Controller row {line}: minimum voltage exceeds maximum")
        missing, failed = [], []
        if row["matched_conditions"].strip().lower() != "yes" or not row["source"].strip():
            missing.append("rating source or matching duty/temperature")
        for field, demand, compare in [
            ("min_v", "pack_min", lambda limit, x: limit <= x),
            ("max_v", "max_v", lambda limit, x: limit >= x),
            ("continuous_dc_a", "controller_a", lambda limit, x: limit >= x),
        ]:
            if field not in ratings or demand not in values:
                missing.append(field + " / " + demand)
            elif not compare(ratings[field], values[demand]):
                failed.append(field)
        if "mass_kg" not in ratings:
            missing.append("mass_kg")
        if "pack_min" in values and "nom_v" in values and values["pack_min"] > values["nom_v"]:
            missing.append("valid pack envelope")
        if "loaded" in values and "max_v" in values and values["loaded"] > values["max_v"]:
            missing.append("valid loaded voltage")
        results.append({"Model": row["model"], "Status": "fail" if failed else "unknown" if missing else "pass",
                        "Mass (kg)": row["mass_kg"], "Source": row["source"], "Rank": None,
                        "Reason": ", ".join(failed + missing) or "Meets specified DC operating-point screen"})
    masses = sorted({Decimal(r["Mass (kg)"]) for r in results if r["Status"] == "pass"})
    for row in results:
        if row["Status"] == "pass":
            row["Rank"] = masses.index(Decimal(row["Mass (kg)"])) + 1
    return sorted(results, key=lambda r:(r["Rank"] is None, r["Rank"] or 0, r["Model"]))


# Each input has an explicit display unit and physical domain. No vehicle defaults.
# A numeric entry is in its displayed unit. Grade is percent rise over horizontal run.
GROUPS = {
    "Electrical": [
        ("voltage", "Measured DC voltage", "V", "nonnegative"),
        ("current", "Simultaneous discharge current", "A", "nonnegative"),
        ("hours", "Constant-load duration", "h", "nonnegative"),
        ("loaded", "Loaded traction voltage at demand point", "V", "positive"),
        ("pack_min", "Minimum operating traction voltage", "V", "positive"),
        ("lv", "Main LV maximum operating voltage", "V", "positive"),
        ("bus", "Simultaneous main LV load", "W", "nonnegative"),
        ("converter", "Converter efficiency", "fraction", "efficiency"),
    ],
    "Battery": [
        ("ns", "Cells in series", "count", "count"), ("np", "Cells in parallel", "count", "count"),
        ("cell_nom", "Cell nominal voltage", "V", "positive"),
        ("cell_max", "Cell design maximum voltage", "V", "positive"),
        ("cell_ah", "Cell charge capacity", "Ah", "positive"),
        ("window", "Usable energy fraction after reserve", "fraction", "efficiency"),
        ("retention", "Energy retention at mission conditions", "fraction", "efficiency"),
    ],
    "Drivetrain": [
        ("ratio", "Motor-to-wheel speed ratio", "ratio", "positive"),
        ("drive_eta", "Motoring drivetrain efficiency", "fraction", "efficiency"),
        ("radius", "Effective rolling radius", "m", "positive"),
        ("motor_rpm", "Forward motor speed", "rpm", "nonnegative"),
        ("motor_nm", "Available motor torque at entered speed", "N·m", "nonnegative"),
        ("motor_eta", "Motor efficiency at demand point", "fraction", "efficiency"),
        ("controller_eta", "Controller efficiency at demand point", "fraction", "efficiency"),
    ],
    "Terrain": [
        ("mass", "Total running mass including driver", "kg", "positive"),
        ("gravity", "Gravitational acceleration", "m/s²", "positive"),
        ("speed", "Forward ground speed", "m/s", "positive"),
        ("accel", "Forward acceleration", "m/s²", "nonnegative"),
        ("grade", "Uphill grade", "% rise/run", "nonnegative"),
        ("crr", "Rolling resistance coefficient", "ratio", "nonnegative"),
        ("crr_min", "Evidenced lower Crr", "ratio", "nonnegative"),
        ("crr_max", "Evidenced upper Crr", "ratio", "nonnegative"),
        ("rho_air", "Air density", "kg/m³", "positive"),
        ("cd", "Drag coefficient", "ratio", "nonnegative"),
        ("area", "Reference frontal area", "m²", "positive"),
    ],
    "Wiring and protection": [
        ("rho_wire", "Resistivity at operating temperature", "Ω·m", "positive"),
        ("length", "Complete conductor loop length", "m", "positive"),
        ("cross", "Conductor cross-section", "mm²", "positive"),
        ("contacts", "Total connection resistance", "Ω", "nonnegative"),
        ("wire_a", "Circuit load current", "A", "nonnegative"),
        ("supply", "Circuit supply voltage", "V", "positive"),
        ("fuse_a", "Main fuse current rating", "A", "positive"),
        ("fuse_v", "Main fuse DC voltage rating", "V", "positive"),
        ("interrupt", "Fuse DC interruption rating", "A", "positive"),
        ("fault", "Documented fault current at fuse", "A", "positive"),
        ("trip", "Fuse trip time at that fault", "ms", "positive"),
        ("air_peak", "AIR peak current rating", "A", "positive"),
    ],
}


def read_field(value, label, domain, *, calculated=False):
    number = magnitude(value, label)
    if domain in ("positive", "count", "efficiency") and number == 0:
        raise ValueError(f"{label} must be positive")
    if domain == "count" and number != number.to_integral_value():
        raise ValueError(f"{label} requires a whole cell count")
    if domain == "efficiency" and number > 1:
        raise ValueError(f"{label} must be in (0, 1]")
    # Bounds on representation protect decimal and float-based operations.
    if not calculated and (len(number.as_tuple().digits) > 24 or (number and abs(number.adjusted()) > 50)):
        raise ValueError(f"{label} exceeds the supported numeric precision or magnitude")
    return number


def additional_checks(values, category):
    """Only compare quantities with known inputs. Each result is scoped to one predicate."""
    checks = [
        ("G05.fuse_nominal_power", ("fuse_a", "nom_v"), lambda a, v: a * v <= POWER_LIMIT_W),
        ("G05.fuse_dc_voltage", ("fuse_v", "max_v"), lambda rating, v: rating >= v),
        ("G06.interrupt_rating", ("interrupt", "fault"), lambda rating, fault: rating > fault),
        ("G06.trip_time_at_declared_fault", ("trip", "fault"), lambda ms, fault: ms < 500),
        ("G07.air_peak_vs_fuse", ("air_peak", "fuse_a"), lambda peak, fuse: peak > fuse),
    ]
    findings = {}
    for name, keys, compare in checks:
        findings[name] = "unknown"
        if all(k in values for k in keys):
            findings[name] = verdict(compare(*(values[k] for k in keys)))
    limit = {"I": 120, "II": 80}.get(category)
    findings["G03.pack_capacity"] = "unknown"
    if limit and "capacity" in values:
        findings["G03.pack_capacity"] = verdict(values["capacity"] <= limit)
    return findings
