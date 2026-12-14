"""Gas migration dynamics, percolation rise velocity, and shut-in pressure accumulation.

Standards & Conventions:
  - Density & Mud Weight: ppg (0.052 psi/ft per ppg)
  - Depths: feet (ft)
  - Pressures: psi
  - Velocities: feet per hour (ft/hr)
  - Time: hours and minutes
  - Inclination: degrees (0° = vertical, 90° = horizontal)

Physical Model:
  During an off-bottom shut-in or lubricate & bleed operation, gas percolates upward
  through the liquid column due to density differential (buoyancy):
    1. Standard Field Rule: V_rise ~ 1,000 ft/hr
    2. Harmathy (1960) terminal rise velocity of a single bubble, vertical:
         V_inf = 1.53 x [ g x g_c x (rho_L - rho_g) x sigma / rho_L^2 ]^0.25
       with rho in lbm/ft3 and sigma in lbf/ft, g_c = 32.174 lbm.ft/(lbf.s2) is needed
       to make the units ft/s. (In SI: 1.53 x [g (rho_L - rho_g) sigma / rho_L^2]^0.25,
       rho in kg/m3, sigma in N/m.)
    3. Inclination, Hasan & Kabir (1988): the rise velocity ALONG the hole is
         V_along = V_inf x sqrt(cos theta) x (1 + sin theta)^1.2
       (faster than vertical up to about 50-60°, zero when horizontal). The vertical
       (TVD) rate, which sets the pressure rise and the arrival times, is
         V_vertical = V_along x cos theta
       That is still faster than vertical up to about 45° (x1.13) and slower beyond
       (60°: x0.75). A planning estimate for one bubble: real kicks rise at rates that
       depend on gas fraction, mud rheology and pipe eccentricity.
    4. Shut-in Casing Pressure Accumulation Rate:
         dP/dt = 0.052 x Mud_Weight_ppg x V_vertical  [psi/hr]
    5. Arrival Times:
         T_shoe = (Bit_TVD - Shoe_TVD) / V_vertical  [hours]
         T_surface = Bit_TVD / V_vertical            [hours]
"""

import math
from typing import Any, Dict

from killsheet.formulas import PSI_PER_FT_PER_PPG
from killsheet.rounding import (
    round_to_hundredth,
    round_to_tenth,
    round_to_whole_number,
)

STANDARD_FIELD_GAS_VELOCITY_FT_PER_HR = 1000.0  # ft/hr standard rule of thumb


def gas_migration_velocity_ft_per_hr(
    mud_weight_ppg: float,
    gas_density_ppg: float = 1.5,
    surface_tension_dynes_per_cm: float = 30.0,
    inclination_deg: float = 0.0,
) -> float:
    """Vertical (TVD) rise rate of a gas bubble through mud, ft/hr (see the module docstring).

    Args:
        mud_weight_ppg: Mud weight in ppg.
        gas_density_ppg: Influx gas density in ppg (default 1.5 ppg).
        surface_tension_dynes_per_cm: Interfacial surface tension (default 30 dynes/cm).
        inclination_deg: Wellbore inclination angle from vertical (0° to 90°).

    Returns:
        Vertical rise rate in ft/hr, rounded to 0.1 ft/hr (0 in a horizontal hole).
    """
    if mud_weight_ppg <= gas_density_ppg or gas_density_ppg <= 0:
        raise ValueError("Mud weight must be greater than gas density.")
    if inclination_deg < 0 or inclination_deg > 90:
        raise ValueError(f"Inclination must be between 0° and 90° (got {inclination_deg}°).")

    return round_to_tenth(harmathy_rise_velocity_ft_per_hr(mud_weight_ppg, gas_density_ppg,
                                                           surface_tension_dynes_per_cm)
                          * inclination_factor_vertical(inclination_deg))


LB_PER_FT3_PER_PPG = 7.48052          # 1 ppg = 7.48052 lbm/ft3
LBF_PER_FT_PER_DYNE_PER_CM = 6.8521766e-5
G_FT_PER_S2 = 32.174                  # gravity
GC_LBM_FT_PER_LBF_S2 = 32.174         # g_c: converts lbm.ft/s2 to lbf


def harmathy_rise_velocity_ft_per_hr(mud_weight_ppg: float, gas_density_ppg: float = 1.5,
                                     surface_tension_dynes_per_cm: float = 30.0) -> float:
    """Harmathy terminal rise velocity in a vertical hole, ft/hr (not rounded)."""
    rho_l = mud_weight_ppg * LB_PER_FT3_PER_PPG
    rho_g = gas_density_ppg * LB_PER_FT3_PER_PPG
    sigma = surface_tension_dynes_per_cm * LBF_PER_FT_PER_DYNE_PER_CM
    radicand = G_FT_PER_S2 * GC_LBM_FT_PER_LBF_S2 * (rho_l - rho_g) * sigma / rho_l ** 2
    return float(1.53 * radicand ** 0.25 * 3600.0)


