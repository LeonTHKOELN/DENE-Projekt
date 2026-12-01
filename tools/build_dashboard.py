"""Erzeugt homeassistant/dashboards/strommix.yaml aus Python-Daten (vermeidet YAML-Einrückungsfehler)."""
import json, textwrap, yaml, sys

class Lit(str): pass
def lit_rep(d, v): return d.represent_scalar('tag:yaml.org,2002:str', v, style='|')
yaml.add_representer(Lit, lit_rep, Dumper=yaml.SafeDumper)
L = lambda s: Lit(textwrap.dedent(s).strip('\n') + '\n')

FILTER = "!/load|share|consumption|cross border/i.test(q.name)"
layers = [("Wasserkraft", ["Hydro Run-of-River", "Hydro water reservoir"], "#4357B8"),
          ("Biomasse", ["Biomass"], "#5E9E5B"),
          ("Wind offshore", ["Wind offshore"], "#1F5F99"),
          ("Wind onshore", ["Wind onshore"], "#7DB3E0"),
          ("Solar", ["Solar", "Geothermal"], "#F2C14E"),
          ("Braunkohle", ["Fossil brown coal / lignite"], "#8B6B4E"),
          ("Steinkohle", ["Fossil hard coal"], "#4B4F55"),
          ("Erdgas", ["Fossil gas"], "#E39A5B"),
          ("Sonstige", ["*"], "#B9BCC2")]
LAYERS = json.dumps([l[1] for l in layers])
NAMED = json.dumps([k for l in layers[:-1] for k in l[1]])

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
        <small><font color="#5E9E5B">■</font> {{{{ '%.1f' | format(d.ee_anteil or 0) {F} }}}} % erneuerbar · <font color="#8B6B4E">■</font> {{{{ '%.1f' | format(d.fossil_anteil or 0) {F} }}}} % fossil · Stand {{{{ d.stand }}}}</small>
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

gen_legend = ('**Erneuerbar** <font color="#4357B8">■</font> Wasserkraft  <font color="#5E9E5B">■</font> Biomasse  '
              '<font color="#1F5F99">■</font> Wind offshore  <font color="#7DB3E0">■</font> Wind onshore  <font color="#F2C14E">■</font> Solar  ·  '
              '**Fossil** <font color="#8B6B4E">■</font> Braunkohle  <font color="#4B4F55">■</font> Steinkohle  <font color="#E39A5B">■</font> Erdgas  ·  '
              '<font color="#B9BCC2">■</font> Sonstige  ·  **—** Last\n')

donut_series = [{"entity": "sensor.energy_charts_public_power", "name": n, "color": c, "data_generator": donut_gen(k)} for n, k, c in layers]

donut_legend = L(f"""
    {{% set d = {D} %}}
    {{% if d is mapping %}}
    {{% for g, anteil in [('Erneuerbar', d.ee_anteil), ('Fossil', d.fossil_anteil), ('Sonstige', d.sonstige_anteil)] %}}
    | **{{{{ g }}}}** | **{{{{ '%.1f' | format(anteil) {F} }}}} %** |
    |:--|--:|
    {{% for q in d.quellen if q.gruppe == g and q.mw > 0 -%}}
    | <font color="{{{{ q.farbe }}}}">■</font> {{{{ q.name }}}} | {{{{ '%.1f' | format(q.anteil) {F} }}}} % |
    {{% endfor %}}

    {{% endfor %}}
    {{% else %}}Daten werden geladen …{{% endif %}}
""")

kosten = L(f"""
    {{% set d = {D} %}}
    {{% if d is mapping %}}
    <small>Beitrag jeder Quelle zu den Stromgestehungskosten in ct/kWh = Gewicht × LCOE · Stand {{{{ d.stand }}}}</small>

    {{% set qs = d.quellen | selectattr('beitrag', 'ne', none) | sort(attribute='beitrag', reverse=true) | list %}}
    {{% set mx = (qs | map(attribute='beitrag') | max) if qs else 1 %}}
    | Quelle | Beitrag | ct/kWh |
    |:--|:--|--:|
    {{% for q in qs -%}}
    | <font color="{{{{ q.farbe }}}}">■</font> **{{{{ q.name }}}}**<br><small>{{{{ '%.1f' | format(q.mw / 1000) {F} }}}} GW · {{{{ '%.1f' | format(q.anteil) {F} }}}} % · LCOE {{{{ q.lcoe | string {F} }}}} ({{{{ q.lcoe_min | string {F} }}}}–{{{{ q.lcoe_max | string {F} }}}})</small> | <font color="{{{{ q.farbe }}}}">{{{{ '█' * ((q.beitrag / (mx or 1) * 14) | round(0) | int) }}}}</font> | {{{{ '%.2f' | format(q.beitrag) {F} }}}} |
    {{% endfor -%}}
    | **LCOE Strommix** | | **{{{{ '%.2f' | format(d.lcoe_mix or 0) {F} }}}}** |

    <small>Ohne LCOE-Wert und nicht gewichtet: {{{{ d.quellen | selectattr('beitrag', 'eq', none) | selectattr('mw', 'gt', 0) | map(attribute='name') | join(', ') }}}} ({{{{ '%.1f' | format(d.ohne_lcoe_anteil) {F} }}}} % der Erzeugung). Werte änderbar in parameter/lcoe.csv.</small>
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
        {"type": "grid", "column_span": 1, "cards": [
            {"type": "markdown", "grid_options": full, "title": "Was kostet der aktuelle Mix?", "content": kosten}]},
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
