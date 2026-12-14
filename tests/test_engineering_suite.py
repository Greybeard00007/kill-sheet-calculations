"""Tests for the 45-module Drilling, Completion & Well Intervention (CWI) Suite.

Skipped when ``openpyxl`` is not installed so the core ``killsheet`` test suite
remains runnable with zero third-party packages.
"""

from __future__ import annotations

import importlib

import pytest

openpyxl = pytest.importorskip("openpyxl")

import build  # noqa: E402
import spot_check  # noqa: E402
from suite.sheets import cover  # noqa: E402


@pytest.fixture(scope="module")
def built_workbook():
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for mod_name in build.SHEET_MODULES:
        mod = importlib.import_module(f"suite.sheets.{mod_name}")
        mod.build(wb)
    cover.build(wb)
    for ws in wb.worksheets:
        build.add_status_formatting(ws)
    return wb


def test_all_45_engineering_sheets_build_cleanly(built_workbook):
    # 45 domain sheets in SHEET_MODULES + 1 Cover sheet = 46 total sheets
    assert len(build.SHEET_MODULES) == 45
    assert len(built_workbook.sheetnames) == 46
    assert built_workbook.sheetnames[0] == "Cover"


def test_cwi_intervention_and_completion_sheets_present(built_workbook):
    names = set(built_workbook.sheetnames)
    expected_cwi_and_drilling = {
        "Kill Sheet",
        "Kill Sheet - Subsea",
        "Well Control",
        "Coiled Tubing",
        "Wireline",
        "Snubbing & Hydraulic Workover",
        "Well Kill - Interventions",
        "Surface Rig-Up",
        "Fishing & Stuck Pipe",
        "Tubing Stress Analysis",
        "Tubing & Packer Forces",
        "Completion Fluids & Brines",
        "Perforating",
        "Stimulation & Fracturing",
        "ESP Design",
        "Gas Lift Design",
        "Rod Pump Design",
        "Production Chemistry",
    }
    assert expected_cwi_and_drilling <= names


@pytest.fixture(scope="module")
def spot_results(built_workbook, tmp_path_factory):
    """Save the built workbook and recalculate it with `formulas`, as spot_check.py does."""
    pytest.importorskip("formulas")
    path = tmp_path_factory.mktemp("suite") / "petroleum_engineering_suite.xlsx"
    built_workbook.save(path)
    return str(path), {(r[0], r[1]): r for r in spot_check.evaluate(str(path))}


def _check_id(check):
    return f"{check[0]}: {check[1]}"


@pytest.mark.parametrize("check", spot_check.CHECKS, ids=_check_id)
def test_spot_check_values(spot_results, check):
    sheet, label, expected, tol = check
    if (sheet, label) in spot_check.KNOWN_ISSUES:
        pytest.xfail(spot_check.KNOWN_ISSUES[(sheet, label)])  # strict: see test_known_issues_still_fail
    _sheet, _label, addr, got, _expected, _tol, ok = spot_results[1][(sheet, label)]
    assert addr is not None, f"Missing {label!r} on sheet {sheet!r}"
    assert got is not None, f"No value in {sheet}!{addr}"
    assert ok, f"{sheet}!{addr} {label}: got {got}, expected {expected} (rel tol {tol})"


def test_known_issues_still_fail(spot_results):
    """When a known issue is fixed, its check passes: remove it from KNOWN_ISSUES."""
    for key, reason in spot_check.KNOWN_ISSUES.items():
        assert not spot_results[1][key][6], f"{key} now passes - remove it from KNOWN_ISSUES ({reason})"


@pytest.mark.parametrize("omw, tvd, sidpp, shoe_tvd, lot_emw, pump, string_bbl", [
    (10.0, 10000, 520, 5000, 14.55, 0.1, 100.03),    # exact KMW 11.0; LOT EMW not on 0.1; 1000.3 stk
    (12.5, 11500, 700, 5150, 14.6, 0.119, 193.6),    # ordinary well
    (9.6, 8000, 250, 4000, 13.04, 0.0839, 120.08),   # 1431.2 stk; MAASP 717.6 -> 717
])
def test_suite_kill_sheet_matches_the_python_engine(spot_results, omw, tvd, sidpp, shoe_tvd, lot_emw, pump,
                                                    string_bbl):
    """Audit M1: the workbook's Kill Sheet tab rounds exactly like the Python engine.

    The inputs are chosen so the old rules (MAASP up, KMW plain ROUNDUP, strokes up)
    give different answers from the engine's.
    """
    from killsheet.formulas import kill_mud_weight, maasp
    from killsheet.rounding import round_down_to_tenth, round_to_whole_number

    got = spot_check.calculate_with(
        spot_results[0], "Kill Sheet",
        {"Current mud weight (OMW)": omw, "Bit / hole true vertical depth (TVD)": tvd,
         "Shut-in drill pipe pressure (SIDPP)": sidpp, "Casing shoe TVD": shoe_tvd,
         "LOT / FIT equivalent mud weight": lot_emw, "Pump output": pump, "Drill string volume": string_bbl},
        ["Kill mud weight (rounded up)", "MAASP (initial, with current mud)", "MAASP with kill mud",
         "Strokes surface to bit"],
    )
    kmw = kill_mud_weight(sidpp, tvd, omw)
    mamw = round_down_to_tenth(lot_emw)
    assert got["Kill mud weight (rounded up)"] == kmw
    assert got["MAASP (initial, with current mud)"] == maasp(mamw, omw, shoe_tvd)
    assert got["MAASP with kill mud"] == maasp(mamw, kmw, shoe_tvd)
    assert got["Strokes surface to bit"] == round_to_whole_number(string_bbl / pump)
