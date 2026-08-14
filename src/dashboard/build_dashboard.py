"""
build_dashboard.py

Renders a self-contained, static HTML "procurement control tower"
dashboard from the processed fact tables. This stands in for what a
Qlik Sense app's sheets would show once the QVDs in data/qvd/ are
loaded into a real Qlik front end - it's included so the analytics are
viewable directly from the repo (e.g. via GitHub Pages) without
requiring a Qlik license to evaluate the project.

Output: dashboard/index.html
"""
import json
from pathlib import Path
import pandas as pd

BASE = Path(__file__).resolve().parents[2]
PROCESSED = BASE / "data" / "processed"
OUT_DIR = BASE / "dashboard"
OUT_DIR.mkdir(exist_ok=True)


def load():
    return {
        "basket": pd.read_csv(PROCESSED / "commodity_basket_index_fact.csv"),
        "spend": pd.read_csv(PROCESSED / "category_spend_fact.csv"),
        "conc": pd.read_csv(PROCESSED / "category_concentration_fact.csv"),
        "kraljic": pd.read_csv(PROCESSED / "kraljic_matrix_fact.csv"),
        "bom": pd.read_csv(PROCESSED / "should_cost_bom_fact.csv"),
        "scenario": pd.read_csv(PROCESSED / "should_cost_scenario_fact.csv"),
        "suppliers": pd.read_csv(PROCESSED / "supplier_dim.csv"),
        "commodity_long": pd.read_csv(PROCESSED / "commodity_prices_long.csv"),
    }


def build_payload(d):
    basket = d["basket"]
    latest = basket.iloc[-1]

    countries = {}
    locs = pd.read_csv(PROCESSED / "apple_supplier_locations.csv")
    country_counts = locs["country"].value_counts().head(10)

    payload = {
        "kpi": {
            "basket_latest": round(float(latest["procurement_basket_index"]), 1),
            "basket_mom": round(float(latest["mom_pct_change"]) * 100, 2),
            "basket_yoy": round(float(latest["yoy_pct_change"]) * 100, 2),
            "basket_date": latest["date"],
            "total_spend": round(float(d["spend"]["estimated_annual_spend_usd_millions"].sum()), 0),
            "supplier_count": int(d["suppliers"].shape[0]),
            "country_count": int(locs["country"].nunique()),
            "high_risk_categories": int((d["conc"]["risk_flag"] == "HIGH").sum()),
        },
        "basket_series": {
            "dates": basket["date"].tolist(),
            "values": [round(v, 2) for v in basket["procurement_basket_index"].tolist()],
        },
        "spend": d["spend"].sort_values("estimated_annual_spend_usd_millions", ascending=False).to_dict("records"),
        "concentration": d["conc"].to_dict("records"),
        "kraljic": d["kraljic"].to_dict("records"),
        "bom": d["bom"].to_dict("records"),
        "scenario": d["scenario"].to_dict("records"),
        "top_countries": [{"country": k, "sites": int(v)} for k, v in country_counts.items()],
    }
    return payload


