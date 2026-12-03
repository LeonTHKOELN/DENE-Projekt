"""Erzeugt homeassistant/dashboards/strommix.yaml aus Python-Daten (vermeidet YAML-Einrückungsfehler)."""
import json, textwrap, yaml, sys

class Lit(str): pass
def lit_rep(d, v): return d.represent_scalar('tag:yaml.org,2002:str', v, style='|')
yaml.add_representer(Lit, lit_rep, Dumper=yaml.SafeDumper)
L = lambda s: Lit(textwrap.dedent(s).strip('\n') + '\n')

FILTER = "!/load|share|consumption|cross border/i.test(q.name)"
# Erzeugungsarten (Name, Farbe, Gruppe, Reihenfolge) kommen aus src/dene/kategorien.py – einzige Stelle dafür
from pathlib import Path as _P
sys.path.insert(0, str(_P(__file__).resolve().parents[1] / "src"))
from dene.kategorien import KATEGORIEN
CATS = [(k.key, k.name, k.farbe, k.gruppe) for k in KATEGORIEN]
layers = [(de, [api], col) for api, de, col, grp in CATS]
LAYERS = json.dumps([l[1] for l in layers])
NAMED = json.dumps([k for l in layers for k in l[1]])

# 15-Minuten-Auflösung wie bei Energy-Charts (keine Mittelung)
SPAN = {"start": "day", "offset": "-4d"}   # gemeinsame Zeitachse für Erzeugung und Preis: vor 4 Tagen 0:00 …
GRAPH_SPAN = "6d"                          # … bis morgen 24:00 (5 Tage + Day-Ahead morgen)


# Gemeinsames Zeitraster für Ist-Werte UND Prognose: alle Reihen des Erzeugungs-Charts liefern Werte
# auf exakt denselben Zeitpunkten (fehlende = null). Nur so passen Tooltip und Flächen zusammen.
GRID = ("const P = (hass.states['sensor.dene_prognose'] || {}).attributes || {}; "
        "const KEY = {solar: 'solar', wind_onshore: 'wind_onshore', wind_offshore: 'wind_offshore', load: 'last'}; "
        "const fcAttr = (k) => { const f = P[KEY[k]]; return f && f.unix_seconds && f.mw ? f : null; }; "
        "const fcVal = (k, t) => { const f = fcAttr(k); if (!f) return null; const i = f.unix_seconds.indexOf(t); return i < 0 ? null : f.mw[i]; }; "
        "const makeGrid = (a) => { const gen = a.production_types.filter(q => " + FILTER + "); let last = -1; "
        "gen.forEach(q => q.data.forEach((v, i) => { if (v !== null && i > last) last = i; })); "
        "const ts = a.unix_seconds.slice(0, last + 1); const lastT = ts.length ? ts[ts.length - 1] : 0; "
        "const fut = [...new Set(['solar', 'wind_onshore', 'wind_offshore', 'load'].flatMap(k => (fcAttr(k) || {}).unix_seconds || []))].filter(t => t > lastT).sort((x, y) => x - y); "
        "return { ts, fut, last, gen }; };")

def gen_layer(K):
    return L(f"""
        // Ist-Werte: kumulierte Summe der Schichten 0..{K} von unten (Flächen wirken gestapelt), 15-min-Werte
        {GRID}
        const a = entity.attributes, LAYERS = {LAYERS}, K = {K};
        const g = makeGrid(a);
        const named = LAYERS.slice(0, K + 1).flat();
        const use = g.gen.filter(q => named.includes(q.name));
        const past = g.ts.map((t, i) => [t * 1000, use.reduce((s, q) => s + Math.max(0, q.data[i] ?? 0), 0) / 1000]);
        return past.concat(g.fut.map(t => [t * 1000, null]));
    """)

