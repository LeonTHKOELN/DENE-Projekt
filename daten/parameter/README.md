# Parameter

## `lcoe.csv` – Stromgestehungskosten je Erzeugungsart

Wird im Home-Assistant-Dashboard für den Vergleich **Börsenpreis vs. Stromgestehungskosten des Strommixes** verwendet.

### Bearbeiten

**Gepflegt wird nur noch die Excel-Datei [`excel/Daten-Logbuch.xlsx`](../excel/Daten-Logbuch.xlsx).** Die CSV wird daraus automatisch erzeugt – nicht mehr von Hand ändern.

1. `excel/Daten-Logbuch.xlsx` herunterladen. Die Werte stehen im Blatt `LCOE_ISE` (Literatur) – das Blatt `LCOE_EnergyCharts` verweist per Formel darauf. Blau hinterlegte Zellen sind Annahmen und dürfen geändert werden.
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
| `lcoe_ansatz_ct_kwh` | **Wert, der gerechnet wird** = Mittelwert aus Min und Max (wie Blatt Strommix) |
| `im_mix` | `ja`: geht in den LCOE des Mixes ein; `nein`: wird nur angezeigt (Pumpspeicher – Doppelzählung; Müll und Kohlegas – Nebenprodukte; Andere – keine Grundlage) |
| `quelle`, `anmerkung` | Herkunft und Annahmen – bei Änderungen bitte mitpflegen |

Alle 15 Erzeugungsarten der API haben eine Zeile:

| Herkunft des Werts | Erzeugungsarten |
|:--|:--|
| direkt aus der Literatur | Wind onshore, Wind offshore, Braunkohle, Steinkohle, Laufwasser, Pumpspeicher (LCOS), Geothermie (Spanne der Bestandsanlagen, Eyerer et al. 2017) |
| gewichtet mit den Aufteilungsannahmen im Blatt Strommix | Solar (PV klein/groß/Freifläche), Erdgas (GuD/Gasturbine), Biomasse (Biogas/feste Biomasse) |
| **Annahme** (Stellvertreter-Technologie, keine eigene Quelle) | Öl → Gasturbine, Kohlegas → Steinkohle (nicht im Mix), Speicherwasser → Laufwasser, Müll → feste Biomasse (nicht im Mix) |
| kein Wert | Andere (Sammelkategorie) |

Leerer Ansatzwert → Anzeige *fehlt*; `im_mix = nein` → Anzeige *nicht im Mix*. Beide gehen nicht in LCOE-Mix, Minimum und Maximum ein.

### Berechnung

Für jede Viertelstunde *t*:

LCOE_Mix(t) = Σ P_i(t) · LCOE_i / Σ P_i(t)

mit P_i = öffentliche Nettoerzeugung der Kategorie *i* (Energy-Charts) über alle Kategorien mit Ansatzwert und `im_mix = ja`. Analog für Minimum und Maximum.

Unterschied zu AP1 (Blatt Strommix): dort wird mit der **Jahreserzeugung 2025** (AGEB) gewichtet, hier mit der **aktuellen Viertelstunde** (Energy-Charts). Die LCOE je Technologie sind dieselben.

### Quellen

Alle Quellen mit Link: Blatt `Quellen` in der Excel. Hauptquelle:

Kost, C.; Müller, P.; Sepúlveda Schweiger, J.; Fluri, V.; Thomsen, J. (2024): *Stromgestehungskosten Erneuerbare Energien.* Fraunhofer ISE, Freiburg, Juli 2024.
<https://www.ise.fraunhofer.de/content/dam/ise/de/documents/publications/studies/DE2024_ISE_Studie_Stromgestehungskosten_Erneuerbare_Energien.pdf>

Wichtige Annahmen der Studie: **Neuanlagen** mit Bezugsjahr 2024 (reale Werte), CO₂-Preis 75–90 €/t (2024), Erdgas 38 €/MWh, ohne Systemkosten (Backup, Netzausbau).

### Grenzen der Methode (für den Bericht)

1. **Neuanlagen vs. Bestand:** Die LCOE gelten für neu gebaute Kraftwerke. Der tatsächliche Kraftwerkspark ist größtenteils abgeschrieben; seine Kosten liegen bei fossilen Anlagen eher bei den Grenzkosten (Brennstoff + CO₂).
2. **Börsenpreis ≠ Durchschnittskosten:** Der Day-Ahead-Preis bildet sich nach dem Merit-Order-Prinzip aus den **Grenzkosten des teuersten noch benötigten Kraftwerks**. LCOE sind **Vollkosten** inkl. Kapital. Der Vergleich zeigt daher, ob die Markterlöse die Vollkosten eines Neubaus mit diesem Mix decken würden – nicht, was der Strom „wirklich kostet“.
3. **Zuordnung:** Energy-Charts unterscheidet nicht nach Anlagengröße (PV) oder Technik (Gas-GuD vs. Gasturbine, Biogas vs. feste Biomasse); die Zuordnung ist eine Modellannahme (siehe Spalte `anmerkung`).
