"""Erzeugt homeassistant/dashboards/strommix.yaml aus Python-Daten (vermeidet YAML-Einrückungsfehler)."""
import json, textwrap, yaml, sys

class Lit(str): pass
def lit_rep(d, v): return d.represent_scalar('tag:yaml.org,2002:str', v, style='|')
yaml.add_representer(Lit, lit_rep, Dumper=yaml.SafeDumper)
L = lambda s: Lit(textwrap.dedent(s).strip('\n') + '\n')

FILTER = "!/load|share|consumption|cross border/i.test(q.name)"
# Jede Erzeugungsart der API einzeln (Transparenz). Reihenfolge = Stapel von unten nach oben.
# (API-Name, Anzeigename, Farbe, Gruppe) – Farben identisch in packages/strommix_kennzahlen.yaml
CATS = [
    ('Hydro Run-of-River', 'Laufwasser', '#4357B8', 'Erneuerbar'),
    ('Hydro water reservoir', 'Speicherwasser', '#8C9BE6', 'Erneuerbar'),
    ('Geothermal', 'Geothermie', '#B5653B', 'Erneuerbar'),
    ('Biomass', 'Biomasse', '#5E9E5B', 'Erneuerbar'),
    ('Wind offshore', 'Wind offshore', '#1F5F99', 'Erneuerbar'),
    ('Wind onshore', 'Wind onshore', '#7DB3E0', 'Erneuerbar'),
    ('Solar', 'Solar', '#F2C14E', 'Erneuerbar'),
    ('Fossil brown coal / lignite', 'Braunkohle', '#8B6B4E', 'Fossil'),
    ('Fossil hard coal', 'Steinkohle', '#4B4F55', 'Fossil'),
    ('Fossil coal-derived gas', 'Kohlegas', '#7A6A8C', 'Fossil'),
    ('Fossil oil', 'Öl', '#A33B3B', 'Fossil'),
    ('Fossil gas', 'Erdgas', '#E39A5B', 'Fossil'),
    ('Hydro pumped storage', 'Pumpspeicher', '#2CA6A4', 'Sonstige'),
    ('Waste', 'Müll', '#8A8F96', 'Sonstige'),
    ('Others', 'Andere', '#C4C7CC', 'Sonstige'),
]
layers = [(de, [api], col) for api, de, col, grp in CATS]
LAYERS = json.dumps([l[1] for l in layers])
NAMED = json.dumps([k for l in layers for k in l[1]])

# Stundenmittel: aus 15-min-Werten werden Stundenwerte (4x weniger Punkte -> schnelleres Zeichnen)
HOURLY = "const hourly = (pts) => { const m = new Map(); pts.forEach(([t, v]) => { if (v === null) return; const k = Math.floor(t / 3600000) * 3600000; const e = m.get(k) || [0, 0]; e[0] += v; e[1] += 1; m.set(k, e); }); return [...m].map(([k, e]) => [k, e[0] / e[1]]); };"

def gen_layer(K):
    return L(f"""
        // kumulierte Summe der Schichten 0..{K} von unten (Flächen wirken gestapelt), Stundenmittel
        {HOURLY}
        const a = entity.attributes, LAYERS = {LAYERS}, K = {K};
        const gen = a.production_types.filter(q => {FILTER});
        const named = LAYERS.slice(0, K + 1).flat();
        const use = named.includes('*') ? gen : gen.filter(q => named.includes(q.name));
        const from = Date.now() / 1000 - 37 * 3600;
        return hourly(a.unix_seconds.map((t, i) => [t * 1000, t < from || gen.every(q => q.data[i] === null) ? null : use.reduce((s, q) => s + Math.max(0, q.data[i] ?? 0), 0) / 1000]));
    """)

LOAD = L(f"""
    {HOURLY}
    const a = entity.attributes, p = a.production_types.find(q => q.name === 'Load');
    if (!p) return [];
    const from = Date.now() / 1000 - 37 * 3600;
    return hourly(a.unix_seconds.map((t, i) => [t * 1000, t < from || p.data[i] === null ? null : p.data[i] / 1000]));
""")

