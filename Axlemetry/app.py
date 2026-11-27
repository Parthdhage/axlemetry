"""Axlemetry calculation workspace."""
import json
from base64 import b64encode
from decimal import Decimal, InvalidOperation
from pathlib import Path

import pandas as pd
import streamlit as st

import calculations as calc
from guardrails import read_field

st.set_page_config(page_title="Axlemetry", layout="wide")
UI = Path(__file__).resolve().parent / "ui"
CHART_BLUE = "#1761d5"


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


st.html(dashboard_style((UI / "dashboard.css").read_text(encoding="utf-8")))
st.html("""
<div class="ax-hero">
  <div class="ax-wordmark">
    <h1>Axlemetry</h1>
    <p>Check a vehicle calculation. Link results and explore what changes.</p>
    <div class="ax-stripe" aria-hidden="true"><i></i><i></i><i></i></div>
  </div>
  <div class="ax-dial" aria-hidden="true"><div class="ax-needle"></div></div>
</div>
""")

BATTERY = "Battery discharge over time"
OPTIONS = [*calc.CHECKERS, BATTERY]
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
        entries[label] = value
    state[f"{card}_submitted"] = entries
    state[f"{card}_evidence"] = "Synthetic classroom example."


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
with st.container(key="calculation_toolbar"):
    pick, add, demo = st.columns([4, 2, 2], vertical_alignment="bottom")
    with pick:
        selection = st.selectbox("Add another calculation", OPTIONS, index=None, placeholder="Search calculations")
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
        st.line_chart(data[shown], color=CHART_BLUE, y_label=shown)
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
            else:
                st.button("Use example", key=f"example_{card}", on_click=fill_example, args=(card, choice),
                          help="Run this card using synthetic values. This replaces its inputs and links.")
            if st.button("Remove", key=f"remove_{card}"):
                state.cards.remove((card,choice))
                st.rerun()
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
        entries, links = {}, {}
        columns = st.columns(min(3, len(fields)))
        for position,(label,input_unit,kind) in enumerate(fields):
            with columns[position % len(columns)]:
                eligible = calc.LINKS.get((choice,label), ())
                upstream = link_source(card, f"link_{card}_{label}", f"Source for {label}", eligible, "Enter a value")
                if upstream is None:
                    placeholder = {"Terminal voltage":"e.g. 50", "Discharge current":"e.g. 16"}.get(label)
                    entries[label] = st.text_input(f"{label} [{input_unit}]", key=f"{card}_{label}", max_chars=80,
                        placeholder=placeholder, help=f"Input domain: {DOMAINS[kind]}. {assumption}")
                else:
                    links[label] = upstream
                    entries[label] = str(completed[upstream][1]) if upstream in completed else ""
                    st.caption(f"{upstream:02d} → {card:02d} · " + (f"{entries[label]} {input_unit}" if entries[label] else "Awaiting result"))
        answer = None
        ready = all(x.strip() for x in entries.values())
        if calculation_requested(card, {**entries, **links}, ready):
            try:
                answer = calc.solve_check(choice, entries, links)
                completed[card] = (choice,answer,unit)
                st.metric("Calculated result", f"{answer:.8g} {unit}", help=f"{equation}. {assumption}")
                st.caption(" · ".join(f"{label} = {entries[label]} {u}" for label,u,_ in fields))
            except (ValueError, ArithmeticError) as error:
                st.warning(str(error))
        elif not ready:
            st.caption("Fill in the missing values, then select Calculate.")
        with st.expander("Assumptions and sources"):
            st.write(assumption)
            show_sources(references)
            evidence = st.text_input("Input source or operating conditions", key=f"{card}_evidence",
                                     help="For example, identify the tire, terrain and pressure associated with a rolling coefficient.")
        if answer is None:
            continue
        export.append({"card":card,"calculation":choice,"value":str(answer),"unit":unit,"equation":equation,
                       "inputs":{label:{"value":entries[label],"unit":u,"domain":DOMAINS[kind]} for label,u,kind in fields},
                       "output_domain":domain,"links":links,"assumptions":assumption,"sources":sources(references),
                       "input_evidence":evidence or "Unspecified"})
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
                            y = calc.solve_check(choice,{**entries,label:str(x)},links)
                        except ValueError:
                            continue
                        samples.append((float(x),float(y)))
                    if samples:
                        frame = pd.DataFrame(samples,columns=[f"{label} ({input_unit})",f"{choice} ({unit})"]).drop_duplicates()
                        st.line_chart(frame.set_index(frame.columns[0]), color=CHART_BLUE)
                        st.caption("Sensitivity sweep with all other inputs fixed. Invalid points are omitted.")
                        export[-1]["sensitivity"] = {"input":label,"input_unit":input_unit,"output_unit":unit,
                                                     "samples":[{"input":x,"result":y} for x,y in samples]}
                    else:
                        st.info("No valid sample points in this sweep.")
                except (ValueError,ArithmeticError) as error:
                    st.warning(str(error))

if export:
    with st.container(border=True, key="calculation_flow"):
        st.subheader("Export results")
        st.download_button("Download JSON", json.dumps({"version":calc.VERSION,"calculations":export},indent=2,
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
            st.graphviz_chart("\n".join([*graph,"}"]))

st.html("""
<footer class="ax-footer">
  <span>Axlemetry</span>
  <a class="ax-signature" href="https://www.linkedin.com/in/parthdhage/" target="_blank"
     rel="noopener noreferrer" aria-label="Thorfin on LinkedIn (opens in a new tab)">Thorfin · LinkedIn</a>
</footer>
""")


