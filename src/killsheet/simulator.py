"""Rig-floor kill simulator: pump strokes, set the choke, see what the well does.

The simulator runs on the kill sheet itself (kill_sheet.py) - it calculates no
targets of its own:

  - Target drill pipe and expected casing pressure come from the kill plot forecast
    for the sheet's method: Driller's (two circulations, shut in between) or Wait
    and Weight (step-down by the depth of the kill mud, every crossover and key point).
    The single-bubble gas model behind the plot is checked against
    tests/reference_model.py.
  - Bottomhole pressure: the forecast casing pressure is the choke that keeps BHP at
    Pf + SF. Every psi the crew holds above or below it moves BHP by the same psi:
        BHP = Pf + SF + (choke - expected casing)
    Holding the forecast keeps the well balanced, including letting the choke fall
    as the kill mud comes up the annulus.
  - Shoe pressure = choke + the mud column above the shoe, with the kill mud front
    tracked through the annulus sections by strokes (original mud above the front,
    kill mud below it). Gas above the shoe is ignored, which overstates the shoe
    pressure (the safe side). The limit is the fracture pressure at the shoe from MAMW.

Needs a Driller's or Wait and Weight sheet with a pit gain (the kill plot needs it)
and a casing forecast (not a horizontal well, where the plot shows drill pipe only).
"""

from typing import Any, Dict, List, Optional

from killsheet.kill_plot import mud_gradient
from killsheet.kill_sheet import DRILLERS, kill_sheet
from killsheet.rounding import round_to_tenth, round_to_whole_number


def _interpolate(points, strokes, field):
    """Value of `field` at `strokes`, straight line between forecast points.

    Points at the same stroke count are events (start-up, shut-in); the last one
    applies from that stroke on.
    """
    before = [p for p in points if p["strokes"] <= strokes]
    after = [p for p in points if p["strokes"] > strokes]
    if not before:
        return points[0][field]
    low = before[-1]
    if not after or low["strokes"] == strokes:
        return low[field]
    high = after[0]
    share = (strokes - low["strokes"]) / (high["strokes"] - low["strokes"])
    return round_to_whole_number(low[field] + share * (high[field] - low[field]))


