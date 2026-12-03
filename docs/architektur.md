# Architektur

Wie die Bausteine zusammenhängen – von der Datenquelle bis zur Karte im Dashboard.

## Grundprinzip

1. **Daten holen** – REST-Sensoren rufen die Energy-Charts-API ab und speichern die Antwort als Attribute.
2. **Rechnen** – Template-Sensoren berechnen Kennzahlen (LCOE-Mix, EE-Anteil …). Die Rechenlogik steht in `homeassistant/packages/`.
3. **Anzeigen** – Das Dashboard liest Sensoren und zeichnet sie. Es wird aus `tools/dashboard_strommix.py` erzeugt, damit Farben, Reihenfolge und Zeitachsen an einer Stelle definiert sind.

> Hinweis für AP8: Laut Projektbeschreibung sollen die Modelle später als **Python-Module** eingebunden werden. Die Berechnungen in den Template-Sensoren sind daher ein Prototyp; mittelfristig wandern sie in Python-Module (siehe [entscheidungen.md](entscheidungen.md), E-10).

## Datenfluss im Detail

```mermaid
flowchart TB
    subgraph API["Energy-Charts API"]
        PP["/public_power<br/>Erzeugung je Quelle, Last"]
        PR["/price<br/>Day-Ahead DE-LU"]
        FC["/public_power_forecast<br/>Solar, Wind on/off, Last"]
    end

    subgraph REST["REST-Sensoren (homeassistant/packages)"]
        S1["energy_charts_public_power<br/>gestern + heute · 15 min"]
        S2["..._public_power_vortag<br/>vorgestern · 6 h"]
        S3["..._public_power_woche<br/>vor 4–3 Tagen · 6 h"]
        S4["energy_charts_day_ahead<br/>vor 4 Tagen bis morgen · 15 min"]
        S5["energy_charts_prognose_*<br/>heute + morgen · 1 h"]
    end

    subgraph PARAM["LCOE-Parameter"]
        X["excel/lcoe_parameter.xlsx"] -->|GitHub-Aktion| C["daten/parameter/lcoe.csv"]
        C -->|read_lcoe.py · alle 5 min| L["sensor.lcoe_parameter"]
    end

    subgraph KZ["Kennzahlen (strommix_kennzahlen.yaml)"]
        M["sensor.lcoe_mix_aktuell<br/>+ Attribut details"]
        B["sensor.boersenpreis_aktuell"]
        D["sensor.boersenpreis_minus_lcoe_mix"]
        E["sensor.ee_anteil_aktuell"]
    end

    PP --> S1 & S2 & S3
    PR --> S4
    FC --> S5
    S1 --> M
    L --> M
    S4 --> B
    M --> D
    B --> D
    M --> E

    subgraph DASH["Dashboard Strommix"]
        K1["KPI-Kacheln"]
        K2["Erzeugung nach Quelle"]
        K3["Börsenpreis vs. LCOE"]
        K4["Strommix jetzt / Kostentabelle"]
    end
    M & B & D & E --> K1
    S1 & S2 & S3 & S5 --> K2
    S1 & S2 & S3 & S4 & L --> K3
    M --> K4
```

## Sensoren

| Sensor | Datei | Quelle | Aktualisierung | Inhalt |
|:--|:--|:--|:--|:--|
| `sensor.energy_charts_public_power` | `energy_charts.yaml` | `/public_power` | 15 min | Erzeugung je Quelle, Last, Anteile – gestern und heute |
| `sensor.energy_charts_public_power_vortag` | `energy_charts_woche.yaml` | `/public_power` | 6 h | vorgestern |
| `sensor.energy_charts_public_power_woche` | `energy_charts_woche.yaml` | `/public_power` | 6 h | vor 4 bis vor 3 Tagen |
| `sensor.energy_charts_day_ahead` | `day_ahead.yaml` | `/price` | 15 min | Day-Ahead-Preis DE-LU, vor 4 Tagen bis morgen |
| `sensor.energy_charts_prognose_*` | `energy_charts_prognose.yaml` | `/public_power_forecast` | 1 h | Prognose Solar, Wind onshore/offshore, Last |
| `sensor.lcoe_parameter` | `lcoe.yaml` | `daten/parameter/lcoe.csv` | 5 min | LCOE Min/Ansatz/Max und Namen je Quelle |
| `sensor.lcoe_mix_aktuell` | `strommix_kennzahlen.yaml` | berechnet | bei Änderung | LCOE des Mixes; Attribut `details` mit allen Kennzahlen und der Liste `quellen` |
| `sensor.boersenpreis_aktuell` | `strommix_kennzahlen.yaml` | berechnet | minütlich | Preis der laufenden Viertelstunde in ct/kWh |
| `sensor.boersenpreis_minus_lcoe_mix` | `strommix_kennzahlen.yaml` | berechnet | bei Änderung | Differenz in ct/kWh |
| `sensor.ee_anteil_aktuell` | `strommix_kennzahlen.yaml` | berechnet | bei Änderung | Anteil Erneuerbare an der öffentlichen Nettoerzeugung |

## Berechnungen

**LCOE des Mixes** je Viertelstunde *t*:

LCOE_Mix(t) = Σᵢ Pᵢ(t) · LCOEᵢ / Σᵢ Pᵢ(t)

über alle Erzeugungsarten *i* mit Ansatzwert in der Excel; Min und Max analog mit den Min- bzw. Max-Werten.

**Beitrag einer Quelle** zum LCOE-Mix: Pᵢ / Σ P · LCOEᵢ – die Summe der Beiträge ergibt den LCOE-Mix.

**Anteil Erneuerbare:** Σ Erzeugung erneuerbar / Σ öffentliche Nettoerzeugung. Zuordnung der Quellen und Begründung: [entscheidungen.md](entscheidungen.md), E-01 bis E-03.

## Dashboards

- Alle Dashboards stehen in `homeassistant/dashboards.yaml`; je Dashboard gibt es ein YAML in `homeassistant/dashboards/` und einen Generator `tools/dashboard_<name>.py`.

- Das YAML `homeassistant/dashboards/strommix.yaml` wird **erzeugt**: `python3 tools/dashboard_strommix.py`. Änderungen immer im Generator vornehmen.
- Im Generator stehen an einer Stelle: Reihenfolge und Farben der 15 Erzeugungsarten (`CATS`), gemeinsame Zeitachse (`SPAN`, `GRAPH_SPAN`), Zusammenführung der Vortages-Sensoren (`MERGE`), Zeitraster für Ist und Prognose (`GRID`).
- Karten: `custom:apexcharts-card` (Marketplace) für Diagramme, eingebaute Markdown-Karten für Kacheln und Tabellen.