TOOLTIP = L("""
    EVAL:function(val, { seriesIndex, dataPointIndex, w }) {
      const s = w.globals.series;
      if (val === null || val === undefined) return '';
      if (seriesIndex === 0) return val.toFixed(1).replace('.', ',') + ' GW';
      const below = seriesIndex < s.length - 1 ? s[seriesIndex + 1][dataPointIndex] : 0;
      return (val - below).toFixed(1).replace('.', ',') + ' GW';
    }
""")

def donut_gen(keys):
    if keys == ["*"]:
        sel = f"gen.filter(q => !{NAMED}.includes(q.name))"
    else:
        sel = f"gen.filter(q => {json.dumps(keys)}.includes(q.name))"
    return L(f"""
        const a = entity.attributes;
        const gen = a.production_types.filter(q => {FILTER});
        for (let i = a.unix_seconds.length - 1; i >= 0; i--) {{
          if (gen.some(q => q.data[i] !== null)) return [[a.unix_seconds[i] * 1000, {sel}.reduce((s, q) => s + Math.max(0, q.data[i] ?? 0), 0) / 1000]];
        }}
        return [];
    """)

def lcoe_gen(key):
    return L(f"""
        {HOURLY}
        const par = hass.states['sensor.lcoe_parameter'];
        if (!par || !par.attributes.{key}) return [];
        const L = par.attributes.{key}, a = entity.attributes;
        return hourly(a.unix_seconds.map((t, i) => {{
          let w = 0, s = 0;
          a.production_types.forEach(p => {{ const c = L[p.name], v = p.data[i]; if (c !== undefined && v !== null && v > 0) {{ w += v * c; s += v; }} }});
          return [t * 1000, s > 0 ? w / s : null];
        }}));
    """)

def price_gen(future):
    cond = "d[0] >= now - 900" if future else "d[0] <= now + 900"
    return L(f"""
        const a = entity.attributes, now = Date.now() / 1000;
        return a.unix_seconds.map((t, i) => [t, a.price[i]]).filter(d => d[1] !== null && {cond}).map(d => [d[0] * 1000, d[1] / 10]);
    """)

D = "state_attr('sensor.lcoe_mix_aktuell', 'details')"
F = "| replace('.', ',')"
full = {"columns": "full"}

kpis = [
    {"type": "markdown", "content": L(f"""
        {{% set d = {D} %}}
        Stromgestehungskosten des Mixes
        {{% if d is mapping and d.lcoe_mix is not none %}}
        # {{{{ '%.1f' | format(d.lcoe_mix) {F} }}}} <small>ct/kWh</small>
        <small>Spanne {{{{ '%.1f' | format(d.lcoe_mix_min or 0) {F} }}}}–{{{{ '%.1f' | format(d.lcoe_mix_max or 0) {F} }}}} · Fraunhofer ISE 2024, Neuanlagen</small>
        {{% else %}}
        # – <small>ct/kWh</small>
        <small>Daten werden geladen …</small>
        {{% endif %}}
    """)},
    {"type": "markdown", "content": L(f"""
        Börsenpreis Day-Ahead
        {{% if has_value('sensor.boersenpreis_aktuell') and states('sensor.boersenpreis_aktuell') | float(0) != 0 %}}
        # {{{{ '%.1f' | format(states('sensor.boersenpreis_aktuell') | float(0)) {F} }}}} <small>ct/kWh</small>
        <small>laufende Viertelstunde ab {{{{ (now().timestamp() // 900 * 900) | timestamp_custom('%H:%M') }}}} Uhr</small>
        {{% else %}}
        # – <small>ct/kWh</small>
        <small>Daten werden geladen …</small>
        {{% endif %}}
    """)},
    {"type": "markdown", "content": L(f"""
        {{% set d = {D} %}}
        Börsenpreis − LCOE
        {{% if d is mapping and d.lcoe_mix is not none and states('sensor.boersenpreis_aktuell') | float(0) != 0 %}}
        {{% set x = states('sensor.boersenpreis_aktuell') | float(0) - d.lcoe_mix %}}
        # {{{{ ('+' if x > 0 else '') ~ ('%.1f' | format(x) {F}) }}}} <small>ct/kWh</small>
        {{% if x >= 0 %}}<font color="#0F7B5A">**Markt über Vollkosten**</font>{{% else %}}<font color="#B4452B">**Markt unter Vollkosten**</font>{{% endif %}}
        <small>Vergleich mit Vollkosten eines Neubaus mit diesem Mix</small>
        {{% else %}}
        # – <small>ct/kWh</small>
        <small>Daten werden geladen …</small>
        {{% endif %}}
    """)},
    {"type": "markdown", "content": L(f"""
        {{% set d = {D} %}}
        Anteil Erneuerbare
        {{% if d is mapping %}}
        # {{{{ '%.0f' | format(d.ee_anteil or 0) }}}} <small>%</small>
        <small>{{{{ '%.1f' | format(d.ee_anteil or 0) {F} }}}} % erneuerbar · {{{{ '%.1f' | format(d.fossil_anteil or 0) {F} }}}} % fossil · {{{{ '%.1f' | format(d.sonstige_anteil or 0) {F} }}}} % sonstige<br>Prüfwert Energy-Charts: {{{{ ('%.1f' | format(d.ee_anteil_api) {F}) ~ ' %' if d.ee_anteil_api is not none else '–' }}}} · Stand {{{{ d.stand }}}}</small>
        {{% else %}}
        # – <small>%</small>
        <small>Daten werden geladen …</small>
        {{% endif %}}
    """)},
]

