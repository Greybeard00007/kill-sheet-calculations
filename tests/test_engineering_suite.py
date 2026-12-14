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
    return {(r[0], r[1]): r for r in spot_check.evaluate(str(path))}


def _check_id(check):
    return f"{check[0]}: {check[1]}"


@pytest.mark.parametrize("check", spot_check.CHECKS, ids=_check_id)
def test_spot_check_values(spot_results, check):
    sheet, label, expected, tol = check
    if (sheet, label) in spot_check.KNOWN_ISSUES:
        pytest.xfail(spot_check.KNOWN_ISSUES[(sheet, label)])  # strict: see test_known_issues_still_fail
    _sheet, _label, addr, got, _expected, _tol, ok = spot_results[(sheet, label)]
    assert addr is not None, f"Missing {label!r} on sheet {sheet!r}"
    assert got is not None, f"No value in {sheet}!{addr}"
    assert ok, f"{sheet}!{addr} {label}: got {got}, expected {expected} (rel tol {tol})"


def test_known_issues_still_fail(spot_results):
    """When a known issue is fixed, its check passes: remove it from KNOWN_ISSUES."""
    for key, reason in spot_check.KNOWN_ISSUES.items():
        assert not spot_results[key][6], f"{key} now passes - remove it from KNOWN_ISSUES ({reason})"
