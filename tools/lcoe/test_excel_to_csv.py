"""Tests für tools/lcoe/excel_to_csv.py (ausführen mit: pytest)."""
import importlib.util
import shutil
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("excel_to_csv", ROOT / "tools/lcoe/excel_to_csv.py")
excel_to_csv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(excel_to_csv)

from dene.lcoe import parameter_lesen


def test_repo_excel_is_valid_and_matches_csv(tmp_path):
    """Die Excel im Repo ist fehlerfrei und erzeugt dieselben Werte wie die CSV im Repo."""
    rows, errors = excel_to_csv.read_excel(excel_to_csv.DEFAULT_XLSX)
    assert errors == []
    out = tmp_path / "lcoe.csv"
    excel_to_csv.write_csv(rows, out)
    assert parameter_lesen(out).ansatz == parameter_lesen(ROOT / "daten/parameter/lcoe.csv").ansatz


def test_invalid_values_are_rejected(tmp_path):
    """Min > Max und Wert ohne Quelle werden gemeldet, die CSV wird nicht geschrieben."""
    xlsx = tmp_path / "lcoe.xlsx"
    shutil.copy(excel_to_csv.DEFAULT_XLSX, xlsx)
    wb = load_workbook(xlsx)
    ws = wb[excel_to_csv.SHEET]
    for r in range(1, ws.max_row + 1):
        if ws.cell(r, 1).value == "Fossil oil":
            ws.cell(r, 3).value, ws.cell(r, 4).value, ws.cell(r, 5).value = 30, 20, 25
            ws.cell(r, 7).value = None   # Quelle entfernen
    wb.save(xlsx)
    rows, errors = excel_to_csv.read_excel(xlsx)
    assert any("Min (30.0) > Max (20.0)" in e for e in errors)
    assert any("ohne Quelle" in e for e in errors)
    out = tmp_path / "out.csv"
    assert excel_to_csv.main(["x", str(xlsx), str(out)]) == 1
    assert not out.exists()


def test_alle_15_kategorien_und_im_mix(tmp_path):
    """Jede Erzeugungsart von Energy-Charts hat eine Zeile; Pumpspeicher ist nicht im Mix."""
    from dene.kategorien import KATEGORIEN
    rows, errors = excel_to_csv.read_excel(excel_to_csv.DEFAULT_XLSX)
    assert errors == []
    assert {r["energy_charts_name"] for r in rows} == {k.key for k in KATEGORIEN}
    pump = next(r for r in rows if r["energy_charts_name"] == "Hydro pumped storage")
    assert pump["im_mix"] == "nein"


def test_weitere_blaetter_stoeren_nicht(tmp_path):
    """Bruno kann eigene Blätter ergänzen – gelesen wird nur LCOE_EnergyCharts."""
    from openpyxl import Workbook
    quelle = load_workbook(excel_to_csv.DEFAULT_XLSX, data_only=True)[excel_to_csv.SHEET]
    wb = Workbook()
    wb.active.title = "Netzentgelte"
    wb.active["A1"] = "energy_charts_name"          # sieht aus wie unsere Kopfzeile – darf nicht stören
    ziel = wb.create_sheet(excel_to_csv.SHEET)
    for row in quelle.iter_rows(values_only=True):  # nur Werte (wie eine in Excel gespeicherte Datei)
        ziel.append(row)
    xlsx = tmp_path / "mit_blatt.xlsx"
    wb.save(xlsx)
    rows, errors = excel_to_csv.read_excel(xlsx)
    assert errors == [] and len(rows) == 15
