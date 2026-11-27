"""Axlemetry calculation workspace."""
import json
from base64 import b64encode
from decimal import Decimal, InvalidOperation
from pathlib import Path

import pandas as pd
import streamlit as st
import altair as alt

import calculations as calc
from guardrails import read_field

st.set_page_config(page_title="Axlemetry | Vehicle Engineering Calculators", layout="wide")
UI = Path(__file__).resolve().parent / "ui"
USE_NOTICE = (
    "Axlemetry supports education and preliminary vehicle design. Results depend on the entered data, "
    "operating conditions and model assumptions. Before fabrication, component selection or vehicle operation, "
    "verify relevant results against independent calculations, manufacturer specifications, applicable rules "
    "and qualified engineering review. Physical inspection, testing and regulatory approval require their "
    "own evidence."
)


@st.dialog("About Axlemetry")
def about():
    st.write("Axlemetry helps students check vehicle engineering calculations, understand assumptions and explore how design choices affect one another.")
    st.write("Created by Thorfin")
    st.caption(f"Version {calc.VERSION}")
    st.write("Equations include their units, domain and source. Calculation steps preserve both entered and normalized values. Each card can record whether its inputs came from measurements, a datasheet, literature or a design assumption.")
    st.write("The battery simulation is exploratory. Fifteen of 22 published battery energy comparisons met the project tolerance. Prediction improvements are planned.")
    with st.expander("Use and limitations"):
        st.write(USE_NOTICE)
        st.write("Calculations are supplied as available, with the accuracy and validation scope described for each model. "
                 "Users are responsible for checking input accuracy and assessing suitability for their application.")
        st.write("References identify the technical basis of calculations. Any manufacturer, organizer or standards-body "
                 "names identify their respective sources. Endorsement requires explicit confirmation from that organization.")
    with st.expander("Data and privacy"):
        st.write("Inputs are sent to the hosting server to perform calculations and held in the current Streamlit session. "
                 "The app does not create a shared database of calculation entries. Session data can be lost when the "
                 "session ends or the server restarts. JSON downloads contain the inputs, notes and results you export.")
        st.write("Use non-sensitive engineering data. Hosting-provider logs and visitor analytics follow the provider's policies. "
                 "Opening an external reference follows that website's privacy practices.")
        st.markdown("[Hosting privacy information](https://streamlit.io/privacy-policy)")
    with st.expander("Engineering references"):
        for key, url in calc.REFERENCES.items():
            st.markdown(f"[{key} · {url.split('/')[2]}]({url})")
    st.caption("Bundled Barlow Condensed and IBM Plex Mono fonts include their open-font licenses.")


with st.container(horizontal=True, horizontal_alignment="right", vertical_alignment="center"):
    st.button("About Axlemetry", on_click=about, key="about_axlemetry")
    dark_mode = st.toggle("Dark mode", key="dark_mode")
CHART_BLUE = "#8eb7ff" if dark_mode else "#1761d5"


@st.cache_data(show_spinner=False)
def dashboard_style(stylesheet):
    faces = (
        ("Axle Barlow", "barlow-700.ttf", 700, "normal"),
        ("Axle Barlow", "barlow-800-italic.ttf", 800, "italic"),
        ("Axle Plex", "plex-mono.ttf", 400, "normal"),
    )
    definitions = []
    for family, filename, weight, style in faces:
        encoded = b64encode((UI / "fonts" / filename).read_bytes()).decode("ascii")
        definitions.append(
            f'@font-face {{font-family:"{family}";font-style:{style};font-weight:{weight};'
            f'src:url(data:font/ttf;base64,{encoded}) format("truetype");font-display:swap}}'
        )
    return "<style>" + "".join(definitions) + stylesheet + "</style>"


style = (UI / "dashboard.css").read_text(encoding="utf-8")
if dark_mode:
    style += (UI / "dark.css").read_text(encoding="utf-8")
st.html(dashboard_style(style))
st.html("""
<div class="ax-hero">
  <div class="ax-wordmark">
    <h1>Axlemetry</h1>
    <div class="ax-stripe" aria-hidden="true"><i></i><i></i><i></i></div>
  </div>
  <div class="ax-dial" aria-hidden="true"><div class="ax-needle"></div></div>
</div>
""")
st.text("Vehicle engineering calculators for electrical power, battery sizing, motor torque, gearing and wiring voltage drop. Check formulas, convert units and compare design choices.")

