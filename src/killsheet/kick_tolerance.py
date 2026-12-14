"""Kick tolerance, kick intensity, and casing seat drilling window calculations.

Standards & Conventions:
  - Density & Gradients: ppg (0.052 psi/ft per ppg)
  - Pressure: psi
  - Depths: ft (TVD)
  - Volume: bbl
  - Annular Capacity: bbl/ft

Physical Model:
  Evaluates the maximum gas influx volume (Kick Tolerance, KT) that can be shut in
  and circulated out using constant bottomhole pressure without hydraulically
  fracturing the open hole at the casing shoe.
  Uses a single-bubble model governed by Boyle's Law (P1 x V1 = P2 x V2), with no
  Z-factor or temperature correction (a stated simplification), and takes the SMALLER
  of two cases:
    1. Shoe case - the gas has been circulated up until its top reaches the shoe and it
       has expanded to its maximum height there:
           KT_shoe = H_max x C_shoe x (P_frac / P_form)
    2. Bottom case - the influx as it is shut in, still at the bottom around the BHA,
       not yet expanded. The same H_max applies (the shoe sees the same pressure
       whatever depth the gas column sits at in the open hole), but the volume is
       measured in the BHA annulus:
           KT_bottom = volume of H_max ft of annulus, bit up (BHA first, then the
                       annulus at the shoe)
  When the BHA annulus is much tighter than the annulus at the shoe, the bottom case
  governs. With no BHA data the bottom case uses the shoe annulus and never governs.
"""

from typing import Optional

from killsheet.formulas import PSI_PER_FT_PER_PPG
from killsheet.rounding import (
    round_down_to_tenth,
    round_down_to_whole_number,
    round_to_tenth,
    round_to_whole_number,
    round_up_to_next_tenth,
)

DEFAULT_GAS_GRADIENT_PSI_PER_FT = 0.10  # Standard conservative gas gradient (0.10 - 0.15 psi/ft)


def kick_intensity_ppg(sidpp_psi: float, tvd_ft: float) -> float:
    """Kick intensity in ppg, rounded to 0.1 ppg.

        Kick Intensity = SIDPP / (0.052 x TVD)

    Represents the equivalent mud weight deficit between the in-situ mud weight
    and the pore pressure of the kicking formation.
    """
    if sidpp_psi < 0:
        raise ValueError(f"SIDPP cannot be negative (got {sidpp_psi} psi).")
    if tvd_ft <= 0:
        raise ValueError(f"TVD must be greater than 0 ft (got {tvd_ft}).")
    return round_to_tenth(sidpp_psi / (PSI_PER_FT_PER_PPG * tvd_ft))


def formation_pore_pressure_psi(mud_weight_ppg: float, tvd_ft: float, sidpp_psi: float) -> int:
    """Formation pore pressure (psi), rounded to whole psi.

        P_form = 0.052 x MW x TVD + SIDPP
    """
    if mud_weight_ppg <= 0 or tvd_ft <= 0:
        raise ValueError("Mud weight and TVD must be greater than 0.")
    if sidpp_psi < 0:
        raise ValueError("SIDPP cannot be negative.")
    return round_to_whole_number(PSI_PER_FT_PER_PPG * mud_weight_ppg * tvd_ft + sidpp_psi)


def shoe_fracture_pressure_psi(lot_emw_ppg: float, shoe_tvd_ft: float) -> int:
    """Formation breakdown / fracture pressure at the casing shoe (psi), whole psi.

        P_frac = 0.052 x LOT_EMW x Shoe_TVD
    """
    if lot_emw_ppg <= 0 or shoe_tvd_ft <= 0:
        raise ValueError("LOT EMW and Shoe TVD must be greater than 0.")
    return round_to_whole_number(PSI_PER_FT_PER_PPG * lot_emw_ppg * shoe_tvd_ft)


