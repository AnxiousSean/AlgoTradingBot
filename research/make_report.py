"""Build reports/pdb_report.html (self-contained, inline SVG charts with hover)."""
import os, sys, json, html
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import intraday as I, run_prop as RP, prop_sim as PS
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
RISK = 0.3
OOS = pd.Timestamp("2024-01-01")

tab, trades = RP.build_table()
tab = tab[tab.index >= "2019-02-01"]
trades = trades[trades.day >= "2019-02-01"]
wf = pd.read_csv(f"{ROOT}/reports/pdb_walkforward.csv")

# ---- Monte Carlo (OOS days, 10k paths, 2-year horizon)
rng = np.random.default_rng(7)
dE, lo, dB = PS.block_bootstrap(tab[tab.index >= OOS], 10000, 730, rng)
risks = [0.25, 0.3, 0.5, 0.75, 1.0]
mc = {}
for r in risks:
    for m in ("guards", "guards_no_dd_halt", "no_guards"):
        o = PS.simulate_paths(dE, lo, dB, r, 8.0, guard=(m != "no_guards"), dd_halt=(m == "guards"))
        mc[(m, r)] = (PS.summarize(o), o)

def st(t):
    R = t.R; return dict(n=len(R), wr=(R > 0).mean(), pf=R[R > 0].sum() / -R[R < 0].sum(), avgR=R.mean())
S_is, S_oos = st(trades[trades.day < OOS]), st(trades[trades.day >= OOS])

# ---------------------------------------------------------------- charts --
W, Hh, PADL, PADB, PADT, PADR = 720, 260, 52, 28, 12, 12

def line_chart(dates, vals, oos_start):
    x0, x1 = 0, len(vals) - 1
    lo_, hi_ = min(0, vals.min()), vals.max()
    sx = lambda i: PADL + (W - PADL - PADR) * (i - x0) / (x1 - x0)
    sy = lambda v: PADT + (Hh - PADT - PADB) * (1 - (v - lo_) / (hi_ - lo_))
    pts = " ".join(f"{sx(i):.1f},{sy(v):.1f}" for i, v in enumerate(vals))
    oi = int(np.searchsorted(dates, oos_start))
    g = []
    for v in np.linspace(0, hi_, 5):
        g.append(f'<line x1="{PADL}" x2="{W-PADR}" y1="{sy(v):.1f}" y2="{sy(v):.1f}" class="grid"/>'
                 f'<text x="{PADL-6}" y="{sy(v)+4:.1f}" class="tick" text-anchor="end">{v:.0f}%</text>')
    for y in range(dates[0].year + 1, dates[-1].year + 1):
        i = int(np.searchsorted(dates, pd.Timestamp(f"{y}-01-01")))
        g.append(f'<text x="{sx(i):.1f}" y="{Hh-8}" class="tick" text-anchor="middle">{y}</text>')
    data = json.dumps([[d.strftime("%Y-%m-%d"), round(float(v), 2)] for d, v in zip(dates, vals)])
    return f'''<svg viewBox="0 0 {W} {Hh}" class="chart" data-line='{data}' data-x0="{PADL}" data-x1="{W-PADR}">
<rect x="{sx(oi):.1f}" y="{PADT}" width="{W-PADR-sx(oi):.1f}" height="{Hh-PADT-PADB}" class="oos"/>
<text x="{sx(oi)+6:.1f}" y="{PADT+14}" class="tick">out-of-sample →</text>
{''.join(g)}<line x1="{PADL}" x2="{W-PADR}" y1="{sy(0):.1f}" y2="{sy(0):.1f}" class="axis"/>
<polyline points="{pts}" class="ln"/><line class="xhair" y1="{PADT}" y2="{Hh-PADB}" x1="-10" x2="-10"/>
<circle class="dot" r="4" cx="-10" cy="-10"/></svg>'''