gen_series = [{"entity": "sensor.energy_charts_public_power", "name": "Last", "type": "line",
               "color": "#1B1F24", "stroke_width": 2, "data_generator": LOAD}]
for K in reversed(range(len(layers))):
    n, _, c = layers[K]
    gen_series.append({"entity": "sensor.energy_charts_public_power", "name": n, "color": c, "data_generator": gen_layer(K)})

def _legend():
    parts = []
    for grp in ("Erneuerbar", "Fossil", "Sonstige"):
        items = "  ".join(f'<font color="{col}">■</font> {de}' for api, de, col, g in CATS if g == grp)
        parts.append(f"**{grp}** {items}")
    return "  ·  ".join(parts) + "  ·  **—** Last\n"
gen_legend = _legend()

donut_series = [{"entity": "sensor.energy_charts_public_power", "name": n, "color": c, "data_generator": donut_gen(k)} for n, k, c in layers]

donut_legend = L(f"""
    {{% set d = {D} %}}
    {{% if d is mapping %}}
    {{% for g, anteil in [('Erneuerbar', d.ee_anteil), ('Fossil', d.fossil_anteil), ('Sonstige', d.sonstige_anteil)] %}}
    | **{{{{ g }}}}** | **{{{{ '%.1f' | format(anteil) {F} }}}} %** |
    |:--|--:|
    {{% for q in d.quellen if q.gruppe == g -%}}
    | <font color="{{{{ q.farbe }}}}">■</font> {{{{ q.name }}}} | {{{{ '%.1f' | format(q.anteil) {F} }}}} % |
    {{% endfor %}}

    {{% endfor %}}
    {{% else %}}Daten werden geladen …{{% endif %}}
""")

kosten = L(f"""
    {{% set d = {D} %}}
    {{% if d is mapping %}}
    <small>Alle Erzeugungsarten der API. Beitrag = Leistung ÷ Summe der Leistungen mit LCOE-Wert × LCOE (Ansatz). Fehlende Werte in parameter/lcoe.csv ergänzen. Stand {{{{ d.stand }}}}</small>

    {{% set mit = d.quellen | selectattr('lcoe', 'ne', none) | sort(attribute='beitrag', reverse=true) | list %}}
    {{% set ohne = d.quellen | selectattr('lcoe', 'eq', none) | sort(attribute='mw', reverse=true) | list %}}
    | Quelle | Leistung | Anteil | LCOE Min | LCOE Ansatz | LCOE Max | Beitrag |
    |:--|--:|--:|--:|--:|--:|--:|
    {{% for q in mit + ohne -%}}
    | <font color="{{{{ q.farbe }}}}">■</font> {{{{ q.name }}}} | {{{{ '%.1f' | format(q.mw / 1000) {F} }}}} GW | {{{{ '%.1f' | format(q.anteil) {F} }}}} % | {{{{ (q.lcoe_min | string {F}) if q.lcoe_min is not none else '–' }}}} | {{{{ ('**' ~ (q.lcoe | string {F}) ~ '**') if q.lcoe is not none else '*fehlt*' }}}} | {{{{ (q.lcoe_max | string {F}) if q.lcoe_max is not none else '–' }}}} | {{{{ ('%.2f' | format(q.beitrag) {F}) if q.beitrag is not none else '–' }}}} |
    {{% endfor -%}}
    | **LCOE Strommix** | {{{{ '%.1f' | format(d.gesamt_gw) {F} }}}} GW | 100 % | {{{{ '%.2f' | format(d.lcoe_mix_min or 0) {F} }}}} | **{{{{ '%.2f' | format(d.lcoe_mix or 0) {F} }}}}** | {{{{ '%.2f' | format(d.lcoe_mix_max or 0) {F} }}}} | **{{{{ '%.2f' | format(d.lcoe_mix or 0) {F} }}}}**<br><small>Min {{{{ '%.2f' | format(d.lcoe_mix_min or 0) {F} }}}} · Max {{{{ '%.2f' | format(d.lcoe_mix_max or 0) {F} }}}}</small> |

    <small>Alle Kosten in ct/kWh. Quellen mit *fehlt* gehen noch nicht in den LCOE Strommix ein ({{{{ '%.1f' | format(d.ohne_lcoe_anteil) {F} }}}} % der Erzeugung). LCOE Min/Max des Mixes: gleiche Gewichtung mit den Min- bzw. Max-Werten.</small>
    {{% else %}}Daten werden geladen …{{% endif %}}
""")

