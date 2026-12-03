# src/dene/ – Python-Module (AP1–AP7)

Die eigentliche Rechenlogik. Unabhängig von Home Assistant und Streamlit, damit beide dieselben Module nutzen (Vorgabe AP8).

| Modul | AP | Inhalt |
|:--|:--|:--|
| `daten/` | AP2 | Datenabruf und Aufbereitung |
| `lcoe/` | AP1 | Stromgestehungskosten, Strompreiszerlegung, Merit-Order |
| `last/` | AP3 | Basis-Lastprofil |
| `komponenten/` | AP4, AP5 | PV, Batterie, Wärmepumpe, E-Auto, Heizstab inkl. Flexibilität |
| `kosten/` | AP6 | Kostenfunktionen |
| `optimierung/` | AP7 | Optimierungsmodell |

Regel: Module rechnen nur – keine Grafiken, keine Dateipfade fest im Code. Grafiken entstehen in `auswertungen/`.
