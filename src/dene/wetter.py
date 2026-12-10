"""PV-relevante Wetterdaten (Einstrahlung, Sonnenscheindauer, Bewölkung, Temperatur).

Quelle: Open-Meteo, Endpunkt /v1/dwd-icon (Modelle des Deutschen Wetterdienstes: ICON-D2 2,1 km,
danach ICON-EU/ICON), Lizenz CC BY 4.0 – "Weather data by Open-Meteo.com".
Doku: https://open-meteo.com/en/docs/dwd-api

Wichtig für die Auswertung:
  - Strahlungswerte (W/m²) sind MITTELWERTE über die vorangehende Viertelstunde. Der API-Zeitstempel
    ist das Intervall-ENDE; hier wird auf den Intervall-BEGINN umgestellt (wie bei Energy-Charts).
  - Auch die Werte von gestern sind Modellwerte (frühere Läufe), keine Messungen.
    Für die Validierung des PV-Modells (AP4) Messdaten verwenden, z. B. DWD-Stationen.
  - global_tilted_irradiance (GTI) = Einstrahlung auf die geneigte Modulebene; Open-Meteo rechnet
    sie mit isotropem Himmel und 20 % Albedo. Neigung/Ausrichtung: daten/parameter/pv_standort.csv.

Zwischenspeicher: daten/roh/wetter/open_meteo.json (nicht im Git). Neue Anfrage frühestens nach
15 min, nach einem Fehler frühestens nach 5 min; bei Fehlern bleibt der letzte gute Stand.

Nur Standardbibliothek – läuft ohne Zusatzpakete auch in Home Assistant.
"""
from __future__ import annotations

import csv
import json
import os
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable

from . import energy_charts as ec

URL = "https://api.open-meteo.com/v1/dwd-icon"
ROOT = Path(__file__).resolve().parents[2]
STANDORT_CSV = ROOT / "daten" / "parameter" / "pv_standort.csv"
CACHE = Path(os.environ.get("DENE_WETTER_CACHE", ROOT / "daten" / "roh" / "wetter" / "open_meteo.json"))
MAX_ALTER_S = 15 * 60
WARTEN_NACH_FEHLER_S = 5 * 60
TIMEOUT_S = 30
VH = 900   # Viertelstunde in s

VIERTELSTUENDLICH = ["shortwave_radiation", "direct_radiation", "diffuse_radiation",
                     "global_tilted_irradiance", "sunshine_duration"]
STUENDLICH = ["temperature_2m", "cloud_cover"]


@dataclass(frozen=True)
class Standort:
    breitengrad: float
    laengengrad: float
    neigung_grad: float
    azimut_grad: float


def standort_lesen(pfad: Path = STANDORT_CSV) -> Standort:
    """Liest Standort und Modulausrichtung aus der CSV (Dezimalkomma)."""
    with open(pfad, encoding="utf-8-sig", newline="") as f:
        werte = {r["schluessel"]: float(r["wert"].replace(",", ".")) for r in csv.DictReader(f, delimiter=";")}
    s = Standort(**{k: werte[k] for k in ("breitengrad", "laengengrad", "neigung_grad", "azimut_grad")})
    if not (-90 <= s.breitengrad <= 90 and -180 <= s.laengengrad <= 180 and 0 <= s.neigung_grad <= 90
            and -180 <= s.azimut_grad <= 180):
        raise ValueError(f"unplausibler PV-Standort: {s}")
    return s


def parameter(s: Standort) -> dict:
    """URL-Parameter: gestern bis Ende morgen, Viertelstunden für Strahlung, Stunden für Temperatur/Wolken."""
    return {"latitude": s.breitengrad, "longitude": s.laengengrad,
            "minutely_15": ",".join(VIERTELSTUENDLICH), "hourly": ",".join(STUENDLICH),
            "tilt": s.neigung_grad, "azimuth": s.azimut_grad,
            "past_days": 1, "forecast_days": 2, "timeformat": "unixtime", "timezone": "Europe/Berlin"}


def abrufen(params: dict, timeout: float = TIMEOUT_S) -> dict:
    url = URL + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "DENE-Projekt TH Koeln"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def aktualisieren(params: dict, jetzt: float, abruf: Callable[[dict], dict] = abrufen,
                  datei: Path = CACHE) -> dict:
    """Gibt den Zwischenspeicher zurück; ruft neu ab, wenn er älter als 15 min ist (oder Ort geändert)."""
    alt = json.loads(datei.read_text()) if datei.exists() else {}
    frisch = alt.get("params") == params and jetzt - alt.get("abgerufen", 0) < MAX_ALTER_S
    fehler_kurz = jetzt - alt.get("fehler_zeit", 0) < WARTEN_NACH_FEHLER_S
    if frisch or fehler_kurz:
        return alt
    try:
        neu = {"abgerufen": jetzt, "params": params, "daten": abruf(params)}
    except Exception as e:  # Netz weg, Timeout, HTTP-Fehler: letzten Stand behalten
        neu = {**alt, "fehler": f"{type(e).__name__}: {e}", "fehler_zeit": jetzt}
    datei.parent.mkdir(parents=True, exist_ok=True)
    tmp = datei.with_suffix(".tmp")
    tmp.write_text(json.dumps(neu))
    tmp.replace(datei)
    return neu


