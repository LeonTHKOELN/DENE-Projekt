# Parameter

## `lcoe.csv` – Stromgestehungskosten je Erzeugungsart

Wird im Home-Assistant-Dashboard für den Vergleich **Börsenpreis vs. Stromgestehungskosten des Strommixes** verwendet.

### Bearbeiten

**Gepflegt wird nur noch die Excel-Datei [`excel/lcoe_parameter.xlsx`](../excel/lcoe_parameter.xlsx).** Die CSV wird daraus automatisch erzeugt – nicht mehr von Hand ändern.

1. `excel/lcoe_parameter.xlsx` herunterladen, im Blatt „LCOE“ die blauen Zellen ändern (Anleitung im Blatt „Anleitung“).
2. Auf GitHub hochladen: Ordner `excel/` → „Add file → Upload files“ → „Commit changes“.
3. Die GitHub-Aktion „LCOE-CSV aus Excel“ prüft die Werte (Min ≤ Ansatz ≤ Max, 0–200 ct/kWh, Quelle vorhanden) und schreibt `daten/parameter/lcoe.csv` (ca. 1 Minute, Reiter „Actions“). Bei Fehlern schlägt sie fehl und die CSV bleibt unverändert.
4. In Home Assistant: `cd /config/dene && git pull` – die Werte sind spätestens nach 1 Minute im Dashboard (`sensor.dene_strommix` liest die CSV bei jedem Aufruf).

Lokal geht es auch ohne GitHub-Aktion: `python3 tools/lcoe/excel_to_csv.py`

### Spalten

| Spalte | Bedeutung |
|---|---|
| `energy_charts_name` | Name der Erzeugungsart in der Energy-Charts API – **nicht ändern** |
| `kategorie` | deutsche Bezeichnung |
| `lcoe_min_ct_kwh` / `lcoe_max_ct_kwh` | Spanne laut Quelle |
| `lcoe_ansatz_ct_kwh` | **Wert, der gerechnet wird.** Startwert = Mittelwert aus Min und Max, frei anpassbar |
| `quelle`, `anmerkung` | Herkunft und Annahmen – bei Änderungen bitte mitpflegen |

Alle 15 Erzeugungsarten der API stehen in der Datei und im Dashboard („Was kostet der aktuelle Mix?“). Leerer Ansatzwert → Anzeige *fehlt*, die Kategorie wird bei der Gewichtung **nicht berücksichtigt**. Zum Ergänzen `lcoe_min_ct_kwh`, `lcoe_ansatz_ct_kwh` und `lcoe_max_ct_kwh` ausfüllen und `quelle` angeben – sobald der Ansatzwert gesetzt ist, geht die Kategorie automatisch in LCOE Mix, Minimum und Maximum ein.

### Berechnung

Für jede Viertelstunde *t*:

LCOE_Mix(t) = Σ P_i(t) · LCOE_i / Σ P_i(t)

mit P_i = öffentliche Nettoerzeugung der Kategorie *i* (Energy-Charts) über alle Kategorien mit Ansatzwert. Analog für Minimum und Maximum.

### Quelle der Startwerte

Kost, C.; Müller, P.; Sepúlveda Schweiger, J.; Fluri, V.; Thomsen, J. (2024): *Stromgestehungskosten Erneuerbare Energien.* Fraunhofer ISE, Freiburg, Juli 2024.
<https://www.ise.fraunhofer.de/content/dam/ise/de/documents/publications/studies/DE2024_ISE_Studie_Stromgestehungskosten_Erneuerbare_Energien.pdf>

Wichtige Annahmen der Studie: **Neuanlagen** mit Bezugsjahr 2024 (reale Werte), CO₂-Preis 75–90 €/t (2024), Erdgas 38 €/MWh, ohne Systemkosten (Backup, Netzausbau).

### Grenzen der Methode (für den Bericht)

1. **Neuanlagen vs. Bestand:** Die LCOE gelten für neu gebaute Kraftwerke. Der tatsächliche Kraftwerkspark ist größtenteils abgeschrieben; seine Kosten liegen bei fossilen Anlagen eher bei den Grenzkosten (Brennstoff + CO₂).
2. **Börsenpreis ≠ Durchschnittskosten:** Der Day-Ahead-Preis bildet sich nach dem Merit-Order-Prinzip aus den **Grenzkosten des teuersten noch benötigten Kraftwerks**. LCOE sind **Vollkosten** inkl. Kapital. Der Vergleich zeigt daher, ob die Markterlöse die Vollkosten eines Neubaus mit diesem Mix decken würden – nicht, was der Strom „wirklich kostet“.
3. **Zuordnung:** Energy-Charts unterscheidet nicht nach Anlagengröße (PV) oder Technik (Gas-GuD vs. Gasturbine, Biogas vs. feste Biomasse); die Zuordnung ist eine Modellannahme (siehe Spalte `anmerkung`).
