# Architektur

Wie die Bausteine zusammenhängen – von der Datenquelle bis zur Karte im Dashboard.

## Grundprinzip: Python rechnet, Home Assistant zeigt an

1. **Daten holen** – `src/dene/energy_charts.py` ruft die Energy-Charts-API ab und speichert jede Antwort im Zwischenspeicher (`daten/roh/energy_charts/`, nicht im Git).
2. **Rechnen** – `src/dene/strommix.py` und `src/dene/lcoe.py` berechnen Kennzahlen und Zeitreihen.
3. **Anzeigen** – Home Assistant ruft `python3 -m dene.homeassistant <befehl>` auf, übernimmt das JSON als Sensor-Attribute und zeigt es im Dashboard. In Home Assistant wird nichts gerechnet.

Dieselben Module können später Streamlit und die Auswertungen für AP1–AP7 nutzen (Vorgabe AP8: Modelle als Python-Module einbinden).

## Datenfluss

```mermaid
flowchart TB
    API["Energy-Charts API<br/>/public_power · /price · /public_power_forecast"]
    X["excel/Daten-Logbuch.xlsx"] -->|GitHub-Aktion| C["daten/parameter/lcoe.csv"]

    subgraph PY["Python (src/dene/)"]
        EC["energy_charts.py<br/>Abruf + Zwischenspeicher<br/>max. 1 Anfrage / 30 s"]
        LC["lcoe.py<br/>Parameter, LCOE-Mix"]
        SM["strommix.py<br/>Kennzahlen, Zeitreihen"]
        EK["endkundenpreis.py<br/>Haushaltspreis je 15 min"]
        WE["wetter.py<br/>PV-Wetter, Zwischenspeicher"]
        HA["homeassistant.py<br/>JSON-Ausgabe"]
    end
    API --> EC --> SM
    C --> LC --> SM --> HA
    EC --> EK --> HA
    OM["Open-Meteo (DWD ICON)"] --> WE --> HA

    subgraph HASS["Home Assistant (homeassistant/packages/)"]
        S1["sensor.dene_strommix · 1 min"]
        S2["sensor.dene_erzeugung · 5 min"]
        S3["sensor.dene_preis · 5 min"]
        S4["sensor.dene_prognose · 15 min"]
        S5["sensor.dene_endkundenpreis · 1 min"]
        S6["sensor.dene_wetter_pv · 5 min"]
        IB["input_boolean.dene_modul3"]
        T["sensor.lcoe_mix_aktuell<br/>sensor.boersenpreis_aktuell<br/>sensor.boersenpreis_minus_lcoe_mix<br/>sensor.ee_anteil_aktuell"]
        D["Dashboard: Reiter Strommix, Strompreis, PV-Wetter"]
    end
    HA --> S1 & S2 & S3 & S4 & S5 & S6
    S1 --> T
    T & S2 & S3 & S4 & S5 & S6 & IB --> D
```

## Python-Module

| Modul | Aufgabe | wichtigste Funktionen |
|:--|:--|:--|
| `kategorien.py` | die 15 Erzeugungsarten: deutscher Name, Farbe, Gruppe, Reihenfolge – **einzige Stelle** dafür (auch das Dashboard liest sie) | `KATEGORIEN`, `kategorie()`, `ist_erzeugung()` |
| `energy_charts.py` | API-Abruf mit Zwischenspeicher und Rate-Limit-Schutz; Zusammenführen mehrerer Abfragen | `standard_abfragen()`, `aktualisieren()`, `zusammenfuehren()` |
| `lcoe.py` | LCOE-Parameter aus der CSV lesen, LCOE eines Mixes | `parameter_lesen()`, `lcoe_mix()` |
| `strommix.py` | Kennzahlen am letzten **vollständigen** Zeitpunkt, LCOE- und Preiszeitreihe | `kennzahlen()`, `lcoe_zeitreihe()`, `letzter_vollstaendiger_index()` |
| `endkundenpreis.py` | Haushaltspreis je Viertelstunde aus Day-Ahead + Lieferant + Netzentgelt (Standard oder § 14a Modul 3) + Umlagen + Steuern/Abgaben + MwSt; Tarifwerte aus `daten/parameter/tarif.csv` | `tarif_lesen()`, `tarifstufe()`, `zeitreihe()`, `kennzahlen()` |
| `waschmaschine.py` | beste Startvorwahl der Waschmaschine: Kosten je möglicher Startzeit aus dem Endkundenpreis (anteilig je Viertelstunde), Ersparnis gegenüber sofortigem Start | `geraet_lesen()`, `startvorwahlen_min()`, `kosten_ct()`, `empfehlung()` |
| `wetter.py` | PV-Wetter von Open-Meteo (DWD ICON): Abruf mit eigenem Zwischenspeicher (≤ 1 Abruf / 15 min), Kennzahlen (Einstrahlung jetzt, Tagessummen kWh/m²) | `standort_lesen()`, `aktualisieren()`, `aufbereiten()`, `kennzahlen()` |
| `homeassistant.py` | Kommandozeile für Home Assistant | `ausgabe("strommix" \| "erzeugung" \| "preis" \| "prognose" \| "endkundenpreis" \| "wetter")` |

Tests liegen direkt daneben (`test_*.py`) und laufen mit `pytest -q` – auch automatisch bei GitHub.