def _zeit(t: float) -> datetime:
    return datetime.fromtimestamp(t, ec.ZEITZONE)


def aufbereiten(roh: dict) -> tuple[dict, dict]:
    """API-Antwort -> (viertelstunden, stunden). Viertelstunden: Zeitstempel = Intervall-Beginn."""
    m, h = roh.get("minutely_15") or {}, roh.get("hourly") or {}
    v = {"unix_seconds": [int(t) - VH for t in m.get("time", [])]}
    namen = {"shortwave_radiation": "ghi", "direct_radiation": "direkt", "diffuse_radiation": "diffus",
             "global_tilted_irradiance": "gti", "sunshine_duration": "sonne_s"}
    for api, de in namen.items():
        v[de] = list(m.get(api, [None] * len(v["unix_seconds"])))
    s = {"unix_seconds": [int(t) for t in h.get("time", [])],
         "temperatur": list(h.get("temperature_2m", [])), "bewoelkung": list(h.get("cloud_cover", []))}
    return v, s


def _summe_tag(v: dict, key: str, tag, faktor: float) -> float | None:
    werte = [x for t, x in zip(v["unix_seconds"], v[key]) if _zeit(t).date() == tag and x is not None]
    return round(sum(werte) * faktor, 2) if werte else None


def kennzahlen(v: dict, s: dict, jetzt: float) -> dict:
    """Werte jetzt, Tagessummen heute/morgen, Spitze morgen."""
    heute = ec.heute_lokal(jetzt)
    morgen = heute + timedelta(days=1)
    i = next((k for k, t in enumerate(v["unix_seconds"]) if t <= jetzt < t + VH), None)
    j = min(range(len(s["unix_seconds"])), key=lambda k: abs(s["unix_seconds"][k] - jetzt), default=None)
    kwh = VH / 3600 / 1000          # W/m² je Viertelstunde -> kWh/m²
    m_idx = [k for k, t in enumerate(v["unix_seconds"]) if _zeit(t).date() == morgen and v["gti"][k] is not None]
    k_max = max(m_idx, key=lambda k: v["gti"][k]) if m_idx else None
    return {
        "jetzt_ab": None if i is None else _zeit(v["unix_seconds"][i]).strftime("%H:%M"),
        "gti_jetzt": None if i is None else v["gti"][i],
        "ghi_jetzt": None if i is None else v["ghi"][i],
        "temperatur_jetzt": None if j is None else s["temperatur"][j],
        "bewoelkung_jetzt": None if j is None else s["bewoelkung"][j],
        "gti_heute_kwh_m2": _summe_tag(v, "gti", heute, kwh),
        "gti_morgen_kwh_m2": _summe_tag(v, "gti", morgen, kwh),
        "ghi_heute_kwh_m2": _summe_tag(v, "ghi", heute, kwh),
        "ghi_morgen_kwh_m2": _summe_tag(v, "ghi", morgen, kwh),
        "sonne_heute_h": _summe_tag(v, "sonne_s", heute, 1 / 3600),
        "sonne_morgen_h": _summe_tag(v, "sonne_s", morgen, 1 / 3600),
        "gti_max_morgen": None if k_max is None else v["gti"][k_max],
        "gti_max_morgen_zeit": None if k_max is None else _zeit(v["unix_seconds"][k_max]).strftime("%H:%M"),
    }


def ausgabe(jetzt: float | None = None, abruf: Callable[[dict], dict] = abrufen, datei: Path = CACHE) -> dict:
    """JSON für Home Assistant (Befehl "wetter")."""
    jetzt = time.time() if jetzt is None else jetzt
    st = standort_lesen()
    cache = aktualisieren(parameter(st), jetzt, abruf, datei)
    if "daten" not in cache:
        return {"stand": "keine Daten", "fehler": cache.get("fehler")}
    v, s = aufbereiten(cache["daten"])
    k = kennzahlen(v, s, jetzt)
    k.update({"abgerufen": _zeit(cache["abgerufen"]).strftime("%d.%m. %H:%M"), "fehler": cache.get("fehler"),
              "standort": {"breitengrad": st.breitengrad, "laengengrad": st.laengengrad,
                           "neigung_grad": st.neigung_grad, "azimut_grad": st.azimut_grad}})
    return {"stand": k["jetzt_ab"] or "keine Daten", "kennzahlen": k, "viertelstunden": v, "stunden": s}
