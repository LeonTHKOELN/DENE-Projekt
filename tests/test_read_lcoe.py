"""Tests für homeassistant/scripts/read_lcoe.py (ausführen mit: pytest)."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("read_lcoe", ROOT / "homeassistant/scripts/read_lcoe.py")
read_lcoe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(read_lcoe)


def test_repo_csv_is_valid():
    """Die gepflegte CSV muss fehlerfrei lesbar sein und plausible Werte enthalten."""
    r = read_lcoe.read_lcoe(ROOT / "daten/parameter/lcoe.csv")
    assert r["fehler"] == []
    assert r["n"] >= 1
    for name, ansatz in r["lcoe"].items():
        assert 0 < ansatz < 100, name
        if name in r["lcoe_min"] and name in r["lcoe_max"]:
            assert r["lcoe_min"][name] <= ansatz <= r["lcoe_max"][name], name


def test_german_excel_format(tmp_path):
    """Semikolon + Dezimalkomma (deutsches Excel)."""
    f = tmp_path / "lcoe.csv"
    f.write_text("energy_charts_name;lcoe_min_ct_kwh;lcoe_max_ct_kwh;lcoe_ansatz_ct_kwh\n"
                 "Solar;4,1;14,4;9,25\nOthers;;;\n", encoding="utf-8-sig")
    r = read_lcoe.read_lcoe(f)
    assert r["lcoe"] == {"Solar": 9.25}
    assert r["lcoe_min"]["Solar"] == 4.1


def test_comma_format_and_bad_value(tmp_path):
    """Komma-getrennt mit Dezimalpunkt; unlesbare Zahl wird gemeldet statt abzustürzen."""
    f = tmp_path / "lcoe.csv"
    f.write_text("energy_charts_name,lcoe_min_ct_kwh,lcoe_max_ct_kwh,lcoe_ansatz_ct_kwh\n"
                 "Solar,4.1,14.4,9.25\nFossil gas,x,18.1,14.5\n", encoding="utf-8")
    r = read_lcoe.read_lcoe(f)
    assert r["lcoe"] == {"Solar": 9.25}
    assert len(r["fehler"]) == 1