def max_gas_height_at_shoe_ft(mud_weight_ppg: float, tvd_ft: float, shoe_tvd_ft: float,
                              lot_emw_ppg: float, sidpp_psi: float,
                              gas_gradient_psi_per_ft: float = DEFAULT_GAS_GRADIENT_PSI_PER_FT) -> int:
    """Maximum vertical height of gas influx (ft) at the casing shoe before exceeding fracture pressure.

        H_max = [P_frac - P_form + 0.052 x MW x (TVD - Shoe_TVD)] / (0.052 x MW - G_gas)

    Returns whole feet, bounded by [0, TVD - Shoe_TVD].
    """
    if tvd_ft <= shoe_tvd_ft:
        raise ValueError(f"TVD ({tvd_ft:,} ft) must be deeper than Shoe TVD ({shoe_tvd_ft:,} ft).")
    if mud_weight_ppg <= 0 or lot_emw_ppg <= 0:
        raise ValueError("Mud weight and LOT EMW must be greater than 0.")

    mud_grad = PSI_PER_FT_PER_PPG * mud_weight_ppg
    if mud_grad <= gas_gradient_psi_per_ft:
        raise ValueError("Mud gradient must exceed gas gradient.")

    p_frac = shoe_fracture_pressure_psi(lot_emw_ppg, shoe_tvd_ft)
    p_form = formation_pore_pressure_psi(mud_weight_ppg, tvd_ft, sidpp_psi)
    open_hole_length = tvd_ft - shoe_tvd_ft

    numerator = p_frac - p_form + mud_grad * open_hole_length
    denominator = mud_grad - gas_gradient_psi_per_ft

    raw_hmax = numerator / denominator
    bounded_hmax = max(0.0, min(float(open_hole_length), raw_hmax))
    return round_to_whole_number(bounded_hmax)


def _annulus_volume_from_bottom_bbl(height_ft, shoe_capacity_bbl_per_ft,
                                    bha_capacity_bbl_per_ft=None, bha_length_ft=None):
    """Volume (bbl) of the lowest `height_ft` of annulus: BHA annulus first, then the shoe annulus."""
    if bha_capacity_bbl_per_ft is None:
        return height_ft * shoe_capacity_bbl_per_ft
    if bha_length_ft is None or height_ft <= bha_length_ft:
        return height_ft * bha_capacity_bbl_per_ft
    return bha_length_ft * bha_capacity_bbl_per_ft + (height_ft - bha_length_ft) * shoe_capacity_bbl_per_ft


def _height_for_volume_from_bottom_ft(volume_bbl, shoe_capacity_bbl_per_ft,
                                      bha_capacity_bbl_per_ft=None, bha_length_ft=None):
    """Inverse of _annulus_volume_from_bottom_bbl: height (ft) that `volume_bbl` fills, bit up."""
    if bha_capacity_bbl_per_ft is None:
        return volume_bbl / shoe_capacity_bbl_per_ft
    bha_volume = None if bha_length_ft is None else bha_length_ft * bha_capacity_bbl_per_ft
    if bha_volume is None or volume_bbl <= bha_volume:
        return volume_bbl / bha_capacity_bbl_per_ft
    return bha_length_ft + (volume_bbl - bha_volume) / shoe_capacity_bbl_per_ft


def _check_bha(bha_capacity_bbl_per_ft, bha_length_ft):
    if bha_capacity_bbl_per_ft is not None and bha_capacity_bbl_per_ft <= 0:
        raise ValueError("BHA annular capacity must be greater than 0.")
    if bha_length_ft is not None:
        if bha_capacity_bbl_per_ft is None:
            raise ValueError("Give the BHA annular capacity with the BHA length.")
        if bha_length_ft <= 0:
            raise ValueError("BHA length must be greater than 0 ft.")


def kick_tolerance_cases(mud_weight_ppg: float, tvd_ft: float, shoe_tvd_ft: float,
                         lot_emw_ppg: float, sidpp_psi: float,
                         annular_capacity_bbl_per_ft: float,
                         gas_gradient_psi_per_ft: float = DEFAULT_GAS_GRADIENT_PSI_PER_FT,
                         bha_annular_capacity_bbl_per_ft: Optional[float] = None,
                         bha_length_ft: Optional[float] = None) -> dict:
    """Kick tolerance (bbl at bottomhole conditions) for both cases, each rounded DOWN to 0.1 bbl.

        H_max      = max gas height the shoe can take (max_gas_height_at_shoe_ft)
        KT_shoe    = H_max x C_shoe x (P_frac / P_form)          [Boyle's Law]
        KT_bottom  = annulus volume of H_max ft, bit up (BHA, then C_shoe)
        KT         = min(KT_shoe, KT_bottom)

    `annular_capacity_bbl_per_ft` is the annulus at the shoe (around the drill pipe).
    `bha_annular_capacity_bbl_per_ft` and `bha_length_ft` describe the annulus around the
    BHA at the bottom; leave them out and the bottom case uses the shoe annulus.
    Returns {"shoe_case_bbl", "bottom_case_bbl", "kick_tolerance_bbl", "governing_case"}.
    """
    if annular_capacity_bbl_per_ft <= 0:
        raise ValueError("Annular capacity must be greater than 0.")
    _check_bha(bha_annular_capacity_bbl_per_ft, bha_length_ft)

    h_max = max_gas_height_at_shoe_ft(
        mud_weight_ppg, tvd_ft, shoe_tvd_ft, lot_emw_ppg, sidpp_psi, gas_gradient_psi_per_ft
    )
    if h_max <= 0:
        return {"shoe_case_bbl": 0.0, "bottom_case_bbl": 0.0, "kick_tolerance_bbl": 0.0,
                "governing_case": "none - the shoe cannot take any influx"}

    p_frac = shoe_fracture_pressure_psi(lot_emw_ppg, shoe_tvd_ft)
    p_form = formation_pore_pressure_psi(mud_weight_ppg, tvd_ft, sidpp_psi)

    shoe_case = round_down_to_tenth(h_max * annular_capacity_bbl_per_ft * (p_frac / p_form))
    bottom_case = round_down_to_tenth(_annulus_volume_from_bottom_bbl(
        h_max, annular_capacity_bbl_per_ft, bha_annular_capacity_bbl_per_ft, bha_length_ft))
    governing = "shoe" if shoe_case <= bottom_case else "bottom"
    return {
        "shoe_case_bbl": shoe_case,
        "bottom_case_bbl": bottom_case,
        "kick_tolerance_bbl": min(shoe_case, bottom_case),
        "governing_case": governing,
    }


