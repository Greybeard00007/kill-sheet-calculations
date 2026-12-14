"""Casing burst, tension-derated collapse, and triaxial integrity under well control.

Standards & Conventions:
  - Diameters & Wall Thickness: inches (in)
  - Yield Strength & Pressures: psi
  - Axial Force: pounds-force (lbf)
  - Safety Factors: dimensionless (typical burst SF >= 1.10, collapse SF >= 1.00 - 1.125)
  - API Specification: API Spec 5CT / API TR 5C3 (ISO 10400)

Physical Model:
  1. API Barlow's Internal Yield (Burst) Pressure:
       P_burst = 0.875 x (2 x Y_p x t / D)
       (includes standard API 12.5% manufacturing wall thickness tolerance factor of 0.875)
  2. Wall Thickness:
       t = (OD - ID) / 2
  3. API 5C3 Collapse (four regimes, chosen by D/t and yield):
       Yield:      P = 2 Y [(D/t - 1) / (D/t)^2]
       Plastic:    P = Y (A / (D/t) - B) - C
       Transition: P = Y (F / (D/t) - G)
       Elastic:    P = 46.95e6 / [(D/t) (D/t - 1)^2]
       A, B, C, F, G are the API 5C3 polynomials in Y. Checked against published
       ratings (9-5/8" 40# L-80 = 3,090 psi, 7" 26# N-80 = 5,410 psi, ...).
  4. Collapse Under Axial Tension (API 5C3):
       s = sigma_axial / Y_p,   Y_pa = [ sqrt(1 - 0.75 s^2) - 0.5 s ] x Y_p
       The four-regime collapse equations are re-run with Y_pa in place of Y_p
       (A, B, C, F, G and the regime limits all change). In the elastic regime
       tension has no effect, as in API 5C3.
  5. Triaxial von Mises Equivalent Stress at the inner wall (Lame):
       sigma_r = -P_i
       sigma_h = [P_i (r_o^2 + r_i^2) - 2 P_o r_o^2] / (r_o^2 - r_i^2)
       sigma_VME = sqrt(0.5 [(sa - sh)^2 + (sh - sr)^2 + (sr - sa)^2])
"""

import math
from typing import Any, Dict, Optional, Tuple

from killsheet.rounding import (
    round_to_hundredth,
    round_to_whole_number,
)

# Standard API steel casing yield grades (psi)
CASING_GRADES = {
    "H-40": 40_000,
    "J-55": 55_000,
    "K-55": 55_000,
    "M-65": 65_000,
    "L-80": 80_000,
    "N-80": 80_000,
    "C-90": 90_000,
    "T-95": 95_000,
    "P-110": 110_000,
    "Q-125": 125_000,
}


def pipe_wall_thickness_in(od_in: float, id_in: float) -> float:
    """Calculates pipe wall thickness in inches."""
    if od_in <= id_in or id_in <= 0:
        raise ValueError(f"OD ({od_in}\") must be greater than ID ({id_in}\").")
    return round((od_in - id_in) / 2.0, 4)


def pipe_cross_section_sq_in(od_in: float, id_in: float) -> float:
    """Calculates cross-sectional steel area in square inches."""
    if od_in <= id_in or id_in <= 0:
        raise ValueError("Invalid pipe diameters.")
    area = (math.pi / 4.0) * (od_in ** 2 - id_in ** 2)
    return round(area, 4)


def api_burst_pressure_psi(
    od_in: float,
    id_in: float,
    yield_strength_psi: float,
    apply_wall_tolerance: bool = True,
) -> int:
    """Calculates API Barlow internal yield (burst) pressure in psi.

        P_burst = Factor x (2 x Y_p x t / OD)
        Factor = 0.875 (with API 12.5% wall tolerance) or 1.0 (nominal)
    """
    if yield_strength_psi <= 0:
        raise ValueError("Yield strength must be positive.")
    t = pipe_wall_thickness_in(od_in, id_in)
    factor = 0.875 if apply_wall_tolerance else 1.0
    p_burst = factor * ((2.0 * yield_strength_psi * t) / od_in)
    return round_to_whole_number(p_burst)


def _api_5c3_coefficients(yield_strength_psi: float) -> Tuple[float, float, float, float, float]:
    """API 5C3 collapse coefficients A, B, C, F, G for a yield strength (psi)."""
    y = yield_strength_psi
    a = 2.8762 + 0.10679e-5 * y + 0.21301e-10 * y ** 2 - 0.53132e-16 * y ** 3
    b = 0.026233 + 0.50609e-6 * y
    c = -465.93 + 0.030867 * y - 0.10483e-7 * y ** 2 + 0.36989e-13 * y ** 3
    ba = b / a
    r = 3 * ba / (2 + ba)
    f = 46.95e6 * r ** 3 / (y * (r - ba) * (1 - r) ** 2)
    g = f * ba
    return a, b, c, f, g