LOAD = L(f"""
        {GRID}
    const a = entity.attributes, p = a.production_types.find(q => q.name === 'Load');
    if (!p) return [];
    const g = makeGrid(a);
    return g.ts.map((t, i) => [t * 1000, p.data[i] === null ? null : p.data[i] / 1000]).concat(g.fut.map(t => [t * 1000, null]));
""")

# Prognose: nur Wind offshore, Wind onshore, Solar (kumuliert, von unten) und Last – mehr bietet die API nicht
FC_LAYERS = [("Wind offshore (Prognose)", ["wind_offshore"], "#A9BFA2"),
             ("Wind onshore (Prognose)", ["wind_offshore", "wind_onshore"], "#CFE2CA"),
             ("Solar (Prognose)", ["wind_offshore", "wind_onshore", "solar"], "#F7D47E")]

def fc_layer(keys):
    return L(f"""
        // Prognose (kumuliert: {' + '.join(keys)}), nur rechts vom letzten Ist-Wert
        {GRID}
        const a = entity.attributes, KEYS = {json.dumps(keys)};
        const g = makeGrid(a);
        const fut = g.fut.map(t => {{ const v = KEYS.map(k => fcVal(k, t)); return [t * 1000, v.every(x => x === null) ? null : v.reduce((s, x) => s + Math.max(0, x ?? 0), 0) / 1000]; }});
        return g.ts.map(t => [t * 1000, null]).concat(fut);
    """)

FC_LOAD = L(f"""
        {GRID}
    const a = entity.attributes;
    const g = makeGrid(a);
    return g.ts.map(t => [t * 1000, null]).concat(g.fut.map(t => {{ const v = fcVal('load', t); return [t * 1000, v === null ? null : v / 1000]; }}));
""")

TOOLTIP = L("""
    EVAL:function({ series, dataPointIndex, w }) {
      // Kompakter Tooltip: zwei Spalten, nur Werte > 0, damit alle Quellen in die Karte passen.
      // Flächen sind kumuliert gespeichert -> Einzelwert = Wert minus Schicht darunter (gleiche Gruppe).
      const n = w.globals.seriesNames, col = w.globals.colors, ist = (x) => x.endsWith('(Prognose)');
      const rows = [];
      n.forEach((nm, i) => {
        const v = series[i][dataPointIndex];
        if (v === null || v === undefined) return;
        let val = v;
        if (!nm.startsWith('Last')) {
          const k = i + 1;
          const below = (k < n.length && ist(n[k]) === ist(nm) && !n[k].startsWith('Last')) ? (series[k][dataPointIndex] ?? 0) : 0;
          val = v - below;
          if (Math.abs(val) < 0.05) return;
        }
        rows.push('<div style="display:flex;gap:5px;align-items:center;white-space:nowrap">'
          + '<span style="width:8px;height:8px;border-radius:50%;flex:none;background:' + col[i] + '"></span>'
          + '<span>' + nm + '</span><b style="margin-left:auto;padding-left:6px">' + val.toFixed(1).replace('.', ',') + ' GW</b></div>');
      });
      const x = w.globals.seriesX[0] ? w.globals.seriesX[0][dataPointIndex] : null;
      const kopf = x ? new Date(x).toLocaleString('de-DE', { weekday: 'short', day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' }) : '';
      return '<div style="padding:6px 8px;font-size:11px;line-height:1.4">'
        + '<div style="font-weight:600;margin-bottom:3px">' + kopf + ' Uhr</div>'
        + '<div style="display:grid;grid-template-columns:auto auto;column-gap:14px">' + rows.join('') + '</div></div>';
    }
""")


def donut_gen(keys):
    return L(f"""
        const d = entity.attributes.details;
        if (!d || !d.quellen) return [];
        const q = d.quellen.filter(x => {json.dumps(keys)}.includes(x.key));
        return [[Date.now(), q.reduce((s, x) => s + x.mw, 0) / 1000]];
    """)

