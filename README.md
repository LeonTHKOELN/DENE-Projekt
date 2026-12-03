# DENE-Projekt – Stromkostenoptimierung (TH Köln, WiSe 2026/27)

Masterprojekt „Optimierung von Stromkosten unter flexiblen Tarifen, dynamischen Netzentgelten (§ 14a EnWG) und aktiver Verbrauchsflexibilität“ – Kohorte 1: Privathaushalte.

## Aktueller Stand

Dashboard „Strommix“ in Home Assistant, Daten live über die Energy-Charts API:

Alle 15 Erzeugungsarten der API werden einzeln dargestellt (keine Sammelkategorien), in allen Karten mit derselben Farbe.

1. **KPI-Kacheln** – Stromgestehungskosten (LCOE) des aktuellen Mixes, Börsenpreis, Differenz, Anteil Erneuerbare (mit Prüfwert „Renewable share of generation“ von Energy-Charts)
2. **Erzeugung nach Quelle** – letzte 5 Tage in 15-min-Auflösung, Reihenfolge und Farben wie energy-charts.info, Last als Linie
3. **Strommix jetzt** (Kreisdiagramm, gruppierte Legende) und **„Was kostet der aktuelle Mix?“** (Beitrag jeder Quelle zum LCOE des Mixes)
4. **Börsenpreis vs. Stromgestehungskosten** – Day-Ahead-Preis gegen mixgewichtete LCOE mit Min–Max-Band, gestern bis morgen

LCOE-Werte werden in [`excel/lcoe_parameter.xlsx`](excel/lcoe_parameter.xlsx) gepflegt; daraus entsteht automatisch [`parameter/lcoe.csv`](parameter/lcoe.csv) – Details und Methodengrenzen in [`parameter/README.md`](parameter/README.md).

```
Energy-Charts API  ──►  REST-Sensor in Home Assistant  ──►  Diagramm im Dashboard
(Fraunhofer ISE)        (alle 15 min)                       (apexcharts-card)
```

## Dateien

| Datei | Inhalt |
|---|---|
| `homeassistant/packages/energy_charts.yaml` | REST-Sensor Stromerzeugung (`/public_power`) |
| `homeassistant/packages/energy_charts_woche.yaml` | Zwei REST-Sensoren für die Vortage (vor 4–3 Tagen, vorgestern), alle 6 h – kleine Abfragen statt einer großen wegen API-Timeouts |
| `homeassistant/packages/energy_charts_prognose.yaml` | Prognosen Solar, Wind onshore/offshore, Last (heute + morgen, stündlich) |
| `homeassistant/packages/day_ahead.yaml` | REST-Sensor Day-Ahead-Preis (`/price`) |
| `homeassistant/packages/lcoe.yaml` | Sensor, der `parameter/lcoe.csv` einliest |
| `homeassistant/scripts/read_lcoe.py` | Liest die CSV (Excel-Format) und gibt JSON aus |
| `homeassistant/packages/strommix_kennzahlen.yaml` | Kennzahlen des aktuellen Mixes (LCOE, EE-Anteil, Börsenpreis, Differenz) |
| `homeassistant/dashboards/strommix.yaml` | Dashboard – **erzeugt** von `tools/build_dashboard.py`, nicht von Hand ändern |
| `tools/build_dashboard.py` | Erzeugt das Dashboard-YAML: `python3 tools/build_dashboard.py` |
| `excel/lcoe_parameter.xlsx` | **Stammdatei** der Stromgestehungskosten je Erzeugungsart – hier werden Werte gepflegt |
| `parameter/lcoe.csv` | Wird automatisch aus der Excel erzeugt (GitHub-Aktion bzw. `tools/excel_to_csv.py`) – nicht von Hand ändern |
| `tools/excel_to_csv.py` | Prüft die Excel und schreibt die CSV |
| `.github/workflows/lcoe-csv.yml` | GitHub-Aktion: erzeugt die CSV bei jeder Änderung der Excel |
| `tests/` | Tests (`pytest`) |

## Einrichtung in Home Assistant

Getestet mit Home Assistant OS 18.4 in VirtualBox auf einem Intel-Mac.

**0. Home Assistant installieren (macOS, Intel)**
Offizielle Anleitung: <https://www.home-assistant.io/installation/macos> – Image „VirtualBox (Intel chip)“. In den VM-Einstellungen: EFI aktivieren, Netzwerk auf **Netzwerkbrücke** (WLAN). Mit NAT ist Home Assistant vom Mac aus nicht erreichbar. Danach im Browser die IP aus dem VM-Fenster mit `:8123` öffnen (z. B. `http://192.168.178.x:8123`).

**1. apexcharts-card installieren**
Einstellungen → **Marketplace** → „apexcharts-card“ suchen → installieren.
(HACS läuft ab Home Assistant 2026.11 nicht mehr, es wurde durch den eingebauten Marketplace ersetzt.)

**2. Repository nach Home Assistant holen**
Add-on „Terminal & SSH“ installieren, starten und öffnen, dann einmalig ausführen:

```bash
cd /config
git clone https://github.com/LeonTHKOELN/DENE-Projekt.git dene
```

**3. `configuration.yaml` ergänzen**

```yaml
homeassistant:
  packages: !include_dir_named dene/homeassistant/packages

lovelace:
  dashboards:
    dene-strommix:
      mode: yaml
      title: Strommix
      icon: mdi:transmission-tower
      show_in_sidebar: true
      filename: dene/homeassistant/dashboards/strommix.yaml

# Die Wochendaten sind groß – nicht in der Datenbank speichern
recorder:
  exclude:
    entities:
      - sensor.energy_charts_public_power
      - sensor.energy_charts_public_power_woche
      - sensor.energy_charts_public_power_vortag
      - sensor.energy_charts_day_ahead
      - sensor.energy_charts_prognose_solar
      - sensor.energy_charts_prognose_wind_onshore
      - sensor.energy_charts_prognose_wind_offshore
      - sensor.energy_charts_prognose_last
      - sensor.lcoe_parameter
      - sensor.lcoe_mix_aktuell
```

Falls `homeassistant:` oder `recorder:` schon existieren, die Zeilen dort ergänzen statt doppelt anlegen.

**4. Home Assistant neu starten**
Einstellungen → System → Neu starten. Danach erscheint „Strommix“ in der Seitenleiste.

**5. Prüfen**
Entwicklerwerkzeuge → Zustände → `sensor.energy_charts_public_power`.
Der Zustand ist die Anzahl der Zeitpunkte (> 0 = Daten sind da). Im Attribut `production_types` stehen die Namen der Erzeugungsarten. Bleibt eine Fläche im Diagramm leer, den Namen in `strommix.yaml` (`x.name === '...'`) an diese Schreibweise anpassen.

## Aktualisieren und Zusammenarbeit

Änderungen werden **nur im GitHub-Repo** gemacht (Branch + Pull Request), nie direkt in Home Assistant – sonst gibt es beim Aktualisieren Konflikte. In Home Assistant dann:

```bash
cd /config/dene && git pull
```

Danach Home Assistant neu starten (neue Sensoren) bzw. Dashboard neu laden (nur Diagramme geändert).

Fernzugriff fürs Team (z. B. aus der Uni): Home Assistant Cloud (Nabu Casa) oder Tailscale – noch nicht eingerichtet. Home Assistant ist nur erreichbar, solange der Host-Rechner läuft.

## Datenquelle und Lizenz

- Daten: [Energy-Charts](https://www.energy-charts.info), Fraunhofer ISE – Lizenz [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), API-Dokumentation: <https://api.energy-charts.info>
- Code: MIT-Lizenz, siehe `LICENSE`
