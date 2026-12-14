"""Tests for kick tolerance, kick intensity, and casing seat drilling window calculations."""

import pytest

from killsheet.kick_tolerance import (
    formation_pore_pressure_psi,
    kick_intensity_ppg,
    kick_tolerance_bbl,
    kick_tolerance_cases,
    kick_tolerance_summary,
    max_gas_height_at_shoe_ft,
    required_shoe_lot_ppg,
    shoe_fracture_pressure_psi,
)


def test_kick_intensity():
    # SIDPP 350 psi at 10,000 ft TVD: 350 / 520 = 0.673 -> 0.7 ppg
    assert kick_intensity_ppg(350, 10_000) == 0.7


def test_pressures_and_kick_tolerance_benchmark():
    # Benchmark case from SPE / Well Control suite:
    # MW = 12.5 ppg, LOT = 14.5 ppg, Shoe TVD = 5,000 ft, TVD = 10,000 ft
    # SIDPP = 350 psi, C_ann = 0.0459 bbl/ft, Gas grad = 0.10 psi/ft
    p_frac = shoe_fracture_pressure_psi(14.5, 5_000)
    assert p_frac == 3770

    p_form = formation_pore_pressure_psi(12.5, 10_000, 350)
    assert p_form == 6850

    # Max gas height at shoe:
    # (3770 - 6850 + 0.65 x 5000) / (0.65 - 0.10) = 170 / 0.55 = 309.09 -> 309 ft
    h_max = max_gas_height_at_shoe_ft(12.5, 10_000, 5_000, 14.5, 350, gas_gradient_psi_per_ft=0.10)
    assert h_max == 309

    # Kick tolerance:
    # V_shoe = 309.09 x 0.0459 = 14.187 bbl
    # KT = 14.187 x (3770 / 6850) = 7.808 -> rounds down to 7.8 bbl
    kt = kick_tolerance_bbl(12.5, 10_000, 5_000, 14.5, 350, 0.0459, gas_gradient_psi_per_ft=0.10)
    assert kt == 7.8


def test_required_shoe_lot():
    # If target kick volume is 7.8 bbl, required LOT EMW should round up to 14.5 ppg
    lot_req = required_shoe_lot_ppg(
        target_kick_volume_bbl=7.8,
        mud_weight_ppg=12.5,
        tvd_ft=10_000,
        shoe_tvd_ft=5_000,
        sidpp_psi=350,
        annular_capacity_bbl_per_ft=0.0459,
        gas_gradient_psi_per_ft=0.10,
    )
    assert lot_req == 14.5


def test_kick_tolerance_summary():
    summary = kick_tolerance_summary(
        mud_weight_ppg=12.5,
        tvd_ft=10_000,
        shoe_tvd_ft=5_000,
        lot_emw_ppg=14.5,
        sidpp_psi=350,
        annular_capacity_bbl_per_ft=0.0459,
    )
    assert summary["kick_intensity_ppg"] == 0.7
    assert summary["equivalent_pore_pressure_ppg"] == 13.2
    assert summary["formation_pressure_psi"] == 6850
    assert summary["shoe_fracture_pressure_psi"] == 3770
    assert summary["shoe_maasp_psi"] == 520
    assert summary["max_gas_height_at_shoe_ft"] == 309
    assert summary["kick_tolerance_bottomhole_bbl"] == 7.8


def test_kick_tolerance_validation():
    with pytest.raises(ValueError, match="cannot be negative"):
        kick_intensity_ppg(-50, 10_000)

    with pytest.raises(ValueError, match="must be deeper than Shoe TVD"):
        max_gas_height_at_shoe_ft(12.5, 5_000, 5_000, 14.5, 350)

    with pytest.raises(ValueError, match="Mud gradient must exceed gas gradient"):
        max_gas_height_at_shoe_ft(1.0, 10_000, 5_000, 14.5, 350, gas_gradient_psi_per_ft=0.10)


# Deeper well for the two-case checks: MW 12.0, TVD 12,000, shoe 9,000, LOT 14.5, SIDPP 300,
# 0.0459 bbl/ft at the shoe. P_form = 7,788, P_frac = 6,786, H_max = 1,660 ft.
DEEP = dict(mud_weight_ppg=12.0, tvd_ft=12_000, shoe_tvd_ft=9_000, lot_emw_ppg=14.5,
            sidpp_psi=300, annular_capacity_bbl_per_ft=0.0459)


def test_bottom_case_governs_with_a_tight_bha():
    # Shoe case: 1,660 x 0.0459 x 6,786 / 7,788 = 66.39 -> 66.3 bbl
    # Bottom case, 900 ft of BHA at 0.0259 bbl/ft: 900 x 0.0259 + 760 x 0.0459 = 58.19 -> 58.1 bbl
    cases = kick_tolerance_cases(**DEEP, bha_annular_capacity_bbl_per_ft=0.0259, bha_length_ft=900)
    assert cases["shoe_case_bbl"] == 66.3
    assert cases["bottom_case_bbl"] == 58.1
    assert cases["kick_tolerance_bbl"] == 58.1
    assert cases["governing_case"] == "bottom"


def test_without_bha_data_the_shoe_case_governs():
    cases = kick_tolerance_cases(**DEEP)
    assert cases["bottom_case_bbl"] == 76.1          # 1,660 x 0.0459 = 76.19
    assert cases["kick_tolerance_bbl"] == 66.3
    assert cases["governing_case"] == "shoe"


def test_summary_reports_both_cases():
    s = kick_tolerance_summary(**DEEP, bha_annular_capacity_bbl_per_ft=0.0259, bha_length_ft=900)
    assert s["kick_tolerance_shoe_case_bbl"] == 66.3
    assert s["kick_tolerance_bottom_case_bbl"] == 58.1
    assert s["kick_tolerance_bottomhole_bbl"] == 58.1
    assert s["governing_case"] == "bottom"


def test_shoe_maasp_rounds_down():
    # 0.052 x 14.5 x 5,150 = 3,883.1 -> 3,883 frac; minus 0.052 x 10.0 x 5,150 = 2,678 -> 1,205.1... down
    s = kick_tolerance_summary(mud_weight_ppg=10.0, tvd_ft=8_000, shoe_tvd_ft=5_150, lot_emw_ppg=14.5,
                               sidpp_psi=200, annular_capacity_bbl_per_ft=0.0459)
    assert s["shoe_maasp_psi"] == 1205


@pytest.mark.parametrize("target", [5.0, 7.8, 30.0, 66.0, 100.0, 115.0])
@pytest.mark.parametrize("bha", [None, (0.0259, 900)])
def test_required_lot_is_the_inverse_of_kick_tolerance(target, bha):
    extra = {} if bha is None else dict(bha_annular_capacity_bbl_per_ft=bha[0], bha_length_ft=bha[1])
    args = dict(DEEP)
    args.pop("lot_emw_ppg")
    lot = required_shoe_lot_ppg(target, **args, **extra)
    assert kick_tolerance_bbl(**DEEP | {"lot_emw_ppg": lot}, **extra) >= target
    # and 0.1 ppg less is not enough
    assert kick_tolerance_bbl(**DEEP | {"lot_emw_ppg": round(lot - 0.1, 1)}, **extra) < target


def test_required_lot_refuses_a_kick_the_open_hole_cannot_hold():
    # 3,000 ft of open hole x 0.0459 bbl/ft = 137.7 bbl is the most it can ever hold
    args = dict(DEEP)
    args.pop("lot_emw_ppg")
    with pytest.raises(ValueError, match="no shoe test"):
        required_shoe_lot_ppg(200.0, **args)
