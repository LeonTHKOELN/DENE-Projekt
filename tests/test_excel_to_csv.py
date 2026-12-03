"""Tests für tools/excel_to_csv.py (ausführen mit: pytest)."""
import importlib.util
import shutil
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("excel_to_csv", ROOT / "tools/excel_to_csv.py")
excel_to_csv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(excel_to_csv)
spec2 = importlib.util.spec_from_file_location("read_lcoe", ROOT / "homeassistant/scripts/read_lcoe.py")
read_lcoe = importlib.util.module_from_spec(spec2)
spec2.loader.exec_module(read_lcoe)


def test_repo_excel_is_valid_and_matches_csv(tmp_path):
    """Die Excel im Repo ist fehlerfrei und erzeugt dieselben Werte wie die CSV im Repo."""
    rows, errors = excel_to_csv.read_excel(excel_to_csv.DEFAULT_XLSX)
    assert errors == []
    out = tmp_path / "lcoe.csv"
    excel_to_csv.write_csv(rows, out)
    assert read_lcoe.read_lcoe(out)["lcoe"] == read_lcoe.read_lcoe(ROOT / "daten/parameter/lcoe.csv")["lcoe"]


def test_invalid_values_are_rejected(tmp_path):
    """Min > Max und Wert ohne Quelle werden gemeldet, die CSV wird nicht geschrieben."""
    xlsx = tmp_path / "lcoe.xlsx"
    shutil.copy(excel_to_csv.DEFAULT_XLSX, xlsx)
    wb = load_workbook(xlsx)
    ws = wb["LCOE"]
    for r in range(1, ws.max_row + 1):
        if ws.cell(r, 1).value == "Fossil oil":
            ws.cell(r, 3).value, ws.cell(r, 4).value, ws.cell(r, 5).value = 30, 20, 25
    wb.save(xlsx)
    rows, errors = excel_to_csv.read_excel(xlsx)
    assert any("Min (30.0) > Max (20.0)" in e for e in errors)
    assert any("ohne Quelle" in e for e in errors)
    out = tmp_path / "out.csv"
    assert excel_to_csv.main(["x", str(xlsx), str(out)]) == 1
    assert not out.exists()
