# Axlemetry

A vehicle engineering calculator for students and motorsport teams.

Check electrical power, battery sizing, road loads, gearing, torque and wiring losses. Link calculations, explore how an input affects the result, and download the calculation record as JSON.

## Features

- 18 calculators with formulas, units, assumptions and source references
- Worked examples for every calculation
- Linked results and sensitivity graphs
- Battery discharge traces for constant power, current and resistance
- Design limits and comparison with a hand-calculated answer
- Responsive interface with bundled fonts and a Thorfin LinkedIn credit

## Run locally

Use Python 3.13.

```sh
python -m venv .venv
```

On Windows:

```powershell
.venv\Scripts\python -m pip install -r requirements.txt
run.cmd
```

On macOS or Linux:

```sh
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py
```

Open the local URL printed by Streamlit. Enter voltage and current, then select **Calculate**. **Use example** fills and runs the sample for that card. Add **Energy required** to link a power result and calculate consumption over a stated duration.

## Export

**Download JSON** includes completed calculations, inputs, equations, assumptions, sources, links and plotted data. Browser sessions keep their own open calculations. Download the record before closing the session.

## Validation and current limitations

All 18 scalar calculators passed their reference checks. Two shaft-power comparisons agreed with published gearmotor data within the selected tolerance.

The battery model passed 15 of 22 comparisons with published cell-energy measurements. Seven points exceeded the project tolerance. Battery prediction improvements are planned for the next version. Use the present discharge model for exploratory calculations with the stated assumptions.

[Validation report](docs/hardware-validation.md) · [Hardware comparison](docs/hardware-results.csv) · [Model assumptions and references](docs/model-assumptions.md)

Reproduce the hardware comparisons with:

```sh
python docs/check_hardware.py
```

## Deployment

### Streamlit Community Cloud

Upload the contents of this project to the root of your GitHub repository, including the hidden `.streamlit` folder and `ui/fonts`.

In Community Cloud, select **Create app**, connect the repository and choose:

- Branch `main`
- Main file path `app.py`
- Python version `3.13` in Advanced settings

Select **Deploy**. The root `requirements.txt` lists the four direct Python dependencies with the versions used for verification. Streamlit and Pint install their own supporting packages. The application runs with the supplied theme and bundled fonts.

Each visitor has a separate browser session. Download JSON to retain completed calculations before ending the session.

[Streamlit Community Cloud dependency documentation](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies)

### Container deployment

For a container:

```sh
docker build -t axlemetry:0.3.1-rc1 .
docker run --rm -p 127.0.0.1:8501:8501 axlemetry:0.3.1-rc1
```

The container listens on port 8501 and provides a health endpoint at `/_stcore/health`. Configure HTTPS and WebSocket forwarding on the hosting platform.

## Project layout

- `calculations.py` contains formulas and the battery simulator.
- `guardrails.py` contains input domains and scoped component and event checks.
- `app.py` provides the calculation interface.
- `ui/` contains styles, bundled fonts and their licenses.
- `docs/` contains assumptions and reproducible hardware comparisons.

[Thorfin · LinkedIn](https://www.linkedin.com/in/parthdhage/)
