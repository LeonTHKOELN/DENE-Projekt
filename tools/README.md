# tools/

| Datei | Aufgabe | Aufruf |
|:--|:--|:--|
| `dashboard_strommix.py` | erzeugt `homeassistant/dashboards/strommix.yaml`; Farben und Reihenfolge kommen aus `src/dene/kategorien.py` | `python3 tools/dashboard_strommix.py` |
| `lcoe/excel_to_csv.py` | liest das Blatt `LCOE_EnergyCharts` aus `excel/Daten-Logbuch.xlsx`, prüft die Werte und schreibt `daten/parameter/lcoe.csv`; läuft automatisch als GitHub-Aktion | `python3 tools/lcoe/excel_to_csv.py` |
| `lcoe/test_excel_to_csv.py` | Test der Umwandlung | `pytest -q` |
| `tarif/excel_to_csv.py` | liest das Blatt `Tarif_Export` (Verweise auf die Blätter BDEW 2026 und RheinNETZ) und schreibt `daten/parameter/tarif.csv`; läuft in derselben GitHub-Aktion | `python3 tools/tarif/excel_to_csv.py` |
| `tarif/test_tarif_export.py` | Test der Tarif-Umwandlung | `pytest -q` |
| `test_dashboard_strommix.py` | führt alle Diagramm-Funktionen des Dashboards mit Python-Ausgaben aus (braucht Node.js) | `pytest -q` |

Ausgelöst wird die Umwandlung von `.github/workflows/lcoe-csv.yml` – dieser Ordner ist von GitHub vorgegeben und kann nicht verschoben werden.

Konvention: ein Generator je Dashboard, `dashboard_<name>.py` → `homeassistant/dashboards/<name>.yaml`.
