"""Unit tests for wellbore hydraulics, nozzle jet optimization, annular pressure losses, and ECD."""

import pytest

from killsheet.hydraulics import (
    annular_flow_regime,
    annular_pressure_loss_psi,
    bit_hydraulic_horsepower,
    bit_hydraulics_report,
    bit_pressure_drop_psi,
    equivalent_circulating_density_ppg,
    hydraulic_horsepower_per_sq_in,
    jet_impact_force_lbf,
    nozzle_velocity_fps,
    total_flow_area_sq_in,
)


def test_tfa_calculation():
    # Three 12/32" nozzles: 3 * (pi/4) * (12/32)^2 = 3 * 0.11045 = 0.3313 sq in
    tfa = total_flow_area_sq_in([12, 12, 12])
    assert tfa == pytest.approx(0.3313, abs=1e-3)

    with pytest.raises(ValueError):
        total_flow_area_sq_in([])
    with pytest.raises(ValueError):
        total_flow_area_sq_in([0, 12])


def test_nozzle_velocity_and_bit_pressure_drop():
    tfa = total_flow_area_sq_in([12, 12, 12])  # ~0.3313
    # Q = 400 gpm, MW = 10 ppg
    v = nozzle_velocity_fps(400.0, tfa)
    assert 350 <= v <= 400

    dp = bit_pressure_drop_psi(10.0, 400.0, tfa)
    assert 1200 <= dp <= 1500


def test_horsepower_and_impact_force():
    dp = 1350
    q = 400.0
    hhp = bit_hydraulic_horsepower(dp, q)
    assert hhp == pytest.approx(315.1, abs=1.0)

    # 8.5" bit area = pi/4 * 8.5^2 = 56.74 sq in
    # HSI = 315.1 / 56.74 = 5.55 hp/sq in
    hsi = hydraulic_horsepower_per_sq_in(hhp, 8.5)
    assert 5.0 <= hsi <= 6.0

    jif = jet_impact_force_lbf(10.0, 400.0, dp)
    assert 700 <= jif <= 900


def test_annular_pressure_loss_and_ecd():
    # 8.5" hole, 5.0" drillpipe, 5000 ft section
    # MW = 10 ppg, PV = 15 cP, YP = 10 lbf/100sqft, Q = 400 gpm
    dp_ann = annular_pressure_loss_psi(
        mud_weight_ppg=10.0,
        plastic_viscosity_cp=15.0,
        yield_point_lbf_100sqft=10.0,
        flow_rate_gpm=400.0,
        hole_diameter_in=8.5,
        pipe_od_in=5.0,
        interval_length_ft=5000.0,
    )
    assert dp_ann > 50

    # ECD at 10,000 ft TVD with 150 psi annular loss
    # delta ECD = 150 / (0.052 * 10000) = 0.288 ppg -> ECD = 10.29 ppg
    ecd = equivalent_circulating_density_ppg(10.0, 150.0, 10_000.0)
    assert ecd == 10.29


def test_bit_hydraulics_report():
    report = bit_hydraulics_report(
        mud_weight_ppg=10.5,
        flow_rate_gpm=450.0,
        bit_diameter_in=8.75,
        nozzle_sizes_in_32nds=[11, 11, 11],
    )
    assert report["tfa_sq_in"] > 0
    assert report["nozzle_velocity_fps"] > 0
    assert report["bit_pressure_drop_psi"] > 0
    assert report["hydraulic_horsepower_hhp"] > 0
    assert report["hsi_hp_per_sq_in"] > 0
    assert report["jet_impact_force_lbf"] > 0


def test_annular_flow_regime_laminar_hand_check():
    # 12 ppg, PV 25, YP 15, 400 gpm, 8-1/2" x 5":
    # V = 24.5 x 400 / (72.25 - 25) = 207.4 ft/min = 3.457 ft/s
    # mu_a = 25 + 5 x 15 x 3.5 / 3.457 = 100.9 cP
    # N_Re = 757 x 12 x 3.457 x 0.816 x 3.5 / 100.9 = 888 -> laminar
    r = annular_flow_regime(12.0, 25.0, 15.0, 400.0, 8.5, 5.0)
    assert r["annular_velocity_ft_per_min"] == 207.4
    assert r["apparent_viscosity_cp"] == 100.9
    assert r["reynolds_number"] == 888
    assert r["regime"] == "laminar"


def test_turbulent_annulus_warns():
    # Brine-like fluid, PV 1, YP 0: N_Re about 67,000
    assert annular_flow_regime(9.0, 1.0, 0.0, 400.0, 8.5, 5.0)["regime"] == "turbulent"
    with pytest.warns(RuntimeWarning, match="turbulent"):
        annular_pressure_loss_psi(9.0, 1.0, 0.0, 400.0, 8.5, 5.0, 10_000)


def test_bit_hydraulics_hand_worked():
    # 10 ppg, 500 gpm, 3 x 12/32" nozzles, 8-1/2" bit
    # TFA = 3 x pi/4 x 0.375^2 = 0.3313 in2
    # Vn = 500 / (3.117 x 0.3313) = 484.2 ft/s
    # dPb = 10 x 500^2 / (12031 x 0.95^2 x 0.3313^2) = 2,097.7 -> 2,098 psi
    # HHP = 2,098 x 500 / 1714 = 612.0;  HSI = 612.0 / 56.745 = 10.79
    # JIF = 0.01733 x 500 x sqrt(10 x 2,098) = 1,255 lbf
    r = bit_hydraulics_report(10.0, 500.0, 8.5, [12, 12, 12])
    assert r["tfa_sq_in"] == 0.3313
    assert r["nozzle_velocity_fps"] == 484.2
    assert r["bit_pressure_drop_psi"] == 2098
    assert r["hydraulic_horsepower_hhp"] == 612.0
    assert r["hsi_hp_per_sq_in"] == 10.79
    assert r["jet_impact_force_lbf"] == 1255


def test_annular_loss_and_ecd_hand_worked():
    # 12 ppg, PV 25, YP 15, 400 gpm, 8-1/2" x 5", 10,000 ft (laminar, see above):
    # [25 x 207.4 / (60000 x 3.5^2) + 15 / (200 x 3.5)] x 10,000 = 284.8 -> 285 psi
    # ECD = 12 + 285 / (0.052 x 10,000) = 12.548 -> 12.55 ppg
    dp = annular_pressure_loss_psi(12.0, 25.0, 15.0, 400.0, 8.5, 5.0, 10_000)
    assert dp == 285
    assert equivalent_circulating_density_ppg(12.0, dp, 10_000) == 12.55
