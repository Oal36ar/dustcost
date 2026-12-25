"""Is the web page's dust fit as good as the command line's?   usage: browser_check.py DATA_DIR CASES SHARD/OF OUT.json     then: browser_check.py score 'OUT*.json'
The known-answer test of own_data_check.py (its held-back roofs and places), answered three ways:
  python   owndata.fit, given hourly satellite sunlight
  same     site/engine.js, given exactly the same numbers: is the port right?
  page     site/engine.js from a CSV file to an answer, with only what the page has: daily sun, monthly temperature, and rain and dust from the page's own 1-degree weather files.
The truth is made from the finer original rain and dust. Set before looking: 'same' within 0.3 points of 'python' for the middle case; 'page' off by 2.0 points or less for the middle case, with 75 to 85% of truths inside its 80% range."""
import sys, os, json, glob, subprocess, base64, warnings; warnings.filterwarnings("ignore"); H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H + "/..", H]
import numpy as np
NODE = """const D=require(process.argv[1]+'/../site/engine.js');const C=JSON.parse(require('fs').readFileSync(0,'utf8'));const F=a=>Float64Array.from(a,v=>v==null?NaN:v);
console.log(JSON.stringify(C.map(c=>{const o={};try{const s=c.same,f=D.fit({kwh:F(s.kwh),clean:F(s.clean),dust:F(s.dust),rain:F(s.rain),before:{dust:F(s.bd),rain:F(s.br)},mult:s.mult,sd:s.sd,cap:s.cap,doy:s.doy,cleaned:Uint8Array.from(s.cleaned)});o.same=D.shareLost(f.L,f.N,F(s.clean).map(v=>v>0?v:0));}catch(e){o.sameError=e.message}
try{const a=D.analyse(c.page);o.page=a.share;o.today=a.today;o.size=a.size;}catch(e){o.pageError=e.message}return o})))"""
def score(pattern):
    R = [x for p in sorted(glob.glob(pattern)) for x in json.load(open(p))]; print(len(R), "cases; middle true loss", f"{np.median([x['truth'] for x in R]):.1%}"); err = [x.get("pageError") or x.get("sameError") for x in R if "page" not in x or "same" not in x]; print("no answer:", err)
    def line(n, S):
        for k in ("python", "same", "page", "prior"):
            Q = [x for x in S if k in x]; e = np.array([x[k] for x in Q]); t = np.array([x["truth"] for x in Q]); print(f"  {n:14s} {k:7s} n={len(Q):3d} middle miss {np.median(abs(e[:, 1] - t)) * 100:4.2f} points, mean {np.mean(abs(e[:, 1] - t)) * 100:4.2f}, bias {np.mean(e[:, 1] - t) * 100:+5.2f}, range holds {np.mean((t >= e[:, 0]) & (t <= e[:, 2])):4.0%}, width {np.median(e[:, 2] - e[:, 0]) * 100:4.1f}")
    line("all", R); line("washed", [x for x in R if x["every"]]); line("never washed", [x for x in R if not x["every"]])
    for d in (90, 180, 365, 730): line(f"{d} days", [x for x in R if x["days"] == d])
    for k in ("same", "page"): v = [abs(x[k][1] - x["python"][1]) * 100 for x in R if k in x]; print(f"{k} against python: middle {np.median(v):.2f} points, 9 in 10 within {np.quantile(v, .9):.2f}")
