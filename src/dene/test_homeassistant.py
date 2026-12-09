"""Ende-zu-Ende-Test der Home-Assistant-Schnittstelle mit nachgebauten API-Antworten."""
import json
from datetime import timedelta

from dene import energy_charts as ec
from dene.homeassistant import ausgabe


def test_alle_befehle_liefern_json(tmp_path):
    jetzt = ec.tagesbeginn_unix(ec.heute_lokal()) + 13 * 3600.0     # heute 13:00
    heute = ec.heute_lokal(jetzt)
    t0 = ec.tagesbeginn_unix(heute - timedelta(days=1))
    ts = [t0 + 900 * i for i in range(4 * 37)]                      # gestern 0:00 bis heute 13:00
    wind = [8000.0] * (len(ts) - 2) + [None, None]                  # Wind noch nicht veröffentlicht
    antwort = {
        "/public_power": {"unix_seconds": ts, "production_types": [
            {"name": "Wind onshore", "data": wind}, {"name": "Fossil gas", "data": [16000.0] * len(ts)},
            {"name": "Load", "data": [60000.0] * len(ts)}]},
        "/price": {"unix_seconds": ts, "price": [95.0] * len(ts)},
        "/public_power_forecast": {"unix_seconds": ts, "forecast_values": [1.0] * len(ts)},
    }
    sp = ec.Zwischenspeicher(tmp_path)
    for k, a in enumerate(ec.standard_abfragen(heute)):
        sp.schreiben(a.name, a.params, antwort[a.pfad], jetzt - 10 * k)

    s = ausgabe("strommix", sp, jetzt, abruf=lambda *_: (_ for _ in ()).throw(AssertionError("kein Abruf")))
    d = s["details"]
    assert d["ee_anteil"] == round(8 / 24 * 100, 1)                 # nicht durch fehlenden Wind verfälscht
    assert d["boersenpreis"] == 9.5
    assert all(a["aktuell"] for a in s["abrufe"])
    e = ausgabe("erzeugung", sp, jetzt)
    assert e["unix_seconds"][-1] == ts[-3]
    p = ausgabe("preis", sp, jetzt)
    assert p["preis"]["ct_kwh"][0] == 9.5 and p["lcoe"]["lcoe"]
    assert ausgabe("prognose", sp, jetzt)["last"]["mw"]
    k = ausgabe("endkundenpreis", sp, jetzt)
    assert k["standard"]["gesamt"] and k["modul3"]["gesamt"]
    assert k["kennzahlen"]["modul3"]["jetzt_stufe"] == "ST"          # 13:00 Uhr
    assert k["kennzahlen"]["ersparnis_modul3_jetzt"] == 0.0           # ST = Standardpreis
    json.dumps([s, e, p, k])