def inclination_factor_along_hole(inclination_deg: float) -> float:
    """Hasan & Kabir: rise velocity along the hole / vertical rise velocity."""
    theta = math.radians(inclination_deg)
    return float(math.sqrt(max(0.0, math.cos(theta))) * (1.0 + math.sin(theta)) ** 1.2)


def inclination_factor_vertical(inclination_deg: float) -> float:
    """TVD rise rate / vertical-hole rise velocity: the along-hole factor x cos(theta)."""
    return inclination_factor_along_hole(inclination_deg) * max(0.0, math.cos(math.radians(inclination_deg)))



def pressure_buildup_rate_psi_per_hr(
    mud_weight_ppg: float,
    migration_velocity_ft_per_hr: float = STANDARD_FIELD_GAS_VELOCITY_FT_PER_HR,
) -> int:
    """Calculates shut-in casing pressure rise rate (psi/hr) due to unexpanded gas migration.

        dP/dt = 0.052 x MW x V_migration
    """
    if mud_weight_ppg <= 0 or migration_velocity_ft_per_hr <= 0:
        raise ValueError("Mud weight and migration velocity must be positive.")
    rate = PSI_PER_FT_PER_PPG * mud_weight_ppg * migration_velocity_ft_per_hr
    return round_to_whole_number(rate)


def time_to_depth_hours(distance_ft: float, migration_velocity_ft_per_hr: float) -> float:
    """Calculates time in hours for migrating gas to traverse a distance."""
    if distance_ft <= 0 or migration_velocity_ft_per_hr <= 0:
        raise ValueError("Distance and velocity must be positive.")
    return round_to_hundredth(distance_ft / migration_velocity_ft_per_hr)


def evaluate_gas_migration(
    mud_weight_ppg: float,
    bit_tvd_ft: float,
    shoe_tvd_ft: float,
    initial_sicp_psi: float,
    inclination_deg: float = 0.0,
    use_field_rule_of_thumb: bool = False,
) -> Dict[str, Any]:
    """Evaluates gas migration velocity, surface pressure rise, and critical arrival times.

    Returns:
        Dictionary with velocity, pressure accumulation rate, time to shoe,
        and time to surface BOP stack.
    """
    if bit_tvd_ft <= shoe_tvd_ft or shoe_tvd_ft <= 0:
        raise ValueError("Bit TVD must be greater than shoe TVD, and shoe TVD must be positive.")

    if use_field_rule_of_thumb:
        velocity = STANDARD_FIELD_GAS_VELOCITY_FT_PER_HR
    else:
        velocity = gas_migration_velocity_ft_per_hr(
            mud_weight_ppg=mud_weight_ppg, inclination_deg=inclination_deg
        )

    if velocity < 1.0:      # horizontal: the gas does not rise in TVD
        return {
            "migration_velocity_ft_per_hr": velocity,
            "pressure_rise_rate_psi_per_hr": 0,
            "time_to_casing_shoe_hr": None,
            "time_to_casing_shoe_min": None,
            "time_to_surface_bop_hr": None,
            "time_to_surface_bop_min": None,
            "initial_sicp_psi": initial_sicp_psi,
            "projected_sicp_at_shoe_psi": None,
            "note": "Horizontal hole: no vertical migration, so no pressure rise or arrival time.",
        }

    dp_dt = pressure_buildup_rate_psi_per_hr(mud_weight_ppg, velocity)
    t_shoe = time_to_depth_hours(bit_tvd_ft - shoe_tvd_ft, velocity)
    t_surface = time_to_depth_hours(bit_tvd_ft, velocity)

    return {
        "migration_velocity_ft_per_hr": velocity,
        "pressure_rise_rate_psi_per_hr": dp_dt,
        "time_to_casing_shoe_hr": t_shoe,
        "time_to_casing_shoe_min": round_to_whole_number(t_shoe * 60.0),
        "time_to_surface_bop_hr": t_surface,
        "time_to_surface_bop_min": round_to_whole_number(t_surface * 60.0),
        "initial_sicp_psi": initial_sicp_psi,
        "projected_sicp_at_shoe_psi": round_to_whole_number(initial_sicp_psi + dp_dt * t_shoe),
    }