HTML_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>Procurement Control Tower — Should-Cost · Commodity Index · Category Management</title>
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.4/chart.umd.min.js"></script>
<style>
:root{
  --bg:#12151a;
  --panel:#191d24;
  --panel-2:#1f242c;
  --line:#2a3038;
  --ink:#e9ecf1;
  --ink-dim:#8b93a1;
  --copper:#c8703f;
  --copper-2:#e8935f;
  --zinc:#5c8a8a;
  --alert:#c85c5c;
  --good:#6fa96f;
  --mono:'IBM Plex Mono', ui-monospace, SFMono-Regular, Menlo, monospace;
  --sans:'IBM Plex Sans', -apple-system, Segoe UI, sans-serif;
}
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500;600&display=swap');
*{box-sizing:border-box;}
body{margin:0;background:var(--bg);color:var(--ink);font-family:var(--sans);}
.ticker{
  background:#0c0e12;border-bottom:1px solid var(--line);
  overflow:hidden;white-space:nowrap;padding:8px 0;font-family:var(--mono);font-size:12.5px;color:var(--ink-dim);
}
.ticker span{display:inline-block;padding:0 24px;border-right:1px solid var(--line);}
.ticker .up{color:var(--good);} .ticker .down{color:var(--alert);}
header{padding:28px 32px 8px;border-bottom:1px solid var(--line);}
.eyebrow{font-family:var(--mono);font-size:11px;letter-spacing:.14em;color:var(--copper-2);text-transform:uppercase;}
h1{font-size:26px;margin:6px 0 4px;font-weight:600;letter-spacing:-.01em;}
.sub{color:var(--ink-dim);font-size:13.5px;max-width:760px;line-height:1.5;}
main{padding:24px 32px 56px;max-width:1280px;margin:0 auto;}
.kpi-row{display:grid;grid-template-columns:repeat(5,1fr);gap:14px;margin:24px 0;}
.kpi{background:var(--panel);border:1px solid var(--line);border-radius:4px;padding:16px 18px;}
.kpi .label{font-family:var(--mono);font-size:10.5px;color:var(--ink-dim);text-transform:uppercase;letter-spacing:.08em;}
.kpi .value{font-family:var(--mono);font-size:26px;font-weight:600;margin-top:6px;color:var(--copper-2);}
.kpi .delta{font-family:var(--mono);font-size:12px;margin-top:4px;}
.grid2{display:grid;grid-template-columns:1.4fr 1fr;gap:16px;margin:16px 0;}
.grid3{display:grid;grid-template-columns:repeat(3,1fr);gap:16px;margin:16px 0;}
.panel{background:var(--panel);border:1px solid var(--line);border-radius:4px;padding:18px 20px;}
.panel h2{font-size:13px;font-family:var(--mono);text-transform:uppercase;letter-spacing:.08em;color:var(--ink-dim);margin:0 0 14px;font-weight:600;}
.panel h2 .n{color:var(--copper-2);}
table{width:100%;border-collapse:collapse;font-size:12.5px;}
th{text-align:left;color:var(--ink-dim);font-family:var(--mono);font-size:10.5px;text-transform:uppercase;letter-spacing:.05em;padding:6px 8px;border-bottom:1px solid var(--line);}
td{padding:7px 8px;border-bottom:1px solid #1c2129;}
tr:hover td{background:var(--panel-2);}
.badge{font-family:var(--mono);font-size:10.5px;padding:2px 7px;border-radius:10px;display:inline-block;}
.badge.A, .badge.HIGH{background:rgba(200,92,92,.18);color:var(--alert);}
.badge.B, .badge.MEDIUM{background:rgba(232,147,95,.18);color:var(--copper-2);}
.badge.C, .badge.LOW{background:rgba(111,169,111,.18);color:var(--good);}
.quad{font-family:var(--mono);font-size:11px;padding:2px 8px;border-radius:3px;}
.quad.Strategic{background:rgba(200,92,92,.18);color:var(--alert);}
.quad.Leverage{background:rgba(111,169,111,.18);color:var(--good);}
.quad.Bottleneck{background:rgba(232,147,95,.18);color:var(--copper-2);}
.quad.Non-Critical{background:rgba(92,138,138,.18);color:var(--zinc);}
canvas{max-width:100%;}
footer{padding:20px 32px 40px;color:var(--ink-dim);font-size:11.5px;font-family:var(--mono);border-top:1px solid var(--line);line-height:1.7;}
footer a{color:var(--copper-2);}
</style>
</head>
<body>

<div class="ticker" id="ticker"></div>

<header>
  <div class="eyebrow">Procurement &amp; Supply Chain Analytics</div>
  <h1>Procurement Control Tower</h1>
  <div class="sub">Should-cost modeling · commodity-index tracking · category management — built on Apple's real FY2023 Supplier List (187 suppliers, 98% of direct spend) and 36 years of real IMF / World Bank commodity price data. Data model exported as native Qlik QVD files in <code>data/qvd/</code>.</div>
</header>

<main>
  <div class="kpi-row" id="kpiRow"></div>

  <div class="grid2">
    <div class="panel">
      <h2>Procurement Commodity Basket Index <span class="n">(should-cost weighted: Aluminum 61% / Copper 36% / Nickel 3%)</span></h2>
      <canvas id="basketChart" height="110"></canvas>
    </div>
    <div class="panel">
      <h2>Should-Cost Scenario — Representative Smartphone BOM</h2>
      <canvas id="scenarioChart" height="130"></canvas>
    </div>
  </div>

  <div class="grid2">
    <div class="panel">
      <h2>Category Spend — Pareto / ABC Classification <span class="n">(FY2023 COGS-anchored estimate)</span></h2>
      <canvas id="spendChart" height="150"></canvas>
    </div>
    <div class="panel">
      <h2>Kraljic Portfolio Positioning</h2>
      <canvas id="kraljicChart" height="150"></canvas>
    </div>
  </div>

  <div class="grid3">
    <div class="panel">
      <h2>Category Spend Table</h2>
      <table id="spendTable"><thead><tr><th>Category</th><th>Spend $M</th><th>Class</th><th>Suppliers</th></tr></thead><tbody></tbody></table>
    </div>
    <div class="panel">
      <h2>Supplier Concentration Risk</h2>
      <table id="concTable"><thead><tr><th>Category</th><th>Country HHI</th><th>Top Country</th><th>Risk</th></tr></thead><tbody></tbody></table>
    </div>
    <div class="panel">
      <h2>Manufacturing Footprint — Top Countries</h2>
      <table id="countryTable"><thead><tr><th>Country</th><th>Sites</th></tr></thead><tbody></tbody></table>
    </div>
  </div>

  <div class="panel" style="margin-top:16px;">
    <h2>Should-Cost BOM Roll-up <span class="n">(iPhone 17 Pro Max-class device, published teardown baseline)</span></h2>
    <table id="bomTable"><thead><tr><th>Component</th><th>Baseline $</th><th>% of BOM</th><th>Material-linked %</th><th>Commodity Driver</th></tr></thead><tbody></tbody></table>
  </div>
</main>

<footer>
  DATA SOURCES (real, public): IMF/World Bank Commodity Price Data ("Pink Sheet") via github.com/datasets/commodity-prices ·
  Apple Inc. FY2023 Supplier List (official Apple disclosure, 98% of direct spend) ·
  Apple Inc. 2023 Form 10-K (SEC EDGAR, CIK 0000320193) ·
  Published iPhone 17 Pro Max BOM teardown cost estimates (industry-standard should-cost baseline).<br/>
  Category taxonomy, spend allocation and should-cost linkages are analyst-built estimates documented in <code>src/etl/</code> — see README for full methodology and citations.
</footer>

<script>
const DATA = __DATA_JSON__;

function fmtPct(v){ const s = v>=0?'+':''; return s + v.toFixed(2) + '%'; }
function deltaClass(v){ return v>=0 ? 'up':'down'; }

// Ticker
const t = DATA.spend.slice(0,10).map(r => {
  return `<span>${r.category.toUpperCase()} · $${r.estimated_annual_spend_usd_millions.toLocaleString()}M · class ${r.abc_class}</span>`;
}).join('');
document.getElementById('ticker').innerHTML = t + t;

// KPIs
const k = DATA.kpi;
const kpis = [
  {label:'Basket Index (base=100)', value: k.basket_latest, delta: fmtPct(k.basket_mom)+' MoM'},
  {label:'Basket Index YoY', value: fmtPct(k.basket_yoy), delta: 'as of '+k.basket_date},
  {label:'Est. Annual Spend Modeled', value: '$'+(k.total_spend/1000).toFixed(1)+'B', delta: 'FY2023 COGS-anchored'},
  {label:'Real Suppliers Tracked', value: k.supplier_count, delta: k.country_count+' countries'},
  {label:'High-Risk Categories', value: k.high_risk_categories, delta: 'country HHI > 4000'},
];
document.getElementById('kpiRow').innerHTML = kpis.map(x => `
  <div class="kpi"><div class="label">${x.label}</div><div class="value">${x.value}</div><div class="delta">${x.delta}</div></div>
`).join('');

Chart.defaults.color = '#8b93a1';
Chart.defaults.borderColor = '#2a3038';
Chart.defaults.font.family = "'IBM Plex Mono', monospace";
Chart.defaults.font.size = 11;

// Basket index line
new Chart(document.getElementById('basketChart'), {
  type:'line',
  data:{ labels: DATA.basket_series.dates, datasets:[{
    data: DATA.basket_series.values, borderColor:'#e8935f', backgroundColor:'rgba(232,147,95,.08)',
    fill:true, pointRadius:0, borderWidth:1.5, tension:0.15,
  }]},
  options:{ plugins:{legend:{display:false}}, scales:{ x:{ ticks:{maxTicksLimit:8} }, y:{ grid:{color:'#1c2129'} } } }
});

// Should-cost scenario bar
new Chart(document.getElementById('scenarioChart'), {
  type:'bar',
  data:{
    labels: DATA.scenario.map(r=>r.scenario.toUpperCase()),
    datasets:[{ data: DATA.scenario.map(r=>r.should_cost_total_usd),
      backgroundColor:['#5c8a8a','#e8935f','#c85c5c'] }]
  },
  options:{ plugins:{legend:{display:false}, tooltip:{callbacks:{label:c=>'$'+c.raw.toFixed(2)}}},
    scales:{ y:{ grid:{color:'#1c2129'}, title:{display:true,text:'Should-cost USD'} } } }
});

// Spend Pareto
const spendSorted = DATA.spend;
new Chart(document.getElementById('spendChart'), {
  data:{
    labels: spendSorted.map(r=>r.category),
    datasets:[
      { type:'bar', label:'Spend $M', data: spendSorted.map(r=>r.estimated_annual_spend_usd_millions),
        backgroundColor: spendSorted.map(r=> r.abc_class==='A'?'#c85c5c':(r.abc_class==='B'?'#e8935f':'#5c8a8a')) },
      { type:'line', label:'Cumulative %', data: spendSorted.map(r=>r.cumulative_spend_pct),
        borderColor:'#e9ecf1', borderWidth:1.5, pointRadius:2, yAxisID:'y1' },
    ]
  },
  options:{
    plugins:{legend:{labels:{boxWidth:10}}},
    scales:{
      x:{ ticks:{ maxRotation:60, minRotation:60, autoSkip:false, font:{size:9.5} } },
      y:{ title:{display:true,text:'$M'}, grid:{color:'#1c2129'} },
      y1:{ position:'right', min:0, max:100, grid:{drawOnChartArea:false}, title:{display:true,text:'Cumulative %'} },
    }
  }
});

// Kraljic scatter
const quadColor = {Strategic:'#c85c5c', Leverage:'#6fa96f', Bottleneck:'#e8935f', 'Non-Critical':'#5c8a8a'};
new Chart(document.getElementById('kraljicChart'), {
  type:'scatter',
  data:{ datasets:[{
    data: DATA.kraljic.map(r=>({x:r.supply_risk_hhi, y:r.estimated_annual_spend_usd_millions, label:r.category, q:r.kraljic_quadrant})),
    backgroundColor: DATA.kraljic.map(r=>quadColor[r.kraljic_quadrant]),
    pointRadius: 7,
  }]},
  options:{
    plugins:{ legend:{display:false},
      tooltip:{ callbacks:{ label:c=> `${c.raw.label} — ${c.raw.q} (spend $${c.raw.y}M, risk HHI ${c.raw.x})` } } },
    scales:{ x:{ title:{display:true,text:'Supply Risk (country HHI)'}, grid:{color:'#1c2129'} },
             y:{ title:{display:true,text:'Spend Impact ($M)'}, grid:{color:'#1c2129'} } }
  }
});

// Tables
function fillTable(id, rows, cols){
  const tbody = document.querySelector('#'+id+' tbody');
  tbody.innerHTML = rows.map(r => '<tr>'+cols.map(c=>c(r)).join('')+'</tr>').join('');
}

fillTable('spendTable', DATA.spend, [
  r=>`<td>${r.category}</td>`,
  r=>`<td>$${r.estimated_annual_spend_usd_millions.toLocaleString()}</td>`,
  r=>`<td><span class="badge ${r.abc_class}">${r.abc_class}</span></td>`,
  r=>`<td>${r.supplier_count}</td>`,
]);

fillTable('concTable', DATA.concentration.sort((a,b)=>b.country_hhi-a.country_hhi), [
  r=>`<td>${r.category}</td>`,
  r=>`<td>${r.country_hhi.toFixed(0)}</td>`,
  r=>`<td>${r.top_country} (${r.top_country_site_share_pct}%)</td>`,
  r=>`<td><span class="badge ${r.risk_flag}">${r.risk_flag}</span></td>`,
]);

fillTable('countryTable', DATA.top_countries, [
  r=>`<td>${r.country}</td>`,
  r=>`<td>${r.sites}</td>`,
]);

fillTable('bomTable', DATA.bom, [
  r=>`<td>${r.component}</td>`,
  r=>`<td>$${r.baseline_cost_usd.toFixed(2)}</td>`,
  r=>`<td>${r.pct_of_bom}%</td>`,
  r=>`<td>${(r.material_linked_pct*100).toFixed(0)}%</td>`,
  r=>`<td>${r.commodity_driver}</td>`,
]);
</script>
</body>
</html>
"""


def main():
    d = load()
    payload = build_payload(d)
    html = HTML_TEMPLATE.replace("__DATA_JSON__", json.dumps(payload))
    out_path = OUT_DIR / "index.html"
    out_path.write_text(html, encoding="utf-8")
    print(f"[dashboard] wrote {out_path} ({len(html)/1024:.1f} KB)")


if __name__ == "__main__":
    main()
