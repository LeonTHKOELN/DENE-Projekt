"""Tests für den Export der Tarifparameter."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("tarif_export", ROOT / "tools/tarif/excel_to_csv.py")
tarif_export = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tarif_export)


def test_excel_liefert_alle_tarifparameter():
    daten, errors = tarif_export.read_excel(tarif_export.DEFAULT_XLSX)
    assert errors == []
    w = daten["werte"]
    assert w["netz_m3_nt"] < w["netz_m3_st"] < w["netz_m3_ht"]
    assert w["ht_beginn"] == "17:00" and w["nt_ende"] == "05:45"


def test_csv_ist_aktuell(tmp_path):
    """Die CSV im Repo entspricht der Excel (sonst Aktion bzw. Skript laufen lassen)."""
    daten, _ = tarif_export.read_excel(tarif_export.DEFAULT_XLSX)
    out = tmp_path / "tarif.csv"
    tarif_export.write_csv(daten, out)
    assert out.read_text(encoding="utf-8-sig") == tarif_export.DEFAULT_CSV.read_text(encoding="utf-8-sig")