def bar_chart(groups, series, values, fmt="{:.0%}"):
    n, k = len(groups), len(series)
    gw = (W - PADL - PADR) / n; bw = min(34, gw / (k + 1))
    sy = lambda v: PADT + (Hh - PADT - PADB) * (1 - v)
    out = []
    for v in (0, .25, .5, .75, 1):
        out.append(f'<line x1="{PADL}" x2="{W-PADR}" y1="{sy(v):.1f}" y2="{sy(v):.1f}" class="grid"/>'
                   f'<text x="{PADL-6}" y="{sy(v)+4:.1f}" class="tick" text-anchor="end">{v:.0%}</text>')
    for gi, g in enumerate(groups):
        cx = PADL + gw * gi + gw / 2
        out.append(f'<text x="{cx:.1f}" y="{Hh-8}" class="tick" text-anchor="middle">{g}</text>')
        for si in range(k):
            v = values[si][gi]; x = cx - (k * bw + (k - 1) * 2) / 2 + si * (bw + 2)
            y = sy(v); h = sy(0) - y
            tip = html.escape(f"{series[si]} · risk {g}: {fmt.format(v)}")
            out.append(f'<path d="M{x:.1f},{sy(0):.1f} V{y+4:.1f} q0,-4 4,-4 h{bw-8:.1f} q4,0 4,4 V{sy(0):.1f} Z" '
                       f'class="s{si+1} hov" data-tip="{tip}"/>'
                       f'<text x="{x+bw/2:.1f}" y="{y-5:.1f}" class="lbl" text-anchor="middle">{fmt.format(v)}</text>')
    legend = "".join(f'<span class="key"><i class="sw s{i+1}"></i>{s}</span>' for i, s in enumerate(series))
    return f'<div class="legend">{legend}</div><svg viewBox="0 0 {W} {Hh}" class="chart">{"".join(out)}</svg>'

def hist_chart(vals, bins):
    c, e = np.histogram(vals, bins=bins); mx = c.max()
    bw = (W - PADL - PADR) / len(c)
    sy = lambda v: PADT + (Hh - PADT - PADB) * (1 - v / mx)
    out = [f'<line x1="{PADL}" x2="{W-PADR}" y1="{sy(0):.1f}" y2="{sy(0):.1f}" class="axis"/>']
    for i, n in enumerate(c):
        x = PADL + i * bw + 1; y = sy(n)
        tip = html.escape(f"{int(e[i])}–{int(e[i+1])} days: {n/len(vals):.1%} of passes")
        if n:
            out.append(f'<path d="M{x:.1f},{sy(0):.1f} V{min(y+4, sy(0)):.1f} q0,-4 4,-4 h{bw-10:.1f} q4,0 4,4 V{sy(0):.1f} Z" class="s1 hov" data-tip="{tip}"/>')
    for i in range(0, len(e), 2):
        out.append(f'<text x="{PADL+i*bw:.1f}" y="{Hh-8}" class="tick" text-anchor="middle">{int(e[i])}</text>')
    return f'<svg viewBox="0 0 {W} {Hh}" class="chart">{"".join(out)}</svg>'

wk = tab.dE.cumsum().resample("W").last()
eq_svg = line_chart(wk.index, wk.to_numpy() * RISK, OOS)
grp = [f"{r}%" for r in risks]
pass_svg = bar_chart(grp, ["Guards as specified (halt at −6% from peak)", "Guards, −6% halt replaced by scaling"],
                     [[mc[("guards", r)][0]["p_pass_both"] for r in risks],
                      [mc[("guards_no_dd_halt", r)][0]["p_pass_both"] for r in risks]])
breach_svg = bar_chart(grp, ["No guards: P(breach)"], [[mc[("no_guards", r)][0]["p_breach"] for r in risks]])
d1 = mc[("guards", RISK)][1]["days_p1"]; d1 = d1[d1 > 0]
hist_svg = hist_chart(d1, np.arange(0, 731, 30))