def lcoe_gen(key):
    # LCOE des Mixes je Viertelstunde – berechnet in src/dene/strommix.py (lcoe_zeitreihe)
    return L(f"""
        const r = entity.attributes.lcoe;
        if (!r || !r.unix_seconds) return [];
        return r.unix_seconds.map((t, i) => [t * 1000, r.{key}[i]]).filter(d => d[1] !== null);
    """)

def price_gen(future):
    cond = "d[0] >= now - 900" if future else "d[0] <= now + 900"
    return L(f"""
        const p = entity.attributes.preis, now = Date.now() / 1000;
        if (!p || !p.unix_seconds) return [];
        return p.unix_seconds.map((t, i) => [t, p.ct_kwh[i]]).filter(d => {cond}).map(d => [d[0] * 1000, d[1]]);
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
        <small>Spanne {{{{ '%.1f' | format(d.lcoe_mix_min or 0) {F} }}}}–{{{{ '%.1f' | format(d.lcoe_mix_max or 0) {F} }}}} · Neuanlagen, Quellen siehe Excel</small>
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
        <small>{{{{ '%.1f' | format(d.ee_anteil or 0) {F} }}}} % erneuerbar · {{{{ '%.1f' | format(d.fossil_anteil or 0) {F} }}}} % fossil · {{{{ '%.1f' | format(d.sonstige_anteil or 0) {F} }}}} % sonstige<br>Prüfwert Energy-Charts: {{{{ ('%.1f' | format(d.get('ee_anteil_api')) {F}) ~ ' %' if d.get('ee_anteil_api') is not none else '–' }}}} · Stand {{{{ d.stand }}}}</small>
        {{% else %}}
        # – <small>%</small>
        <small>Daten werden geladen …</small>
        {{% endif %}}
    """)},
]

# Reihenfolge: Linien zuerst, dann Ist-Schichten von oben nach unten, dann Prognose-Schichten von oben nach unten
gen_series = [{"entity": "sensor.dene_erzeugung", "name": "Last", "type": "line",
               "color": "#1B1F24", "stroke_width": 2, "data_generator": LOAD},
              {"entity": "sensor.dene_erzeugung", "name": "Last (Prognose)", "type": "line",
               "color": "#1B1F24", "stroke_width": 2, "stroke_dash": 4, "data_generator": FC_LOAD}]
for K in reversed(range(len(layers))):
    n, _, c = layers[K]
    gen_series.append({"entity": "sensor.dene_erzeugung", "name": n, "color": c, "data_generator": gen_layer(K)})
# Residuallast (Prognose) = Last-Prognose minus Wind- und Solarprognose: der Teil, den konventionelle Kraftwerke,
# Biomasse, Speicher und Importe decken müssen. Gezeichnet als Fläche bis zur Last-Prognose; der Tooltip zieht
# die Wind-/Solarfläche darunter ab und zeigt so die Residuallast.
FC_RESID = L(f"""
    {GRID}
    const a = entity.attributes;
    const g = makeGrid(a);
    return g.ts.map(t => [t * 1000, null]).concat(g.fut.map(t => {{ const v = fcVal('load', t); return [t * 1000, v === null ? null : v / 1000]; }}));
""")
gen_series.append({"entity": "sensor.dene_erzeugung", "name": "Residuallast (Prognose)", "color": "#C8CCD2", "opacity": 0.6, "data_generator": FC_RESID})
for n, keys, c in reversed(FC_LAYERS):
    gen_series.append({"entity": "sensor.dene_erzeugung", "name": n, "color": c, "opacity": 0.45, "data_generator": fc_layer(keys)})

