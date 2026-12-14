"""Unit tests for gas migration dynamics and surface pressure accumulation."""

import pytest

from killsheet.gas_migration import (
    evaluate_gas_migration,
    gas_migration_velocity_ft_per_hr,
    harmathy_rise_velocity_ft_per_hr,
    inclination_factor_along_hole,
    inclination_factor_vertical,
    pressure_buildup_rate_psi_per_hr,
    time_to_depth_hours,
)


def test_harmathy_matches_a_hand_worked_si_value():
    """Audit M2: the oilfield-unit formula needs g x g_c.

    Hand-worked in SI: 12 ppg = 1,437.92 kg/m3, 1.5 ppg gas = 179.74 kg/m3,
    sigma = 0.030 N/m, g = 9.80665 m/s2:
    V = 1.53 x [9.80665 x 1,258.18 x 0.030 / 1,437.92^2]^0.25 = 0.17698 m/s
      = 0.17698 x 3,600 / 0.3048 = 2,090.3 ft/hr.
    (Without g_c the code gave 877.6 ft/hr - 32.174^0.25 = 2.38 times too slow.)
    """
    assert harmathy_rise_velocity_ft_per_hr(12.0) == pytest.approx(2090.3, abs=0.1)
    assert gas_migration_velocity_ft_per_hr(12.0) == 2090.3


def test_inclination_factors_hasan_kabir():
    # along the hole: sqrt(cos t) x (1 + sin t)^1.2
    assert inclination_factor_along_hole(0) == 1.0
    assert inclination_factor_along_hole(45) == pytest.approx(0.84090 * 1.70711 ** 1.2, rel=1e-4)  # 1.5976
    # vertical rate = along-hole x cos t: faster than vertical at 45 deg, slower at 60
    assert inclination_factor_vertical(45) == pytest.approx(1.1296, abs=1e-4)
    assert inclination_factor_vertical(60) == pytest.approx(0.7474, abs=1e-4)
    assert inclination_factor_vertical(90) == pytest.approx(0.0, abs=1e-6)


def test_hand_worked_arrival_times():
    # 12 ppg, 4,000 ft TVD from the bit to the shoe at 2,090.3 ft/hr
    rep = evaluate_gas_migration(12.0, 10_000.0, 6_000.0, 500.0)
    assert rep["time_to_casing_shoe_hr"] == 1.91          # 4,000 / 2,090.3 = 1.914
    assert rep["time_to_surface_bop_hr"] == 4.78          # 10,000 / 2,090.3 = 4.784
    assert rep["pressure_rise_rate_psi_per_hr"] == 1304   # 0.052 x 12 x 2,090.3 = 1,304.3


def test_horizontal_hole_has_no_arrival_time():
    rep = evaluate_gas_migration(12.0, 10_000.0, 6_000.0, 500.0, inclination_deg=90.0)
    assert rep["migration_velocity_ft_per_hr"] == 0.0
    assert rep["pressure_rise_rate_psi_per_hr"] == 0
    assert rep["time_to_casing_shoe_hr"] is None
    assert "Horizontal" in rep["note"]


def test_migration_velocity():
    # 10 ppg mud, 0 deg vertical
    v_vert = gas_migration_velocity_ft_per_hr(10.0, inclination_deg=0.0)
    assert v_vert == pytest.approx(harmathy_rise_velocity_ft_per_hr(10.0), abs=0.05)

    # 45 deg: the vertical rate is still faster than in a vertical hole (x1.13)
    v_45 = gas_migration_velocity_ft_per_hr(10.0, inclination_deg=45.0)
    assert v_45 > v_vert

    # Horizontal 90 deg -> vertical rise reaches 0
    v_90 = gas_migration_velocity_ft_per_hr(10.0, inclination_deg=90.0)
    assert v_90 == 0.0


def test_pressure_buildup_rate():
    # 10 ppg mud at 1000 ft/hr -> 0.052 * 10 * 1000 = 520 psi/hr
    dp_dt = pressure_buildup_rate_psi_per_hr(10.0, 1000.0)
    assert dp_dt == 520


def test_time_to_depth():
    # 5,000 ft at 1,000 ft/hr -> 5.0 hrs
    t = time_to_depth_hours(5000.0, 1000.0)
    assert t == 5.0


def test_evaluate_gas_migration():
    rep = evaluate_gas_migration(
        mud_weight_ppg=12.0,
        bit_tvd_ft=10_000.0,
        shoe_tvd_ft=6_000.0,
        initial_sicp_psi=500.0,
        use_field_rule_of_thumb=True,
    )
    assert rep["migration_velocity_ft_per_hr"] == 1000.0
    assert rep["pressure_rise_rate_psi_per_hr"] == 624  # 0.052 * 12 * 1000 = 624
    assert rep["time_to_casing_shoe_hr"] == 4.0        # (10000 - 6000) / 1000 = 4.0
    assert rep["time_to_casing_shoe_min"] == 240
    assert rep["time_to_surface_bop_hr"] == 10.0       # 10000 / 1000 = 10.0
    assert rep["projected_sicp_at_shoe_psi"] == 500 + 624 * 4


def test_validation_errors():
    with pytest.raises(ValueError):
        gas_migration_velocity_ft_per_hr(8.0, gas_density_ppg=9.0)
    with pytest.raises(ValueError):
        evaluate_gas_migration(10.0, 5000.0, 6000.0, 500.0)
