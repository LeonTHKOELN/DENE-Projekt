# tools/

| Datei | Aufgabe | Aufruf |
|:--|:--|:--|
| `dashboard_strommix.py` | erzeugt `homeassistant/dashboards/strommix.yaml` (Farben, Reihenfolge, Zeitachsen, Karten an einer Stelle) | `python3 tools/dashboard_strommix.py` |
| `lcoe/excel_to_csv.py` | prüft `excel/lcoe_parameter.xlsx` und schreibt `daten/parameter/lcoe.csv`; läuft automatisch als GitHub-Aktion | `python3 tools/lcoe/excel_to_csv.py` |
| `lcoe/read_lcoe.py` | liest die CSV in Home Assistant ein (`sensor.lcoe_parameter`) | wird von Home Assistant aufgerufen |
| `lcoe/test_*.py` | Tests für beide Skripte | `pytest -q` |

Ausgelöst wird die Umwandlung von `.github/workflows/lcoe-csv.yml` – dieser Ordner ist von GitHub vorgegeben und kann nicht verschoben werden.

Konvention: ein Generator je Dashboard, `dashboard_<name>.py` → `homeassistant/dashboards/<name>.yaml`.