if sys.argv[1] == "score": score(sys.argv[2]); sys.exit()
D, CASES, SH, OUT = sys.argv[1:5]; sys.argv = ["x", D, H + "/../site"]
import pandas as pd; from concurrent.futures import ThreadPoolExecutor; from dustcost import owndata as od, learned, weather; from build_grid import load, doy; from features import climate; from dustcost.model import hsu_loss, daily_dust; from build_tiles import sun_byte, SUN
PLACES = "AbuDhabi 24.45 54.38,Riyadh 24.7 46.7,Dakar 14.7 -17.4,Khartoum 15.5 32.6,Nairobi -1.29 36.8,Jodhpur 26.3 73,Lima -12.05 -77,Windhoek -22.6 17.1".split(",")
name = [p.split()[0] for p in PLACES]; la, lo = (np.array([float(p.split()[i]) for p in PLACES]) for i in (1, 2)); p25, p10, rain, poa, tilt = load(la, lo); dust = daily_dust(p25, p10, tilt); X = climate(p25, p10, rain, la, lo)
c = learned.summarise(*learned.posterior(X, learned.mass_quantiles(dust, rain, poa, (365,), phases=2, thin=3))[:2])[:, :, 0]; psd = np.log(c[2] / c[0]) / 2 / learned.Z90; cap = float(np.median(learned.weights()["cap"])); base = [od.match_yearly(dust[:, i], rain[:, i], c[1, i], cap=cap) for i in range(len(name))]
T = pd.read_parquet(H + "/../build/tier2.parquet"); T = T[T.climate.isin(["CF", "DF"])]; ids = [i for i in sorted(T.system_id.unique()) if i % 2]; G = {i: T[T.system_id == i].set_index("date").asfreq("D") for i in ids}; roofs = pd.read_csv(f"{D}/pvdaq/rooftops.csv").set_index("system_id")
def tile(a, b):
    f = lambda v: int(np.floor(v / 10) * 10); t = json.load(open(f"{H}/../site/weather/{f(a)}_{f(b)}.json")); q = np.array(t["cells"]); i = int((((q - [a, b]) * [1, np.cos(np.radians(a))]) ** 2).sum(1).argmin()); n = t["days"]; g = lambda k, m: np.frombuffer(base64.b64decode(t[k]), "u1").reshape(-1, m)[i:i + 1]
    return {**t, "sun": g("sun", n), "rain": g("rain", (n + 1) // 2), "dust": g("dust", -(-n // t["block"]))}
tiles = [tile(a, b) for a, b in zip(la, lo)]; a_, of = map(int, SH.split("/")); cases, meta = [], []; b64 = lambda x: base64.b64encode(np.ascontiguousarray(x).tobytes()).decode(); nul = lambda v: [None if not np.isfinite(x) else round(float(x), 6) for x in v]
def draw(n):
    rng = np.random.default_rng(50000 + n); i = ids[rng.integers(len(ids))]; j = int(rng.integers(len(name))); g = G[i]; days = min([90, 180, 365, 730][n // of % 4], len(g)); s = rng.integers(0, len(g) - days + 1); g = g.iloc[s:s + days]; k = min(g.index[0].dayofyear, 365) - 1; k += 365 * int(rng.integers(0, 2)) if days <= 365 else 0; ix = np.arange(k, k + days); ib = np.arange(k - 365, k) % 1096
    every = [0, 30, 60, 120][rng.integers(4)]; cl = np.zeros(days, bool)
    if every: cl[rng.integers(0, every)::every] = True
    return rng, i, j, g, days, ix, ib, every, cl
P = [draw(n) for n in range(a_, int(CASES), of)]
sunstore = weather._archive("nasa-power/syn1deg/temporal/power_syn1deg_daily_temporal_lst.zarr")["ALLSKY_SFC_SW_DWN"]; temp = np.load(f"{D}/temp.npy", mmap_mode="r"); mon = np.arange("2023-01-01", "2026-01-01", dtype="datetime64[D]").astype("datetime64[M]").astype(int) % 12
with ThreadPoolExecutor(16) as ex: suns = list(ex.map(lambda p: sunstore.sel(lat=roofs.lat[p[1]], lon=roofs.lon[p[1]], method="nearest").sel(time=slice(str(p[3].index[0].date()), str(p[3].index[-1].date()))).values * .024, P))
for (rng, i, j, g, days, ix, ib, every, cl), sun in zip(P, suns):
    z = rng.normal(); th = np.exp(rng.uniform(0, np.log(15))); keep, hand, land = rng.uniform(0, .5), rng.uniform(0, .15), rng.gamma(2, .5, 365 + days); m = 0.; tr = np.empty(days); du, ra = dust[:, j], rain[:, j]
    for t, x in enumerate(np.r_[ib, ix]):
        if t >= 365 and cl[t - 365]: m *= hand
        m = (m * keep if ra[x] >= th else m) + base[j] * np.exp(psd[j] * z) * du[x] * land[t]
        if t >= 365: tr[t - 365] = m
    tr = hsu_loss(tr, cap); y = g.kwh.values * (1 - tr); e = g.clean.values; w = np.nan_to_num(e); r = roofs.loc[i]
    try: f = od.fit(y, e, du[ix], ra[ix], base[j], psd[j], cl, (du[ib], ra[ib]), g.index.dayofyear.values, cap)
    except ValueError: continue
    meta.append(dict(roof=int(i), place=name[j], days=days, every=every, truth=float((tr * w).sum() / w.sum()), python=od.lost(f, e).tolist(), prior=od.lost(dict(loss=f["prior"], p=np.ones(f["prior"].shape[1])), e).tolist()))
    s = tiles[j]["sun"].copy(); s[0, ix] = sun_byte(sun); ii, jj = int(round((r.lat + 90) / .5)), int(round((r.lon + 180) / .625)) % 576; Q = np.array([temp[::7, ii, jj][mon[::7] == q].mean() for q in range(12)])
    day = np.datetime64("2023-01-01") + ix; csv = "date,kwh,cleaned\n" + "".join(f"{d},{'' if not np.isfinite(v) else round(float(v), 3)},{'yes' if q else ''}\n" for d, v, q in zip(day, y, cl))
    cases.append(dict(same=dict(kwh=nul(y), clean=nul(e), dust=du[ix].tolist(), rain=ra[ix].tolist(), bd=du[ib].tolist(), br=ra[ib].tolist(), mult=base[j], sd=float(psd[j]), cap=cap, doy=g.index.dayofyear.tolist(), cleaned=[int(v) for v in cl]),
        page=dict(text=csv, lat=float(r.lat), lon=float(r.lon), kwp=float(r.kwp), tilt=float(r.tilt), azimuth=float(r.azimuth), roof=True, cap=cap, curve=dict(low=float(c[0, j]), mid=float(c[1, j]), high=float(c[2, j])), tile={**tiles[j], "cells": [[float(r.lat), float(r.lon)]], "sun": b64(s), "rain": b64(tiles[j]["rain"]), "dust": b64(tiles[j]["dust"]), "temp": b64(np.clip(np.rint((Q + 60) * 2), 0, 255).astype("u1"))})))
res = json.loads(subprocess.run(["node", "-e", NODE, H], input=json.dumps(cases), capture_output=True, text=True, check=True).stdout); json.dump([{**m, **r} for m, r in zip(meta, res)], open(OUT, "w"))
