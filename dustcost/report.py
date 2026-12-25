"""One self-contained HTML page for an owndata.analyse() result. No scripts, no outside files, nothing sent anywhere. Blue is measured, brown is the model."""
from html import escape
import numpy as np
CSS = """:root{--bg:#fff;--ink:#15191c;--soft:#5a6268;--rule:#d9dcde;--model:#9a5520;--data:#1f5fa8;--wash:#15191c}
@media(prefers-color-scheme:dark){:root{--bg:#14171a;--ink:#eceeef;--soft:#a3abb1;--rule:#363c41;--model:#d98f55;--data:#7db0ea;--wash:#eceeef}}
body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.55 Georgia,serif}main{max-width:860px;margin:auto;padding:40px 20px}h1{font-size:34px;line-height:1.2;font-weight:500;margin:0 0 12px;text-wrap:balance}h2{font-size:21px;font-weight:500;margin:40px 0 4px}p,li{max-width:66ch}
.s{color:var(--soft)}svg{width:100%;height:auto;display:block;font:13px system-ui,sans-serif}svg text{fill:var(--soft)}.c{overflow-x:auto}@media(max-width:640px){.c svg{width:680px}h1{font-size:27px}}table{border-collapse:collapse;font-variant-numeric:tabular-nums}td,th{padding:6px 18px 6px 0;border-bottom:1px solid var(--rule);text-align:left}"""
W, H, X0, Y1 = 820, 260, 44, 226

