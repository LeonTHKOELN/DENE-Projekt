"""DENE – Fachlogik der Stromkostenoptimierung.

Alles, was gerechnet wird, steht hier – unabhängig von Home Assistant und Streamlit.
Home Assistant ruft die Module nur über ``python3 -m dene.homeassistant`` auf und zeigt die Ergebnisse an.

Module:
    kategorien      Die 15 Erzeugungsarten von Energy-Charts (Name, Farbe, Gruppe)
    energy_charts   Datenabruf von der Energy-Charts-API mit Zwischenspeicher
    lcoe            LCOE-Parameter lesen, LCOE eines Strommixes berechnen
    strommix        Kennzahlen zum Strommix (Anteile, LCOE-Mix, Börsenpreis)
    homeassistant   Schnittstelle für Home Assistant (gibt JSON aus)
"""