BATTERY = "Battery discharge over time"
ACCELERATION = "Vehicle acceleration over time"
OPTIONS = [*calc.CHECKERS, BATTERY, ACCELERATION]
CATEGORIES = {
    "Electrical": ["Required DC voltage", "Required DC current", "DC electrical power",
                   "Energy required", "Battery power required", "Wiring voltage drop"],
    "Battery": ["Pack nominal voltage", "Pack charge capacity", "Nominal pack energy", BATTERY],
    "Drivetrain": ["Wheel torque required", "Motor torque required", "Wheel speed",
                   "Motor speed required", "Shaft power required"],
    "Vehicle": ["Mass to add or remove", "Remaining component mass allowance",
                "Maximum mass for a given acceleration", "Road force required", ACCELERATION],
}
DOMAINS = {"positive":"> 0", "nonnegative":"≥ 0", "count":"positive whole number", "efficiency":"0 < η ≤ 1"}
state = st.session_state
MAX_CARDS = 12
EXAMPLES = {
    "Required DC voltage": ("3000", "50"),
    "Required DC current": ("3000", "60"),
    "DC electrical power": ("50", "16"),
    "Energy required": ("800", "0.5"),
    "Mass to add or remove": ("250", "265"),
    "Remaining component mass allowance": ("250", "200"),
    "Maximum mass for a given acceleration": ("600", "100", "2"),
    "Wheel torque required": ("12", "0.5"),
    "Road force required": ("100", "9.81", "5", "0.015", "8", "1.2", "0.8", "1", "0"),
    "Motor torque required": ("250", "0.3", "5", "0.9"),
    "Wheel speed": ("600", "5"),
    "Motor speed required": ("8", "5", "0.3"),
    "Shaft power required": ("10", "1200"),
    "Battery power required": ("1250", "0.85", "0.95", "30"),
    "Pack nominal voltage": ("14", "3.6"),
    "Pack charge capacity": ("2", "4"),
    "Nominal pack energy": ("50.4", "8"),
    "Wiring voltage drop": ("20", "0.00000002", "5", "10", "0"),
}
if "cards" not in state:
    state.cards = [(1, "DC electrical power")]
    state.next_card = 2


def add_card(choice):
    if choice is None or len(state.cards) >= MAX_CARDS:
        return
    state.cards.append((state.next_card, choice))
    state.next_card += 1


def fill_battery_example(card):
    state[f"{card}_mode"] = "Constant power"
    state.pop(f"{card}_loadlink", None)
    for label, value in zip(BATTERY_FIELDS, ("8", "100", "800", "38", "25", "1800", "2")):
        state[f"{card}_{label}"] = value
    state[f"{card}_curve"] = "soc_percent,ocv_v,resistance_ohm\n0,40,0.14\n20,44,0.09\n60,49,0.06\n100,57,0.06"
    state[f"{card}_basis"] = "Synthetic pack curve for teaching only."
    state[f"{card}_submitted"] = ("Constant power", {
        label: state[f"{card}_{label}"] for label in BATTERY_FIELDS
    }, state[f"{card}_curve"])


def load_example():
    if len(state.cards) < MAX_CARDS:
        add_card(BATTERY)
        fill_battery_example(state.cards[-1][0])


def fill_example(card, choice):
    fields = calc.CHECKERS[choice][2]
    entries = {}
    for (label, _, _), value in zip(fields, EXAMPLES[choice], strict=True):
        state[f"{card}_{label}"] = value
        state.pop(f"link_{card}_{label}", None)
        state.pop(f"unit_{card}_{label}", None)
        entries[label] = value
    state[f"{card}_submitted"] = entries
    state[f"{card}_evidence"] = "Synthetic classroom example."
    state[f"{card}_origin"] = "Synthetic example"


def fill_acceleration_example(card):
    examples = ("200", "75", "0", "0.3", "4", "0.9", "0.8", "0.6", "9.81", "0",
                "0.015", "1.2", "0.7", "0.9", "20", "0.05")
    entries = {}
    for (label, _, _), value in zip(calc.ACCELERATION_FIELDS, examples, strict=True):
        state[f"{card}_accel_{label}"] = value
        entries[label] = value
    curve = "rpm,torque_nm\n0,50\n2000,50\n4000,30\n6000,15"
    state[f"{card}_accel_curve"] = curve
    state[f"{card}_accel_gears"] = "3, 2, 1"
    state[f"{card}_accel_basis"] = "Synthetic teaching inputs."
    state[f"{card}_submitted"] = (entries, curve, "3, 2, 1")


