"""Rig-floor simulator: it must follow the kill sheet, not its own numbers (audit M4)."""

import sys
from pathlib import Path

import pytest

from killsheet.kill_sheet import DRILLERS, WAIT_AND_WEIGHT
from killsheet.simulator import WellKillSimulator

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "examples"))
from example_well import WELL  # noqa: E402

SHAPES = ("tapered_", "deviated_", "deviated_tapered_", "horizontal_", "horizontal_tapered_")
KILL_SHEET_EXAMPLES = (["example_well", "wait_and_weight_well"]
                       + [f"{shape}well" for shape in SHAPES]
                       + [f"wait_and_weight_{shape}well" for shape in SHAPES])


def _run(sim, choke=None):
    """Pump to every forecast point; return the records."""
    last, records = 0, []
    for point in sim.points:
        if point["strokes"] > last:
            records.append(sim.step(point["strokes"] - last, choke))
            last = point["strokes"]
    return records


def test_the_method_changes_the_kill():
    drillers = WellKillSimulator(WELL, method=DRILLERS)
    ww = WellKillSimulator(WELL, method=WAIT_AND_WEIGHT)
    # Driller's: ICP + SF held for the whole 1st circulation (one bottoms up, 4,557 stk)
    assert drillers.target_drill_pipe_pressure(1000) == 1450
    assert drillers.target_drill_pipe_pressure(4000) == 1450
    # W&W: the drill pipe is already stepping down at 1,000 stk
    assert ww.target_drill_pipe_pressure(1000) < 1450
    # Driller's pumps two circulations: bottoms up + surface to bit + bottoms up
    assert drillers.total_strokes == 4557 + 1627 + 4557
    assert ww.total_strokes == 1627 + 4557


def test_targets_come_from_the_kill_plot():
    ww = WellKillSimulator(WELL, method=WAIT_AND_WEIGHT)
    for point in ww.points:
        if point["strokes"] > 0:
            assert ww.target_drill_pipe_pressure(point["strokes"]) == point["drill_pipe_psi"] or \
                point["strokes"] == ww.points[-1]["strokes"]
    # kill mud at the bit: FCP + SF (829 + 50 = 879 psi; the sheet's FCP is 829)
    assert ww.target_drill_pipe_pressure(1627) == ww.sheet["fcp_psi"] + 50


def test_following_the_forecast_keeps_bhp_at_pf_plus_sf():
    for method in (DRILLERS, WAIT_AND_WEIGHT):
        sim = WellKillSimulator(WELL, method=method)
        records = _run(sim)
        assert all(r["bhp_psi"] == sim.bhp_target_psi for r in records)
        assert not any(r["is_underbalanced"] for r in records)
    # Pf = SIDPP + 0.052 x OMW x TVD = 650 + 0.052 x 10.4 x 11,500 = 650 + 6,219.2 = 6,869
    assert sim.formation_pressure_psi == 6869
    assert sim.bhp_target_psi == 6869 + 50


def test_choke_error_moves_bhp_one_for_one():
    sim = WellKillSimulator(WELL, method=WAIT_AND_WEIGHT)
    expected = sim.expected_casing_pressure(3000)
    low = sim.step(3000, choke_psi=expected - 100)
    assert low["bhp_psi"] == sim.bhp_target_psi - 100
    # 100 psi under the forecast: below Pf + SF (50) -> underbalanced by 50 psi
    assert low["is_underbalanced"]


def test_holding_sicp_all_the_way_overbalances_and_loads_the_shoe():
    """The old simulator called this 'balanced'. Holding SICP + SF while kill mud comes up
    the annulus puts the kill mud hydrostatic on top: BHP rises and the shoe breaks down."""
    sim = WellKillSimulator(WELL, method=WAIT_AND_WEIGHT)
    end = sim.step(sim.total_strokes, choke_psi=WELL["sicp_psi"] + WELL["safety_margin_psi"])
    assert end["bhp_psi"] > sim.bhp_target_psi + 700
    assert end["is_shoe_fractured"]


def test_shoe_column_changes_gradually_as_kill_mud_passes_the_shoe():
    sim = WellKillSimulator(WELL, method=WAIT_AND_WEIGHT)
    records = _run(sim)
    maasps = [r["maasp_psi"] for r in records]
    # original-mud MAASP until the front reaches the shoe, kill-mud MAASP at the end,
    # and values in between while the front is above the shoe - not one jump
    assert maasps[0] == sim.sheet["maasp_original_psi"]
    assert maasps[-1] == sim.sheet["maasp_after_kill_psi"]
    between = {m for m in maasps if sim.sheet["maasp_after_kill_psi"] < m < sim.sheet["maasp_original_psi"]}
    assert len(between) > 10


def test_kill_mud_front_tvd():
    sim = WellKillSimulator(WELL, method=WAIT_AND_WEIGHT)
    assert sim.kill_mud_front_tvd_ft(1627) is None          # still at the bit
    # bit to shoe = 2,405 stk: the front is at the shoe (5,150 ft)
    assert sim.kill_mud_front_tvd_ft(1627 + 2405) == pytest.approx(5150, abs=1)
    assert sim.kill_mud_front_tvd_ft(1627 + 4557) == pytest.approx(0, abs=1)


@pytest.mark.parametrize("example", KILL_SHEET_EXAMPLES)
def test_every_example_well_holds_bhp_on_the_forecast(example):
    well = __import__(example).WELL
    sim = WellKillSimulator(well)
    records = _run(sim)
    assert all(r["bhp_psi"] == sim.bhp_target_psi for r in records)
    assert records[-1]["maasp_psi"] == sim.sheet["maasp_after_kill_psi"]


def test_needs_a_pit_gain_and_a_casing_forecast(monkeypatch):
    with pytest.raises(ValueError, match="pit gain"):
        WellKillSimulator(dict(WELL, pit_gain_bbl=None))
    import killsheet.simulator as simulator
    real = simulator.kill_sheet

    def no_casing_forecast(**inputs):
        sheet = real(**inputs)
        sheet["plot"]["casing_forecast_valid"] = False
        return sheet

    monkeypatch.setattr(simulator, "kill_sheet", no_casing_forecast)
    with pytest.raises(ValueError, match="casing forecast"):
        WellKillSimulator(WELL)


def test_dashboard():
    sim = WellKillSimulator(WELL)
    text = sim.render_dashboard(sim.step(0))
    assert "Driller's" in text and "[NORMAL]" in text
    text = sim.render_dashboard(sim.step(100, choke_psi=0))
    assert "UNDERBALANCED" in text
    with pytest.raises(ValueError):
        sim.step(-1)
