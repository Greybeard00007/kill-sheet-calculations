"""Command-line interface (CLI) for the Kill Sheet Calculator and Well Engineering Suite."""

import argparse

from killsheet import __version__
from killsheet.kick_tolerance import kick_tolerance_summary
from killsheet.kill_sheet import DRILLERS, WAIT_AND_WEIGHT
from killsheet.simulator import WellKillSimulator
from killsheet.subsea import subsea_kill_summary
from killsheet.tripping import trip_slug_summary


def _load_well(path):
    """The WELL dict of an example file such as examples/example_well.py."""
    import importlib.util
    import os
    import sys

    folder = os.path.dirname(os.path.abspath(path))   # examples import kill_sheet_printer beside them
    if folder not in sys.path:
        sys.path.insert(0, folder)
    spec = importlib.util.spec_from_file_location("simulated_well", path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"Can't load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.WELL


def cmd_simulate(args):
    """Run the rig-floor simulator on an example well's kill sheet."""
    method = {"drillers": DRILLERS, "wait-and-weight": WAIT_AND_WEIGHT}.get(args.method)
    try:
        sim = WellKillSimulator(_load_well(args.well), method=method)
    except (ValueError, FileNotFoundError) as error:
        raise SystemExit(f"Can't simulate {args.well}: {error}") from error
    except TypeError as error:
        raise SystemExit(f"Can't simulate {args.well}: the simulator needs a Driller's or Wait and "
                         f"Weight kill sheet well ({error})") from error

    if args.interactive:
        print("Rig-floor kill simulator. Enter strokes to pump, optionally followed by the choke "
              "pressure to hold (e.g. '200' or '200 650'). 'q' quits.")
        print(sim.render_dashboard(sim.step(0)))
        while sim.cumulative_strokes < sim.total_strokes:
            try:
                parts = input("\nstrokes [choke psi]: ").strip().split()
            except (EOFError, KeyboardInterrupt):
                break
            if parts and parts[0].lower() in ("q", "quit", "exit"):
                break
            try:
                delta = int(parts[0]) if parts else 100
                choke = float(parts[1]) if len(parts) > 1 else None
            except ValueError:
                print("Enter a whole number of strokes, and optionally a choke pressure.")
                continue
            print(sim.render_dashboard(sim.step(delta, choke)))
        print("Simulation ended.")
    else:
        print(f"KILL SIMULATION ({sim.method}) - choke held on the forecast")
        last = 0
        for point in sim.points:
            if point["strokes"] > last:
                print(sim.render_dashboard(sim.step(point["strokes"] - last)))
                last = point["strokes"]


def cmd_subsea(args):
    """Run subsea well control calculations."""
    res = subsea_kill_summary(
        original_mud_weight_ppg=args.omw,
        tvd_ft=args.tvd,
        shoe_tvd_ft=args.shoe_tvd,
        lot_emw_ppg=args.lot,
        sidpp_psi=args.sidpp,
        sicp_psi=args.sicp,
        scr_pressure_psi=args.scr,
        pump_output_bbl_per_stk=args.pump_output,
        choke_line_id_in=args.cl_id,
        choke_line_length_ft=args.cl_len,
        clf_psi=args.clf,
        water_depth_ft=args.water_depth,
        air_gap_ft=args.air_gap,
    )
    print("SUBSEA WELL CONTROL SUMMARY")
    print("=" * 60)
    print(f"Kill Mud Weight:             {res['kill_mud_weight_ppg']:.1f} ppg")
    print(f"Static MAASP:                {res['static_maasp_psi']:,} psi")
    print(f"Dynamic MAASP:               {res['dynamic_maasp_psi']:,} psi (CLF: {res['choke_line_friction_psi']:,} psi)")
    print(f"Choke Pressure at Ramp:      {res['choke_pressure_at_kill_rate_psi']:,} psi (SICP - CLF)")
    print(f"Choke Line Volume:           {res['choke_line_volume_bbl']:.1f} bbl ({res['choke_line_strokes']:,} strokes)")
    print(f"Riser Margin MW:             {res['riser_margin_mud_weight_ppg']:.1f} ppg (+{res['riser_margin_delta_ppg']:.1f} ppg)")
    print(f"Post-Disconnect BHP:         {res['post_disconnect_bhp_psi']:,} psi")
    print(f"Disconnect Status:           {res['disconnect_overbalance_psi']:,} psi vs formation")


def cmd_tripping(args):
    """Run tripping and slug calculations."""
    res = trip_slug_summary(
        desired_dry_pipe_ft=args.dry_pipe,
        dp_capacity_bbl_per_ft=args.dp_cap,
        original_mud_weight_ppg=args.omw,
        slug_weight_ppg=args.slug_mw,
        pump_output_bbl_per_stk=args.pump_output,
    )
    print("TRIPPING & SLUG OPERATIONS")
    print("=" * 60)
    print(f"Desired Dry Pipe:            {res['desired_dry_pipe_ft']:,} ft")
    print(f"Slug Volume Required:        {res['slug_volume_bbl']:.1f} bbl")
    print(f"Slug Length in Pipe:         {res['slug_length_ft']:,} ft")
    print(f"Pit Gain from U-Tubing:      {res['pit_gain_bbl']:.1f} bbl")
    if res["pump_strokes"]:
        print(f"Pump Strokes to Displace:    {res['pump_strokes']:,} strokes")


def cmd_kick_tolerance(args):
    """Run kick tolerance calculations."""
    res = kick_tolerance_summary(
        mud_weight_ppg=args.mw,
        tvd_ft=args.tvd,
        shoe_tvd_ft=args.shoe_tvd,
        lot_emw_ppg=args.lot,
        sidpp_psi=args.sidpp,
        annular_capacity_bbl_per_ft=args.ann_cap,
        bha_annular_capacity_bbl_per_ft=args.bha_cap,
        bha_length_ft=args.bha_len,
    )
    print("KICK TOLERANCE & CASING SEAT DRILLING WINDOW")
    print("=" * 60)
    print(f"Kick Intensity:              {res['kick_intensity_ppg']:.1f} ppg")
    print(f"Equivalent Pore Pressure:    {res['equivalent_pore_pressure_ppg']:.1f} ppg")
    print(f"Formation Pressure:          {res['formation_pressure_psi']:,} psi")
    print(f"Shoe Fracture Pressure:      {res['shoe_fracture_pressure_psi']:,} psi")
    print(f"Shoe MAASP:                  {res['shoe_maasp_psi']:,} psi")
    print(f"Max Gas Height at Shoe:      {res['max_gas_height_at_shoe_ft']:,} ft")
    print(f"Shoe case (gas at shoe):     {res['kick_tolerance_shoe_case_bbl']:.1f} bbl")
    print(f"Bottom case (around BHA):    {res['kick_tolerance_bottom_case_bbl']:.1f} bbl")
    print(f"Kick Tolerance (Bottomhole): {res['kick_tolerance_bottomhole_bbl']:.1f} bbl ({res['governing_case']} case governs)")


def build_parser():
    parser = argparse.ArgumentParser(
        prog="killsheet",
        description="Kill Sheet Calculator & Petroleum Engineering Suite CLI",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", help="Available subcommands")

    # Subsea command
    subsea_p = subparsers.add_parser("subsea", help="Calculate subsea well control, CLF, and riser margin")
    subsea_p.add_argument("--omw", type=float, default=12.0, help="Original mud weight (ppg)")
    subsea_p.add_argument("--tvd", type=float, default=10000, help="Total vertical depth (ft)")
    subsea_p.add_argument("--shoe-tvd", type=float, default=6000, help="Casing shoe TVD (ft)")
    subsea_p.add_argument("--lot", type=float, default=15.0, help="Shoe LOT/FIT (ppg EMW)")
    subsea_p.add_argument("--sidpp", type=float, default=500, help="SIDPP (psi)")
    subsea_p.add_argument("--sicp", type=float, default=700, help="SICP (psi)")
    subsea_p.add_argument("--scr", type=float, default=750, help="SCR pressure (psi)")
    subsea_p.add_argument("--pump-output", type=float, default=0.102, help="Pump output (bbl/stk)")
    subsea_p.add_argument("--cl-id", type=float, default=3.0, help="Choke line ID (in)")
    subsea_p.add_argument("--cl-len", type=float, default=1650, help="Choke line length (ft)")
    subsea_p.add_argument("--clf", type=float, default=250, help="Choke line friction (psi)")
    subsea_p.add_argument("--water-depth", type=float, default=1500, help="Water depth (ft)")
    subsea_p.add_argument("--air-gap", type=float, default=75, help="Air gap (ft)")
    subsea_p.set_defaults(func=cmd_subsea)

    # Tripping command
    trip_p = subparsers.add_parser("tripping", help="Calculate heavy slug volume, dry pipe height, and pit gain")
    trip_p.add_argument("--dry-pipe", type=float, default=250, help="Desired dry pipe height (ft)")
    trip_p.add_argument("--dp-cap", type=float, default=0.0178, help="Drill pipe capacity (bbl/ft)")
    trip_p.add_argument("--omw", type=float, default=10.0, help="Original mud weight (ppg)")
    trip_p.add_argument("--slug-mw", type=float, default=12.0, help="Slug mud weight (ppg)")
    trip_p.add_argument("--pump-output", type=float, default=0.102, help="Pump output (bbl/stk)")
    trip_p.set_defaults(func=cmd_tripping)

    # Kick tolerance command
    kt_p = subparsers.add_parser("kick-tolerance", help="Calculate kick tolerance and maximum gas influx volume")
    kt_p.add_argument("--mw", type=float, default=12.5, help="Mud weight (ppg)")
    kt_p.add_argument("--tvd", type=float, default=10000, help="Well TVD (ft)")
    kt_p.add_argument("--shoe-tvd", type=float, default=5000, help="Casing shoe TVD (ft)")
    kt_p.add_argument("--lot", type=float, default=14.5, help="Shoe fracture gradient (ppg EMW)")
    kt_p.add_argument("--sidpp", type=float, default=350, help="Anticipated SIDPP (psi)")
    kt_p.add_argument("--ann-cap", type=float, default=0.0459, help="Annular capacity at shoe (bbl/ft)")
    kt_p.add_argument("--bha-cap", type=float, default=None, help="Annular capacity around the BHA (bbl/ft), optional")
    kt_p.add_argument("--bha-len", type=float, default=None, help="BHA length (ft), optional")
    kt_p.set_defaults(func=cmd_kick_tolerance)

    # Simulator command
    sim_p = subparsers.add_parser("simulate", help="Rig-floor kill simulator on an example well's kill sheet")
    sim_p.add_argument("--well", default="examples/example_well.py",
                       help="Example file with a WELL dict (Driller's or Wait and Weight, with a pit gain)")
    sim_p.add_argument("--method", default=None, choices=["drillers", "wait-and-weight"],
                       help="Override the well's method")
    sim_p.add_argument("--interactive", action="store_true", help="Pump and set the choke step by step")
    sim_p.set_defaults(func=cmd_simulate)

    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if hasattr(args, "func"):
        args.func(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