def plot_lines(frame):
    table = frame.reset_index()
    x = table.columns[0]
    long = table.melt(id_vars=x, var_name="Run", value_name="Value")
    chart = alt.Chart(long).mark_line().encode(
        x=alt.X(f"{x}:Q"), y=alt.Y("Value:Q", title=" / ".join(str(c) for c in frame.columns)),
        color=alt.Color("Run:N", scale=alt.Scale(range=[CHART_BLUE, "#e7a45e" if dark_mode else "#a64d18"])),
        tooltip=[alt.Tooltip(f"{x}:Q"), "Run:N", alt.Tooltip("Value:Q", format=".5g")],
    ).configure(
        background="#17232c" if dark_mode else "#ffffff",
        axis=alt.AxisConfig(labelColor="#e8eff8" if dark_mode else "#273447",
                            titleColor="#e8eff8" if dark_mode else "#273447",
                            gridColor="#344351" if dark_mode else "#e4e9ef"),
        legend=alt.LegendConfig(labelColor="#e8eff8" if dark_mode else "#273447",
                                titleColor="#e8eff8" if dark_mode else "#273447"),
    )
    st.altair_chart(chart, width="stretch", theme=None)


def acceleration_card(card):
    values = {}
    with st.expander("Vehicle, road and simulation inputs", expanded=True):
        columns = st.columns(3)
        for i, (label, unit, domain) in enumerate(calc.ACCELERATION_FIELDS):
            values[label] = columns[i % 3].text_input(
                f"{label} [{unit}]", key=f"{card}_accel_{label}", max_chars=80,
                help=f"Domain: {DOMAINS[domain]}. Physical mass determines weight. Equivalent rotating mass affects acceleration.")
    gears = st.text_input("Gear ratios, first to last", key=f"{card}_accel_gears", max_chars=150,
                          help="Comma-separated decreasing ratios. Use one ratio for a fixed reduction, and set final drive accordingly.")
    curve = st.text_area("Electric motor full-load torque curve", key=f"{card}_accel_curve", max_chars=100000,
                         help="CSV header rpm,torque_nm. Start at zero rpm and list strictly increasing speeds. The simulation ends at the final gear's maximum curve rpm.")
    evidence = st.text_input("Torque curve and parameter source", key=f"{card}_accel_basis")
    with st.expander("Assumptions and sources"):
        st.write(calc.ACCELERATION_ASSUMPTIONS)
        st.caption("Fdrive = min(T × gear × final drive × efficiency / radius, μ × driven normal load). "
                   "a = (Fdrive − Frolling − Fgrade − Fdrag) / effective inertial mass. "
                   "Speed and distance are integrated from rest.")
        show_sources("R04 R05 R07 R08 R09")
    signature = (values, curve, gears)
    if not calculation_requested(card, signature, bool(curve.strip() and gears.strip()) and all(v.strip() for v in values.values())):
        st.caption("Fill the fields or select Use example, then Calculate.")
        return None
    result_key = f"{card}_accel_result"
    cached = state.get(result_key)
    if cached is None or cached["signature"] != signature:
        trace, stop = calc.acceleration_timeline(values, curve, gears)
        previous = cached["trace"] if cached else None
        cached = {"signature": signature, "trace": trace, "stop": stop, "previous": previous}
        state[result_key] = cached
    trace = cached["trace"]
    final = trace[-1]
    for column, label in zip(st.columns(3), ("Speed (km/h)", "Distance (m)", "Acceleration (m/s²)")):
        column.metric(label, f"{final[label]:.4g}")
    st.info(cached["stop"])
    st.caption("Final simulated speed is the speed at this duration or stopping limit.")
    field = st.selectbox("Plot quantity", [k for k in final if k != "Time (s)"], key=f"{card}_accel_plot")
    current = pd.DataFrame(trace).set_index("Time (s)")[field].rename("Current run")
    comparison = current.to_frame()
    if cached["previous"]:
        previous = pd.DataFrame(cached["previous"]).set_index("Time (s)")[field].rename("Previous run")
        comparison = pd.concat([current, previous], axis=1)
        st.caption("Current run and previous successful run. Different durations keep their own time coverage.")
    comparison.columns = [f"{col} · {field}" for col in comparison.columns]
    plot_lines(comparison)
    with st.expander("Time samples"):
        st.dataframe(pd.DataFrame(trace), hide_index=True)
    return {"card": card, "calculation": ACCELERATION, "inputs": values, "gear_ratios": gears,
            "input_units": {label: unit for label, unit, _ in calc.ACCELERATION_FIELDS},
            "torque_curve_csv": curve, "input_evidence": evidence or "Unspecified",
            "assumptions": calc.ACCELERATION_ASSUMPTIONS, "sources": sources("R04 R05 R07 R08 R09"),
            "trace": trace, "previous_trace": cached["previous"], "stop": cached["stop"]}


