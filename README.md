# DENE-Projekt – Stromkostenoptimierung (TH Köln, WiSe 2026/27)

Masterprojekt „Optimierung von Stromkosten unter flexiblen Tarifen, dynamischen Netzentgelten (§ 14a EnWG) und aktiver Verbrauchsflexibilität“ – Kohorte 1: Privathaushalte.

## Aktueller Stand

Erster Schritt: **ein Diagramm in Home Assistant**, das die öffentliche Nettostromerzeugung in Deutschland für die aktuelle Woche zeigt – so wie auf [energy-charts.info](https://www.energy-charts.info/charts/power/chart.htm). Die Daten kommen live über die Energy-Charts API.

```
Energy-Charts API  ──►  REST-Sensor in Home Assistant  ──►  Diagramm im Dashboard
(Fraunhofer ISE)        (alle 15 min)                       (apexcharts-card)
```

## Dateien

| Datei | Inhalt |
|---|---|
| `homeassistant/packages/energy_charts.yaml` | REST-Sensor, der die Daten von der API holt |
| `homeassistant/dashboards/strommix.yaml` | Dashboard mit dem Diagramm |

## Einrichtung in Home Assistant

**1. apexcharts-card installieren**
HACS → Frontend → „apexcharts-card“ suchen → Herunterladen.

**2. Repository nach Home Assistant holen**
Add-on „Terminal & SSH“ öffnen und einmalig ausführen:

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
```

Falls `homeassistant:` oder `recorder:` schon existieren, die Zeilen dort ergänzen statt doppelt anlegen.

**4. Home Assistant neu starten**
Einstellungen → System → Neu starten. Danach erscheint „Strommix“ in der Seitenleiste.

**5. Prüfen**
Entwicklerwerkzeuge → Zustände → `sensor.energy_charts_public_power`.
Der Zustand ist die Anzahl der Zeitpunkte (> 0 = Daten sind da). Im Attribut `production_types` stehen die Namen der Erzeugungsarten. Bleibt eine Fläche im Diagramm leer, den Namen in `strommix.yaml` (`x.name === '...'`) an diese Schreibweise anpassen.

## Aktualisieren

```bash
cd /config/dene && git pull
```

Danach Home Assistant neu starten (Sensor) bzw. Dashboard neu laden (Diagramm).

## Datenquelle und Lizenz

- Daten: [Energy-Charts](https://www.energy-charts.info), Fraunhofer ISE – Lizenz [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), API-Dokumentation: <https://api.energy-charts.info>
- Code: MIT-Lizenz, siehe `LICENSE`