def pct(x): return f"{x:.0%}"
mct = "".join(
    f"<tr><td>{r}%</td>" + "".join(
        f"<td>{pct(mc[(m, r)][0]['p_pass_p1'])}</td><td>{pct(mc[(m, r)][0]['p_pass_both'])}</td><td>{pct(mc[(m, r)][0]['p_breach'])}</td><td>{pct(mc[(m, r)][0]['p_halt'])}</td><td>{mc[(m, r)][0]['med_days_p1']:.0f}</td>"
        for m in ("guards", "guards_no_dd_halt")) + f"<td>{pct(mc[('no_guards', r)][0]['p_breach'])}</td></tr>" for r in risks)
yr = trades.assign(y=trades.day.dt.year).groupby("y").apply(lambda g: pd.Series(st(g)))
yrt = "".join(f"<tr><td>{y}</td><td>{int(r.n)}</td><td>{r.wr:.0%}</td><td>{r.pf:.2f}</td><td>{r.avgR:+.3f}</td></tr>" for y, r in yr.iterrows())
sy_ = trades[trades.day >= OOS].groupby("sym").apply(lambda g: pd.Series(st(g)))
symt = "".join(f"<tr><td>{s.replace('USDT','')}</td><td>{int(r.n)}</td><td>{r.wr:.0%}</td><td>{r.pf:.2f}</td></tr>" for s, r in sy_.iterrows())
wft = "".join(f"<tr><td>{r.test}</td><td>{r.chosen}</td><td>{r.n}</td><td>{r.wr:.0%}</td><td>{r.R:+.1f}</td><td>{r.R*RISK:+.1f}%</td><td>{r.fixed_R*RISK:+.1f}%</td></tr>" for r in wf.itertuples())
eqv = tab.dE.cumsum(); maxdd = (eqv.cummax() - eqv).max()
oe = tab[tab.index >= OOS].dE.cumsum(); maxdd_oos = (oe.cummax() - oe).max()
g_ok = lambda b: '<b class="ok">PASS</b>' if b else '<b class="bad">FAIL</b>'
gm = mc[("guards", RISK)][0]
gates = [
    ("Profit factor ≥ 1.25 (out-of-sample)", f"{S_oos['pf']:.2f}", S_oos["pf"] >= 1.25),
    ("≥ 150 trades (out-of-sample)", f"{S_oos['n']}", S_oos["n"] >= 150),
    (f"Every walk-forward window ≥ −3% (at {RISK}% risk, deployed params)", f"worst {wf.fixed_R.min()*RISK:+.1f}%", wf.fixed_R.min() * RISK >= -3),
    (f"P(breach) ≤ 15% (at {RISK}%, guards on)", pct(gm["p_breach"]), gm["p_breach"] <= .15),
    (f"Worst simulated day ≤ 2.5% (at {RISK}%, no guard cap)", f"{-tab.low.min()*RISK:.1f}%", -tab.low.min() * RISK <= 2.5),
]
gtab = "".join(f"<tr><td>{a}</td><td>{b}</td><td>{g_ok(c)}</td></tr>" for a, b, c in gates)