def sources(references):
    return {key:calc.REFERENCES[key] for key in references.split() if key in calc.REFERENCES}


def show_sources(references):
    for key, url in sources(references).items():
        st.markdown(f"[{key} · {url.split('/')[2]}]({url})")


def link_source(card, key, label, eligible, manual_label):
    choices = {n: name for n, name in state.cards if n < card and name in eligible}
    selected = state.get(key)
    if selected is not None and selected not in choices:
        choices[selected] = "Removed calculation"
    if not choices:
        return None
    return st.selectbox(
        label, [None, *choices], key=key,
        format_func=lambda n: manual_label if n is None else f"{n:02d} · {choices[n]}",
    )


def calculation_requested(card, signature, ready):
    key = f"{card}_submitted"
    if st.button("Calculate", key=f"calculate_{card}", type="primary"):
        if ready:
            state[key] = signature
    elif key in state and state[key] != signature:
        del state[key]
    return ready and state.get(key) == signature


BATTERY_FIELDS = ("Capacity (Ah)", "Starting SOC (%)", "Load", "Terminal cutoff (V)",
                  "Current limit (A)", "Duration (s)", "Step (s)")
category = st.radio("Browse calculators", ["All", *CATEGORIES], horizontal=True, key="calculator_category")
with st.container(key="calculation_toolbar"):
    pick, add, demo = st.columns([4, 2, 2], vertical_alignment="bottom")
    with pick:
        available = OPTIONS if category in (None, "All") else CATEGORIES[category]
        selection = st.selectbox("Add another calculation", available, index=None, placeholder="Search calculations",
                                 key=f"picker_{category or 'All'}")
    with add:
        st.button("Add calculation", on_click=add_card, args=(selection,), type="primary", width="stretch",
                  disabled=selection is None or len(state.cards) >= MAX_CARDS)
    with demo:
        st.button("Try battery example", on_click=load_example, width="stretch", disabled=len(state.cards) >= MAX_CARDS,
                  help="Adds a new battery card with synthetic values, ready to explore.")
if not state.cards:
    st.info("Choose a calculation above to get started.")
elif len(state.cards) >= MAX_CARDS:
    st.caption(f"{MAX_CARDS} calculations open. Remove a card to add another.")

completed = {}
export = []


