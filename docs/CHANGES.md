# Changes and explanation

The Dockerfile copied .streamlit/config.toml, but that file was absent from Git. It is now tracked with a simple light theme, headless setting and disabled usage statistics. The development container matches the documented Python version and no longer turns off Streamlit's normal CORS/XSRF protections or installs an unpinned second Streamlit version.

The new standard-library unittest suite checks all 18 scalar calculations with small reference answers, invalid field domains, a linked 800 W to 400 Wh example, unit conversions, ideal constant-current/power/resistance agreement, circuit limits, constant-force acceleration, additional inertia, grip and gear changes. It prints the actual number of invalid cases exercised. That makes the software claims reproducible.

The hardware comparison still has seven failed battery cases. No new accuracy improvement is claimed. The release label in the report now matches calculations.py. Explain that passing an equation/reference test establishes software behavior for stated assumptions; comparing against independent measured data is a different validation step.

Demonstrate 50 V times 16 A = 800 W, link that into half an hour to get 400 Wh, run the tests, then show the hardware report's failed cases. The existing formulas and design remain intact. Maintenance used coding-assistant help; do not claim that the test additions independently validate a vehicle or battery pack.
