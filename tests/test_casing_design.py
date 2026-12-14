"""Unit tests for casing burst, tension-derated collapse, and well control integrity."""

import pytest

from killsheet.casing_design import (
    api_burst_pressure_psi,
    api_collapse_pressure,
    biaxial_yield_strength_derating,
    derated_collapse_pressure_psi,
    evaluate_casing_well_control_integrity,
    pipe_cross_section_sq_in,
    pipe_wall_thickness_in,
    tension_derated_collapse_psi,
    von_mises_stress_psi,
)


def test_dimensions():
    # 9-5/8" 40 lb/ft (ID = 8.835")
    t = pipe_wall_thickness_in(9.625, 8.835)
    assert t == pytest.approx(0.395, abs=1e-3)

    as_in2 = pipe_cross_section_sq_in(9.625, 8.835)
    assert 11.0 <= as_in2 <= 12.0


def test_api_burst():
    # 9-5/8" 40 lb/ft L-80 casing (Yp = 80,000 psi)
    # Barlow with 0.875: 0.875 * (2 * 80000 * 0.395 / 9.625) = 5745 psi
    p_burst = api_burst_pressure_psi(9.625, 8.835, 80_000, apply_wall_tolerance=True)
    assert 5600 <= p_burst <= 5900


def test_biaxial_collapse_derating():
    # L-80 steel (80,000 psi yield) under 20,000 psi axial tension (s = 0.25)
    # y_pa = [sqrt(1 - 0.75 * 0.25^2) - 0.5 * 0.25] * 80000 = [0.976 - 0.125] * 80000 = 68,095 psi
    y_pa = biaxial_yield_strength_derating(80_000, 20_000)
    assert 65_000 <= y_pa <= 70_000

    # Under zero tension -> y_pa == yp
    assert biaxial_yield_strength_derating(80_000, 0) == 80_000.0


def test_derated_collapse():
    # Nominal collapse = 3000 psi
    p_col_derated = derated_collapse_pressure_psi(
        nominal_collapse_psi=3000.0,
        yield_strength_psi=80_000.0,
        axial_tensile_load_lbf=200_000.0,
        cross_section_sq_in=11.45,
    )
    assert p_col_derated < 3000
    assert p_col_derated > 2000


def test_casing_well_control_evaluation():
    rep = evaluate_casing_well_control_integrity(
        od_in=9.625,
        id_in=8.835,
        casing_grade="L-80",
        nominal_collapse_psi=3090.0,
        hanging_weight_lbf=250_000.0,
        anticipated_surface_sicp_psi=1500.0,
        external_fluid_collapse_psi=2000.0,
    )
    assert rep["burst_integrity_ok"] is True
    assert rep["burst_safety_factor"] > 1.10
    assert rep["tension_derated_collapse_psi"] < 3090.0
    assert rep["casing_grade"] == "L-80"


# Published API collapse ratings (API rounds to the nearest 10 psi).
@pytest.mark.parametrize("od,t,yp,regime,published", [
    (9.625, 0.395, 80_000, "transition", 3090),   # 9-5/8" 40# L-80
    (9.625, 0.472, 80_000, "plastic", 4760),      # 9-5/8" 47# N-80
    (7.0, 0.362, 80_000, "plastic", 5410),        # 7" 26# N-80
    (5.5, 0.304, 80_000, "plastic", 6280),        # 5-1/2" 17# N-80
    (13.375, 0.380, 55_000, "transition", 1130),  # 13-3/8" 54.5# J-55
    (7.0, 0.408, 110_000, "plastic", 8530),       # 7" 29# P-110
    (20.0, 0.438, 55_000, "elastic", 520),        # 20" 94# K-55
])
def test_api_5c3_collapse_matches_published_ratings(od, t, yp, regime, published):
    p, got_regime = api_collapse_pressure(od, t, yp)
    assert got_regime == regime
    assert abs(p - published) <= 6


def test_tension_derating_reruns_5c3_with_derated_yield():
    # 9-5/8" 40# L-80 with 250,000 lbf: A = 11.454 in2, sigma = 21,827 psi, s = 0.2728
    # Y_pa = [sqrt(1 - 0.75 x 0.2728^2) - 0.5 x 0.2728] x 80,000 = 66,822 psi
    r = tension_derated_collapse_psi(9.625, 8.835, 80_000, 250_000)
    assert r["derated_yield_psi"] == pytest.approx(66_822, abs=2)
    assert r["regime"] == r["derated_regime"] == "transition"
    assert r["derated_collapse_psi"] == 2808
    # The old ratio method (3,090 x 66,822 / 80,000 = 2,581) over-derated by about 230 psi
    assert r["derated_collapse_psi"] > 2581


def test_tension_does_not_derate_elastic_collapse():
    r = tension_derated_collapse_psi(20.0, 19.124, 55_000, 300_000)
    assert r["regime"] == "elastic"
    assert r["derating_factor"] == 1.0
    assert r["derated_collapse_psi"] == r["api_collapse_psi"]


def test_von_mises_hand_check():
    # 9-5/8" 40#, 1,500 psi inside, 0 outside, 250,000 lbf:
    # sa = 21,827, sr = -1,500, sh = 1,500 x (23.160 + 19.514) / 3.646 = 17,556
    # VME = sqrt(0.5 x [(4,271)^2 + (19,056)^2 + (23,327)^2]) = 21,513
    assert von_mises_stress_psi(9.625, 8.835, 1500, 0, 250_000) == pytest.approx(21_513, abs=2)


def test_evaluation_reports_5c3_and_von_mises():
    rep = evaluate_casing_well_control_integrity(
        od_in=9.625, id_in=8.835, casing_grade="L-80", nominal_collapse_psi=None,
        hanging_weight_lbf=250_000.0, anticipated_surface_sicp_psi=1500.0, external_fluid_collapse_psi=2000.0,
    )
    assert rep["nominal_collapse_psi"] == 3086
    assert rep["collapse_regime"] == "transition"
    assert rep["tension_derated_collapse_psi"] == 2808
    assert rep["von_mises_safety_factor"] == pytest.approx(80_000 / 21_512, abs=0.01)
    assert rep["von_mises_ok"] is True