def battery_card(card):
    formula = "V = OCV(SOC) − I × R(SOC)   |   P = V × I   |   ΔSOC = −I × Δt / (3600 × Q)"
    st.caption(formula + "  ·  SOC in the equation is a fraction.")
    mode = st.selectbox("Load behavior", ["Constant power", "Constant current", "Constant resistance"], key=f"{card}_mode")
    link = link_source(card, f"{card}_loadlink", "Power source",
                       ("DC electrical power", "Battery power required"), "Enter power") if mode == "Constant power" else None
    columns = st.columns(3)
    values = {}
    for position, label in enumerate(BATTERY_FIELDS):
        with columns[position % 3]:
            shown = {"Constant power":"Load (W)", "Constant current":"Load (A)", "Constant resistance":"Load (Ω)"}[mode] if label=="Load" else label
            if label == "Load" and link:
                values[label] = str(completed[link][1]) if link in completed else ""
                st.caption(f"{shown} from {link:02d} · {values[label] or 'Awaiting result'}")
            else:
                widget_key = f"{card}_Load_{mode}" if label == "Load" and mode != "Constant power" else f"{card}_{label}"
                values[label] = st.text_input(shown, key=widget_key, max_chars=80, help="Positive value. Starting SOC also has a maximum of 100%.")
    curve = st.text_area("Pack data · SOC (%), open-circuit voltage (V), resistance (Ω)", key=f"{card}_curve",
                         max_chars=100000, help="CSV header: soc_percent,ocv_v,resistance_ohm. Supply ascending SOC points at applicable conditions.")
    basis = st.text_input("Curve source and test conditions", key=f"{card}_basis",
                          help="Give the pack, temperature and source or identify a teaching assumption.")
    with st.expander("Assumptions and sources"):
        st.write(calc.BATTERY_ASSUMPTION)
        st.caption("Hardware comparison: 15 of 22 published constant-current energy points met the project screening tolerance. Treat this trace as exploratory, especially at high discharge rates.")
        st.write("Capacity, cutoff and current limit are user-supplied. The trace stops at the first detected limit or the edge of the curve.")
        show_sources("R16 R01")
    signature = (mode, {**values, **({"Load":link} if link else {})}, curve)
    if not calculation_requested(card, signature, bool(curve.strip()) and all(x.strip() for x in values.values())):
        return None
    nums = [float(read_field(value, label, "positive", calculated=label == "Load" and link is not None))
            for label,value in values.items()]
    trace, stop = calc.battery_timeline(curve, *nums[:3], mode, *nums[3:])
    st.info(stop)
    if trace:
        final = trace[-1]
        for col, label in zip(st.columns(3), ("SOC (%)","Terminal voltage (V)","Current (A)")):
            col.metric(label, f"{final[label]:.4g}")
        data = pd.DataFrame(trace).set_index("Time (s)")
        shown = st.selectbox("Time trace", list(data.columns), key=f"{card}_trace")
        plot_lines(data[[shown]])
        with st.expander("Samples and units"):
            st.dataframe(data)
    return {"card":card,"calculation":BATTERY,"mode":mode,"inputs":values,"curve_csv":curve,
            "curve_source":basis or "Unspecified","power_link":link,"equation":formula,
            "assumptions":calc.BATTERY_ASSUMPTION,"sources":sources("R16 R01"),"trace":trace,"stop":stop}


