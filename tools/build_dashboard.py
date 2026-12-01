"""Erzeugt homeassistant/dashboards/strommix.yaml (einfache Variante).

Prinzip: Alle Berechnungen passieren in Template-Sensoren (packages/strommix_kennzahlen.yaml).
Diagramme lesen nur den Verlauf dieser einfachen Sensoren – kein JavaScript in den Karten.

Aufruf: python3 tools/build_dashboard.py
"""
import sys, textwrap, yaml

class Lit(str): pass
yaml.add_representer(Lit, lambda d, v: d.represent_scalar('tag:yaml.org,2002:str', v, style='|'), Dumper=yaml.SafeDumper)
L = lambda s: Lit(textwrap.dedent(s).strip('\n') + '\n')

D = "state_attr('sensor.lcoe_mix_aktuell', 'details')"
F = "| replace('.', ',')"
full = {"columns": "full"}

def kpi(title, ok, value, unit, note):
    return {"type": "markdown", "content": L(f"""
        {{% set d = {D} %}}
        {title}
        {{% if {ok} %}}
        # {value} <small>{unit}</small>
        <small>{note}</small>
        {{% else %}}
        # – <small>{unit}</small>
        <small>Daten werden geladen …</small>
        {{% endif %}}
    """)}

kpis = [
    kpi("Stromgestehungskosten des Mixes", "d is mapping and d.lcoe_mix is not none",
        f"{{{{ '%.1f' | format(d.lcoe_mix) {F} }}}}", "ct/kWh",
        f"Spanne {{{{ '%.1f' | format(d.lcoe_mix_min) {F} }}}}–{{{{ '%.1f' | format(d.lcoe_mix_max) {F} }}}} · Fraunhofer ISE 2024"),
    kpi("Börsenpreis Day-Ahead", "states('sensor.boersenpreis_aktuell') | float(0) != 0",
        f"{{{{ '%.1f' | format(states('sensor.boersenpreis_aktuell') | float(0)) {F} }}}}", "ct/kWh",
        "laufende Viertelstunde"),
    kpi("Börsenpreis − LCOE", "d is mapping and d.lcoe_mix is not none and states('sensor.boersenpreis_aktuell') | float(0) != 0",
        f"{{% set x = states('sensor.boersenpreis_aktuell') | float(0) - d.lcoe_mix %}}{{{{ ('+' if x > 0 else '') ~ ('%.1f' | format(x) {F}) }}}}", "ct/kWh",
        "{% if x >= 0 %}Markt über Vollkosten eines Neubaus{% else %}Markt unter Vollkosten eines Neubaus{% endif %}"),
    kpi("Anteil Erneuerbare", "d is mapping",
        "{{ '%.0f' | format(d.ee_anteil) }}", "%",
        f"fossil {{{{ '%.0f' | format(d.fossil_anteil) }}}} % · Stand {{{{ d.stand[-5:] }}}} Uhr"),
]

# Erzeugung: Plotly-Karte stapelt nativ (stackgroup) und liest den HA-Verlauf
src = [("sensor.erzeugung_wasserkraft", "Wasserkraft", "#4357B8"),
       ("sensor.erzeugung_biomasse", "Biomasse", "#5E9E5B"),
       ("sensor.erzeugung_wind_offshore", "Wind offshore", "#1F5F99"),
       ("sensor.erzeugung_wind_onshore", "Wind onshore", "#7DB3E0"),
       ("sensor.erzeugung_solar", "Solar", "#F2C14E"),
       ("sensor.erzeugung_braunkohle", "Braunkohle", "#8B6B4E"),
       ("sensor.erzeugung_steinkohle", "Steinkohle", "#4B4F55"),
       ("sensor.erzeugung_erdgas", "Erdgas", "#E39A5B"),
       ("sensor.erzeugung_sonstige", "Sonstige", "#B9BCC2")]
plotly_entities = [{"entity": e, "name": n, "stackgroup": "erzeugung", "fillcolor": c,
                    "line": {"color": c, "width": 0.5, "shape": "hv"}} for e, n, c in src]
plotly_entities.append({"entity": "sensor.last_deutschland", "name": "Last", "line": {"color": "#1B1F24", "width": 2, "shape": "hv"}})

mix_table = L(f"""
    {{% set d = {D} %}}
    {{% if d is mapping %}}
    <small>{{{{ '%.1f' | format(d.gesamt_gw) {F} }}}} GW öffentliche Nettoerzeugung · Stand {{{{ d.stand }}}}</small>

    | Quelle | Leistung | Anteil |
    |:--|--:|--:|
    {{% for g, anteil in [('Erneuerbar', d.ee_anteil), ('Fossil', d.fossil_anteil), ('Sonstige', d.sonstige_anteil)] -%}}
    | **{{{{ g }}}}** | | **{{{{ '%.1f' | format(anteil) {F} }}}} %** |
    {{% for q in d.quellen if q.gruppe == g and q.mw >= 100 -%}}
    | <font color="{{{{ q.farbe }}}}">■</font> {{{{ q.name }}}} | {{{{ '%.1f' | format(q.mw / 1000) {F} }}}} GW | {{{{ '%.1f' | format(q.anteil) {F} }}}} % |
    {{% endfor -%}}
    {{% endfor %}}
    {{% else %}}Daten werden geladen …{{% endif %}}
""")

