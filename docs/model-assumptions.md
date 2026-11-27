# Axlemetry model assumptions

Axlemetry checks equations for general vehicle design. The workspace takes operating data from the user. Evidence determines which inputs and limits apply to the selected vehicle.

## What the vehicle research supports

- Ayyakkannu et al., SAE 2023-01-5166, §2.1, break tractive effort into rolling, aerodynamic and grade loads. They use 0.05 for dry sand as an input in their example and subsequently examine a CVT-based drivetrain. Axlemetry adopts the force terms and exposes the coefficient as an input. The fixed-gear card applies at a stated ratio. [Author-uploaded SAE paper on ResearchGate](https://www.researchgate.net/publication/384051352_Computer_Aided_Engineering_Analysis_of_Four-Wheel_Drive_Mechanical_Powertrain_of_an_Electric_All-Terrain_Vehicle_e-ATV)
- Dhawade and Dhage describe an eBAJA simulation with SOC-dependent open-circuit voltage, terminal resistance, polarization and module-level instrumentation. Their ResearchGate entry gives simulation results in the abstract. Axlemetry uses the model structure as context. [ResearchGate abstract](https://www.researchgate.net/publication/407573326_Hierarchical_Battery_Pack_Integration_and_Parametric_Analysis_for_eBAJA_Electric_All-Terrain_Vehicle_Powertrain_Simulation_in_MATLABSimulink)
- Simpson et al. compare constant rolling resistance against models with tire pressure and speed dependence. This supports using a scalar Crr for one evidenced operating condition and varying it explicitly for sensitivity. For another terrain or tire, obtain applicable data. [Primary study, §§2.2–2.3](https://www.mdpi.com/2032-6653/13/8/132)
- The battery study uses an open-circuit-voltage source plus resistance and shows experimentally that both can vary with charge state. A first-order model adds a polarization branch. Axlemetry's battery card uses the simpler series-resistance model so the charge, voltage sag and current relationships are visible from the supplied table. [Battery charge and energy study, §2.3](https://www.mdpi.com/1996-1073/15/21/7902) · [PyBaMM Thévenin model](https://docs.pybamm.org/en/latest/source/api/models/equivalent_circuit/thevenin.html)

## Assumptions by calculation

| Calculation | Why the assumption is used | What can change and what to enter |
| --- | --- | --- |
| DC power and required voltage/current | Power is the product of contemporaneous terminal values. The inverse solves for one operand at a given operating point. | Enter measured or required values at the same boundary. Use loaded voltage and a component's current envelope to assess feasibility. |
| Energy required | Multiplying by duration integrates a constant load or a representative time-average. | Variable power needs a power history or a defensible average. |
| Mass change / remaining allowance | The result is the difference of two masses for the same inventory boundary. | State whether the driver, fluids and battery are included. Enter a target or cap appropriate to the vehicle. |
| Maximum mass for a given acceleration | Newton's law gives an inverse when the opposing force is independently known. | Grade and rolling forces often depend on mass. For those cases evaluate the road-force card across a mass sweep. |
| Road force | Resolve weight parallel and normal to the incline. The scalar rolling model needs normal load. Quadratic drag assumes still air and a matching Cd and area. | Enter forward speed, percent grade, acceleration, total running mass and evidence-matched Crr. Speed, grade and surface can change along a mission. Sweep a selected input for a local comparison. |
| Wheel torque, motor torque and wheel speed | Effective radius converts force to torque. Fixed gear ratio sets the rotational speed ratio. Point efficiency accounts for motoring losses. | Use loaded tire radius and efficiency at the same torque and speed. Tire slip, gear changes and motor torque/speed availability require additional data. |
| Shaft and battery power | Multiply motor torque by angular speed at the same point. Divide mechanical output by each stage efficiency to estimate propulsion input, then add auxiliary power at the pack boundary. | Use efficiency data at the same torque, speed, voltage and temperature. As operating conditions vary, use updated inputs or efficiency maps. |
| Pack nominal voltage and capacity | Matched series cells add voltage. Matched parallel cells add charge capacity. | Enter rated cell values at stated conditions. Real pack capability depends on cell variation, sag and operating limits. |
| Nominal pack energy | Multiplying nominal voltage by rated charge yields a rating estimate. | For delivered energy use time-integrated terminal power and a stated cutoff. |
| Wiring voltage drop | A uniform conductor uses geometry and resistivity at a specified temperature, with contact resistance in series. | Use the complete current loop. Current and temperature can change. Ampacity depends on installation and thermal evidence. |
| Battery discharge timeline | Integrate current to update SOC and integrate terminal power to update delivered energy. Interpolate pack OCV and resistance within the supplied SOC curve. | Supply a pack-level curve, effective capacity, initial SOC, cutoff, current limit, duration and time step. Inspect the plotted variables. Halve the time step and check sensitivity, especially near cutoff. |

## Electric vehicle acceleration

The acceleration card uses a motor torque curve beginning at zero rpm and gear ratios supplied in decreasing order. It calculates motor rpm from rolling speed and overall ratio, interpolates torque, and limits transmitted force by the entered tire coefficient and driven-axle normal-load fraction. An ideal traction controller reduces applied torque when requested force exceeds grip. The trace shows both requested and applied torque. Road loads use physical vehicle and driver mass. Additional equivalent rotating mass affects only inertial acceleration.

The integrator holds acceleration over each time interval, updates speed with a forward Euler step, and integrates distance using the average of the start/end speeds. It clips an interval at a gear's rpm boundary before making an instantaneous upshift. In the final gear it stops at the supplied maximum motor rpm. It preserves the previous successful run for a chart comparison. Changes in motor temperature, battery voltage, shifting delay, clutch behavior, dynamic axle transfer and tire slip need additional models. The torque curve must already describe the relevant operating conditions.

Analytical checks cover constant force, constant acceleration and distance, rotating equivalent mass, grip limitation, rpm boundaries and gear changes. These checks establish numerical behavior for stated assumptions. Field acceleration accuracy remains unvalidated. [Vehicle dynamics equations](https://www.mathworks.com/help/sdl/ref/vehiclebody.html)

## What students should see in the battery trace

The C-rate is current divided by the entered Ah capacity. For an ideal 800 W terminal load, falling from 50 V to 40 V raises current from 16 A to 20 A, or 2 C to 2.5 C on an 8 Ah basis. At fixed current C-rate stays constant. A fixed resistance draws less current as its terminal voltage falls. The capability to sustain a load also depends on the actual battery and controller limits.

The battery card displays SOC, OCV, terminal voltage, internal resistance, current, C-rate, power and delivered energy over time. Its synthetic example illustrates model behavior. A vehicle prediction needs measured or manufacturer-supported parameters matched to temperature, age and load, plus independent validation. Pack imbalance, polarization, temperature dynamics and regeneration need additional models and inputs.