def kick_tolerance_bbl(mud_weight_ppg: float, tvd_ft: float, shoe_tvd_ft: float,
                       lot_emw_ppg: float, sidpp_psi: float,
                       annular_capacity_bbl_per_ft: float,
                       gas_gradient_psi_per_ft: float = DEFAULT_GAS_GRADIENT_PSI_PER_FT,
                       bha_annular_capacity_bbl_per_ft: Optional[float] = None,
                       bha_length_ft: Optional[float] = None) -> float:
    """Kick tolerance (bbl at bottomhole conditions): the smaller of the shoe and bottom cases.

    Rounded DOWN to 0.1 bbl. See kick_tolerance_cases() for both cases.
    """
    kick_tolerance: float = kick_tolerance_cases(
        mud_weight_ppg, tvd_ft, shoe_tvd_ft, lot_emw_ppg, sidpp_psi, annular_capacity_bbl_per_ft,
        gas_gradient_psi_per_ft, bha_annular_capacity_bbl_per_ft, bha_length_ft,
    )["kick_tolerance_bbl"]
    return kick_tolerance


def required_shoe_lot_ppg(target_kick_volume_bbl: float, mud_weight_ppg: float,
                          tvd_ft: float, shoe_tvd_ft: float, sidpp_psi: float,
                          annular_capacity_bbl_per_ft: float,
                          gas_gradient_psi_per_ft: float = DEFAULT_GAS_GRADIENT_PSI_PER_FT,
                          bha_annular_capacity_bbl_per_ft: Optional[float] = None,
                          bha_length_ft: Optional[float] = None) -> float:
    """Minimum LOT / FIT (ppg EMW) for the kick tolerance to reach the target kick volume.

    The inverse of kick_tolerance_bbl(), for both cases, rounded UP to the next 0.1 ppg.
    The answer always satisfies kick_tolerance_bbl(..., answer, ...) >= target.

    Shoe case. With the gas height H not limited by the open hole:
        V x P_form = H x C_shoe x P_frac,  H = [P_frac - P_form + G_mud x OH] / (G_mud - G_gas)
        -> P_frac^2 + (G_mud x OH - P_form) x P_frac - V x P_form x (G_mud - G_gas) / C_shoe = 0
    If that H is taller than the open hole, H = OH and P_frac = V x P_form / (OH x C_shoe).

    Bottom case. H = the height V fills bit up, which must fit in the open hole, and
        P_frac = P_form - G_mud x OH + (G_mud - G_gas) x H

    Raises ValueError if the target can't fit in the open hole at any LOT (bottom case).
    """
    if target_kick_volume_bbl <= 0:
        raise ValueError("Target kick volume must be > 0 bbl.")
    if tvd_ft <= shoe_tvd_ft:
        raise ValueError("TVD must be deeper than shoe TVD.")
    if annular_capacity_bbl_per_ft <= 0:
        raise ValueError("Annular capacity must be greater than 0.")
    _check_bha(bha_annular_capacity_bbl_per_ft, bha_length_ft)

    p_form = formation_pore_pressure_psi(mud_weight_ppg, tvd_ft, sidpp_psi)
    mud_grad = PSI_PER_FT_PER_PPG * mud_weight_ppg
    diff_grad = mud_grad - gas_gradient_psi_per_ft
    if diff_grad <= 0:
        raise ValueError("Mud gradient must exceed gas gradient.")
    open_hole_ft = tvd_ft - shoe_tvd_ft

    # Shoe case
    b_coeff = mud_grad * open_hole_ft - p_form
    k_const = target_kick_volume_bbl * p_form * diff_grad / annular_capacity_bbl_per_ft
    p_frac_shoe = (-b_coeff + (b_coeff ** 2 + 4 * k_const) ** 0.5) / 2.0
    if (p_frac_shoe - p_form + mud_grad * open_hole_ft) / diff_grad > open_hole_ft:
        p_frac_shoe = target_kick_volume_bbl * p_form / (open_hole_ft * annular_capacity_bbl_per_ft)

    # Bottom case
    h_bottom = _height_for_volume_from_bottom_ft(
        target_kick_volume_bbl, annular_capacity_bbl_per_ft, bha_annular_capacity_bbl_per_ft, bha_length_ft)
    if h_bottom > open_hole_ft:
        raise ValueError(
            f"A {target_kick_volume_bbl:g} bbl influx is {h_bottom:,.0f} ft tall at the bottom, more than the "
            f"{open_hole_ft:,.0f} ft of open hole: no shoe test can give this kick tolerance."
        )
    p_frac_bottom = p_form - mud_grad * open_hole_ft + diff_grad * h_bottom

    p_frac_req = max(p_frac_shoe, p_frac_bottom)
    lot = round_up_to_next_tenth(p_frac_req / (PSI_PER_FT_PER_PPG * shoe_tvd_ft))
    # Whole-psi and whole-foot rounding inside the forward calculation can leave it a
    # hair short; step up 0.1 ppg until the forward answer meets the target.
    for _ in range(5):
        if kick_tolerance_bbl(mud_weight_ppg, tvd_ft, shoe_tvd_ft, lot, sidpp_psi, annular_capacity_bbl_per_ft,
                              gas_gradient_psi_per_ft, bha_annular_capacity_bbl_per_ft,
                              bha_length_ft) >= target_kick_volume_bbl:
            return lot
        lot = round_to_tenth(lot + 0.1)
    raise ValueError("Could not find a shoe test that gives this kick tolerance.")