price_legend = L("""
    <font color="#6A4C93">**—**</font> Day-Ahead-Börsenpreis  <font color="#6A4C93">**- -**</font> Preis morgen  <font color="#2E8B57">**—**</font> LCOE Mix (Ansatz)  <font color="#9CCFB0">■</font> LCOE Min–Max

    Über dem grünen Band decken die Markterlöse die Vollkosten neuer Anlagen für diesen Mix, darunter nicht. Der Börsenpreis folgt den Grenzkosten (Merit-Order), die LCOE sind Vollkosten von Neuanlagen – kein direkter Kostenvergleich.

    <small>Daten: Energy-Charts (Fraunhofer ISE), CC BY 4.0 · LCOE: Fraunhofer ISE, Stromgestehungskosten Erneuerbare Energien, Juli 2024 · Werte in parameter/lcoe.csv</small>
""")

pp = "sensor.energy_charts_public_power"
dash = {"title": "Strommix", "views": [{
    "title": "Strommix", "path": "strommix", "icon": "mdi:transmission-tower",
    "type": "sections", "max_columns": 2,
    "sections": [
        {"type": "grid", "column_span": 2, "cards": [
            {"type": "heading", "heading": "Strommix Deutschland", "heading_style": "title", "grid_options": full},
            {"type": "grid", "columns": 4, "square": False, "grid_options": full, "cards": kpis}]},
        {"type": "grid", "column_span": 2, "cards": [
            {"type": "custom:apexcharts-card", "grid_options": full,
             "header": {"show": True, "title": "Erzeugung nach Quelle – letzte 36 Stunden (GW)", "show_states": False},
             "graph_span": "36h", "update_interval": "15min",
             "yaxis": [{"min": 0, "decimals": 0}],
             "apex_config": {"chart": {"height": 340, "animations": {"enabled": False}}, "legend": {"show": False}, "fill": {"type": "solid"},
                             "tooltip": {"shared": True, "y": {"formatter": TOOLTIP}}},
             "all_series_config": {"type": "area", "opacity": 1, "stroke_width": 0, "extend_to": False, "float_precision": 1},
             "series": gen_series},
            {"type": "markdown", "grid_options": full, "content": Lit(gen_legend)}]},
        {"type": "grid", "column_span": 1, "cards": [
            {"type": "custom:apexcharts-card", "grid_options": full, "chart_type": "donut",
             "header": {"show": True, "title": "Strommix jetzt", "show_states": False},
             "update_interval": "15min",
             "apex_config": {"chart": {"height": 300, "animations": {"enabled": False}}, "legend": {"show": False}, "dataLabels": {"enabled": False},
                             "plotOptions": {"pie": {"donut": {"size": "62%", "labels": {"show": True, "total": {
                                 "show": True, "label": "GW Erzeugung",
                                 "formatter": Lit("EVAL:function(w) { return w.globals.seriesTotals.reduce((a, b) => a + b, 0).toFixed(1).replace('.', ','); }\n")}}}}}},
             "all_series_config": {"unit": "GW", "float_precision": 1},
             "series": donut_series},
            {"type": "markdown", "grid_options": full, "content": donut_legend}]},
        {"type": "grid", "column_span": 2, "cards": [
            {"type": "markdown", "grid_options": full, "title": "Was kostet der aktuelle Mix? – Stromgestehungskosten je Erzeugungsart", "content": kosten}]},
        {"type": "grid", "column_span": 2, "cards": [
            {"type": "custom:apexcharts-card", "grid_options": full,
             "header": {"show": True, "title": "Börsenpreis vs. Stromgestehungskosten – gestern bis morgen (ct/kWh)", "show_states": False},
             "graph_span": "3d", "span": {"end": "day", "offset": "+1d"},
             "now": {"show": True, "label": "jetzt"}, "update_interval": "15min",
             "yaxis": [{"min": 0, "decimals": 0}],
             "apex_config": {"chart": {"height": 320, "animations": {"enabled": False}}, "legend": {"show": False}, "fill": {"type": "solid"}, "tooltip": {"shared": True}},
             "all_series_config": {"extend_to": False, "unit": "ct/kWh", "float_precision": 1},
             "series": [
                 {"entity": pp, "name": "LCOE Max", "type": "area", "color": "#D3EBDD", "opacity": 1, "stroke_width": 0, "data_generator": lcoe_gen("lcoe_max")},
                 {"entity": pp, "name": "LCOE Min", "type": "area", "color": "#FFFFFF", "opacity": 1, "stroke_width": 0, "data_generator": lcoe_gen("lcoe_min")},
                 {"entity": pp, "name": "LCOE Mix (Ansatz)", "type": "line", "color": "#2E8B57", "stroke_width": 3, "data_generator": lcoe_gen("lcoe")},
                 {"entity": "sensor.energy_charts_day_ahead", "name": "Börsenpreis", "type": "line", "color": "#6A4C93", "stroke_width": 2, "data_generator": price_gen(False)},
                 {"entity": "sensor.energy_charts_day_ahead", "name": "Börsenpreis morgen", "type": "line", "color": "#6A4C93", "stroke_width": 2, "stroke_dash": 5, "data_generator": price_gen(True)},
             ]},
            {"type": "markdown", "grid_options": full, "content": price_legend}]},
    ]}]}