page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>PDB Breakout Report</title><style>
:root{{color-scheme:light;--bg:#fff;--card:#f7f7f5;--t1:#191919;--t2:#666;--grid:#e6e6e6;--s1:#257de0;--s2:#f47230;--ok:#008a17;--bad:#c8252c;--oos:rgba(37,125,224,.07)}}
@media (prefers-color-scheme:dark){{:root:not([data-theme="light"]){{color-scheme:dark;--bg:#191919;--card:#222;--t1:#efefef;--t2:#9c9c9c;--grid:#333;--s1:#338ced;--s2:#e76624;--ok:#0aac23;--bad:#eb6263;--oos:rgba(51,140,237,.10)}}}}
:root[data-theme="dark"]{{color-scheme:dark;--bg:#191919;--card:#222;--t1:#efefef;--t2:#9c9c9c;--grid:#333;--s1:#338ced;--s2:#e76624;--ok:#0aac23;--bad:#eb6263;--oos:rgba(51,140,237,.10)}}
body{{margin:0;background:var(--bg);color:var(--t1);font:15px/1.5 system-ui,-apple-system,Segoe UI,sans-serif}}
main{{max-width:780px;margin:0 auto;padding:24px 16px 64px}} h1{{font-size:26px;margin:0 0 4px}} h2{{font-size:18px;margin:36px 0 8px}}
.sub{{color:var(--t2)}} .card{{background:var(--card);border-radius:10px;padding:14px 16px;margin:12px 0}}
table{{border-collapse:collapse;width:100%;font-size:13.5px;font-variant-numeric:tabular-nums}} td,th{{padding:5px 8px;border-bottom:1px solid var(--grid);text-align:right}}
td:first-child,th:first-child{{text-align:left}} th{{color:var(--t2);font-weight:600}} .scroll{{overflow-x:auto}}
.ok{{color:var(--ok)}} .bad{{color:var(--bad)}} .kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}}
.kpi b{{display:block;font-size:24px}} .kpi span{{color:var(--t2);font-size:13px}}
svg.chart{{width:100%;height:auto;display:block}} .grid{{stroke:var(--grid);stroke-width:1}} .axis{{stroke:var(--t2);stroke-width:1}}
.tick,.lbl{{fill:var(--t2);font-size:11px}} .lbl{{fill:var(--t1)}} .ln{{fill:none;stroke:var(--s1);stroke-width:2}} .oos{{fill:var(--oos)}}
.s1{{fill:var(--s1)}} .s2{{fill:var(--s2)}} .xhair{{stroke:var(--t2);stroke-dasharray:3 3}} .dot{{fill:var(--s1);stroke:var(--bg);stroke-width:2}}
.legend{{display:flex;gap:16px;flex-wrap:wrap;font-size:13px;color:var(--t2)}} .sw{{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:6px}}
.sw.s1{{background:var(--s1)}} .sw.s2{{background:var(--s2)}}
#tip{{position:fixed;pointer-events:none;background:var(--t1);color:var(--bg);padding:4px 8px;border-radius:6px;font-size:12px;display:none;z-index:9}}
</style></head><body><main>
<h1>PDB: previous-day breakout, crypto</h1>
<div class="sub">BTC, ETH, SOL, XRP · one bot per coin · Binance 5-minute data 2019-02 → 2026-10 · costs 0.03%/side · generated by research/make_report.py</div>
<div class="card">Enter on a break of yesterday's high (uptrend) or low (downtrend), stop 1×daily ATR, close by 16:55 New York the next day.
Parameters were tuned on 2019–2023 only. <b>Recommended risk: {RISK}% per trade per coin.</b> Breaches are prevented by PropGuard's daily stop. Without it the account breaches often (see below).</div>
<div class="kpis">
<div class="card kpi"><b>{S_oos['pf']:.2f}</b><span>profit factor, out-of-sample</span></div>
<div class="card kpi"><b>{S_oos['wr']:.0%}</b><span>win rate, out-of-sample ({S_oos['n']} trades)</span></div>
<div class="card kpi"><b>{pct(gm['p_pass_both'])}</b><span>P(pass both phases) at {RISK}%</span></div>
<div class="card kpi"><b>{gm['med_days_p1']:.0f} days</b><span>median to pass Phase 1</span></div></div>
<h2>Selection gates</h2><div class="card scroll"><table><tr><th>Gate</th><th>Result</th><th></th></tr>{gtab}</table></div>
<h2>Equity: % of account at {RISK}% risk (not compounded, 4 coins)</h2>
<div class="sub">Max drawdown {maxdd:.1f}R full history ({maxdd*RISK:.1f}%), {maxdd_oos:.1f}R out-of-sample ({maxdd_oos*RISK:.1f}%). Coins move together (same-day correlation 0.46–0.68), so drawdowns stack.</div>
<div class="card">{eq_svg}</div>
<h2>Monte Carlo: chance of passing both phases</h2>
<div class="sub">10,000 two-year paths, 5–10 day blocks of out-of-sample days, exact GFT rules (daily base = higher of balance/equity at 5 PM NY; 4% daily; 10% static; 3 profitable days ≥ 0.5%).</div>
<div class="card">{pass_svg}</div>
<div class="card scroll"><table><tr><th rowspan=2>Risk</th><th colspan=5>Guards as specified</th><th colspan=5>−6% halt replaced by scaling</th><th>No guards</th></tr>
<tr><th>P1</th><th>Both</th><th>Breach</th><th>Halted</th><th>Med. days P1</th><th>P1</th><th>Both</th><th>Breach</th><th>Halted</th><th>Med. days P1</th><th>Breach</th></tr>{mct}</table></div>
<div class="sub">"Halted" = PropGuard stopped trading (−6% from peak or equity at −7%). The account is still alive, but the run didn't pass.</div>
<h2>Without PropGuard the account breaches</h2><div class="card">{breach_svg}</div>
<h2>Days to pass Phase 1 at {RISK}% (guards as specified)</h2><div class="card">{hist_svg}</div>
<h2>Walk-forward (2-year train → 6-month test)</h2><div class="card scroll"><table><tr><th>Test window</th><th>Chosen on train</th><th>Trades</th><th>WR</th><th>R</th><th>@{RISK}%</th><th>Deployed params @{RISK}%</th></tr>{wft}</table></div>
<h2>By year (all coins)</h2><div class="card scroll"><table><tr><th>Year</th><th>Trades</th><th>Win rate</th><th>PF</th><th>Avg R</th></tr>{yrt}</table></div>
<h2>By coin (out-of-sample)</h2><div class="card scroll"><table><tr><th>Coin</th><th>Trades</th><th>Win rate</th><th>PF</th></tr>{symt}</table></div>
<h2>Caveats</h2><div class="card"><ul>
<li>Data is Binance spot. GFT's crypto CFD prices, spreads and weekend sessions on TradeLocker may differ. Check spreads before going live.</li>
<li>The simulator models PropGuard's −2.5% daily stop as closing at −2.6%. A fast gap through the stop would lose more.</li>
<li>Win rate is ~48%, not 60–70%. The edge comes from winners being larger than losers.</li>
<li>Bot ↔ research parity (Backtrader vs numpy engine): &gt;99% of trades identical on all four coins.</li></ul></div>
</main><div id="tip"></div><script>
(function(){{const tip=document.getElementById('tip');
function show(e,t){{tip.textContent=t;tip.style.display='block';tip.style.left=(e.clientX+12)+'px';tip.style.top=(e.clientY-28)+'px'}}
function hide(){{tip.style.display='none'}}
document.querySelectorAll('.hov').forEach(el=>{{el.addEventListener('mousemove',e=>show(e,el.dataset.tip));el.addEventListener('mouseleave',hide)}});
document.querySelectorAll('svg[data-line]').forEach(svg=>{{const d=JSON.parse(svg.dataset.line),x0=+svg.dataset.x0,x1=+svg.dataset.x1;
const pl=svg.querySelector('polyline').getAttribute('points').split(' ').map(p=>p.split(',').map(Number));
const xh=svg.querySelector('.xhair'),dot=svg.querySelector('.dot');
svg.addEventListener('mousemove',e=>{{const r=svg.getBoundingClientRect(),x=(e.clientX-r.left)*svg.viewBox.baseVal.width/r.width;
let i=Math.round((x-x0)/(x1-x0)*(d.length-1));i=Math.max(0,Math.min(d.length-1,i));
xh.setAttribute('x1',pl[i][0]);xh.setAttribute('x2',pl[i][0]);dot.setAttribute('cx',pl[i][0]);dot.setAttribute('cy',pl[i][1]);
show(e,d[i][0]+': '+(d[i][1]>=0?'+':'')+d[i][1].toFixed(1)+'%')}});svg.addEventListener('mouseleave',()=>{{hide();xh.setAttribute('x1',-10);xh.setAttribute('x2',-10);dot.setAttribute('cx',-10)}})}});}})();
</script></body></html>"""
open(f"{ROOT}/reports/pdb_report.html", "w").write(page)
print("gates:"); [print(" ", a, b, c) for a, b, c in gates]
print("wrote reports/pdb_report.html")