def kick_tolerance_summary(mud_weight_ppg: float, tvd_ft: float, shoe_tvd_ft: float,
                           lot_emw_ppg: float, sidpp_psi: float,
                           annular_capacity_bbl_per_ft: float,
                           gas_gradient_psi_per_ft: float = DEFAULT_GAS_GRADIENT_PSI_PER_FT,
                           bha_annular_capacity_bbl_per_ft: Optional[float] = None,
                           bha_length_ft: Optional[float] = None) -> dict:
    """Kick tolerance evaluation summary dictionary.

    `kick_tolerance_bottomhole_bbl` is the smaller of the shoe and bottom cases;
    `governing_case` says which. MAASP is rounded DOWN (it is a maximum).
    """
    ki = kick_intensity_ppg(sidpp_psi, tvd_ft)
    p_form = formation_pore_pressure_psi(mud_weight_ppg, tvd_ft, sidpp_psi)
    p_frac = shoe_fracture_pressure_psi(lot_emw_ppg, shoe_tvd_ft)
    h_max = max_gas_height_at_shoe_ft(
        mud_weight_ppg, tvd_ft, shoe_tvd_ft, lot_emw_ppg, sidpp_psi, gas_gradient_psi_per_ft
    )
    v_shoe = round_to_tenth(h_max * annular_capacity_bbl_per_ft)
    cases = kick_tolerance_cases(
        mud_weight_ppg, tvd_ft, shoe_tvd_ft, lot_emw_ppg, sidpp_psi,
        annular_capacity_bbl_per_ft, gas_gradient_psi_per_ft,
        bha_annular_capacity_bbl_per_ft, bha_length_ft,
    )

    return {
        "mud_weight_ppg": mud_weight_ppg,
        "kick_intensity_ppg": ki,
        "equivalent_pore_pressure_ppg": round_to_tenth(mud_weight_ppg + ki),
        "formation_pressure_psi": p_form,
        "shoe_fracture_pressure_psi": p_frac,
        "shoe_maasp_psi": round_down_to_whole_number(p_frac - PSI_PER_FT_PER_PPG * mud_weight_ppg * shoe_tvd_ft),
        "max_gas_height_at_shoe_ft": h_max,
        "max_gas_volume_at_shoe_bbl": v_shoe,
        "kick_tolerance_shoe_case_bbl": cases["shoe_case_bbl"],
        "kick_tolerance_bottom_case_bbl": cases["bottom_case_bbl"],
        "kick_tolerance_bottomhole_bbl": cases["kick_tolerance_bbl"],
        "governing_case": cases["governing_case"],
    }