def api_collapse_pressure(od_in: float, wall_thickness_in: float, yield_strength_psi: float) -> Tuple[int, str]:
    """API 5C3 collapse resistance (psi, whole psi) and its regime name.

    The regime (yield, plastic, transition, elastic) is chosen from D/t and the yield
    strength; see the module docstring for the four equations.
    """
    if yield_strength_psi <= 0:
        raise ValueError("Yield strength must be positive.")
    if wall_thickness_in <= 0 or od_in <= 2 * wall_thickness_in:
        raise ValueError("Wall thickness must be positive and less than half the OD.")
    y = yield_strength_psi
    a, b, c, f, g = _api_5c3_coefficients(y)
    dt = od_in / wall_thickness_in
    dt_yield_plastic = (math.sqrt((a - 2) ** 2 + 8 * (b + c / y)) + (a - 2)) / (2 * (b + c / y))
    dt_plastic_transition = y * (a - f) / (c + y * (b - g))
    dt_transition_elastic = (2 + b / a) / (3 * b / a)
    if dt <= dt_yield_plastic:
        return round_to_whole_number(2 * y * (dt - 1) / dt ** 2), "yield"
    if dt <= dt_plastic_transition:
        return round_to_whole_number(y * (a / dt - b) - c), "plastic"
    if dt <= dt_transition_elastic:
        return round_to_whole_number(y * (f / dt - g)), "transition"
    return round_to_whole_number(46.95e6 / (dt * (dt - 1) ** 2)), "elastic"


def biaxial_yield_strength_derating(
    yield_strength_psi: float,
    axial_tensile_stress_psi: float,
) -> float:
    """Reduced effective yield strength (Y_pa) under axial tension, per API 5C3.

        s = sigma_axial / Y_p
        Y_pa = [ sqrt(1.0 - 0.75 x s^2) - 0.5 x s ] x Y_p
    """
    if yield_strength_psi <= 0:
        raise ValueError("Yield strength must be positive.")
    if axial_tensile_stress_psi < 0:
        # Compression does not reduce collapse in the biaxial tensile model
        return float(yield_strength_psi)

    s = axial_tensile_stress_psi / yield_strength_psi
    if s >= 1.0:
        raise ValueError(f"Axial tension ({axial_tensile_stress_psi:,} psi) exceeds yield strength ({yield_strength_psi:,} psi)!")

    radicand = max(0.0, 1.0 - 0.75 * (s ** 2))
    derate_factor = math.sqrt(radicand) - 0.5 * s
    y_pa = derate_factor * yield_strength_psi
    return round(y_pa, 1)


def tension_derated_collapse_psi(
    od_in: float,
    id_in: float,
    yield_strength_psi: float,
    axial_tensile_load_lbf: float,
    nominal_collapse_psi: Optional[float] = None,
) -> Dict[str, Any]:
    """Collapse resistance under axial tension, per API 5C3.

    Computes Y_pa, then re-runs the four-regime collapse equations with Y_pa.
    If a table rating `nominal_collapse_psi` is given, the 5C3 derating FACTOR
    (P_5C3(Y_pa) / P_5C3(Y_p)) is applied to it, so a catalogue value is respected.

    Returns {"api_collapse_psi", "regime", "derated_yield_psi", "derated_regime",
             "derating_factor", "derated_collapse_psi"}.
    """
    t = pipe_wall_thickness_in(od_in, id_in)
    area = pipe_cross_section_sq_in(od_in, id_in)
    p_api, regime = api_collapse_pressure(od_in, t, yield_strength_psi)
    sigma_axial = max(0.0, axial_tensile_load_lbf / area)
    y_pa = biaxial_yield_strength_derating(yield_strength_psi, sigma_axial)
    p_derated_api, derated_regime = api_collapse_pressure(od_in, t, y_pa)
    factor = min(1.0, p_derated_api / p_api)
    base = nominal_collapse_psi if nominal_collapse_psi is not None else p_api
    if base <= 0:
        raise ValueError("Nominal collapse pressure must be positive.")
    return {
        "api_collapse_psi": p_api,
        "regime": regime,
        "derated_yield_psi": y_pa,
        "derated_regime": derated_regime,
        "derating_factor": round(factor, 4),
        "derated_collapse_psi": round_to_whole_number(base * factor),
    }


def derated_collapse_pressure_psi(
    nominal_collapse_psi: float,
    yield_strength_psi: float,
    axial_tensile_load_lbf: float,
    cross_section_sq_in: float,
    od_in: Optional[float] = None,
    id_in: Optional[float] = None,
) -> int:
    """Tension-derated collapse resistance (psi).

    With `od_in` and `id_in`: the API 5C3 method (tension_derated_collapse_psi).
    Without them the pipe geometry is unknown, so this falls back to the simplified
    ratio P_nom x (Y_pa / Y_p). That ratio is exact in the yield regime and
    over-derates (errs safe) in the elastic regime, where 5C3 applies no derating.
    """
    if nominal_collapse_psi <= 0:
        raise ValueError("Nominal collapse pressure must be positive.")
    if cross_section_sq_in <= 0:
        raise ValueError("Cross-sectional area must be positive.")
    if od_in is not None and id_in is not None:
        derated: int = tension_derated_collapse_psi(
            od_in, id_in, yield_strength_psi, axial_tensile_load_lbf, nominal_collapse_psi
        )["derated_collapse_psi"]
        return derated

    sigma_axial = max(0.0, axial_tensile_load_lbf / cross_section_sq_in)
    y_pa = biaxial_yield_strength_derating(yield_strength_psi, sigma_axial)
    return round_to_whole_number(nominal_collapse_psi * (y_pa / yield_strength_psi))


