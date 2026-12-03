# daten/

| Ordner | Inhalt | Im Git? |
|:--|:--|:--|
| `parameter/` | Modellparameter, z. B. `lcoe.csv` (automatisch aus `excel/`) | ja |
| `roh/` *(kommt später)* | unveränderte API-Abzüge | nein – per Skript jederzeit neu abrufbar |
| `aufbereitet/` *(kommt später)* | bereinigte Zeitreihen (z. B. Jahresdatensatz, Parquet) | ja – Grundlage aller Ergebnisse |

Jeder Datensatz wird im [Datenlogbuch](../docs/datenlogbuch.md) dokumentiert: Quelle, Abrufdatum, Verarbeitungsschritte.