class WellKillSimulator:
    """Step through a kill: strokes pumped, choke held, and the pressures that follow."""

    def __init__(self, well: Dict[str, Any], method: Optional[str] = None):
        """well: the inputs of kill_sheet() (an example file's WELL). method overrides its method."""
        inputs = dict(well, method=method) if method else dict(well)
        self.sheet = kill_sheet(**inputs)
        plot = self.sheet["plot"]
        if "unavailable" in plot:
            raise ValueError("The simulator needs the kill plot: give the pit gain (pit_gain_bbl).")
        if not plot["casing_forecast_valid"]:
            raise ValueError("No casing forecast for this well (horizontal): the simulator can't "
                             "work out BHP from the choke.")
        self.method = self.sheet["method"]
        self.points: List[Dict[str, Any]] = plot["points"]
        self.total_strokes = self.points[-1]["strokes"]
        sf = self.sheet["safety_margin_psi"]
        bit_tvd, omw = inputs["bit_tvd_ft"], inputs["original_mud_weight_ppg"]
        self.formation_pressure_psi = round_to_whole_number(inputs["sidpp_psi"] + 0.052 * omw * bit_tvd)
        self.bhp_target_psi = self.formation_pressure_psi + sf
        self.fracture_at_shoe_psi = plot["fracture_at_shoe_psi"]
        self.shoe_tvd_ft = inputs["shoe_tvd_ft"]
        self.omw_gradient = mud_gradient(omw)
        self.kmw_gradient = mud_gradient(self.sheet["kill_mud_weight_ppg"])
        self.pump_output = inputs["pump_output_bbl_per_stk"]
        self.to_bit = self.sheet["surface_to_bit_strokes"]
        # Driller's: the kill mud is pumped in the 2nd circulation, after one bottoms up.
        self.kill_mud_start = self.sheet["bit_to_surface_strokes"] if self.method == DRILLERS else 0

        self.cumulative_strokes = 0
        self.choke_psi: Optional[float] = None     # None: follow the forecast
        self.history: List[Dict[str, Any]] = []

    # --- the forecast ---------------------------------------------------------------
    def target_drill_pipe_pressure(self, strokes: int) -> int:
        """Drill pipe pressure to hold at this stroke count (from the kill plot)."""
        return int(_interpolate(self.points, strokes, "drill_pipe_psi"))

    def expected_casing_pressure(self, strokes: int) -> int:
        """Casing (choke) pressure that keeps BHP at Pf + SF at this stroke count."""
        return int(_interpolate(self.points, strokes, "casing_psi"))

    # --- where the kill mud is ------------------------------------------------------
    def _kill_mud_strokes(self, strokes):
        return max(0, strokes - self.kill_mud_start)

    def kill_mud_front_tvd_ft(self, strokes: int) -> Optional[float]:
        """TVD of the kill mud front in the annulus (None while it is still in the string)."""
        in_annulus = self._kill_mud_strokes(strokes) - self.to_bit
        if in_annulus <= 0:
            return None
        rows = self.sheet["annulus_depths"]              # bit up, strokes from the bit
        for low, high in zip(rows, rows[1:]):
            if in_annulus <= high["strokes"]:
                span = high["strokes"] - low["strokes"]
                share = (in_annulus - low["strokes"]) / span if span else 1.0
                return float(low["tvd_ft"] + share * (high["tvd_ft"] - low["tvd_ft"]))
        return 0.0

    def _shoe_column_psi(self, front_tvd):
        """Hydrostatic of the mud above the shoe: original mud above the front, kill mud below."""
        if front_tvd is None or front_tvd >= self.shoe_tvd_ft:
            return self.omw_gradient * self.shoe_tvd_ft
        return self.kmw_gradient * (self.shoe_tvd_ft - front_tvd) + self.omw_gradient * front_tvd

    def _stages(self, strokes, front_tvd):
        if self.method == DRILLERS and strokes < self.kill_mud_start:
            return "1st circulation: original mud", "Circulating the influx out (bottoms up)"
        kill = self._kill_mud_strokes(strokes)
        prefix = "2nd circulation: " if self.method == DRILLERS else ""
        if kill < self.to_bit:
            string = f"{prefix}kill mud in the string ({kill * 100 // self.to_bit}%)"
            return string, "Original mud" if self.method == DRILLERS else "Original mud and the influx"
        if front_tvd is None:
            return f"{prefix}kill mud at the bit", "Kill mud entering the annulus"
        where = "below the shoe" if front_tvd >= self.shoe_tvd_ft else "above the shoe"
        if front_tvd <= 0:
            return f"{prefix}string full of kill mud", "Kill mud to surface"
        return f"{prefix}string full of kill mud", f"Kill mud front {where}, {front_tvd:,.0f} ft TVD"

    # --- one step -------------------------------------------------------------------
    def step(self, delta_strokes: int, choke_psi: Optional[float] = None) -> Dict[str, Any]:
        """Pump delta_strokes. choke_psi: the casing pressure the crew holds (default: the forecast)."""
        if delta_strokes < 0:
            raise ValueError("Strokes pumped cannot be negative.")
        self.cumulative_strokes += delta_strokes
        if choke_psi is not None:
            self.choke_psi = max(0.0, float(choke_psi))
        s = self.cumulative_strokes
        expected = self.expected_casing_pressure(s)
        choke = expected if self.choke_psi is None else self.choke_psi
        front = self.kill_mud_front_tvd_ft(s)
        column = self._shoe_column_psi(front)
        shoe = round_to_whole_number(choke + column)
        if front is None or front >= self.shoe_tvd_ft:
            maasp_now = self.sheet["maasp_original_psi"]
        elif front <= 0:
            maasp_now = self.sheet["maasp_after_kill_psi"]
        else:                                     # kill mud part way up above the shoe
            maasp_now = int(self.fracture_at_shoe_psi - round_to_whole_number(column))
        bhp = round_to_whole_number(self.bhp_target_psi + (choke - expected))
        string_stage, annulus_stage = self._stages(s, front)
        record = {
            "strokes": s,
            "bbl_pumped": round_to_tenth(s * self.pump_output),
            "drill_pipe_stage": string_stage,
            "annulus_stage": annulus_stage,
            "target_dpp_psi": self.target_drill_pipe_pressure(s),
            "expected_casing_psi": expected,
            "choke_psi": round_to_whole_number(choke),
            "shoe_pressure_psi": shoe,
            "maasp_psi": maasp_now,
            "shoe_margin_psi": self.fracture_at_shoe_psi - shoe,
            "bhp_psi": bhp,
            "bhp_target_psi": self.bhp_target_psi,
            "is_underbalanced": bhp < self.formation_pressure_psi,
            "is_shoe_fractured": shoe >= self.fracture_at_shoe_psi,
        }
        self.history.append(record)
        return record

    def render_dashboard(self, latest: Dict[str, Any]) -> str:
        """ASCII rig floor panel for one step."""
        lines = [
            "=" * 72,
            f" WELL KILL RIG CONSOLE  |  {self.sheet['title']}  |  {self.method}",
            "=" * 72,
            f" Pumped:            {latest['strokes']:,} of {self.total_strokes:,} stk  ({latest['bbl_pumped']:.1f} bbl)",
            f" Drill string:      {latest['drill_pipe_stage']}",
            f" Annulus:           {latest['annulus_stage']}",
            "-" * 72,
            f" Drill pipe target: {latest['target_dpp_psi']:,} psi",
            f" Choke:             {latest['choke_psi']:,} psi  (forecast {latest['expected_casing_psi']:,} psi)",
            f" Casing shoe:       {latest['shoe_pressure_psi']:,} psi  (fracture {self.fracture_at_shoe_psi:,} psi,"
            f" margin {latest['shoe_margin_psi']:,} psi; MAASP now {latest['maasp_psi']:,} psi)",
            f" Bottom hole:       {latest['bhp_psi']:,} psi  (Pf {self.formation_pressure_psi:,} + SF ="
            f" {latest['bhp_target_psi']:,} psi)",
            "-" * 72,
        ]
        alerts = []
        if latest["is_shoe_fractured"]:
            alerts.append("[CRITICAL] Shoe pressure at or above fracture: losses likely.")
        if latest["is_underbalanced"]:
            alerts.append("[WARNING] UNDERBALANCED: BHP below formation pressure - the well is flowing.")
        elif latest["bhp_psi"] < latest["bhp_target_psi"]:
            alerts.append("[CAUTION] BHP below Pf + SF: choke is under the forecast.")
        if not alerts:
            alerts.append("[NORMAL] BHP at or above Pf + SF, shoe below fracture.")
        lines.extend(alerts)
        lines.append("=" * 72)
        return "\n".join(lines)