## API-Abfragen

| Name im Zwischenspeicher | Endpoint | Zeitraum | erneuert nach |
|:--|:--|:--|:--|
| `erzeugung_aktuell` | `/public_power` | gestern + heute | 15 min |
| `preis` | `/price?bzn=DE-LU` | vor 4 Tagen bis morgen | 15 min |
| `prognose_last` | `/public_power_forecast` (day-ahead) | heute + morgen | 1 h |
| `erzeugung_vortag` | `/public_power` | vorgestern | 6 h |
| `erzeugung_woche` | `/public_power` | vor 4 bis vor 3 Tagen | 6 h |

Je Aufruf höchstens eine Anfrage, frühestens 30 s nach der letzten; nach HTTP 429 zwei Minuten Pause; bei Fehlern bleibt der letzte gute Stand. Der Stand jeder Abfrage steht im Attribut `abrufe` von `sensor.dene_strommix`.

## Sensoren in Home Assistant

| Sensor | Datei | Inhalt (Attribute) |
|:--|:--|:--|
| `sensor.dene_strommix` | `packages/dene.yaml` | `details` (alle Kennzahlen + Liste `quellen`), `abrufe` (Stand der API-Abfragen) |
| `sensor.dene_erzeugung` | `packages/dene.yaml` | `unix_seconds`, `production_types` – 5 Tage, nur vollständige Viertelstunden |
| `sensor.dene_preis` | `packages/dene.yaml` | `preis` (ct/kWh), `lcoe` (Ansatz/Min/Max je Viertelstunde, ct/kWh) |
| `sensor.dene_prognose` | `packages/dene.yaml` | `last` – Lastprognose Day-Ahead (MW) |
| `sensor.dene_endkundenpreis` | `packages/dene.yaml` | `standard`, `modul3` (Bestandteile je Viertelstunde, heute + morgen, ct/kWh), `kennzahlen` (Preis jetzt, Ø heute, Min/Max kommend, Tarif) |
| `sensor.dene_waschmaschine` | `packages/dene.yaml` | `standard`, `modul3` (Kosten jetzt, bester Start, Startvorwahl, Ersparnis), `optionen_standard`, `optionen_modul3` (Kosten je möglicher Startzeit) |
| `sensor.dene_wetter_pv` | `packages/dene.yaml` | `viertelstunden` (GHI, direkt, diffus, GTI, Sonnenschein), `stunden` (Temperatur, Bewölkung), `kennzahlen` – gestern bis morgen |
| `input_boolean.dene_modul3` | `packages/dene.yaml` | Schalter im Reiter „Strompreis“: aus = Standard-Netzentgelt, an = § 14a Modul 3 |
| `sensor.lcoe_mix_aktuell`, `…boersenpreis_aktuell`, `…boersenpreis_minus_lcoe_mix`, `…ee_anteil_aktuell` | `packages/strommix_kennzahlen.yaml` | einzelne Zahlen aus `details` – nur weitergereicht |

## Berechnungen

**LCOE des Mixes** je Viertelstunde *t* (`lcoe.lcoe_mix`):

LCOE_Mix(t) = Σᵢ Pᵢ(t) · LCOEᵢ / Σᵢ Pᵢ(t) über alle Erzeugungsarten *i* mit Ansatzwert und Pᵢ > 0;
Min/Max analog (fehlt nur Min oder Max, gilt der Ansatzwert).

**Beitrag einer Quelle:** Pᵢ / Σ P · LCOEᵢ – die Summe der Beiträge ergibt den LCOE-Mix (im Test geprüft).

**Anteil Erneuerbare:** Σ Erzeugung erneuerbar / Σ öffentliche Nettoerzeugung; Prüfwert: „Renewable share of generation“ der API zum selben Zeitpunkt.

**Vollständige Zeitpunkte:** Gerechnet wird nur bis zur letzten Viertelstunde, in der alle Erzeugungsarten gemeldet sind (E-14).

## Dashboards

- Alle Dashboards stehen in `homeassistant/dashboards.yaml`; je Dashboard gibt es ein YAML in `homeassistant/dashboards/` und einen Generator `tools/dashboard_<name>.py`.
- Das YAML wird **erzeugt** (`python3 tools/dashboard_strommix.py`), Änderungen immer im Generator.
- Das Dashboard enthält nur Darstellungslogik: Flächen stapeln (E-07), gemeinsames Zeitraster für Ist und Prognose (E-08).
- Karten: `custom:apexcharts-card` (Marketplace) für Diagramme, Markdown-Karten für Kacheln und Tabellen.

**Endkundenpreis** je Viertelstunde *t* (`endkundenpreis.zeitreihe`, alle Werte ct/kWh):

p_brutto(t) = (p_DA(t) + a_Lieferant + NE(t) + U + S) · (1 + MwSt)

mit p_DA = Day-Ahead-Preis (EUR/MWh ÷ 10), NE(t) = Netzentgelt-Arbeitspreis (Standard konstant; Modul 3 je nach Zeitfenster NT/ST/HT), U = §19-Aufschlag + Offshore-Netzumlage + KWKG-Umlage, S = Stromsteuer + Konzessionsabgabe. Grundpreise, Messstellenbetrieb und der Modul-1-Rabatt sind Fixkosten pro Jahr und daher nicht enthalten (keine Doppelzählung in AP6).
