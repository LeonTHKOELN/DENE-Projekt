"""Tests für dene.lcoe (ausführen mit: pytest)."""
from pathlib import Path

from dene.lcoe import LcoeParameter, STANDARD_CSV, lcoe_mix, parameter_lesen


def test_repo_csv_ist_gueltig():
    """Die gepflegte CSV ist fehlerfrei lesbar und plausibel (Min ≤ Ansatz ≤ Max)."""
    p = parameter_lesen(STANDARD_CSV)
    assert p.fehler == []
    assert p.ansatz
    for key, wert in p.ansatz.items():
        assert 0 < wert < 100, key
        assert p.min_wert(key) <= wert <= p.max_wert(key), key


def test_deutsches_excel_format(tmp_path: Path):
    f = tmp_path / "lcoe.csv"
    f.write_text("energy_charts_name;lcoe_min_ct_kwh;lcoe_max_ct_kwh;lcoe_ansatz_ct_kwh\n"
                 "Solar;4,1;14,4;9,25\nOthers;;;\n", encoding="utf-8-sig")
    p = parameter_lesen(f)
    assert p.ansatz == {"Solar": 9.25}
    assert p.minimum["Solar"] == 4.1


def test_unlesbare_zahl_wird_gemeldet(tmp_path: Path):
    f = tmp_path / "lcoe.csv"
    f.write_text("energy_charts_name,lcoe_min_ct_kwh,lcoe_max_ct_kwh,lcoe_ansatz_ct_kwh\n"
                 "Solar,4.1,14.4,9.25\nFossil gas,x,18.1,14.5\n", encoding="utf-8")
    p = parameter_lesen(f)
    assert p.ansatz == {"Solar": 9.25}
    assert len(p.fehler) == 1


def test_fehlende_datei_stuerzt_nicht_ab(tmp_path: Path):
    assert parameter_lesen(tmp_path / "gibtsnicht.csv").fehler


def test_lcoe_mix_von_hand_nachgerechnet():
    """2 GW à 10 ct + 3 GW à 20 ct = 16 ct/kWh; Art ohne Wert und negative Leistung zählen nicht."""
    p = LcoeParameter(ansatz={"A": 10, "B": 20}, minimum={"A": 5}, maximum={"B": 30})
    m = lcoe_mix({"A": 2000, "B": 3000, "C": 9999, "D": -50}, p)
    assert m["lcoe_mix"] == 16
    assert m["lcoe_mix_min"] == (2000 * 5 + 3000 * 20) / 5000     # B ohne Min -> Ansatz
    assert m["lcoe_mix_max"] == (2000 * 10 + 3000 * 30) / 5000    # A ohne Max -> Ansatz
    assert m["abgedeckt_mw"] == 5000


def test_lcoe_mix_ohne_erzeugung():
    assert lcoe_mix({}, LcoeParameter(ansatz={"A": 1}))["lcoe_mix"] is None


def test_nicht_im_mix_wird_nicht_gewichtet(tmp_path: Path):
    f = tmp_path / "lcoe.csv"
    f.write_text("energy_charts_name;lcoe_ansatz_ct_kwh;im_mix\nA;10;ja\nPump;22;nein\n", encoding="utf-8")
    p = parameter_lesen(f)
    assert p.ansatz == {"A": 10, "Pump": 22} and not p.im_mix("Pump")
    assert lcoe_mix({"A": 1000, "Pump": 1000}, p)["lcoe_mix"] == 10
