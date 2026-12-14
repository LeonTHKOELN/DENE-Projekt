# Datenlogbuch

Lückenlose Dokumentation aller genutzten Daten (Anforderung AP1/AP2). Neue Einträge **oben** in der Chronik ergänzen.

## Datenquellen

| ID | Datensatz | Herausgeber | Zugriff | Auflösung | Einheit | Lizenz | Genutzt für |
|:--|:--|:--|:--|:--|:--|:--|:--|
| Q-01 | Öffentliche Nettostromerzeugung DE je Quelle, Last | Fraunhofer ISE, Energy-Charts | API `/public_power?country=de` | 15 min | MW | CC BY 4.0 | Erzeugungs-Chart, Strommix, LCOE-Mix |
| Q-02 | Day-Ahead-Börsenpreis DE-LU | Energy-Charts (Daten der Strombörse) | API `/price?bzn=DE-LU` | 15 min | EUR/MWh | je Gebotszone, Feld `license_info` der API | Preis-Chart, KPI, später AP6 |
| Q-03 | Prognose Solar, Wind onshore/offshore, Last | Energy-Charts | API `/public_power_forecast` | 15 min | MW | CC BY 4.0 | Prognose im Erzeugungs-Chart |
| Q-04 | Anteil Erneuerbare an der Erzeugung | Energy-Charts | API `/public_power` (Reihe „Renewable share of generation“) | 15 min | % | CC BY 4.0 | Prüfwert für den eigenen EE-Anteil |
| Q-05 | LCOE je Technologie (Neuanlagen) | Kost et al. (2024), Fraunhofer ISE; Keuneke et al. (2023), BMWK (Laufwasser); Sayer et al. (2024) (Pumpspeicher); Eyerer et al. (2017), Geothermie-Allianz Bayern/TUM (Geothermie) – vollständige Liste: Blatt `Quellen` in `excel/Daten-Logbuch.xlsx` | PDF | – | ct/kWh | – | LCOE je Erzeugungsart |
| Q-07 | PV-Wetter Köln: Global-, Direkt-, Diffusstrahlung, Einstrahlung auf die Modulebene (GTI), Sonnenscheindauer; Bewölkung, Temperatur 2 m | Open-Meteo, Modelle des DWD (ICON-D2 2,1 km, ICON-EU) | API `https://api.open-meteo.com/v1/dwd-icon` | Strahlung 15 min, Wolken/Temperatur 1 h | W/m², s, %, °C | CC BY 4.0, Namensnennung „Weather data by Open-Meteo.com“ mit Link | Reiter „PV-Wetter“, später AP4 (PV-Modell) |
| Q-08 | Waschmaschine Miele W1 (PowerWash, 8 kg): Startvorwahl bis 24 h, Raster 30 min bis 3 h, danach 1 h | Miele Produktdatenblatt; Miele-Gebrauchsanweisung (W1, 7-Segment) | PDF | – | – | – | `daten/parameter/waschmaschine.csv`; Energie je Wäsche noch zu messen |
| Q-06 | Abgrenzung erneuerbarer Stromerzeugung (Pumpspeicher, biogener Abfallanteil) | AG Energiebilanzen; Umweltbundesamt (AGEE-Stat) | PDF | – | – | – | Zuordnung der Quellen zu Erneuerbar/Fossil/Sonstige |

API-Dokumentation: <https://api.energy-charts.info> (OpenAPI: `/openapi.json`)

## Eigenschaften und Einschränkungen der Quellen

| Thema | Beobachtung | Konsequenz |
|:--|:--|:--|
| Rate Limit | Standard ca. 2 Anfragen/min (Burst 4), Preis-Endpoint 2/min (Burst 2), dynamisch je Serverlast | Python-Abruf mit Zwischenspeicher: höchstens 1 Anfrage je 30 s, nach HTTP 429 zwei Minuten Pause |
| Abfragegröße | `/public_power` über ≥ 3 Tage lief wiederholt in Timeouts (> 60 s), 1–2 Tage nicht | Vortage in Stücken ≤ 2 Tage (E-05) |
| Veröffentlichungsverzug | Ist-Erzeugung erscheint mit ca. 2 h Verzug | Dashboard zeigt „Stand“; für Echtzeitentscheidungen Prognosen nutzen |
| Prüfwert EE-Anteil | erscheint später als die Erzeugungswerte | Wert zum selben Zeitpunkt wie die Kennzahlen |
| Unterschiedlicher Veröffentlichungsverzug je Quelle | jüngste Viertelstunden unvollständig (z. B. Wind fehlt) | nur vollständige Viertelstunden werden ausgewertet (E-14) |
| Zeitstempel | Unix-Sekunden (UTC), Beginn des Intervalls | Umrechnung in lokale Zeit im Frontend |
| Fehlende Werte | `null` = noch nicht verfügbar | nicht interpoliert, sondern ausgelassen bzw. als 0 im Stapel |
| Q-07 Zeitstempel | Strahlung = Mittel über die **vorangehende** Viertelstunde, Zeitstempel = Intervall-Ende | in `wetter.py` auf Intervall-Beginn verschoben (gleiche Konvention wie Energy-Charts) |
| Q-07 Vergangenheit | auch „gestern“ sind Modellwerte früherer Läufe, keine Messungen | für die Validierung des PV-Modells (AP4) Messdaten nutzen (z. B. DWD-Stationen) |
| Q-07 GTI | von Open-Meteo aus Direkt-/Diffusstrahlung berechnet (isotroper Himmel, 20 % Albedo) | Neigung 30°, Süd = Annahme in `daten/parameter/pv_standort.csv` |