# Pumpspeicher-Verbrauch: Strom, den Pumpspeicher zum Hochpumpen aus dem Netz beziehen. Wie bei Energy-Charts
# als negative Fläche unter der Nulllinie. Kein Teil der Erzeugung -> nicht in Anteilen und LCOE (src/dene/kategorien.py).
PUMP_COLOR = "#4B5DAD"
PUMP_USE = L(f"""
    {GRID}
    const a = entity.attributes;
    const p = a.production_types.find(q => /pumped/i.test(q.name) && /consumption/i.test(q.name));
    if (!p) return [];
    const g = makeGrid(a);
    return g.ts.map((t, i) => [t * 1000, p.data[i] === null ? null : -Math.abs(p.data[i]) / 1000]).concat(g.fut.map(t => [t * 1000, null]));
""")
gen_series.append({"entity": "sensor.dene_erzeugung", "name": "Pumpspeicher Verbrauch", "color": PUMP_COLOR, "data_generator": PUMP_USE})

def _legend():
    parts = []
    for grp in ("Erneuerbar", "Fossil", "Sonstige"):
        items = "  ".join(f'<font color="{col}">■</font> {de}' for api, de, col, g in CATS if g == grp)
        parts.append(f"**{grp}** {items}")
    return "  ·  ".join(parts) + "  ·  **—** Last  ·  <font color=\"" + PUMP_COLOR + "\">■</font> Pumpspeicher Verbrauch (negativ)\n\n<small>Rechts vom letzten Ist-Wert: **helle Flächen** = Prognose für Wind offshore, Wind onshore und Solar, **grau** = Residuallast (Last-Prognose minus Wind und Solar) – diesen Teil müssen Gas, Kohle, Biomasse, Speicher und Importe decken; für sie liefert Energy-Charts keine Prognose. **Gestrichelt** = Last-Prognose.</small>\n"
gen_legend = _legend()

donut_series = [{"entity": "sensor.lcoe_mix_aktuell", "name": n, "color": c, "data_generator": donut_gen(k)} for n, k, c in layers]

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
    <small>LCOE Min/Ansatz/Max und Beitrag in ct/kWh · Beitrag = Gewicht × LCOE (Ansatz) · Stand {{{{ d.stand }}}}</small>

    {{% set mit = d.quellen | selectattr('beitrag', 'ne', none) | sort(attribute='beitrag', reverse=true) | list %}}
    {{% set ohne = d.quellen | selectattr('beitrag', 'eq', none) | list %}}
    | Quelle | Min | Ansatz | Max | Beitrag |
    |:--|--:|--:|--:|--:|
    {{% for q in mit + ohne -%}}
    | <font color="{{{{ q.farbe }}}}">■</font> {{{{ q.name }}}} | {{{{ (q.lcoe_min | string {F}) if q.lcoe_min is not none else '–' }}}} | {{{{ ('**' ~ (q.lcoe | string {F}) ~ '**') if q.lcoe is not none else '*fehlt*' }}}} | {{{{ (q.lcoe_max | string {F}) if q.lcoe_max is not none else '–' }}}} | {{{{ ('%.2f' | format(q.beitrag) {F}) if q.beitrag is not none else ('*nicht im Mix*' if q.lcoe is not none else '–') }}}} |
    {{% endfor -%}}
    | **LCOE Strommix** | {{{{ '%.2f' | format(d.lcoe_mix_min or 0) {F} }}}} | **{{{{ '%.2f' | format(d.lcoe_mix or 0) {F} }}}}** | {{{{ '%.2f' | format(d.lcoe_mix_max or 0) {F} }}}} | **{{{{ '%.2f' | format(d.lcoe_mix or 0) {F} }}}}**<br><small>Min {{{{ '%.2f' | format(d.lcoe_mix_min or 0) {F} }}}} · Max {{{{ '%.2f' | format(d.lcoe_mix_max or 0) {F} }}}}</small> |

    <small>Werte pflegen in excel/Daten-Logbuch.xlsx, Blatt LCOE_EnergyCharts. Quellen mit *fehlt* oder *nicht im Mix* gehen nicht in den LCOE Strommix ein ({{{{ '%.1f' | format(d.ohne_lcoe_anteil) {F} }}}} % der Erzeugung). LCOE Min/Max des Mixes: gleiche Gewichtung mit den Min- bzw. Max-Werten.</small>
    {{% else %}}Daten werden geladen …{{% endif %}}
