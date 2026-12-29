# Axlemetry

A vehicle engineering calculator for students and motorsport teams.

Check electrical power, battery sizing, road loads, gearing, torque and wiring losses. Link calculations, explore how an input affects the result, and download the calculation record as JSON.

## Features

- 18 calculators with formulas, units, assumptions and source references
- Worked examples for every calculation
- Linked results and sensitivity graphs
- Battery discharge traces for constant power, current and resistance
- Design limits and comparison with a hand-calculated answer
- Switchable light and dark themes with responsive controls
- Calculator categories, selectable input units and a table of calculation steps
- Input provenance and related-calculator shortcuts

## About

Axlemetry was created by Thorfin to help students understand the vehicle consequences of the values they enter. The About panel contains the engineering references and current model limitations.


## Acceleration over time

Select **Vehicle** and add **Vehicle acceleration over time**. **Use example** runs a synthetic electric drivetrain from rest. Supply a zero-rpm motor torque point for launch and increasing rpm points, decreasing gear ratios, final drive, physical mass, optional equivalent rotating mass, road conditions and tire grip. Enter the parameter source beside the curve.

The simulator limits wheel force by the declared driven-axle grip, integrates speed and distance and changes gear at the supplied maximum motor rpm. The chart can display speed, acceleration, distance, gear, motor quantities or road loads. Change an input and select Calculate to compare with the previous successful run. JSON includes both traces. Halve the time step to assess numerical sensitivity.

The model uses instantaneous shifts and fixed driven-axle load fraction. The example is a teaching case. Vehicle-specific acceleration needs independent measurements for validation. [Vehicle dynamics reference](https://www.mathworks.com/help/sdl/ref/vehiclebody.html)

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

## Working with units and evidence

Browse Electrical, Battery, Drivetrain or Vehicle to narrow the calculator list. Open **Input units** before entering values to choose units such as mA, kW, minutes, km/h, inches or efficiency percent. Linked results use the formula's own units.

After calculating, **Show calculation** lists each original value alongside its normalized value. **Assumptions and sources** records the input basis and evidence. **Compare and graph** can compare your result with a measured reference or your own answer and show the relative difference. A zero reference displays the absolute difference.

Open **Use this result next** for compatible follow-up calculations. The added card's source menu connects it to the earlier result.

## Validation and current limitations

The committed test suite checks all 18 scalar calculators against reference answers and covers input domains, conversion, battery behavior and acceleration. Run `python -m unittest discover -s tests -v` after installing requirements. Two shaft-power comparisons agreed with published gearmotor data within the selected tolerance.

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

Select **Deploy**. The root `requirements.txt` lists the five direct Python dependencies with the versions used for verification. The listed packages install their own supporting dependencies. The application runs with the supplied theme and bundled fonts.

Each visitor has a separate browser session. Download JSON to retain completed calculations before ending the session.

### Search visibility

Set the deployed app to Public and keep a stable subdomain. The app uses a descriptive browser title and native Streamlit text describing the calculator topics. Add the deployed address to the repository's About website field and link to it in public project posts. Streamlit describes weekly indexing for public apps. Search-engine inclusion and ranking depend on the search provider. Check discovery by searching for `site:your-app.streamlit.app`. [Streamlit indexing guidance](https://docs.streamlit.io/deploy/streamlit-community-cloud/share-your-app/indexability)

[Streamlit Community Cloud dependency documentation](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies)

### Container deployment

For a container:

```sh
docker build -t axlemetry:0.5.1-rc1 .
docker run --rm -p 127.0.0.1:8501:8501 axlemetry:0.5.1-rc1
```

The container listens on port 8501 and provides a health endpoint at `/_stcore/health`. Configure HTTPS and WebSocket forwarding on the hosting platform.

## Project layout

- `calculations.py` contains formulas and the battery simulator.
- `guardrails.py` contains input domains and scoped component and event checks.
- `app.py` provides the calculation interface.
- `ui/` contains styles, bundled fonts and their licenses.
- `docs/` contains assumptions and reproducible hardware comparisons.

## Maintenance explanation

The previously missing .streamlit/config.toml is now tracked, so the Docker COPY and deployment instructions refer to a real file. The development container uses Python 3.13 and keeps Streamlit's normal CORS/XSRF protections enabled. The numerical tests are committed instead of described only in prose. These are software checks; they do not turn the exploratory battery model into a validated pack-design tool. See [change notes](docs/CHANGES.md).

For the existing narrowly scoped rulebook and controller predicates, see [guardrail scope and testing](docs/rulebook-guardrails.md). Software tests are not physical or competition certification.