kosten = L(f"""
    {{% set d = {D} %}}
    {{% if d is mapping %}}
    <small>Beitrag = Anteil an der Erzeugung mit LCOE-Wert × LCOE der Quelle</small>

    {{% set qs = d.quellen | selectattr('beitrag', 'ne', none) | selectattr('mw', 'gt', 0) | sort(attribute='beitrag', reverse=true) | list %}}
    | Quelle | LCOE | Beitrag |
    |:--|--:|--:|
    {{% for q in qs -%}}
    | <font color="{{{{ q.farbe }}}}">■</font> {{{{ q.name }}}} | {{{{ q.lcoe | string {F} }}}} | **{{{{ '%.2f' | format(q.beitrag) {F} }}}}** |
    {{% endfor -%}}
    | **LCOE Strommix** | | **{{{{ '%.2f' | format(d.lcoe_mix) {F} }}}}** |

    <small>Alle Werte in ct/kWh. Ohne LCOE-Wert ({{{{ '%.1f' | format(d.ohne_lcoe_anteil) {F} }}}} % der Erzeugung) nicht gewichtet. Werte änderbar in parameter/lcoe.csv.</small>
    {{% else %}}Daten werden geladen …{{% endif %}}
""")

hinweis = L("""
    **Lesehilfe:** Liegt der Börsenpreis über der LCOE-Spanne (Minimum–Maximum), decken die Markterlöse die Vollkosten neuer Anlagen für diesen Mix. Der Börsenpreis folgt den Grenzkosten (Merit-Order), die LCOE sind Vollkosten von Neuanlagen – kein direkter Kostenvergleich.

    <small>Daten: Energy-Charts (Fraunhofer ISE), CC BY 4.0 · LCOE: Fraunhofer ISE, Stromgestehungskosten Erneuerbare Energien, Juli 2024 · Verläufe füllen sich ab Einrichtung der Sensoren.</small>
""")

dash = {"title": "Strommix", "views": [{
    "title": "Strommix", "path": "strommix", "icon": "mdi:transmission-tower",
    "type": "sections", "max_columns": 2,
    "sections": [
        {"type": "grid", "column_span": 2, "cards": [
            {"type": "heading", "heading": "Strommix Deutschland", "heading_style": "title", "grid_options": full},
            {"type": "grid", "columns": 4, "square": False, "grid_options": full, "cards": kpis}]},
        {"type": "grid", "column_span": 2, "cards": [
            {"type": "custom:plotly-graph", "grid_options": full,
             "title": "Erzeugung nach Quelle (GW)", "hours_to_show": 36, "refresh_interval": 300,
             "layout": {"height": 360, "legend": {"orientation": "h"}, "yaxis": {"rangemode": "tozero", "title": {"text": "GW"}}},
             "entities": plotly_entities}]},
        {"type": "grid", "column_span": 1, "cards": [
            {"type": "markdown", "grid_options": full, "title": "Strommix jetzt", "content": mix_table}]},
        {"type": "grid", "column_span": 1, "cards": [
            {"type": "markdown", "grid_options": full, "title": "Was kostet der aktuelle Mix?", "content": kosten}]},
        {"type": "grid", "column_span": 2, "cards": [
            {"type": "history-graph", "grid_options": full, "title": "Börsenpreis vs. Stromgestehungskosten (ct/kWh)",
             "hours_to_show": 48,
             "entities": [{"entity": "sensor.boersenpreis_aktuell", "name": "Börsenpreis Day-Ahead"},
                          {"entity": "sensor.lcoe_mix_aktuell", "name": "LCOE Mix (Ansatz)"},
                          {"entity": "sensor.lcoe_mix_minimum", "name": "LCOE Minimum"},
                          {"entity": "sensor.lcoe_mix_maximum", "name": "LCOE Maximum"}]},
            {"type": "markdown", "grid_options": full, "content": hinweis}]},
    ]}]}

HEAD = """# Dashboard "Strommix" (YAML-Modus) – einfache Variante
# ERZEUGT von tools/build_dashboard.py – Änderungen dort vornehmen: python3 tools/build_dashboard.py
#
# Prinzip: Alle Berechnungen in Template-Sensoren (packages/strommix_kennzahlen.yaml).
# Diagramme lesen nur den Verlauf dieser Sensoren, kein JavaScript in den Karten.
#   - KPI-Kacheln, Strommix-Tabelle, Kostentabelle: Markdown (eingebaut)
#   - Erzeugung nach Quelle: custom:plotly-graph (Marketplace: "Plotly Graph Card"), stapelt nativ
#   - Börsenpreis vs. LCOE: history-graph (eingebaut)
# Verläufe füllen sich ab dem Zeitpunkt, an dem die Sensoren existieren.

"""
out = sys.argv[1] if len(sys.argv) > 1 else "homeassistant/dashboards/strommix.yaml"
open(out, "w").write(HEAD + yaml.dump(dash, Dumper=yaml.SafeDumper, allow_unicode=True, sort_keys=False, width=4000))
print("geschrieben:", out)
