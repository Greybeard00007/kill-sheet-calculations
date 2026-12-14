"""Tests for SI Metric conversions and wrapper functions."""


from killsheet.si import (
    bar_to_psi,
    bbl_per_ft_to_m3_per_m,
    bbl_to_m3,
    fcp_si,
    ft_to_m,
    icp_si,
    kg_m3_to_ppg,
    kill_mud_weight_si,
    kill_sheet_si,
    kpa_to_psi,
    m3_per_m_to_bbl_per_ft,
    m3_to_bbl,
    m_to_ft,
    maasp_si,
    max_allowable_mud_weight_si,
    ppg_to_kg_m3,
    psi_to_bar,
    psi_to_kpa,
)


def test_conversion_helpers_round_trip():
    # Density
    assert abs(kg_m3_to_ppg(ppg_to_kg_m3(12.5)) - 12.5) < 1e-9
    # Pressure
    assert abs(kpa_to_psi(psi_to_kpa(1500.0)) - 1500.0) < 1e-9
    assert abs(bar_to_psi(psi_to_bar(2000.0)) - 2000.0) < 1e-9
    # Length
    assert abs(m_to_ft(ft_to_m(10000.0)) - 10000.0) < 1e-9
    # Volume
    assert abs(m3_to_bbl(bbl_to_m3(500.0)) - 500.0) < 1e-9
    # Capacity
    assert abs(m3_per_m_to_bbl_per_ft(bbl_per_ft_to_m3_per_m(0.0178)) - 0.0178) < 1e-9


def test_si_core_calculations():
    # Baseline vertical well worked by hand in SI, P (kPa) = 0.00981 x kg/m3 x m:
    # OMW 1246.2 kg/m3 (10.4 ppg), SIDPP 4481.6 kPa (650 psi), TVD 3505.2 m (11,500 ft)
    # KMW = 1246.2 + 4481.6 / (0.00981 x 3505.2) = 1376.53 -> UP to the next 10 = 1380 kg/m3
    assert kill_mud_weight_si(sidpp_kpa=4481.6, tvd_m=3505.2, original_mud_weight_kg_m3=1246.2) == 1380
    # An exact multiple of 10 still goes up (the metric form of the 0.1 ppg rule):
    # 1200 + 2943 / (0.00981 x 3000) = 1300.0 -> 1310
    assert kill_mud_weight_si(sidpp_kpa=2943.0, tvd_m=3000.0, original_mud_weight_kg_m3=1200.0) == 1310

    # ICP: 4481.6 + 5171.1 = 9652.7 -> 9653 kPa
    assert icp_si(4481.6, 5171.1) == 9653

    # FCP: 5171.1 x 1380 / 1246.2 = 5726.3 -> 5726 kPa
    assert fcp_si(5171.1, 1380, 1246.2) == 5726

    # MAMW: 1150.3 + 9307.9 / (0.00981 x 1569.7) = 1754.76 -> DOWN to 1750 kg/m3
    assert max_allowable_mud_weight_si(9307.9, 1569.7, 1150.3) == 1750

    # MAASP: (1750 - 1246.2) x 0.00981 x 1569.7 = 7757.89 -> DOWN to 7757 kPa
    assert maasp_si(1750, 1246.2, 1569.7) == 7757


def test_rounding_helpers_for_si():
    from killsheet.rounding import round_down_to_ten, round_up_to_next_ten
    assert round_up_to_next_ten(1376.53) == 1380
    assert round_up_to_next_ten(1380.0) == 1390
    assert round_up_to_next_ten(1379.9999999) == 1390     # tidied to 1380 first, then up
    assert round_down_to_ten(1754.76) == 1750
    assert round_down_to_ten(1750.0) == 1750


def test_kill_sheet_si_wrapper():
    # Run a complete baseline well using SI inputs
    from killsheet.kill_sheet import DRILLERS

    # Drill string: 10,000 ft 5" DP (0.0178 bbl/ft), 900 ft HWDP (0.0087 bbl/ft), 600 ft DC (0.0077 bbl/ft)
    ds_si = [
        ("DP 5 in", bbl_per_ft_to_m3_per_m(0.0178), ft_to_m(10000)),
        ("HWDP 5 in", bbl_per_ft_to_m3_per_m(0.0087), ft_to_m(900)),
        ("DC 6.5 in", bbl_per_ft_to_m3_per_m(0.0077), ft_to_m(600)),
    ]
    # Annulus: 600 ft DCxOH (0.0291 bbl/ft), 900 ft HWDPxOH (0.0459 bbl/ft), 4,850 ft DPxOH (0.0459 bbl/ft), 5,150 ft DPxCsg (0.0489 bbl/ft)
    oh_si = [
        ("DC x OH", bbl_per_ft_to_m3_per_m(0.0291), ft_to_m(600)),
        ("HWDP x OH", bbl_per_ft_to_m3_per_m(0.0459), ft_to_m(900)),
        ("DP x OH", bbl_per_ft_to_m3_per_m(0.0459), ft_to_m(4850)),
    ]
    ch_si = [
        ("DP x Csg", bbl_per_ft_to_m3_per_m(0.0489), ft_to_m(5150)),
    ]

    res = kill_sheet_si(
        title="Baseline Vertical Well - SI",
        bit_tvd_m=ft_to_m(11500),
        shoe_tvd_m=ft_to_m(5150),
        original_mud_weight_kg_m3=ppg_to_kg_m3(10.4),
        lot_pressure_kpa=psi_to_kpa(1350),
        test_mud_weight_kg_m3=ppg_to_kg_m3(9.6),
        sidpp_kpa=psi_to_kpa(650),
        sicp_kpa=psi_to_kpa(800),
        scr_pressure_kpa=psi_to_kpa(750),
        safety_margin_kpa=psi_to_kpa(50),
        pump_output_m3_per_stk=bbl_to_m3(0.117),
        drill_string_si=ds_si,
        open_hole_annulus_si=oh_si,
        cased_hole_annulus_si=ch_si,
        method=DRILLERS,
    )

    assert res["kill_mud_weight_kg_m3"] == round(ppg_to_kg_m3(11.5), 1)
    assert res["surface_to_bit_strokes"] == 1627
    assert res["drill_string_volume_m3"] > 0
    assert res["annulus_volume_m3"] > 0
    assert "icp_bar" in res
    assert "fcp_bar" in res
