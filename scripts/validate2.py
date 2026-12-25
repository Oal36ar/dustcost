"""Correction factor = A * (site mean dust)^(b-1), fitted on dry rates; tested leave-one-place-out, then on unseen long-exposure losses."""
import sys, os; sys.argv[1:] = ["../dustcost_data", "build"]; sys.path.insert(0, "scripts"); sys.path.insert(0, ".")
import io, contextlib, numpy as np
with contextlib.redirect_stdout(io.StringIO()): from validate import *
nm = np.array(names); D = dust.mean(0)
def rate(fac, idx=slice(None)):
    c = np.cumsum(np.vstack([np.zeros(dust.shape[1]), dust * fac]), 0); l = dc.hsu_loss(c[14:] - c[:-14]) / 14 * 100; out = []
    for i, r in enumerate(R):
        a, b = (int(v) - 1 for v in r["months"].split("-")); m = mon[:len(l)]; k = (m >= a) & (m <= b) if a <= b else (m >= a) | (m <= b); out.append(l[k, i].mean())
    return np.array(out)
As, bs = np.geomspace(.1, 8, 45), np.linspace(0, 1, 11); E = np.array([[np.log(rate(A * (D / .02) ** (b - 1)) / obs) for b in bs] for A in As])
def fit2(w): s = ((E ** 2) * w).sum(-1); return np.unravel_index(s.argmin(), s.shape)
i, j = fit2(W); loo2 = np.array([E[fit2(W * (nm != n))][k] for k, n in enumerate(nm)]); site = np.array([abs(loo2[nm == v].mean()) for v in u])
print(f"A={As[i]:.2f} b={bs[j]:.1f}  in-sample x/{s(E[i,j]):.2f}  leave-one-out x/{s(loo2):.2f}  within 2x: {np.mean(site<np.log(2)):.0%}, within 1.5x: {np.mean(site<np.log(1.5)):.0%}")
print("folds:", sorted({(round(float(As[a]),2), round(float(bs[b]),1)) for a, b in (fit2(W * (nm != n)) for n in u)}))
# unseen: (name, lat, lon, start month, days, kind, measured %)
H = [("Santiago, year mean",-33.4,-70.7,1,365,"mean",7),("Calama (high Atacama) year, <=3",-22.45,-68.9,1,365,"mean",3),("Arica-Iquique coast year, worst 39",-20.2,-70.1,1,365,"mean",39),
 ("Laghouat Algeria, Feb-Aug mean",33.78,2.83,2,181,"mean",13.4),("Doha, 6 months end",25.3,51.4,6,181,"end",43),("Al Ain, 3 months end",24.2,55.7,4,107,"end",13),("Nairobi, 90 days",-1.3,36.8,7,90,"end",12),
 ("Aswan, 21 days",24.1,32.9,6,21,"end",5),("Taxila, 6 weeks",33.7,72.8,10,42,"end",6.74),("Muscat, 72-day cycle mean",23.6,58.4,7,72,"mean",31.1),("Khartoum, 3 months (4.3-16.8)",15.5,32.6,3,90,"end",10),
 ("Kalkbult SA, July mean",-30.2,24.1,7,31,"mean",1),("Malaga, year mean",36.7,-4.5,1,365,"mean",4),("Alice Springs, 14 dry days <=0.56",-23.8,133.9,6,14,"dry",.56),("Diass, 14 days",14.6,-17.1,2,14,"dry",12)]
la2, lo2 = np.array([h[1] for h in H]), np.array([h[2] for h in H]); q25, q10, rn, po, ti = load(la2, lo2); d2 = daily_dust(q25, q10, ti)
for lab, fac in (("raw", np.ones(len(H))), ("corrected", As[i] * (d2.mean(0) / .02) ** (bs[j] - 1))):
    P = []
    for k, h in enumerate(H):
        v = []
        for y in (2023, 2024, 2025):
            a = int((np.datetime64(f"{y}-{h[3]:02d}-01") - np.datetime64("2023-01-01")).astype(int)); z = slice(a, a + h[4]); l = dc.simulate(d2[z][:, k], rn[z][:, k] * (h[5] != "dry"), factor=fac[k]); v.append(((l * po[z][:, k]).sum() / po[z][:, k].sum() if h[5] == "mean" else l[-1]) * 100)
        P.append(np.mean(v))
    P = np.array(P); O = np.array([h[6] for h in H]); e = np.log(P / O); print(f"\n{lab}: unseen sites typical error x/{np.exp(np.sqrt((e**2).mean())):.2f}, bias x{np.exp(e.mean()):.2f}, within 2x {np.mean(abs(e)<np.log(2)):.0%}")
    if lab == "corrected":
        for h, p in zip(H, P): print(f"  {h[0]:38s} measured {h[6]:5.1f}  model {p:5.1f}")

S = {n: [] for n in dc.SCENARIOS}; F = dc.site_factor(d2)
for n, c in dc.SCENARIOS.items():
    for k, h in enumerate(H):
        v = []
        for y in (2023, 2024, 2025):
            a = int((np.datetime64(f"{y}-{h[3]:02d}-01") - np.datetime64("2023-01-01")).astype(int)); z = slice(a, a + h[4]); l = dc.simulate(d2[z][:, k], rn[z][:, k] * (h[5] != "dry"), factor=F[k] * c["k"], rain_mm=c["rain_mm"]); v.append(((l * po[z][:, k]).sum() / po[z][:, k].sum() if h[5] == "mean" else l[-1]) * 100)
        S[n].append(np.mean(v))
inn = [(a <= o <= b) for a, b, o in zip(S["low"], S["high"], O)]; print(f"\nlow-high range contains the measured value at {sum(inn)} of {len(H)} unseen cases")
for h, a, b, o, i in zip(H, S["low"], S["high"], O, inn): print(f"  {'in ' if i else 'OUT'} {h[0]:38s} {a:5.1f} - {b:5.1f}  measured {o}")