def von_mises_stress_psi(
    od_in: float,
    id_in: float,
    internal_pressure_psi: float,
    external_pressure_psi: float,
    axial_force_lbf: float,
) -> int:
    """Triaxial von Mises equivalent stress (psi) at the inner wall, Lame thick-wall stresses.

        sigma_a = F / A_steel
        sigma_r = -P_i
        sigma_h = [P_i (r_o^2 + r_i^2) - 2 P_o r_o^2] / (r_o^2 - r_i^2)
        sigma_VME = sqrt(0.5 [(sa - sh)^2 + (sh - sr)^2 + (sr - sa)^2])

    Axial force is positive in tension. Bending is not included.
    """
    area = pipe_cross_section_sq_in(od_in, id_in)
    ro2, ri2 = (od_in / 2.0) ** 2, (id_in / 2.0) ** 2
    sa = axial_force_lbf / area
    sr = -internal_pressure_psi
    sh = (internal_pressure_psi * (ro2 + ri2) - 2.0 * external_pressure_psi * ro2) / (ro2 - ri2)
    vme = math.sqrt(0.5 * ((sa - sh) ** 2 + (sh - sr) ** 2 + (sr - sa) ** 2))
    return round_to_whole_number(vme)


def evaluate_casing_well_control_integrity(
    od_in: float,
    id_in: float,
    casing_grade: str,
    nominal_collapse_psi: Optional[float],
    hanging_weight_lbf: float,
    anticipated_surface_sicp_psi: float,
    external_fluid_collapse_psi: float = 0.0,
) -> Dict[str, Any]:
    """Casing integrity check at the wellhead under a well control load.

    Burst: API Barlow rating against the surface shut-in pressure (no backup).
    This checks the top of the string only; deeper, the burst load depends on the
    gas column inside and the backup fluid outside, which are not modelled here.
    Collapse: API 5C3 rating derated for the hanging weight. Pass
    `nominal_collapse_psi=None` to use the computed 5C3 rating.
    von Mises: at the top joint, with SICP inside, nothing outside and the hanging
    weight as tension; design factor 1.25.

    Returns:
        Dictionary with burst rating, derated collapse rating, safety factors,
        and integrity check status.
    """
    if casing_grade not in CASING_GRADES:
        raise ValueError(f"Unknown casing grade '{casing_grade}'. Supported: {list(CASING_GRADES.keys())}")

    yp = CASING_GRADES[casing_grade]
    as_in2 = pipe_cross_section_sq_in(od_in, id_in)
    t_in = pipe_wall_thickness_in(od_in, id_in)

    p_burst_api = api_burst_pressure_psi(od_in, id_in, yp, apply_wall_tolerance=True)
    collapse = tension_derated_collapse_psi(od_in, id_in, yp, hanging_weight_lbf, nominal_collapse_psi)
    p_collapse_derated = collapse["derated_collapse_psi"]
    nominal = nominal_collapse_psi if nominal_collapse_psi is not None else collapse["api_collapse_psi"]
    vme = von_mises_stress_psi(od_in, id_in, anticipated_surface_sicp_psi, 0.0, hanging_weight_lbf)
    vme_sf = round_to_hundredth(yp / vme) if vme > 0 else 999.0

    burst_sf = round_to_hundredth(p_burst_api / anticipated_surface_sicp_psi) if anticipated_surface_sicp_psi > 0 else 999.0
    collapse_sf = round_to_hundredth(p_collapse_derated / external_fluid_collapse_psi) if external_fluid_collapse_psi > 0 else 999.0

    burst_ok = burst_sf >= 1.10
    collapse_ok = collapse_sf >= 1.00

    return {
        "casing_grade": casing_grade,
        "yield_strength_psi": yp,
        "wall_thickness_in": t_in,
        "cross_section_sq_in": as_in2,
        "api_burst_rating_psi": p_burst_api,
        "nominal_collapse_psi": round_to_whole_number(nominal),
        "api_5c3_collapse_psi": collapse["api_collapse_psi"],
        "collapse_regime": collapse["regime"],
        "collapse_derating_factor": collapse["derating_factor"],
        "tension_derated_collapse_psi": p_collapse_derated,
        "surface_sicp_psi": anticipated_surface_sicp_psi,
        "burst_safety_factor": burst_sf,
        "burst_integrity_ok": burst_ok,
        "collapse_safety_factor": collapse_sf,
        "collapse_integrity_ok": collapse_ok,
        "von_mises_stress_psi": vme,
        "von_mises_safety_factor": vme_sf,
        "von_mises_ok": vme_sf >= 1.25,
    }