## Prüfungen (Validierung)

| Datum | Prüfung | Ergebnis |
|:--|:--|:--|
| 03.12.2026 | Abgleich aller Erzeugungsarten 10:30 Uhr mit energy-charts.info (Tooltip) | Übereinstimmung bis auf Rundung (< 0,05 GW je Quelle), z. B. Erdgas 19,207 GW ↔ 19,2 GW, Braunkohle 12,163 ↔ 12,2 GW |
| 03.12.2026 | Plausibilität Gesamterzeugung vs. Last | Last liegt meist 5–15 GW über der öffentlichen Nettoerzeugung (Importe, industrielle Eigenerzeugung), nachts zeitweise darunter (Export) – plausibel |
| 01.12.2026 | Abgleich Kurvenform mit energy-charts.info | Unterschiede nur durch Stapelreihenfolge und Mittelung → Reihenfolge und 15-min-Auflösung angeglichen |
| 03.12.2026 | Eigener EE-Anteil vs. Prüfwert (13:15 Uhr) | **Abweichung** 14,9 % ↔ 26,3 %: unvollständige letzte Viertelstunde → behoben durch E-14 |
| laufend | Eigener EE-Anteil vs. Prüfwert Energy-Charts | in der KPI-Kachel sichtbar |
| laufend | LCOE-Excel: Min ≤ Ansatz ≤ Max, 0–200 ct/kWh, Quelle vorhanden | automatisch in der GitHub-Aktion und in `tools/lcoe/test_*.py` |

## Chronik

| Datum | Eintrag |
|:--|:--|
| 14.12.2026 | Waschmaschinen-Empfehlung (E-19), Parameter Q-08; Energie je Wäsche = Annahme bis zur Messung |
| 10.12.2026 | Q-07 ergänzt: PV-Wetter (Open-Meteo/DWD ICON) für Köln, Reiter „PV-Wetter“ (E-18) |
| 09.12.2026 | Excel des Teams übernommen (BDEW 2026, RheinNetz 2026); Blatt `Tarif_Export` ergänzt → `daten/parameter/tarif.csv`; Endkundenpreis-Sensor und Reiter „Strompreis“ (E-17) |
| 03.12.2026 | Inhalte aus Abgabe_AP_1.docx in die Excel übertragen: Blätter Netzentgelt_StromNEV, Netzentgelt_14a, Strompreis_2026, Boerse_MeritOrder, Offene_Punkte; Quellen ergänzt |
| 03.12.2026 | Abruf und Berechnung nach Python verlagert (`src/dene/`), Zwischenspeicher `daten/roh/energy_charts/` |
| 03.12.2026 | LCOE für alle 15 Erzeugungsarten im Blatt `LCOE_EnergyCharts` der AP1-Excel (`excel/Daten-Logbuch.xlsx`), verknüpft mit `LCOE_ISE`/`Strommix`; CSV wird automatisch erzeugt und geprüft |
| 03.12.2026 | Prognose-Sensoren (Q-03) ergänzt |
| 03.12.2026 | Validierung gegen energy-charts.info (siehe oben); Dunkelflaute mit Day-Ahead-Preisen bis ca. 994 EUR/MWh (16:45 Uhr) als Fallbeispiel für Merit-Order |
| 01.12.2026 | Vortage in zwei kleine Abfragen geteilt (Timeouts bei ≥ 3 Tagen) |
| 01.12.2026 | Erster Abruf Q-01, Q-02 über REST-Sensoren in Home Assistant |
