"""Die Erzeugungsarten der Energy-Charts-API – einzige Stelle für Namen, Farben und Gruppen.

Reihenfolge und Farben wie auf energy-charts.info (Stapel von unten nach oben), damit unsere
Diagramme direkt mit dem Original verglichen werden können.

Gruppen (Begründung in docs/entscheidungen.md, E-01 bis E-03):
    Erneuerbar  Solar, Wind, Biomasse, Lauf- und Speicherwasser, Geothermie
    Fossil      Braunkohle, Steinkohle, Erdgas, Öl, Kohlegas
    Sonstige    Pumpspeicher (speichert Netzstrom), Müll, Andere
"""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Kategorie:
    key: str      # Name in der API, z. B. "Fossil gas"
    name: str     # deutscher Anzeigename
    farbe: str    # Farbe wie auf energy-charts.info
    gruppe: str   # "Erneuerbar", "Fossil" oder "Sonstige"


KATEGORIEN: list[Kategorie] = [
    Kategorie("Hydro Run-of-River", "Laufwasser", "#3949C6", "Erneuerbar"),
    Kategorie("Biomass", "Biomasse", "#5FAE5F", "Erneuerbar"),
    Kategorie("Fossil brown coal / lignite", "Braunkohle", "#A89888", "Fossil"),
    Kategorie("Fossil hard coal", "Steinkohle", "#555555", "Fossil"),
    Kategorie("Fossil oil", "Öl", "#8E7C68", "Fossil"),
    Kategorie("Fossil coal-derived gas", "Kohlegas", "#E8D3A0", "Fossil"),
    Kategorie("Fossil gas", "Erdgas", "#F0AB7E", "Fossil"),
    Kategorie("Geothermal", "Geothermie", "#5A5AAE", "Erneuerbar"),
    Kategorie("Hydro water reservoir", "Speicherwasser", "#C9D4F8", "Erneuerbar"),
    Kategorie("Hydro pumped storage", "Pumpspeicher", "#5DADE2", "Sonstige"),
    Kategorie("Others", "Andere", "#A99BCB", "Sonstige"),
    Kategorie("Waste", "Müll", "#6E5038", "Sonstige"),
    Kategorie("Wind offshore", "Wind offshore", "#A9BFA2", "Erneuerbar"),
    Kategorie("Wind onshore", "Wind onshore", "#CFE2CA", "Erneuerbar"),
    Kategorie("Solar", "Solar", "#F7D47E", "Erneuerbar"),
]
GRUPPEN = ("Erneuerbar", "Fossil", "Sonstige")

_NACH_KEY = {k.key: k for k in KATEGORIEN}
# Reihen der API, die keine Erzeugung sind (Last, Anteile, Import/Export)
_KEINE_ERZEUGUNG = re.compile(r"load|share|consumption|cross border", re.IGNORECASE)


def ist_erzeugung(api_name: str) -> bool:
    """True für Erzeugungsarten, False für Last, Anteile und Austausch mit dem Ausland."""
    return not _KEINE_ERZEUGUNG.search(api_name)


def kategorie(api_name: str) -> Kategorie:
    """Kategorie zu einem API-Namen; unbekannte (neue) Namen landen grau unter 'Sonstige'."""
    return _NACH_KEY.get(api_name) or Kategorie(api_name, api_name, "#B9BCC2", "Sonstige")
