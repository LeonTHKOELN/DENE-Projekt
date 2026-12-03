# DENE-Projekt – Stromkostenoptimierung für Privathaushalte

Masterprojekt im Studiengang Wirtschaftsingenieurwesen, TH Köln, WiSe 2026/27 (Betreuung: Prof. Michael Freiburg)
**„Optimierung von Stromkosten in der Bundesrepublik Deutschland unter flexiblen Tarifen, dynamischen Netzentgelten (EnWG § 14a) und aktiver Verbrauchsflexibilität“** – Kohorte 1: Privathaushalte (Ein-/Zweifamilienhaus).

> **In 30 Sekunden:** Live-Daten zu Stromerzeugung und Börsenpreis kommen von der Energy-Charts-API (Fraunhofer ISE) nach Home Assistant. Dort werden sie mit Stromgestehungskosten (LCOE) aus einer Excel-Stammdatei verrechnet und in einem Dashboard dargestellt. Alles, was gerechnet wird, ist in diesem Repo nachvollziehbar und getestet.

---

## Inhalt

1. [Was das Repo heute kann](#was-das-repo-heute-kann)
2. [Wie die Daten fließen](#wie-die-daten-fließen)
3. [Ordnerstruktur](#ordnerstruktur)
4. [Schnellstart](#schnellstart)
5. [Bezug zu den Arbeitspaketen](#bezug-zu-den-arbeitspaketen)
6. [Weiterführende Dokumentation](#weiterführende-dokumentation)
7. [Quellen und Lizenz](#quellen-und-lizenz)

---

## Was das Repo heute kann

Dashboard **„Strommix“** in Home Assistant:

| Karte | Inhalt |
|:--|:--|
| KPI-Kacheln | LCOE des aktuellen Strommixes (mit Spanne), Day-Ahead-Börsenpreis, Differenz, Anteil Erneuerbare (mit Prüfwert von Energy-Charts) |
| Erzeugung nach Quelle | alle 15 Erzeugungsarten einzeln, letzte 5 Tage, 15-min-Auflösung, Reihenfolge und Farben wie [energy-charts.info](https://www.energy-charts.info); rechts davon Prognose (Wind, Solar, Last) |
| Börsenpreis vs. LCOE | gleiche Zeitachse wie die Erzeugung: Day-Ahead-Preis (inkl. morgen) gegen LCOE des Mixes mit Min–Max-Band |
| Strommix jetzt | Kreisdiagramm und Tabelle nach Erneuerbar / Fossil / Sonstige |
| Was kostet der aktuelle Mix? | LCOE Min/Ansatz/Max je Erzeugungsart und Beitrag zum Mix; fehlende Werte als *fehlt* markiert |

**Validiert:** Die Erzeugungswerte stimmen mit energy-charts.info überein (Abgleich 03.12.2026, 10:30 Uhr, Abweichung nur durch Rundung) – siehe [Datenlogbuch](docs/datenlogbuch.md).

---

## Wie die Daten fließen

```mermaid
flowchart LR
    subgraph Quellen
        API["Energy-Charts API<br/>(Fraunhofer ISE)<br/>Erzeugung · Preis · Prognose"]
        XLSX["excel/lcoe_parameter.xlsx<br/>LCOE-Stammdaten<br/>(von uns gepflegt)"]
    end
    subgraph GitHub
        ACT["GitHub-Aktion<br/>prüft Werte"]
        CSV["daten/parameter/lcoe.csv"]
    end
    subgraph HA["Home Assistant"]
        REST["REST-Sensoren<br/>(packages/*.yaml)"]
        LCOE["sensor.lcoe_parameter"]
        KZ["Kennzahlen-Sensoren<br/>(LCOE-Mix, EE-Anteil …)"]
        DB["Dashboard Strommix"]
    end
    API -->|alle 15 min / 1 h / 6 h| REST
    XLSX -->|Upload| ACT --> CSV
    CSV -->|git pull| LCOE
    REST --> KZ
    LCOE --> KZ
    REST --> DB
    KZ --> DB
```

Ausführlich mit allen Sensoren und Abhängigkeiten: [docs/architektur.md](docs/architektur.md)

---

## Ordnerstruktur

```
DENE-Projekt/
├── src/dene/          Python-Module – die Rechenlogik (AP1–AP7)
│   ├── daten/           AP2  Datenabruf, Aufbereitung
│   ├── lcoe/            AP1  Stromgestehungskosten, Merit-Order
│   ├── last/            AP3  Basis-Lastprofil
│   ├── komponenten/     AP4/5 PV, Batterie, Wärmepumpe, E-Auto, Heizstab
│   ├── kosten/          AP6  Kostenfunktionen, § 14a
│   └── optimierung/     AP7  Optimierungsmodell
├── auswertungen/      Skripte und Grafiken je AP (ap1/ … ap7/)
├── daten/
│   ├── roh/             API-Abzüge (nicht im Git)
│   ├── aufbereitet/     bereinigte Zeitreihen
│   └── parameter/       lcoe.csv – automatisch aus excel/
├── excel/             Excel-Modelle, z. B. LCOE-Stammdatei
├── homeassistant/     AP8: Sensoren, Dashboards, Hilfsskripte
├── app/               Streamlit-Oberfläche
├── tools/             Generatoren und Konverter
├── tests/             automatische Tests
├── docs/              Architektur, Datenlogbuch, Entscheidungen, Einrichtung
└── abgabe/            Bericht und Präsentation
```

Jeder Ordner hat ein kurzes README, das erklärt, was hineingehört.

**Was ändere ich wo?**

| Ich will … | Datei |
|:--|:--|
| LCOE-Werte ändern | `excel/lcoe_parameter.xlsx` |
| ein Modell programmieren | `src/dene/<modul>/` |
| eine Grafik für den Bericht erzeugen | `auswertungen/apN/` |
| einen Sensor ändern | `homeassistant/packages/` |
| ein Dashboard ändern | `tools/dashboard_<name>.py`, danach ausführen |
| ein neues Dashboard anlegen | Generator in `tools/` + Eintrag in `homeassistant/dashboards.yaml` |
| eine Entscheidung begründen | `docs/entscheidungen.md` |

---

## Schnellstart

**Home Assistant einrichten:** siehe [docs/home-assistant-einrichtung.md](docs/home-assistant-einrichtung.md). Kurzfassung:

```bash
# im Terminal-Add-on von Home Assistant
cd /config
git clone https://github.com/LeonTHKOELN/DENE-Projekt.git dene
```

`configuration.yaml` ergänzen (Details in der Einrichtungsanleitung):

```yaml
homeassistant:
  packages: !include_dir_named dene/homeassistant/packages

lovelace:
  dashboards: !include dene/homeassistant/dashboards.yaml
```

Die Liste der Dashboards liegt damit im Repo – neue Dashboards kommen per `git pull` dazu (danach einmal neu starten).

**Aktualisieren:** `cd /config/dene && git pull`, danach „Alle YAML-Konfigurationen neu laden“.

**LCOE-Werte ändern:** `excel/lcoe_parameter.xlsx` herunterladen → bearbeiten → hochladen. Die CSV entsteht automatisch. Siehe [daten/parameter/README.md](daten/parameter/README.md).

**Lokal testen:**

```bash
pip install -r requirements.txt
pytest -q
python3 tools/excel_to_csv.py        # Excel → CSV
python3 tools/dashboard_strommix.py     # Dashboard-YAML neu erzeugen
```

---

## Bezug zu den Arbeitspaketen

| AP | Was dieses Repo heute beiträgt | Offen |
|:--|:--|:--|
| AP1 LCOE, § 14a, Strompreis | LCOE-Stammdaten mit Quellen, Vergleich Börsenpreis vs. LCOE des Mixes, Merit-Order-Beispiele aus Live-Daten | eigene LCOE-Berechnung (Annuitätenmethode), Netzentgelt-Excel, Strompreiszerlegung |
| AP2 Daten | Abruf Erzeugung, Day-Ahead-Preis, Prognosen per API; Datenlogbuch begonnen | Jahresdatensatz (Datei), Lastprofile, Wetterdaten |
| AP3–AP7 | – | Lastprofil, Szenarien, Flexibilität, Kostenfunktion, Optimierung (Python) |
| AP8 Home Assistant | Dashboard-Gerüst, Datenanbindung, Repo-Workflow | Anlagen (PV, Batterie, WP, E-Auto, Heizstab), Optimierungsvorschläge, Python-Module einbinden |

---

## Weiterführende Dokumentation

| Dokument | Wofür |
|:--|:--|
| [docs/architektur.md](docs/architektur.md) | Wie hängt alles zusammen? Welcher Sensor liefert was? |
| [docs/datenlogbuch.md](docs/datenlogbuch.md) | Welche Daten, woher, wie geprüft? |
| [docs/entscheidungen.md](docs/entscheidungen.md) | Warum Pumpspeicher nicht erneuerbar? Warum mehrere Vortages-Sensoren? … |
| [docs/home-assistant-einrichtung.md](docs/home-assistant-einrichtung.md) | Installation, Netzwerk (Uni/zu Hause), Tailscale, Fehlersuche |
| [daten/parameter/README.md](daten/parameter/README.md) | LCOE-Methodik, Formel, Grenzen |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Arbeitsweise im Team |

---

## Quellen und Lizenz

- **Daten:** [Energy-Charts](https://www.energy-charts.info), Fraunhofer ISE – Lizenz [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); API-Dokumentation: <https://api.energy-charts.info>
- **LCOE-Startwerte:** Kost, C. et al. (2024): *Stromgestehungskosten Erneuerbare Energien*, Fraunhofer ISE – weitere Quellen je Zeile in der Excel
- **Code:** MIT-Lizenz, siehe [LICENSE](LICENSE)