for card, choice in list(state.cards):
    with st.container(border=True, key=f"calculation_card_{card}"):
        with st.container(key=f"card_heading_{card}"):
            head, actions = st.columns([5, 2.4])
        with actions, st.container(horizontal=True, horizontal_alignment="right"):
            if choice == BATTERY:
                st.button("Use example", key=f"example_{card}", on_click=fill_battery_example, args=(card,),
                          help="Replace this card’s inputs with synthetic values.")
            elif choice == ACCELERATION:
                st.button("Use example", key=f"example_{card}", on_click=fill_acceleration_example, args=(card,),
                          help="Run a synthetic electric vehicle example.")
            else:
                st.button("Use example", key=f"example_{card}", on_click=fill_example, args=(card, choice),
                          help="Run this card using synthetic values. This replaces its inputs and links.")
            if st.button("Remove", key=f"remove_{card}"):
                state.cards.remove((card,choice))
                st.rerun()
        if choice == ACCELERATION:
            with head:
                st.subheader(f"{card:02d} · {choice}", help=calc.ACCELERATION_ASSUMPTIONS)
            try:
                result = acceleration_card(card)
                if result:
                    export.append(result)
            except (ValueError, ArithmeticError) as error:
                st.warning(str(error))
            continue
        if choice == BATTERY:
            with head:
                st.subheader(f"{card:02d} · {choice}", help=calc.BATTERY_ASSUMPTION)
            try:
                result = battery_card(card)
                if result:
                    export.append(result)
            except (ValueError, ArithmeticError) as error:
                st.warning(str(error))
            continue
        unit, equation, fields, operation, assumption, domain, references = calc.CHECKERS[choice]
        with head:
            st.subheader(f"{card:02d} · {choice}", help=f"{equation}. {assumption} Output domain: {domain}.")
        st.caption(f"{equation}   ·   {domain}")
        selected_units = {}
        with st.expander("Input units"):
            st.caption("Choose units before entering values. Linked results use the formula’s units.")
            for label, input_unit, _ in fields:
                choices = calc.INPUT_UNITS.get(input_unit, (input_unit,))
                selected_units[label] = st.selectbox(f"Unit for {label}", choices, key=f"unit_{card}_{label}") if len(choices) > 1 else input_unit
        entries, links, original, input_errors = {}, {}, {}, []
        columns = st.columns(min(3, len(fields)))
        for position,(label,input_unit,kind) in enumerate(fields):
            with columns[position % len(columns)]:
                eligible = calc.LINKS.get((choice,label), ())
                upstream = link_source(card, f"link_{card}_{label}", f"Source for {label}", eligible, "Enter a value")
                if upstream is None:
                    placeholder = {"Terminal voltage":"e.g. 50", "Discharge current":"e.g. 16"}.get(label)
                    chosen_unit = selected_units[label]
                    raw_value = st.text_input(f"{label} [{chosen_unit}]", key=f"{card}_{label}", max_chars=80,
                        placeholder=placeholder, help=f"Input domain: {DOMAINS[kind]}. {assumption}")
                    original[label] = {"value": raw_value, "unit": chosen_unit}
                    entries[label] = ""
                    if raw_value.strip():
                        try:
                            entries[label] = calc.convert_input(raw_value, chosen_unit, input_unit)
                        except (ValueError, ArithmeticError) as error:
                            input_errors.append(f"{label}: {error}")
                else:
                    links[label] = upstream
                    entries[label] = str(completed[upstream][1]) if upstream in completed else ""
                    original[label] = {"value": entries[label], "unit": input_unit, "source_card": upstream}
                    st.caption(f"{upstream:02d} → {card:02d} · " + (f"{entries[label]} {input_unit}" if entries[label] else "Awaiting result"))
        answer = None
        for error in input_errors:
            st.warning(error)
        ready = all(x.strip() for x in entries.values())
        converted = [label for label,u,_ in fields if selected_units[label] != u and label not in links]
        if calculation_requested(card, {**entries, **links}, ready):
            try:
                answer = calc.solve_check(choice, entries, [*links, *converted])
                completed[card] = (choice,answer,unit)
                st.metric("Calculated result", f"{answer:.8g} {unit}", help=f"{equation}. {assumption}")
                st.caption(" · ".join(f"{label} = {entries[label]} {u}" for label,u,_ in fields))
            except (ValueError, ArithmeticError) as error:
                st.warning(str(error))
        elif not ready:
            st.caption("Fill in the missing values, then select Calculate.")
        with st.expander("Assumptions and sources"):
            st.write(assumption)
            st.caption("Supported input range: " + " · ".join(f"{label} {DOMAINS[kind]} {u}" for label,u,kind in fields))
            show_sources(references)
            origin = st.selectbox("Input basis", ["Unspecified", "Measured", "Manufacturer data", "Literature", "Design assumption", "Synthetic example"],
                                  key=f"{card}_origin")
            evidence = st.text_input("Input source or operating conditions", key=f"{card}_evidence",
                                     help="For example, identify the tire, terrain and pressure associated with a rolling coefficient.")
        if answer is None:
            continue
        export.append({"card":card,"calculation":choice,"value":str(answer),"unit":unit,"equation":equation,
                       "inputs":{label:{"value":entries[label],"unit":u,"domain":DOMAINS[kind]} for label,u,kind in fields},
                       "output_domain":domain,"links":links,"assumptions":assumption,"sources":sources(references),
                       "input_evidence":evidence or "Unspecified","original_inputs":original,"input_basis":origin})
        with st.expander("Show calculation"):
            st.code(equation, language=None)
            st.dataframe([{"Input":label, "Entered":original[label]["value"], "Entered unit":original[label]["unit"],
                           "Formula value":entries[label], "Formula unit":u} for label,u,_ in fields], hide_index=True)
            st.write(f"Result = {answer:.8g} {unit}")
            st.caption(assumption)
        with st.expander("Compare and graph"):
            bounds = st.columns(3)
            limits = [column.text_input(f"{label} [{unit}]", key=f"{card}_{label}", max_chars=80)
                      for column,label in zip(bounds,("Lower design limit","Upper design limit","Your answer"))]
            try:
                lower, upper, own = [Decimal(value) if value.strip() else None for value in limits]
                if any(v is not None and not v.is_finite() for v in (lower,upper,own)):
                    raise ValueError("Enter finite comparison values.")
                if lower is not None and upper is not None and lower>upper:
                    raise ValueError("Lower limit exceeds upper limit.")
                if lower is not None or upper is not None:
                    inside = (lower is None or lower<=answer) and (upper is None or answer<=upper)
                    st.write("Within your limits." if inside else "Outside your limits.")
                    export[-1]["design_limits"] = {"lower":str(lower) if lower is not None else None,
                        "upper":str(upper) if upper is not None else None,"within":inside}
                if own is not None:
                    st.write(f"Difference from your answer: {answer-own:.8g} {unit}")
                    relative = 100 * (answer-own) / own if own else None
                    if relative is not None:
                        st.caption(f"Relative difference: {relative:+.3f}% of the entered answer.")
                    else:
                        st.caption("Relative difference is undefined for an entered answer of zero.")
                    export[-1]["comparison"] = {"reference_value":str(own), "unit":unit, "difference":str(answer-own),
                                                "relative_difference_percent":str(relative) if relative is not None else None}
            except (InvalidOperation, ValueError, ArithmeticError):
                st.warning("Enter finite numeric comparison values and ordered limits.")
            label, input_unit, kind = st.selectbox("Vary one input", fields, key=f"{card}_sweep", format_func=lambda f:f[0])
            start_col, end_col = st.columns(2)
            start = start_col.text_input(f"Sweep from [{input_unit}]",key=f"{card}_{label}_from",max_chars=80)
            end = end_col.text_input(f"Sweep to [{input_unit}]",key=f"{card}_{label}_to",max_chars=80)
            if start.strip() and end.strip():
                try:
                    lo = read_field(start,label,kind)
                    hi = read_field(end,label,kind)
                    if hi <= lo:
                        raise ValueError("Sweep end must be greater than start.")
                    samples = []
                    for i in range(25):
                        x = lo+(hi-lo)*i/24
                        if kind == "count":
                            x = x.to_integral_value()
                        x = +x.quantize(Decimal(1).scaleb(x.adjusted()-18)) if x and kind != "count" else x
                        try:
                            y = calc.solve_check(choice,{**entries,label:str(x)},[*links, *converted])
                        except ValueError:
                            continue
                        samples.append((float(x),float(y)))
                    if samples:
                        frame = pd.DataFrame(samples,columns=[f"{label} ({input_unit})",f"{choice} ({unit})"]).drop_duplicates()
                        plot_lines(frame.set_index(frame.columns[0]))
                        st.caption("Sensitivity sweep with all other inputs fixed. Invalid points are omitted.")
                        export[-1]["sensitivity"] = {"input":label,"input_unit":input_unit,"output_unit":unit,
                                                     "samples":[{"input":x,"result":y} for x,y in samples]}
                    else:
                        st.info("No valid sample points in this sweep.")
                except (ValueError,ArithmeticError) as error:
                    st.warning(str(error))
        next_calculations = sorted({target for (target, _), upstream in calc.LINKS.items() if choice in upstream})
        if next_calculations:
            with st.expander("Use this result next"):
                st.caption("Add a calculation, then select this card in its source menu.")
                for target in next_calculations:
                    st.button(target, key=f"next_{card}_{target}", on_click=add_card, args=(target,),
                              disabled=len(state.cards) >= MAX_CARDS)