def _axis(day, top, fmt, ticks):
    n = len(day); x = lambda i: X0 + (W - X0 - 8) * i / max(n - 1, 1); y = lambda v: Y1 - (Y1 - 12) * np.clip(v / top, 0, 1); o = []
    for v in ticks: o.append(f'<line x1="{X0}" x2="{W - 8}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="var(--rule)"/><text x="{X0 - 6}" y="{y(v) + 4:.1f}" text-anchor="end">{fmt(v)}</text>')
    first = [i for i, d in enumerate(day) if str(d)[8:] == "01"]; first = first[::max(1, -(-len(first) // 8))]
    for i in first:
        if x(i) < W - 60: o.append(f'<line x1="{x(i):.1f}" x2="{x(i):.1f}" y1="{Y1}" y2="{Y1 + 5}" stroke="var(--soft)"/><text x="{x(i):.1f}" y="{Y1 + 20}">{day[i].astype(object):%b %Y}</text>')
    return x, y, "".join(o)

def html(a, lines, title=None):
    day, D = a["date"], a["daily"]; hi = float(np.nanmax(D[:, 2])); step = next(s for s in (.01, .02, .05, .1, .2) if hi / s <= 5 or s == .2); top = np.ceil(hi / step + 1e-9) * step; x, y, ax = _axis(day, top, lambda v: f"{v:.0%}", np.arange(0, top + step / 2, step)); n = range(len(day))
    band = " ".join(f"{x(i):.1f},{y(D[i, 2]):.1f}" for i in n) + " " + " ".join(f"{x(i):.1f},{y(D[i, 0]):.1f}" for i in reversed(n)); mid = " ".join(f"{x(i):.1f},{y(D[i, 1]):.1f}" for i in n)
    marks = "".join(f'<path d="M{x(i):.1f} 4l5 0l-5 8l-5 -8z" fill="var(--wash)"><title>Washed {day[i]}</title></path>' for i in np.flatnonzero(a["cleaned"])) + "".join(f'<line x1="{x(i):.1f}" x2="{x(i):.1f}" y1="{Y1}" y2="{Y1 - 3 - min(a["rain"][i], 30) / 2:.1f}" stroke="var(--data)" stroke-width="1.5" opacity=".55"><title>{day[i]}: {a["rain"][i]:.0f} mm of rain</title></line>' for i in np.flatnonzero(a["rain"] >= 1))
    c1 = f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Share of output lost to dust each day">{ax}<polygon points="{band}" fill="var(--model)" opacity=".22"/>{marks}<polyline points="{mid}" fill="none" stroke="var(--model)" stroke-width="2"/></svg>'
    r = a["ratio"]; t2 = min(1.6, max(1.2, float(np.nanpercentile(r, 99)))); x, y, ax = _axis(day, t2, lambda v: f"{v:.0%}", (0, .25, .5, .75, 1)); dots = "".join(f'<circle cx="{x(i):.1f}" cy="{y(r[i]):.1f}" r="2" fill="{"var(--data)" if a["ok"][i] else "none"}" stroke="var(--data)" opacity=".6"/>' for i in n if np.isfinite(r[i]))
    c2 = f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Measured output as a share of what a clean system would make">{ax}{dots}<polyline points="{" ".join(f"{x(i):.1f},{y(1 - D[i, 1]):.1f}" for i in n)}" fill="none" stroke="var(--model)" stroke-width="2"/></svg>'
    plan = "" if "plan" not in a else "<h2>What each washing routine would cost in a year</h2><p class=s>Lost energy plus washing, in typical weather.</p><table><tr><th>Wash every</th><th>Yearly cost</th></tr>" + "".join(f"<tr><td>{'never' if v >= 365 else f'{v} days'}{' (cheapest)' if v == a['best'] else ''}</td><td>{c:,.0f}</td></tr>" for v, c in a["plan"].items()) + "</table>"
    steps = [("Sunlight on flat ground", a["drivers"][0][1])] + a["drivers"][1:] + [("Dust, from your data", -float(a["kwh"][1])), ("Everything else at your site", None)]; left = 0; bars = []; end = a["measured_total"]
    steps[-1] = (steps[-1][0], end - sum(v for _, v in steps[:-1])); peak = max(np.cumsum([v for _, v in steps])); u = (W - 330) / peak
    for i, (n_, v) in enumerate(steps + [("What you made", end)]):
        tot = i == 0 or i == len(steps); lo, hi_ = (0, v) if tot else (min(left, left + v), max(left, left + v)); left = v if tot else left + v; c = "var(--data)" if i == len(steps) else "var(--model)" if n_.startswith("Dust") else "var(--soft)"
        bars.append(f'<text x="222" y="{i * 26 + 18}" text-anchor="end">{escape(n_)}</text><rect x="{232 + lo * u:.1f}" y="{i * 26 + 5}" width="{max((hi_ - lo) * u, 1):.1f}" height="17" fill="{c}"/><text x="{238 + hi_ * u:.1f}" y="{i * 26 + 18}">{v:+,.0f}</text>' if not tot else f'<text x="222" y="{i * 26 + 18}" text-anchor="end">{escape(n_)}</text><rect x="232" y="{i * 26 + 5}" width="{v * u:.1f}" height="17" fill="{c}"/><text x="{238 + v * u:.1f}" y="{i * 26 + 18}">{v:,.0f}</text>')
    c3 = f'<svg viewBox="0 0 {W} {26 * (len(steps) + 1) + 6}" role="img" aria-label="Energy after each yield driver">{"".join(bars)}</svg>'
    return f"""<!DOCTYPE html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{escape(title or 'What dust cost this system')}</title><style>{CSS}</style><main>
<h1>{escape(lines[0].split(' (80%')[0])}</h1><p>{escape(lines[0])}</p>{''.join(f'<p>{escape(l)}</p>' for l in lines[1:] if not l.startswith('Note: '))}
<h2>Output lost to dust, day by day</h2><p class=s>The line is the middle estimate and the band is the 80% range. Blue ticks are rain; triangles are the days you marked as washed.</p><div class=c tabindex=0>{c1}</div>
<h2>Your readings against a clean system</h2><p class=s>Each dot is a day of yours. The line is what dust alone explains. Scatter is mostly cloud that satellites misjudge; hollow dots were left out.</p><div class=c tabindex=0>{c2}</div><h2>Where the sunlight went</h2><p class=s>kWh over the days used. Grey steps are standard values for your location and size, brown is dust from your data, blue is what you measured.</p><div class=c tabindex=0>{c3}</div>{plan}
<h2>How far to trust this</h2><ul>{''.join(f'<li>{escape(l[6:])}</li>' for l in lines if l.startswith('Note: '))}<li>This separates dust from other losses by its pattern: a slow fall, then a jump after rain or washing. Without rain or washing it leans on the global estimate.</li><li>Dusty air also dims sunlight, and satellites partly miss it. Some haze may be counted as dust.</li><li>To be sure, wash one row and compare it with its neighbour for a week.</li></ul></main></html>"""
