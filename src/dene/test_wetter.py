"""Tests für wetter.py mit einer nachgebauten Open-Meteo-Antwort (kein Netzzugriff)."""
import math
from datetime import timedelta

import pytest

from dene import energy_charts as ec
from dene import wetter

VH = 900


def fake_api(heute, gti_spitze=800.0):
    """Gestern bis Ende morgen; Strahlung als Sinusbogen 8–16 Uhr, Zeitstempel = Intervall-ENDE (wie API)."""
    t0 = ec.tagesbeginn_unix(heute - timedelta(days=1))
    t1 = ec.tagesbeginn_unix(heute + timedelta(days=2))
    ende = list(range(t0 + VH, t1 + VH, VH))
    def bogen(t_end):
        h = ((t_end - VH - t0) % 86400) / 3600 + 0.125    # Mitte des Intervalls in Stunden
        return round(gti_spitze * math.sin(math.pi * (h - 8) / 8), 1) if 8 <= h <= 16 else 0.0
    gti = [bogen(t) for t in ende]
    stunden = list(range(t0, t1, 3600))
    return {"minutely_15": {"time": ende, "global_tilted_irradiance": gti,
                            "shortwave_radiation": [g * 0.8 for g in gti],
                            "direct_radiation": [g * 0.5 for g in gti], "diffuse_radiation": [g * 0.3 for g in gti],
                            "sunshine_duration": [VH if g > 120 else 0 for g in gti]},
            "hourly": {"time": stunden, "temperature_2m": [5.0] * len(stunden), "cloud_cover": [40] * len(stunden)}}


@pytest.fixture
def jetzt():
    return ec.tagesbeginn_unix(ec.heute_lokal()) + 12 * 3600 + 5 * 60    # heute 12:05


def test_standort_aus_csv():
    s = wetter.standort_lesen()
    assert 47 < s.breitengrad < 55 and 5 < s.laengengrad < 16      # in Deutschland
    p = wetter.parameter(s)
    assert p["tilt"] == s.neigung_grad and p["azimuth"] == s.azimut_grad and p["timeformat"] == "unixtime"


def test_zeitstempel_auf_intervallbeginn(jetzt):
    roh = fake_api(ec.heute_lokal(jetzt))
    v, _ = wetter.aufbereiten(roh)
    assert v["unix_seconds"][0] == roh["minutely_15"]["time"][0] - VH
    assert v["unix_seconds"][0] == ec.tagesbeginn_unix(ec.heute_lokal(jetzt) - timedelta(days=1))


def test_tagessumme_analytisch(jetzt):
    """Integral eines Sinusbogens: 800 W/m² · 8 h · 2/π = 4,07 kWh/m²."""
    v, s = wetter.aufbereiten(fake_api(ec.heute_lokal(jetzt)))
    k = wetter.kennzahlen(v, s, jetzt)
    assert k["gti_heute_kwh_m2"] == pytest.approx(0.8 * 8 * 2 / math.pi, rel=0.01)
    assert k["gti_morgen_kwh_m2"] == pytest.approx(k["gti_heute_kwh_m2"], abs=0.01)
    assert k["ghi_heute_kwh_m2"] == pytest.approx(0.8 * k["gti_heute_kwh_m2"], rel=0.01)
    assert k["jetzt_ab"] == "12:00" and k["gti_jetzt"] > 790          # Mittag = Spitze
    assert k["gti_max_morgen_zeit"] in ("11:45", "12:00")
    assert 0 < k["sonne_heute_h"] <= 8
    assert k["temperatur_jetzt"] == 5.0 and k["bewoelkung_jetzt"] == 40


def test_zwischenspeicher_und_fehler(tmp_path, jetzt):
    datei = tmp_path / "w.json"
    aufrufe = []
    def ok(p):
        aufrufe.append(p)
        return fake_api(ec.heute_lokal(jetzt))
    s = wetter.standort_lesen()
    p = wetter.parameter(s)
    wetter.aktualisieren(p, jetzt, ok, datei)
    wetter.aktualisieren(p, jetzt + 600, ok, datei)                   # < 15 min: kein neuer Abruf
    assert len(aufrufe) == 1
    def kaputt(p):
        raise OSError("Netz weg")
    c = wetter.aktualisieren(p, jetzt + 1000, kaputt, datei)          # Fehler: alter Stand bleibt
    assert "daten" in c and "Netz weg" in c["fehler"]
    wetter.aktualisieren(p, jetzt + 1100, ok, datei)                   # < 5 min nach Fehler: warten
    assert len(aufrufe) == 1


def test_ausgabe_ohne_daten(tmp_path, jetzt):
    def kaputt(p):
        raise OSError("Netz weg")
    out = wetter.ausgabe(jetzt, kaputt, tmp_path / "w.json")
    assert out["stand"] == "keine Daten"
