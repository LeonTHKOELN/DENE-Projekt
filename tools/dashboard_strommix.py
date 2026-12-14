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
        "const fut = [...new Set(((fcAttr('load') || {}).unix_seconds || []))].filter(t => t > lastT).sort((x, y) => x - y); "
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

# Reihenfolge: Linien (Last, Last-Prognose) zuerst, dann Schichten von oben nach unten
gen_series = [{"entity": "sensor.dene_erzeugung", "name": "Last", "type": "line",
               "color": "#1B1F24", "stroke_width": 2, "data_generator": LOAD},
              {"entity": "sensor.dene_erzeugung", "name": "Last (Prognose)", "type": "line",
               "color": "#1B1F24", "stroke_width": 2, "stroke_dash": 4, "data_generator": FC_LOAD}]
for K in reversed(range(len(layers))):
    n, _, c = layers[K]
    gen_series.append({"entity": "sensor.dene_erzeugung", "name": n, "color": c, "data_generator": gen_layer(K)})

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
    return "  ·  ".join(parts) + "  ·  **—** Last  ·  <font color=\"" + PUMP_COLOR + "\">■</font> Pumpspeicher Verbrauch (negativ)\n\n<small>Rechts vom letzten Ist-Wert: **gestrichelt** = Last-Prognose (Day-Ahead, Energy-Charts). Für die Erzeugung zeigen wir keine Prognose (E-16).</small>\n"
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
_dash_tmp = {"title": "DENE", "views": [{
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

# ---------------------------------------------------------------------------------------------
# Zweiter Reiter "Strompreis": Haushaltspreis je Viertelstunde (Day-Ahead + Lieferant + Netzentgelt
# + Umlagen + Steuern/Abgaben + MwSt), umschaltbar Standard-Netzentgelt vs. § 14a Modul 3.
# Berechnung vollständig in src/dene/endkundenpreis.py; Werte aus excel/Daten-Logbuch.xlsx (Blatt Tarif_Export).
# ---------------------------------------------------------------------------------------------
EP = "sensor.dene_endkundenpreis"
M3 = "input_boolean.dene_modul3"
# Schichten von unten nach oben (Schlüssel im Sensor-Attribut, Name, Farbe)
EK_LAYERS = [("boerse", "Börsenpreis", "#6A4C93"), ("lieferant", "Lieferantenaufschlag", "#B9A6D6"),
             ("netz", "Netzentgelt", "#E07A1F"), ("umlagen", "Umlagen (§19, Offshore, KWKG)", "#C9A227"),
             ("steuern_abgaben", "Stromsteuer + Konzessionsabgabe", "#7A8B99"), ("mwst", "Mehrwertsteuer", "#C4CDD5")]

def ek_layer(variante, k):
    keys = json.dumps([x[0] for x in EK_LAYERS[:k + 1]])
    return L(f"""
        // kumulierte Summe der Bestandteile 0..{k} (apexcharts stapelt data_generator-Reihen nicht)
        const r = entity.attributes.{variante};
        if (!r || !r.unix_seconds) return [];
        const keys = {keys};
        return r.unix_seconds.map((t, i) => [t * 1000, keys.reduce((s, key) => s + (r[key][i] ?? 0), 0)]);
    """)

def ek_total(variante):
    return L(f"""
        const r = entity.attributes.{variante};
        if (!r || !r.unix_seconds) return [];
        return r.unix_seconds.map((t, i) => [t * 1000, r.gesamt[i]]);
    """)

EK_TOOLTIP = L("""
    EVAL:function({ series, dataPointIndex, w }) {
      // Reihen: Gesamt (Linie), dann Schichten von oben nach unten, kumuliert -> Einzelwert = Wert minus Schicht darunter
      const n = w.globals.seriesNames, col = w.globals.colors, rows = [];
      n.forEach((nm, i) => {
        const v = series[i][dataPointIndex];
        if (v === null || v === undefined) return;
        const below = (i > 0 && i + 1 < n.length) ? (series[i + 1][dataPointIndex] ?? 0) : 0;
        const val = i === 0 ? v : v - below;
        rows.push('<div style="display:flex;gap:6px;align-items:center;white-space:nowrap">'
          + '<span style="width:8px;height:8px;border-radius:50%;flex:none;background:' + col[i] + '"></span>'
          + (i === 0 ? '<b>' + nm + '</b>' : '<span>' + nm + '</span>')
          + '<b style="margin-left:auto;padding-left:10px">' + val.toFixed(2).replace('.', ',') + ' ct/kWh</b></div>');
      });
      const x = w.globals.seriesX[0] ? w.globals.seriesX[0][dataPointIndex] : null;
      const kopf = x ? new Date(x).toLocaleString('de-DE', { weekday: 'short', day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' }) : '';
      return '<div style="padding:6px 8px;font-size:11px;line-height:1.45">'
        + '<div style="font-weight:600;margin-bottom:3px">' + kopf + ' Uhr</div>' + rows.join('') + '</div>';
    }
""")

def ek_chart(variante, titel):
    series = [{"entity": EP, "name": "Endkundenpreis brutto", "type": "line", "color": "#1B1F24",
               "stroke_width": 2, "data_generator": ek_total(variante)}]
    for k in reversed(range(len(EK_LAYERS))):
        _, name, col = EK_LAYERS[k]
        series.append({"entity": EP, "name": name, "type": "area", "color": col, "opacity": 1,
                       "stroke_width": 0, "data_generator": ek_layer(variante, k)})
    return {"type": "custom:apexcharts-card", "grid_options": full,
            "header": {"show": True, "title": titel, "show_states": False},
            "graph_span": "2d", "span": {"start": "day"}, "now": {"show": True, "label": "jetzt"},
            "update_interval": "15min", "yaxis": [{"decimals": 0}],
            "apex_config": {"chart": {"height": 360, "animations": {"enabled": False}}, "legend": {"show": False},
                            "fill": {"type": "solid"}, "tooltip": {"shared": True, "custom": EK_TOOLTIP}},
            "all_series_config": {"extend_to": False, "unit": "ct/kWh", "float_precision": 2, "curve": "stepline"},
            "series": series}

def _cond(state, card):
    return {"type": "conditional", "grid_options": full,
            "conditions": [{"condition": "state", "entity": M3, "state": state}], "card": card}

K = f"state_attr('{EP}', 'kennzahlen')"
EK_SET = f"""{{% set m = is_state('{M3}', 'on') %}}
        {{% set k = {K} %}}
        {{% set d = (k.modul3 if m else k.standard) if k is mapping else none %}}"""

def ek_kpi(titel, wert, unter):
    return {"type": "markdown", "content": L(f"""
        {EK_SET}
        {titel}
        {{% if d is mapping and d.jetzt is not none %}}
        # {wert} <small>ct/kWh</small>
        <small>{unter}</small>
        {{% else %}}
        # – <small>ct/kWh</small>
        <small>Daten werden geladen …</small>
        {{% endif %}}
    """)}

ek_kpis = [
    ek_kpi("Strompreis jetzt (brutto)", f"{{{{ '%.1f' | format(d.jetzt) {F} }}}}",
           f"ab {{{{ d.jetzt_ab }}}} Uhr · {{{{ 'Netzentgelt ' ~ d.jetzt_stufe if m else 'Standard-Netzentgelt' }}}} · Börse {{{{ '%.1f' | format(d.jetzt_boerse) {F} }}}} + Netz {{{{ '%.2f' | format(d.jetzt_netz) {F} }}}} netto"),
    ek_kpi("Durchschnitt heute", f"{{{{ '%.1f' | format(d.mittel_heute or 0) {F} }}}}",
           "ungewichteter Mittelwert aller Viertelstunden von heute"),
    ek_kpi("Günstigste kommende Viertelstunde", f"{{{{ '%.1f' | format(d.min_kommend) {F} }}}}",
           "{{ d.min_kommend_zeit }} Uhr · bis Ende der bekannten Day-Ahead-Preise"),
    ek_kpi("Teuerste kommende Viertelstunde", f"{{{{ '%.1f' | format(d.max_kommend) {F} }}}}",
           "{{ d.max_kommend_zeit }} Uhr · Verbrauch hier möglichst vermeiden"),
]

ek_schalter = {"type": "entities", "grid_options": full, "state_color": True, "entities": [
    {"entity": M3, "name": "§ 14a EnWG Modul 3 – zeitvariables Netzentgelt", "icon": "mdi:clock-time-four-outline"}]}

ek_vergleich = {"type": "markdown", "grid_options": full, "title": "Standard vs. Modul 3", "content": L(f"""
    {{% set k = {K} %}}
    {{% if k is mapping and k.tarif is mapping %}}
    {{% set t = k.tarif %}}
    | | Standard | Modul 3 |
    |:--|--:|--:|
    | Preis jetzt (brutto) | {{{{ '%.2f' | format(k.standard.jetzt or 0) {F} }}}} | {{{{ '%.2f' | format(k.modul3.jetzt or 0) {F} }}}} ({{{{ k.modul3.jetzt_stufe }}}}) |
    | Ø heute (brutto) | {{{{ '%.2f' | format(k.standard.mittel_heute or 0) {F} }}}} | {{{{ '%.2f' | format(k.modul3.mittel_heute or 0) {F} }}}} |
    | Günstigste kommende Vh. | {{{{ '%.2f' | format(k.standard.min_kommend or 0) {F} }}}} · {{{{ k.standard.min_kommend_zeit }}}} | {{{{ '%.2f' | format(k.modul3.min_kommend or 0) {F} }}}} · {{{{ k.modul3.min_kommend_zeit }}}} |

    {{% set e = k.ersparnis_modul3_jetzt %}}
    {{% if e is not none %}}Modul 3 jetzt: **{{{{ ('−' if e > 0 else '+') ~ ('%.2f' | format(e | abs) {F}) }}}} ct/kWh** gegenüber Standard.{{% endif %}}

    **Netzentgelt netto (ct/kWh):** Standard {{{{ t.netz_standard | string {F} }}}} · Modul 3: NT {{{{ t.netz_m3_nt | string {F} }}}} ({{{{ t.nt }}}}) · ST {{{{ t.netz_m3_st | string {F} }}}} · HT {{{{ t.netz_m3_ht | string {F} }}}} ({{{{ t.ht }}}})
    {{% else %}}Daten werden geladen …{{% endif %}}
""")}

ek_legende = {"type": "markdown", "grid_options": full, "content": L(
    "  ".join(f'<font color="{c}">■</font> {n}' for _, n, c in EK_LAYERS) + '  **—** Endkundenpreis brutto' + """

    <small>Arbeitspreis je kWh für einen Haushalt im Netzgebiet RheinNetz (Köln) bei einem dynamischen Tarif: Day-Ahead-Börsenpreis + Lieferantenaufschlag + Netzentgelt + Umlagen + Stromsteuer und Konzessionsabgabe, darauf 19 % MwSt. **Nicht enthalten:** Grundpreise, Messstellenbetrieb und der pauschale Netzentgelt-Rabatt nach Modul 1 (Fixkosten pro Jahr, nicht pro kWh). Lieferantenaufschlag ist eine Annahme (Excel, Blatt Tarif_Export). Bei negativem Börsenpreis liegt die Börsen-Schicht unter der Nulllinie; die Einzelwerte zeigt der Tooltip. Quellen: RheinNetz Preisblatt 2026, BDEW-Strompreisanalyse 2026 – siehe excel/Daten-Logbuch.xlsx.</small>
""")}

# Waschmaschine (Startvorwahl): Kosten jetzt vs. bester Start – src/dene/waschmaschine.py
WM = "sensor.dene_waschmaschine"
wm_text = {"type": "markdown", "grid_options": full, "title": "Waschmaschine – wann starten?", "content": L(f"""
    {{% set m = is_state('{M3}', 'on') %}}
    {{% set e = state_attr('{WM}', 'modul3' if m else 'standard') %}}
    {{% if e is mapping and e.jetzt_kosten_ct is not none %}}
    | | Start | Kosten | Ø Preis |
    |:--|:--|--:|--:|
    | **Jetzt starten** | sofort | {{{{ '%.1f' | format(e.jetzt_kosten_ct) {F} }}}} ct | {{{{ '%.1f' | format(e.jetzt_preis_ct_kwh) {F} }}}} ct/kWh |
    | **Bester Start** | {{{{ e.beste_start }}}}–{{{{ e.beste_ende }}}} Uhr | {{{{ '%.1f' | format(e.beste_kosten_ct) {F} }}}} ct | {{{{ '%.1f' | format(e.beste_preis_ct_kwh) {F} }}}} ct/kWh |

    {{% if e.ersparnis_ct > 0 %}}
    ## Startvorwahl **{{{{ e.beste_startvorwahl_text }}}}** einstellen → **{{{{ '%.1f' | format(e.ersparnis_ct) {F} }}}} ct** gespart ({{{{ '%.0f' | format(e.ersparnis_prozent) }}}} %)
    {{% else %}}
    ## Jetzt starten – später wird es nicht günstiger
    {{% endif %}}
    <small>QuickPowerWash, {{{{ e.dauer_min | int }}}} min, {{{{ e.energie_kwh | string {F} }}}} kWh je Wäsche (**Annahme, noch messen**) · Endkundenpreis {{{{ 'mit § 14a Modul 3' if m else 'mit Standard-Netzentgelt' }}}} · Preise bekannt bis {{{{ e.preise_bekannt_bis }}}} Uhr · Startvorwahl der Maschine: bis 3 h in 30-min-, danach in 1-h-Schritten. Echte Ersparnis nur mit dynamischem Stromtarif.</small>
    {{% else %}}Daten werden geladen …{{% endif %}}
""")}

def wm_gen(attr):
    return L(f"""
        const o = entity.attributes.{attr};
        if (!o) return [];
        return o.map(x => [x.start * 1000, x.kosten_ct]);
    """)

def wm_chart(attr, titel):
    return {"type": "custom:apexcharts-card", "grid_options": full,
            "header": {"show": True, "title": titel, "show_states": False},
            "graph_span": "2d", "span": {"start": "day"}, "now": {"show": True, "label": "jetzt"},
            "update_interval": "5min", "yaxis": [{"decimals": 0}],
            "apex_config": {"chart": {"height": 220, "animations": {"enabled": False}}, "legend": {"show": False},
                            "plotOptions": {"bar": {"columnWidth": "70%"}}},
            "all_series_config": {"extend_to": False, "float_precision": 1},
            "series": [{"entity": WM, "name": "Kosten einer Wäsche", "type": "column", "color": "#2E7D9A",
                        "unit": "ct", "data_generator": wm_gen(attr)}]}

dash["views"].append({
    "title": "Strompreis", "path": "strompreis", "icon": "mdi:cash-clock",
    "type": "sections", "max_columns": 2,
    "sections": [
        {"type": "grid", "column_span": 2, "cards": [
            {"type": "heading", "heading": "Strompreis für Haushalte je Viertelstunde", "heading_style": "title", "grid_options": full},
            ek_schalter,
            {"type": "grid", "columns": 4, "square": False, "grid_options": full, "cards": ek_kpis}]},
        {"type": "grid", "column_span": 2, "cards": [
            _cond("off", ek_chart("standard", "Endkundenpreis heute + morgen – Standard-Netzentgelt (ct/kWh brutto)")),
            _cond("on", ek_chart("modul3", "Endkundenpreis heute + morgen – § 14a Modul 3 (ct/kWh brutto)")),
            ek_legende]},
        {"type": "grid", "column_span": 2, "cards": [
            wm_text,
            _cond("off", wm_chart("optionen_standard", "Kosten einer Wäsche je möglicher Startzeit (ct) – Standard")),
            _cond("on", wm_chart("optionen_modul3", "Kosten einer Wäsche je möglicher Startzeit (ct) – § 14a Modul 3"))]},
        {"type": "grid", "column_span": 2, "cards": [ek_vergleich]},
    ]})

# ---------------------------------------------------------------------------------------------
# Dritter Reiter "PV-Wetter": Einstrahlung (Viertelstunde), Bewölkung und Temperatur (Stunde) für den
# PV-Standort aus daten/parameter/pv_standort.csv. Abruf und Kennzahlen: src/dene/wetter.py
# ---------------------------------------------------------------------------------------------
WT = "sensor.dene_wetter_pv"

def w_reihe(key, basis=None):
    # Viertelstundenwerte; mit basis: kumuliert (Fläche gestapelt auf basis)
    add = f" + (v.{basis}[i] ?? 0)" if basis else ""
    return L(f"""
        const v = entity.attributes.viertelstunden;
        if (!v || !v.unix_seconds) return [];
        return v.unix_seconds.map((t, i) => [t * 1000, v.{key}[i] === null ? null : v.{key}[i]{add}]);
    """)

def w_stunde(key):
    return L(f"""
        const s = entity.attributes.stunden;
        if (!s || !s.unix_seconds) return [];
        return s.unix_seconds.map((t, i) => [t * 1000, s.{key}[i]]);
    """)

W_TOOLTIP = L("""
    EVAL:function({ series, dataPointIndex, w }) {
      // Reihen: GTI (Linie), Direkt (kumuliert auf Diffus), Diffus -> Direkt = Wert minus Diffus, GHI = Summe
      const n = w.globals.seriesNames, col = w.globals.colors, s = (i) => series[i][dataPointIndex];
      if (s(0) === null || s(0) === undefined) return '';
      const f = (x) => Math.round(x).toString() + ' W/m²';
      const zeile = (c, name, wert, fett) => '<div style="display:flex;gap:6px;align-items:center;white-space:nowrap">'
        + '<span style="width:8px;height:8px;border-radius:50%;flex:none;background:' + c + '"></span>'
        + (fett ? '<b>' + name + '</b>' : '<span>' + name + '</span>')
        + '<b style="margin-left:auto;padding-left:10px">' + wert + '</b></div>';
      const x = w.globals.seriesX[0] ? w.globals.seriesX[0][dataPointIndex] : null;
      const kopf = x ? new Date(x).toLocaleString('de-DE', { weekday: 'short', day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' }) : '';
      return '<div style="padding:6px 8px;font-size:11px;line-height:1.45"><div style="font-weight:600;margin-bottom:3px">' + kopf + ' Uhr</div>'
        + zeile(col[0], n[0], f(s(0)), true)
        + zeile('#999', 'Global horizontal (GHI)', f(s(1)), false)
        + zeile(col[1], n[1], f(s(1) - s(2)), false)
        + zeile(col[2], n[2], f(s(2)), false) + '</div>';
    }
""")

W_SPAN = {"start": "day", "offset": "-1d"}
w_strahlung = {"type": "custom:apexcharts-card", "grid_options": full,
    "header": {"show": True, "title": "Sonneneinstrahlung gestern – morgen (W/m², Mittel je Viertelstunde)", "show_states": False},
    "graph_span": "3d", "span": W_SPAN, "now": {"show": True, "label": "jetzt"}, "update_interval": "15min",
    "yaxis": [{"min": 0, "decimals": 0}],
    "apex_config": {"chart": {"height": 340, "animations": {"enabled": False}}, "legend": {"show": False},
                    "fill": {"type": "solid"}, "tooltip": {"shared": True, "custom": W_TOOLTIP}},
    "all_series_config": {"extend_to": False, "unit": "W/m²", "float_precision": 0},
    "series": [
        {"entity": WT, "name": "Modulebene (GTI)", "type": "line", "color": "#D9480F", "stroke_width": 2, "data_generator": w_reihe("gti")},
        {"entity": WT, "name": "Direktstrahlung (horizontal)", "type": "area", "color": "#F2B705", "opacity": 1, "stroke_width": 0, "data_generator": w_reihe("direkt", "diffus")},
        {"entity": WT, "name": "Diffusstrahlung (horizontal)", "type": "area", "color": "#9DB4C0", "opacity": 1, "stroke_width": 0, "data_generator": w_reihe("diffus")},
    ]}

w_wolken = {"type": "custom:apexcharts-card", "grid_options": full,
    "header": {"show": True, "title": "Bewölkung (%) und Temperatur (°C) – stündlich", "show_states": False},
    "graph_span": "3d", "span": W_SPAN, "now": {"show": True, "label": "jetzt"}, "update_interval": "15min",
    "yaxis": [{"id": "wolken", "min": 0, "max": 100, "decimals": 0},
              {"id": "temp", "opposite": True, "decimals": 0}],
    "apex_config": {"chart": {"height": 220, "animations": {"enabled": False}}, "legend": {"show": True}, "fill": {"type": "solid"},
                    "tooltip": {"shared": True}},
    "all_series_config": {"extend_to": False, "float_precision": 1},
    "series": [
        {"entity": WT, "name": "Bewölkung", "type": "area", "color": "#B0BEC5", "opacity": 0.6, "stroke_width": 0, "unit": "%", "yaxis_id": "wolken", "data_generator": w_stunde("bewoelkung")},
        {"entity": WT, "name": "Temperatur 2 m", "type": "line", "color": "#C62828", "stroke_width": 2, "unit": "°C", "yaxis_id": "temp", "data_generator": w_stunde("temperatur")},
    ]}

WK = f"state_attr('{WT}', 'kennzahlen')"
def w_kpi(titel, bedingung, wert, einheit, unter):
    return {"type": "markdown", "content": L(f"""
        {{% set k = {WK} %}}
        {titel}
        {{% if k is mapping and {bedingung} is not none %}}
        # {wert} <small>{einheit}</small>
        <small>{unter}</small>
        {{% else %}}
        # – <small>{einheit}</small>
        <small>Daten werden geladen …</small>
        {{% endif %}}
    """)}

w_kpis = [
    w_kpi("Einstrahlung Modulebene jetzt", "k.gti_jetzt", "{{ '%.0f' | format(k.gti_jetzt) }}", "W/m²",
          f"ab {{{{ k.jetzt_ab }}}} Uhr · horizontal {{{{ '%.0f' | format(k.ghi_jetzt or 0) }}}} W/m²"),
    w_kpi("Einstrahlung heute (Modulebene)", "k.gti_heute_kwh_m2", f"{{{{ '%.2f' | format(k.gti_heute_kwh_m2) {F} }}}}", "kWh/m²",
          f"Sonnenschein {{{{ '%.1f' | format(k.sonne_heute_h or 0) {F} }}}} h · horizontal {{{{ '%.2f' | format(k.ghi_heute_kwh_m2 or 0) {F} }}}} kWh/m²"),
    w_kpi("Einstrahlung morgen (Modulebene)", "k.gti_morgen_kwh_m2", f"{{{{ '%.2f' | format(k.gti_morgen_kwh_m2) {F} }}}}", "kWh/m²",
          f"Sonnenschein {{{{ '%.1f' | format(k.sonne_morgen_h or 0) {F} }}}} h · Spitze {{{{ '%.0f' | format(k.gti_max_morgen or 0) }}}} W/m² um {{{{ k.gti_max_morgen_zeit }}}} Uhr"),
    w_kpi("Temperatur und Bewölkung jetzt", "k.temperatur_jetzt", f"{{{{ '%.1f' | format(k.temperatur_jetzt) {F} }}}}", "°C",
          "Bewölkung {{ '%.0f' | format(k.bewoelkung_jetzt or 0) }} % · Modellwert, stündlich"),
]

w_hinweis = {"type": "markdown", "grid_options": full, "content": L(f"""
    {{% set k = {WK} %}}
    <font color="#D9480F">**—**</font> Einstrahlung auf die Modulebene (GTI)  <font color="#F2B705">■</font> Direktstrahlung  <font color="#9DB4C0">■</font> Diffusstrahlung (beide horizontal, Summe = Globalstrahlung GHI)

    <small>{{% if k is mapping %}}Standort {{{{ k.standort.breitengrad | string {F} }}}}° N, {{{{ k.standort.laengengrad | string {F} }}}}° O · Modul {{{{ k.standort.neigung_grad | int }}}}° geneigt, Azimut {{{{ k.standort.azimut_grad | int }}}}° (0 = Süd) · abgerufen {{{{ k.abgerufen }}}}{{% if k.fehler %}} · <font color="#B4452B">letzter Abruf fehlgeschlagen: {{{{ k.fehler }}}}</font>{{% endif %}}<br>{{% endif %}}
    Modelldaten des Deutschen Wetterdienstes (ICON-D2/ICON-EU), auch für gestern – **keine Messwerte**. Strahlung = Mittel der Viertelstunde, dargestellt am Intervallbeginn. 1 kWh/m² auf der Modulebene entspricht bei Standard-Testbedingungen (1000 W/m²) 1 kWh je kWp vor Verlusten; der reale Ertrag ist um die Performance Ratio geringer (für AP4 mit Quelle festlegen). Standort und Ausrichtung: daten/parameter/pv_standort.csv (Annahmen).<br>
    [Weather data by Open-Meteo.com](https://open-meteo.com/) (CC BY 4.0)</small>
""")}

dash["views"].append({
    "title": "PV-Wetter", "path": "pv-wetter", "icon": "mdi:weather-sunny",
    "type": "sections", "max_columns": 2,
    "sections": [
        {"type": "grid", "column_span": 2, "cards": [
            {"type": "heading", "heading": "Wetter für Photovoltaik", "heading_style": "title", "grid_options": full},
            {"type": "grid", "columns": 4, "square": False, "grid_options": full, "cards": w_kpis}]},
        {"type": "grid", "column_span": 2, "cards": [w_strahlung, w_wolken, w_hinweis]},
    ]})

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
# Reiter "Strompreis" (zweite Ansicht):
#   Schalter input_boolean.dene_modul3 (Standard-Netzentgelt / § 14a Modul 3), KPI-Kacheln, gestapelter
#   Endkundenpreis je Viertelstunde (heute + morgen) aus sensor.dene_endkundenpreis, Waschmaschinen-Empfehlung
#   (sensor.dene_waschmaschine: Kosten jetzt vs. beste Startvorwahl), Vergleichstabelle
#
# Reiter "PV-Wetter" (dritte Ansicht):
#   KPI-Kacheln, Einstrahlung (GTI, direkt, diffus) je Viertelstunde und Bewölkung/Temperatur je Stunde,
#   gestern bis morgen, aus sensor.dene_wetter_pv (Open-Meteo, Modelle des DWD)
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