if export:
    with st.container(border=True, key="calculation_flow"):
        st.subheader("Export results")
        st.download_button("Download JSON", json.dumps({"version":calc.VERSION,"use_notice":USE_NOTICE,"calculations":export},indent=2,
            ensure_ascii=False,allow_nan=False), "axlemetry-calculations.json", "application/json", on_click="ignore")
        edges = []
        for item in export:
            pairs = dict(item.get("links", {}))
            if item.get("power_link"):
                pairs["Power"] = item["power_link"]
            for field, source in pairs.items():
                edges.append((source, item["card"], field))
        if edges:
            st.caption("Calculation flow")
            nodes = {item["card"]:item["calculation"] for item in export}
            graph = ['digraph { rankdir=LR; bgcolor="transparent"; node [shape=box style="rounded,filled" fillcolor="#edf4ff" color="#96afe0" fontcolor="#171c26"]; edge [color="#1761d5" fontcolor="#31445f"];']
            graph.extend(f'n{n} [label="{n:02d} · {label}"];' for n,label in nodes.items())
            graph.extend(f'n{source} -> n{target} [label="{field}"];' for source,target,field in edges)
            graph_text = "\n".join([*graph,"}"])
            if dark_mode:
                graph_text = graph_text.replace("#edf4ff", "#17232c").replace("#171c26", "#e8eff8").replace("#31445f", "#c1d6f6")
            st.graphviz_chart(graph_text)

st.html("""
<footer class="ax-footer">
  <span>Axlemetry</span>
  <a class="ax-signature" href="https://www.linkedin.com/in/parthdhage/" target="_blank"
     rel="noopener noreferrer" aria-label="Thorfin on LinkedIn (opens in a new tab)">Thorfin</a>
</footer>
""")