""")

price_legend = L("""
    <font color="#6A4C93">**—**</font> Day-Ahead-Börsenpreis  <font color="#6A4C93">**- -**</font> Preis morgen  <font color="#2E8B57">**—**</font> LCOE Mix (Ansatz)  <font color="#9CCFB0">■</font> LCOE Min–Max

    Über dem grünen Band decken die Markterlöse die Vollkosten neuer Anlagen für diesen Mix, darunter nicht. Der Börsenpreis folgt den Grenzkosten (Merit-Order), die LCOE sind Vollkosten von Neuanlagen – kein direkter Kostenvergleich.

    <small>Daten: Energy-Charts (Fraunhofer ISE), CC BY 4.0 · LCOE: Kost et al. (2024), Fraunhofer ISE, u. a. – Quellen je Erzeugungsart in excel/Daten-Logbuch.xlsx</small>
""")

pp = "sensor.dene_preis"
_dash_tmp = {"title": "Strommix", "views": [{
    "title": "Strommix", "path": "strommix", "icon": "mdi:transmission-tower",
    "type": "sections", "max_columns": 2,
    "sections": [
        {"type": "grid", "column_span": 2, "cards": [
            {"type": "heading", "heading": "Strommix Deutschland", "heading_style": "title", "grid_options": full},
            {"type": "grid", "columns": 4, "square": False, "grid_options": full, "cards": kpis}]},
        {"type": "grid", "column_span": 2, "cards": [
            {"type": "custom:apexcharts-card", "grid_options": full,
             "header": {"show": True, "title": "Erzeugung nach Quelle – letzte 5 Tage (GW)", "show_states": False},
             "graph_span": GRAPH_SPAN, "span": SPAN, "now": {"show": True, "label": "jetzt"}, "update_interval": "15min",
             "yaxis": [{"decimals": 0}],
             "apex_config": {"chart": {"height": 340, "animations": {"enabled": False}}, "legend": {"show": False}, "fill": {"type": "solid"},
                             "tooltip": {"shared": True, "custom": TOOLTIP}},
             "all_series_config": {"type": "area", "opacity": 1, "stroke_width": 0, "extend_to": False, "float_precision": 1},
             "series": gen_series},
            {"type": "markdown", "grid_options": full, "content": Lit(gen_legend)}]},
        {"type": "grid", "column_span": 2, "cards": [
            {"type": "custom:apexcharts-card", "grid_options": full,
             "header": {"show": True, "title": "Börsenpreis vs. Stromgestehungskosten – letzte 5 Tage + morgen (ct/kWh)", "show_states": False},
             "graph_span": GRAPH_SPAN, "span": SPAN,
             "now": {"show": True, "label": "jetzt"}, "update_interval": "15min",
             "yaxis": [{"min": 0, "decimals": 0}],
             "apex_config": {"chart": {"height": 340, "animations": {"enabled": False}}, "legend": {"show": False}, "fill": {"type": "solid"}, "tooltip": {"shared": True}},
             "all_series_config": {"extend_to": False, "unit": "ct/kWh", "float_precision": 1},
             "series": [
                 {"entity": pp, "name": "LCOE Max", "type": "area", "color": "#D3EBDD", "opacity": 1, "stroke_width": 0, "data_generator": lcoe_gen("lcoe_max")},
                 {"entity": pp, "name": "LCOE Min", "type": "area", "color": "#FFFFFF", "opacity": 1, "stroke_width": 0, "data_generator": lcoe_gen("lcoe_min")},
                 {"entity": pp, "name": "LCOE Mix (Ansatz)", "type": "line", "color": "#2E8B57", "stroke_width": 3, "data_generator": lcoe_gen("lcoe")},
                 {"entity": "sensor.dene_preis", "name": "Börsenpreis", "type": "line", "color": "#6A4C93", "stroke_width": 2, "data_generator": price_gen(False)},
                 {"entity": "sensor.dene_preis", "name": "Börsenpreis morgen", "type": "line", "color": "#6A4C93", "stroke_width": 2, "stroke_dash": 5, "data_generator": price_gen(True)},
             ]},
            {"type": "markdown", "grid_options": full, "content": price_legend}]},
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
    ]}]}

# Anordnung: Erzeugungs-Chart und Preis-Chart direkt untereinander (gleiche Zeitachse), Legenden darunter
_secs = _dash_tmp["views"][0]["sections"]
def _find(text):
    return next(x for x in _secs if text in str(x["cards"][0].get("header", {}).get("title", "")) or text in str(x["cards"][0].get("title", "")) or text in str(x["cards"][0].get("heading", "")))
_kpi, _gen, _preis = _find("Strommix Deutschland"), _find("Erzeugung nach Quelle"), _find("Börsenpreis vs.")
_mix, _kosten = _find("Strommix jetzt"), _find("Was kostet")
_gen_chart, _gen_legend = _gen["cards"]
_preis_chart, _preis_legend = _preis["cards"]
_charts = {"type": "grid", "column_span": 2, "cards": [_gen_chart, _preis_chart, _gen_legend, _preis_legend]}
_dash_tmp["views"][0]["sections"] = [_kpi, _charts, _mix, _kosten]
dash = _dash_tmp

HEAD = """# Dashboard "Strommix" (YAML-Modus) – Umsetzung des Mockups vom 01.12.2026
# ERZEUGT von tools/dashboard_strommix.py – Änderungen bitte dort vornehmen und neu erzeugen:
#   python3 tools/dashboard_strommix.py
#
# Aufbau (Sections-Ansicht, 2 Spalten):
#   1. KPI-Kacheln: LCOE des Mixes, Börsenpreis, Differenz, Anteil Erneuerbare
#   2. Erzeugung nach Quelle und direkt darunter Börsenpreis vs. LCOE (gleiche Zeitachse), danach Legenden (zusammengesetzt aus zwei Sensoren)
#   3. Börsenpreis vs. Stromgestehungskosten – direkt unter der Erzeugung, gleiche Zeitachse (vor 4 Tagen bis morgen)
#   4. links: Strommix jetzt (Donut) + gruppierte Legende | rechts: "Was kostet der aktuelle Mix?"
#
# Datenquellen (homeassistant/packages/dene.yaml): sensor.dene_erzeugung, sensor.dene_preis, sensor.dene_prognose,
#   sensor.lcoe_mix_aktuell – berechnet in Python (src/dene/), das Dashboard zeigt nur an
# Voraussetzung: apexcharts-card (Marketplace)
#
# Technische Hinweise:
#   - Jede der 15 Erzeugungsarten der API wird einzeln dargestellt (keine Sammelkategorien).
#   - Erzeugung: apexcharts-card stapelt Flächen mit data_generator nicht. Jede Reihe liefert daher die
#     kumulierte Summe bis zu ihrer Schicht; gezeichnet wird von oben nach unten, der Tooltip rechnet
#     den Einzelwert zurück (Wert minus Schicht darunter).
#   - Auflösung 15 Minuten wie bei Energy-Charts; Animationen aus (schwache Hardware/VM).
#   - LCOE-Band: Maximum als hellgrüne Fläche, Minimum als Fläche in Kartenfarbe darüber.
#     Im dunklen Theme die Farbe von "LCOE Min" auf die Kartenfarbe des Themes ändern.

"""
out = sys.argv[1] if len(sys.argv) > 1 else "homeassistant/dashboards/strommix.yaml"
open(out, "w").write(HEAD + yaml.dump(dash, Dumper=yaml.SafeDumper, allow_unicode=True, sort_keys=False, width=4000))
print("geschrieben:", out)
