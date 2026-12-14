"""Rig-floor kill simulator on the baseline well (example_well.py).

Runs the Wait and Weight kill on the forecast choke, then shows what happens if
the crew holds SICP on the choke all the way instead of letting it fall as the
kill mud comes up the annulus.

Run with:  python examples/example_simulator.py
"""

from example_well import WELL

from killsheet.kill_sheet import WAIT_AND_WEIGHT
from killsheet.simulator import WellKillSimulator


def run_example():
    sim = WellKillSimulator(WELL, method=WAIT_AND_WEIGHT)
    print("RIG-FLOOR KILL SIMULATION - choke held on the forecast")
    last = 0
    for point in sim.points:
        if point["strokes"] > last:
            print(sim.render_dashboard(sim.step(point["strokes"] - last)))
            last = point["strokes"]

    held = WellKillSimulator(WELL, method=WAIT_AND_WEIGHT)
    sicp_plus_sf = WELL["sicp_psi"] + WELL["safety_margin_psi"]
    print(f"\nSAME KILL - choke held at SICP + SF ({sicp_plus_sf} psi) the whole way")
    print(held.render_dashboard(held.step(held.total_strokes, choke_psi=sicp_plus_sf)))


if __name__ == "__main__":
    run_example()
