# daten/

| Ordner | Inhalt | Im Git? |
|:--|:--|:--|
| `roh/` | unveränderte API-Abzüge | nein – per Skript jederzeit neu abrufbar |
| `aufbereitet/` | bereinigte Zeitreihen (z. B. Jahresdatensatz, Parquet) | ja – Grundlage aller Ergebnisse |
| `parameter/` | Modellparameter, z. B. `lcoe.csv` (automatisch aus `excel/`) | ja |

Jeder Datensatz wird im [Datenlogbuch](../docs/datenlogbuch.md) dokumentiert: Quelle, Abrufdatum, Verarbeitungsschritte.