HEAD = """# Dashboard "Strommix" (YAML-Modus) – Umsetzung des Mockups vom 01.12.2026
# ERZEUGT von tools/build_dashboard.py – Änderungen bitte dort vornehmen und neu erzeugen:
#   python3 tools/build_dashboard.py
#
# Aufbau (Sections-Ansicht, 2 Spalten):
#   1. KPI-Kacheln: LCOE des Mixes, Börsenpreis, Differenz, Anteil Erneuerbare
#   2. Erzeugung nach Quelle, letzte 36 h (GW), Last als Linie
#   3. links: Strommix jetzt (Donut) + gruppierte Legende | rechts: "Was kostet der aktuelle Mix?"
#   4. Börsenpreis vs. Stromgestehungskosten, gestern bis morgen
#
# Datenquellen (homeassistant/packages/): energy_charts.yaml, day_ahead.yaml, lcoe.yaml, strommix_kennzahlen.yaml
# Voraussetzung: apexcharts-card (Marketplace)
#
# Technische Hinweise:
#   - Jede der 15 Erzeugungsarten der API wird einzeln dargestellt (keine Sammelkategorien).
#   - Erzeugung: apexcharts-card stapelt Flächen mit data_generator nicht. Jede Reihe liefert daher die
#     kumulierte Summe bis zu ihrer Schicht; gezeichnet wird von oben nach unten, der Tooltip rechnet
#     den Einzelwert zurück (Wert minus Schicht darunter).
#   - Performance: Erzeugung und LCOE als Stundenmittel, Animationen aus (schwache Hardware/VM).
#   - LCOE-Band: Maximum als hellgrüne Fläche, Minimum als Fläche in Kartenfarbe darüber.
#     Im dunklen Theme die Farbe von "LCOE Min" auf die Kartenfarbe des Themes ändern.

"""
out = sys.argv[1] if len(sys.argv) > 1 else "homeassistant/dashboards/strommix.yaml"
open(out, "w").write(HEAD + yaml.dump(dash, Dumper=yaml.SafeDumper, allow_unicode=True, sort_keys=False, width=4000))
print("geschrieben:", out)
