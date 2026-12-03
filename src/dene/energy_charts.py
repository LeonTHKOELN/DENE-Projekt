"""Datenabruf von der Energy-Charts-API (Fraunhofer ISE, Lizenz CC BY 4.0).

API-Doku: https://api.energy-charts.info

Warum ein Zwischenspeicher?
    Die API erlaubt nur ca. 2 Anfragen pro Minute, große Zeiträume laufen in Timeouts, und Daten
    erscheinen mit ca. 2 h Verzug. Deshalb:
      - Jede Abfrage wird als JSON-Datei gespeichert (Standard: daten/roh/energy_charts/, nicht im Git).
      - Je Aufruf wird höchstens EINE Anfrage gestellt, und frühestens 30 s nach der letzten.
      - Nach "zu viele Anfragen" (HTTP 429) wird 2 Minuten pausiert.
      - Schlägt eine Abfrage fehl, bleibt der letzte gute Stand erhalten.
    Wird das Modul häufig aufgerufen (z. B. jede Minute aus Home Assistant), füllt sich der
    Zwischenspeicher nach und nach, ohne die API zu überlasten.

Nur Standardbibliothek – läuft ohne Zusatzpakete auch in Home Assistant.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable

try:                      # Sperre gegen gleichzeitige Aufrufe (Linux/macOS; unter Windows ohne Sperre)
    import fcntl
except ImportError:       # pragma: no cover
    fcntl = None

try:
    from zoneinfo import ZoneInfo
    ZEITZONE = ZoneInfo("Europe/Berlin")
except Exception:         # pragma: no cover – ohne Zeitzonendaten: lokale Zeit des Systems
    ZEITZONE = None

BASIS_URL = "https://api.energy-charts.info"
STANDARD_CACHE = Path(os.environ.get("DENE_CACHE", Path(__file__).resolve().parents[2] / "daten" / "roh" / "energy_charts"))
ABSTAND_S = 30            # mindestens 30 s zwischen zwei Anfragen (Rate Limit ca. 2/min)
PAUSE_NACH_429_S = 120
WARTEN_NACH_FEHLER_S = 300
TIMEOUT_S = 45


class ApiFehler(Exception):
    def __init__(self, status: int | None, text: str):
        super().__init__(f"HTTP {status}: {text}" if status else text)
        self.status = status


@dataclass(frozen=True)
class Abfrage:
    """Eine Abfrage mit fester Gültigkeitsdauer im Zwischenspeicher."""
    name: str          # Dateiname im Zwischenspeicher
    pfad: str          # Endpoint, z. B. "/public_power"
    params: dict       # Abfrageparameter
    max_alter_s: int   # danach wird neu abgerufen


def heute_lokal(jetzt: float | None = None) -> date:
    t = time.time() if jetzt is None else jetzt
    return datetime.fromtimestamp(t, ZEITZONE).date()


def tagesbeginn_unix(tag: date) -> int:
    """Unix-Zeit von 0:00 Uhr deutscher Zeit am angegebenen Tag."""
    return int(datetime(tag.year, tag.month, tag.day, tzinfo=ZEITZONE).timestamp())


def standard_abfragen(heute: date) -> list[Abfrage]:
    """Alle Abfragen für das Strommix-Dashboard, wichtigste zuerst.

    Erzeugung in Stücken von höchstens 2 Tagen (größere Abfragen liefen in Timeouts),
    ältere Tage nur alle 6 h, weil sie sich kaum noch ändern.
    """
    d = lambda n: (heute + timedelta(days=n)).isoformat()
    pp = lambda a, b: {"country": "de", "start": d(a), "end": d(b)}
    fc = lambda typ, art: {"country": "de", "production_type": typ, "forecast_type": art, "start": d(0), "end": d(1)}
    return [
        Abfrage("erzeugung_aktuell", "/public_power", pp(-1, 0), 900),
        Abfrage("preis", "/price", {"bzn": "DE-LU", "start": d(-4), "end": d(1)}, 900),
        Abfrage("prognose_wind_onshore", "/public_power_forecast", fc("wind_onshore", "current"), 3600),
        Abfrage("prognose_wind_offshore", "/public_power_forecast", fc("wind_offshore", "current"), 3600),
        Abfrage("prognose_solar", "/public_power_forecast", fc("solar", "current"), 3600),
        Abfrage("prognose_last", "/public_power_forecast", fc("load", "day-ahead"), 3600),
        # "current" reicht nur bis Ende des heutigen Tages -> für morgen zusätzlich die Day-Ahead-Prognose
        Abfrage("prognose_wind_onshore_da", "/public_power_forecast", fc("wind_onshore", "day-ahead"), 3600),
        Abfrage("prognose_wind_offshore_da", "/public_power_forecast", fc("wind_offshore", "day-ahead"), 3600),
        Abfrage("prognose_solar_da", "/public_power_forecast", fc("solar", "day-ahead"), 3600),
        Abfrage("erzeugung_vortag", "/public_power", pp(-2, -2), 21600),
        Abfrage("erzeugung_woche", "/public_power", pp(-4, -3), 21600),
    ]


def abrufen(pfad: str, params: dict, timeout: float = TIMEOUT_S) -> dict:
    """Eine Anfrage an die API. Wirft ApiFehler bei HTTP-Fehlern, Timeouts oder ungültigem JSON."""
    url = f"{BASIS_URL}{pfad}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": "DENE-Projekt (TH Koeln)", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise ApiFehler(e.code, e.reason) from e
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ApiFehler(None, f"keine Verbindung: {e}") from e
    except json.JSONDecodeError as e:
        raise ApiFehler(None, "Antwort ist kein JSON") from e


class Zwischenspeicher:
    """Speichert jede Abfrage als <name>.json mit Abrufzeit und Parametern."""

    def __init__(self, ordner: Path = STANDARD_CACHE):
        self.ordner = Path(ordner)
        self.ordner.mkdir(parents=True, exist_ok=True)
        self._status_datei = self.ordner / "_status.json"

    def lesen(self, name: str) -> dict | None:
        """{'abgerufen': unix, 'params': {...}, 'daten': {...}} oder None."""
        try:
            return json.loads((self.ordner / f"{name}.json").read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            return None

    def daten(self, name: str) -> dict | None:
        eintrag = self.lesen(name)
        return eintrag["daten"] if eintrag else None

    def schreiben(self, name: str, params: dict, daten: dict, jetzt: float) -> None:
        tmp = self.ordner / f"{name}.json.tmp"
        tmp.write_text(json.dumps({"abgerufen": jetzt, "params": params, "daten": daten}), encoding="utf-8")
        tmp.replace(self.ordner / f"{name}.json")   # atomar: Leser sehen nie eine halbe Datei

    def status(self) -> dict:
        try:
            return json.loads(self._status_datei.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            return {"letzte_anfrage": 0, "pause_bis": 0, "fehler": {}}

    def status_schreiben(self, status: dict) -> None:
        self._status_datei.write_text(json.dumps(status), encoding="utf-8")

    def veraltet(self, a: Abfrage, jetzt: float) -> bool:
        e = self.lesen(a.name)
        return e is None or e.get("params") != a.params or jetzt - e.get("abgerufen", 0) > a.max_alter_s


def aktualisieren(speicher: Zwischenspeicher, abfragen: list[Abfrage], jetzt: float | None = None,
                  abruf: Callable[[str, dict], dict] = abrufen) -> str:
    """Ruft höchstens EINE veraltete Abfrage ab (die wichtigste). Gibt zurück, was passiert ist.

    Mögliche Ergebnisse: "aktuell", "gesperrt" (anderer Aufruf läuft), "pause", "warten",
    "abgerufen: <name>", "fehler: <name>: <grund>".
    """
    jetzt = time.time() if jetzt is None else jetzt
    sperre = open(speicher.ordner / "_sperre", "w")
    try:
        if fcntl:
            try:
                fcntl.flock(sperre, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                return "gesperrt"
        st = speicher.status()
        if jetzt < st.get("pause_bis", 0):
            return "pause"
        fehler = st.setdefault("fehler", {})
        offen = [a for a in abfragen if speicher.veraltet(a, jetzt)
                 and jetzt >= fehler.get(a.name, {}).get("naechster_versuch", 0)]
        if not offen:
            return "aktuell"
        if jetzt - st.get("letzte_anfrage", 0) < ABSTAND_S:
            return "warten"

        a = offen[0]
        st["letzte_anfrage"] = jetzt
        try:
            daten = abruf(a.pfad, a.params)
            speicher.schreiben(a.name, a.params, daten, jetzt)
            fehler.pop(a.name, None)
            ergebnis = f"abgerufen: {a.name}"
        except ApiFehler as e:
            if e.status == 429:
                st["pause_bis"] = jetzt + PAUSE_NACH_429_S
            fehler[a.name] = {"zeit": jetzt, "grund": str(e), "naechster_versuch": jetzt + WARTEN_NACH_FEHLER_S}
            ergebnis = f"fehler: {a.name}: {e}"
        speicher.status_schreiben(st)
        return ergebnis
    finally:
        sperre.close()


def zusammenfuehren(teile: list[dict | None]) -> dict:
    """Fügt mehrere /public_power-Antworten zu einer Zeitreihe zusammen.

    Teile von alt nach neu übergeben; bei gleichen Zeitpunkten gewinnt das neuere Teil.
    Ergebnis: {'unix_seconds': [...], 'production_types': [{'name', 'data'}, ...]}
    """
    werte: dict[int, dict[str, float | None]] = {}
    namen: list[str] = []
    for teil in teile:
        if not teil or not teil.get("unix_seconds"):
            continue
        for p in teil.get("production_types", []):
            if p["name"] not in namen:
                namen.append(p["name"])
        for i, t in enumerate(teil["unix_seconds"]):
            werte[t] = {p["name"]: p["data"][i] for p in teil.get("production_types", []) if i < len(p["data"])}
    ts = sorted(werte)
    return {"unix_seconds": ts,
            "production_types": [{"name": n, "data": [werte[t].get(n) for t in ts]} for n in namen]}


def prognosen_zusammenfuehren(aktuell: dict | None, day_ahead: dict | None) -> dict:
    """Kombiniert zwei Prognosen: 'current' (genauer, nur heute) hat Vorrang, 'day-ahead' füllt den Rest.

    Ergebnis: {'unix_seconds': [...], 'mw': [...]} – nur Zeitpunkte mit Wert.
    """
    werte: dict[int, float] = {}
    for f in (day_ahead, aktuell):          # aktuell zuletzt -> überschreibt
        if not f:
            continue
        for t, v in zip(f.get("unix_seconds", []), f.get("forecast_values", [])):
            if v is not None:
                werte[t] = v
    ts = sorted(werte)
    return {"unix_seconds": ts, "mw": [werte[t] for t in ts]}
