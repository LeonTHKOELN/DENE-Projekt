"""Prüft, dass alle Diagramm-Funktionen des Dashboards mit echten Ausgaben der Python-Module laufen.

Führt die JavaScript-Generatoren (data_generator) mit Node.js aus; ohne Node wird der Test übersprungen.
"""
import json
import shutil
import subprocess
from datetime import timedelta
from pathlib import Path

import pytest
import yaml

from dene import energy_charts as ec
from dene.homeassistant import ausgabe
from dene.kategorien import KATEGORIEN
from dene import wetter
from dene.test_wetter import fake_api

ROOT = Path(__file__).resolve().parents[1]


def _speicher_fuellen(sp, heute, jetzt):
    def pp(a, b):
        t0 = ec.tagesbeginn_unix(heute + timedelta(days=a))
        t1 = min(ec.tagesbeginn_unix(heute + timedelta(days=b + 1)), int(jetzt))
        ts = list(range(t0, t1, 900))
        reihen = [{"name": k.key, "data": [1000.0] * len(ts)} for k in KATEGORIEN]
        return {"unix_seconds": ts, "production_types": reihen + [{"name": "Load", "data": [60000.0] * len(ts)},
                {"name": "Hydro pumped storage consumption", "data": [-2000.0] * len(ts)}]}
    morgen_ende = ec.tagesbeginn_unix(heute + timedelta(days=2))
    for a in ec.standard_abfragen(heute):
        if a.pfad == "/public_power":
            d = {"erzeugung_aktuell": pp(-1, 0), "erzeugung_vortag": pp(-2, -2), "erzeugung_woche": pp(-4, -3)}[a.name]
        elif a.pfad == "/price":
            ts = list(range(ec.tagesbeginn_unix(heute - timedelta(days=4)), morgen_ende, 900))
            d = {"unix_seconds": ts, "price": [90.0] * len(ts)}
        else:
            ts = list(range(int(jetzt) - 3600, morgen_ende, 900))
            d = {"unix_seconds": ts, "forecast_values": [5000.0] * len(ts)}
        sp.schreiben(a.name, a.params, d, jetzt)


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js nicht installiert")
def test_alle_diagrammreihen_liefern_werte(tmp_path):
    jetzt = ec.tagesbeginn_unix(ec.heute_lokal()) + 13 * 3600.0
    sp = ec.Zwischenspeicher(tmp_path)
    _speicher_fuellen(sp, ec.heute_lokal(jetzt), jetzt)
    out = {k: ausgabe(k, sp, jetzt) for k in ("strommix", "erzeugung", "preis", "prognose", "endkundenpreis", "waschmaschine")}
    states = {f"sensor.dene_{k}": {"attributes": v} for k, v in out.items()}
    states["sensor.lcoe_mix_aktuell"] = {"attributes": {"details": out["strommix"]["details"]}}
    states["input_boolean.dene_modul3"] = {"state": "on", "attributes": {}}
    w = wetter.ausgabe(jetzt, lambda p: fake_api(ec.heute_lokal(jetzt)), tmp_path / "wetter.json")
    states["sensor.dene_wetter_pv"] = {"attributes": w}

    reihen = []
    def suchen(x):
        if isinstance(x, dict):
            if "data_generator" in x:
                reihen.append((x["entity"], x["name"], x["data_generator"]))
            for v in x.values():
                suchen(v)
        elif isinstance(x, list):
            for v in x:
                suchen(v)
    suchen(yaml.safe_load((ROOT / "homeassistant/dashboards/strommix.yaml").read_text()))

    js = f"const hass = {{states: {json.dumps(states)}}}; const res = [];\n"
    for ent, name, gen in reihen:
        js += (f"{{ const entity = hass.states[{json.dumps(ent)}]; "
               f"const r = (function(entity, hass) {{\n{gen}\n}})(entity, hass); "
               f"res.push([{json.dumps(name)}, r.filter(x => x[1] !== null).length]); }}\n")
    js += "console.log(JSON.stringify(res));"
    datei = tmp_path / "dashboard.js"
    datei.write_text(js)
    r = subprocess.run(["node", str(datei)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    leer = [name for name, n in json.loads(r.stdout) if n == 0]
    assert leer == [], f"Reihen ohne Werte: {leer}"
    namen = [name for name, _ in json.loads(r.stdout)]
    assert namen.count("Endkundenpreis brutto") == 2   # Standard und Modul 3 (umschaltbar)
    assert {"Modulebene (GTI)", "Bewölkung", "Temperatur 2 m"} <= set(namen)
    assert namen.count("Kosten einer Wäsche") == 2


def test_strompreis_reiter_hat_umschalter():
    dash = yaml.safe_load((ROOT / "homeassistant/dashboards/strommix.yaml").read_text())
    ansicht = next(v for v in dash["views"] if v["path"] == "strompreis")
    text = json.dumps(ansicht)
    assert '"state": "on"' in text and '"state": "off"' in text and "input_boolean.dene_modul3" in text
