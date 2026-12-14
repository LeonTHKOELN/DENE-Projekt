"""Tests der Startzeit-Empfehlung mit Handrechnungen."""
import pytest

from dene import waschmaschine as wm

G = wm.Geraet(energie_kwh=1.0, dauer_min=57, startvorwahl_max_h=24,
              startvorwahl_schritt_bis_3h_min=30, startvorwahl_schritt_ab_3h_min=60)
T0 = 1_800_000_000 // 900 * 900          # beliebige volle Viertelstunde


def test_startvorwahl_raster():
    d = wm.startvorwahlen_min(G)
    assert d[:8] == [0, 30, 60, 90, 120, 150, 180, 240]
    assert d[-1] == 1440 and len(d) == 1 + 6 + 21


def test_kosten_anteilig_handrechnung():
    """57 min ab voller Viertelstunde: 15/57 je der ersten drei, 12/57 in der vierten."""
    ts = [T0 + i * 900 for i in range(4)]
    p = [10.0, 20.0, 30.0, 40.0]
    erwartet = (15 * 10 + 15 * 20 + 15 * 30 + 12 * 40) / 57
    assert wm.kosten_ct(T0, G, ts, p) == pytest.approx(erwartet)


def test_kosten_start_mitten_in_viertelstunde():
    """Start 5 min nach Viertelstundenbeginn: 10 + 15 + 15 + 15 + 2 min."""
    ts = [T0 + i * 900 for i in range(5)]
    p = [10.0, 20.0, 30.0, 40.0, 50.0]
    erwartet = (10 * 10 + 15 * 20 + 15 * 30 + 15 * 40 + 2 * 50) / 57
    assert wm.kosten_ct(T0 + 300, G, ts, p) == pytest.approx(erwartet)


def test_konstanter_preis_gibt_energie_mal_preis():
    ts = [T0 + i * 900 for i in range(10)]
    assert wm.kosten_ct(T0 + 123, G, ts, [30.0] * 10) == pytest.approx(30.0)


def test_fehlender_preis():
    assert wm.kosten_ct(T0, G, [T0, T0 + 900], [10.0, 10.0]) is None


def test_empfehlung_findet_guenstiges_fenster():
    """Preis 40 ct, nur 3–5 h später 20 ct: beste Startvorwahl 3 h, Ersparnis 20 ct bei 1 kWh."""
    ts = [T0 + i * 900 for i in range(40)]
    p = [20.0 if 12 <= i < 20 else 40.0 for i in range(40)]
    e = wm.empfehlung({"unix_seconds": ts, "gesamt": p}, G, T0)
    assert e["jetzt_kosten_ct"] == pytest.approx(40.0)
    assert e["beste_startvorwahl_min"] == 180 and e["beste_kosten_ct"] == pytest.approx(20.0)
    assert e["ersparnis_ct"] == pytest.approx(20.0) and e["ersparnis_prozent"] == 50.0
    assert all(o["start"] + 57 * 60 <= ts[-1] + 900 for o in e["optionen"])   # nur bekannte Preise


def test_gleichstand_nimmt_fruehesten_start():
    ts = [T0 + i * 900 for i in range(40)]
    e = wm.empfehlung({"unix_seconds": ts, "gesamt": [30.0] * 40}, G, T0)
    assert e["beste_startvorwahl_text"] == "sofort" and e["ersparnis_ct"] == 0


def test_repo_csv():
    g = wm.geraet_lesen()
    assert g.dauer_min == 57
