"""Your own daily kWh in, the energy dust cost you out.

    log(actual / expected) = size error + ageing + season + slow drift + log(1 - dust) + daily noise

Expected output comes from chain.py. The dust curve follows the physics in model.py, starting from the global estimate for the place.
The dust rate may change through the record: a dusty harvest or a fire year is not like the next one. A thousand possible dust histories start from what the
global model believes and are moved step by step towards the data (sequential Monte Carlo). Everything else is Gaussian given the history, so it is solved exactly. Plain numpy.
"""
import numpy as np
from . import money
from .model import hsu_loss

# Spreads of what is not dust, set on development roofs only (scripts/own_data_check.py, which scores other roofs)
SIZE, AGEING, SEASON, HALF, DRIFT_DAYS, CLOUD = 0.25, 0.020, 0.10, 0.03, 20.0, 2.0
WASH = np.array([1, 2.5, 5, 10, 20.0]); WASH_P = np.array([.15, .25, .3, .2, .1])      # rain (mm in a day) that washes the panels
LEFT = np.array([0, .4]); LEFT_P = np.array([.65, .35])                                 # share of the dust such rain leaves behind
HAND = 0.15                                                                          # most that hand washing leaves behind
TRUST = 0.5           # evidence is discounted, because real dust and satellite rain do not follow the rules exactly
VARY, KNOT, MEMORY = 0.7, 45, 90.0      # log spread of the dust rate over time, days between knots, days it takes to forget
DRIFTS, DRIFT_P = (.025, .045, .08), (.35, .45, .2)                                       # how much roofs wander for reasons that are not dust
PARTICLES = 800
MIN_DAYS = 45

def histories(dust, rain, mult, wash, left, clean=None, start=None, cap=.5, hand=0):
    """Daily loss for every combination given as equal-length arrays. dust, rain: days. mult: one per history, or days x histories. clean: True on days the panels were washed by hand, before that day's output."""
    n = mult.shape[-1]; rate = mult if mult.ndim == 2 else np.broadcast_to(mult, (len(dust), n)); m = np.zeros(n) if start is None else start.copy(); out = np.empty((len(dust), n), "f4")
    for d in range(len(dust)):
        if clean is not None and clean[d]: m = m * hand
        m = np.where(rain[d] >= wash, m * left, m) + rate[d] * dust[d]; out[d] = m
    return hsu_loss(out, cap), m

def match_yearly(dust, rain, loss, wash=5.0, cap=.5):
    """Dust multiplier that makes a never-cleaned system lose `loss` on average, so the physics starts from the global estimate."""
    k = np.geomspace(.01, 100, 60); y = histories(dust, rain, k, np.full(60, wash), np.zeros(60), cap=cap)[0][min(60, len(dust) // 3):].mean(0); return float(np.exp(np.interp(np.log(loss), np.log(np.maximum(y, 1e-9)), np.log(k))))

def _cov(t, noise, drift, doy):
    s = [np.sin(2 * np.pi * doy / 365.25), np.cos(2 * np.pi * doy / 365.25), np.sin(4 * np.pi * doy / 365.25), np.cos(4 * np.pi * doy / 365.25)]; yr = (t - t.mean()) / 365.25
    C = SIZE ** 2 + AGEING ** 2 * np.outer(yr, yr) + drift ** 2 * np.exp(-np.abs(t[:, None] - t) / DRIFT_DAYS)
    for v, sd in zip(s, (SEASON, SEASON, HALF, HALF)): C += sd ** 2 * np.outer(v, v)
    C[np.diag_indices(len(t))] += noise ** 2; return C

def fit(kwh, expected, dust, rain, prior_mult, prior_sd, cleaned=None, before=None, doy=None, cap=.5, trust=TRUST, particles=PARTICLES, seed=0, through=None):
    """kwh, expected (clean output), dust, rain: one value per day, nan where missing. before: (dust, rain) for the year up to the first day.
    through: (dust levels, days) table of output left at each dust level, when the inverter limit hides part of the dust; None = output falls as fast as light.
    prior_mult, prior_sd: middle and log spread of the global estimate. Returns a dict with the chance of each history and what follows from it."""
    T = len(kwh); cleaned = np.zeros(T, bool) if cleaned is None else np.asarray(cleaned, bool); doy = np.arange(T) if doy is None else np.asarray(doy)
    q = np.where((expected > 0) & (kwh > 0), kwh / np.where(expected > 0, expected, 1), np.nan); mid = np.nanmedian(q); fault = (q < .35 * mid) | (np.isfinite(kwh) & (expected > 0) & (kwh <= 0))
    ok = np.isfinite(q) & ~fault & (q < 2.5 * mid); t = np.flatnonzero(ok).astype(float)
    if len(t) < MIN_DAYS: raise ValueError(f"only {len(t)} usable days; at least {MIN_DAYS} are needed")
    left_log = (lambda v: np.log1p(-v)) if through is None else (lambda v, tab=through[:, ok]: np.log(np.maximum(money._at(tab, v), 1e-3)).astype("f4"))
    rng = np.random.default_rng(seed); N = particles; T0 = 0 if before is None else len(before[0]); at = np.arange(0, T0 + T + KNOT, KNOT); hat = np.maximum(1 - abs(np.arange(T0 + T)[:, None] - at) / KNOT, 0)
    time = hat @ np.linalg.cholesky(np.exp(-abs(at[:, None] - at) / MEMORY) + 1e-9 * np.eye(len(at))); time = (time / np.sqrt((time ** 2).sum(1, keepdims=True))).astype("f4")     # turns independent normals into a slowly changing rate
    P = 5; edges = np.cumsum(WASH_P)[:-1]
    def world(x):       # everything unknown about dust, as independent standard normals x: (5 + knots, histories)
        u = _phi(x[1:P]); rate = prior_mult * np.exp(prior_sd * x[0] + VARY * (time @ x[P:])); w = WASH[np.searchsorted(edges, u[0])]; left = np.where(u[1] < LEFT_P[0], 0, .8 * (u[1] - LEFT_P[0]) / LEFT_P[1]); start = u[2] > .5; hand = HAND * u[3]
        m0 = histories(*before, rate[:T0], w, left, cap=cap)[1] * start if T0 else np.zeros(x.shape[1]); L, end = histories(dust, rain, rate[T0:], w, left, cleaned, m0, cap, hand)
        return dict(loss=L, end=end, rate=rate[T0:], m0=m0, wash=w, left=left, hand=hand, mult=prior_mult * np.exp(prior_sd * x[0]))
    y = np.log(q[ok]); top = np.array([np.max(expected[max(0, i - 15):i + 16], where=np.isfinite(expected[max(0, i - 15):i + 16]), initial=1e-9) for i in np.flatnonzero(ok)])
    shape = 1 + CLOUD * np.clip(1 - expected[ok] / top, 0, 1); heavy = np.ones(len(t)); d = doy[ok].astype(float)
    x0 = rng.standard_normal((P + len(at), N)); first = world(x0); ref = y - left_log(np.median(first["loss"][ok], 1))
    noise = max(1.48 * np.median(abs(np.diff(ref))) / 2 ** .5 / np.median(shape), .01); drift = .04
    def tune(ref, noise, drift, heavy):       # noise size, drift size and outlying days around one dust history
        def score(n, f): C = _cov(t, n * shape * heavy, f, d); K = np.linalg.cholesky(C); u = np.linalg.solve(K, ref); return -(u @ u) / 2 - np.log(np.diag(K)).sum() - np.log(f / .04) ** 2 / 2 / .5 ** 2, K, C
        for step in (1.5, 1.2):
            for _ in range(4):
                c = [(score(n, f)[0], n, f) for n, f in ((noise, drift), (noise * step, drift), (noise / step, drift), (noise, drift * step), (noise, drift / step))]; b = max(c)
                if b[1:] == (noise, drift): break
                noise, drift = b[1:]
        K, C = score(noise, drift)[1:]; e = (noise * shape * heavy) ** 2 * np.linalg.solve(C, ref); return noise, drift, np.sqrt((4 + (e / (noise * shape)) ** 2) / 5).clip(1)      # Student-t, 4 degrees of freedom
    for stage in range(2):         # the second pass re-tunes the noise around the dust found in the first
        noise, drift, heavy = tune(ref, noise, drift, heavy); C = _cov(t, noise * shape * heavy, drift, d); Q = []; n = N if stage else N // 2
        for f_, pf in zip(DRIFTS, DRIFT_P): Kf = np.linalg.cholesky(_cov(t, noise * shape * heavy, f_, d)); Q.append((np.linalg.inv(Kf).astype("f4"), np.log(pf) - np.log(np.diag(Kf)).sum()))
        yw = y.astype("f4")
        def chi(v):       # every dust history is judged under every drift size, so a sag is not called drift before dust gets a hearing
            z = yw[:, None] - left_log(v["loss"][ok]); return np.logaddexp.reduce([k - ((Wq @ z) ** 2).sum(0).astype("f8") / 2 for Wq, k in Q])
        x = x0[:, :n].copy(); v = world(x); ll = chi(v); b, beta = 0.0, .5
        while b < trust:
            lo, hi = b, trust; ess = lambda c: (lambda w: w.sum() ** 2 / (w ** 2).sum())(np.exp((c - b) * (ll - ll.max())))
            if ess(hi) < .5 * n:
                for _ in range(25): mid_ = (lo + hi) / 2; lo, hi = (mid_, hi) if ess(mid_) > .5 * n else (lo, mid_)
                nb = max(lo, b + 1e-5)
            else: nb = trust
            w = np.exp((nb - b) * (ll - ll.max())); b = nb; k = np.searchsorted(np.cumsum(w) / w.sum(), (rng.random() + np.arange(n)) / n).clip(max=n - 1); x, ll = x[:, k], ll[k]
            for move in range(4 if b < trust else 8):
                part = rng.random((len(x), n)) < (.4 if move % 2 else 1); new = np.where(part, (1 - beta ** 2) ** .5 * x + beta * rng.standard_normal(x.shape), x); ln = chi(world(new)); yes = np.log(rng.random(n)) < b * (ln - ll)
                x[:, yes], ll[yes] = new[:, yes], ln[yes]; beta = float(np.clip(beta * np.exp(yes.mean() - .3), .05, .95))
        v = world(x); ref = y - left_log(v["loss"][ok].mean(1))
    p = np.full(n, 1 / n); alpha = np.linalg.solve(C, y - left_log(v["loss"][ok]).mean(1)); size = float(np.exp(SIZE ** 2 * alpha.sum()))
    return dict(v, p=p, prior=first["loss"], ok=ok, fault=fault, noise=noise, drift=drift, size=size, z=x[0], cap=cap)

def _phi(x):
    """Normal cumulative probability (Abramowitz and Stegun 26.2.17, error below 1e-7)."""
    a = abs(x); k = 1 / (1 + .2316419 * a); q = np.exp(-a * a / 2) / 2.5066282746 * k * (.319381530 + k * (-.356563782 + k * (1.781477937 + k * (-1.821255978 + k * 1.330274429)))); return np.where(x >= 0, 1 - q, q)

def quantiles(v, p, q=(.1, .5, .9)):
    o = np.argsort(v); c = np.cumsum(p[o]); return np.interp(q, (c - p[o] / 2) / c[-1], v[o])

def lost(f, clean_kwh):
    """Low, middle, high of the share of clean energy lost over the record, counting only days with an expected value."""
    w = np.nan_to_num(clean_kwh); return quantiles((f["loss"] * w[:, None]).sum(0) / w.sum(), f["p"])

def after(f, dust, rain, clean_kwh, price, cost, every=None, picks=200, seed=0, lost=None):
    """What washing is worth from here, over a year of typical weather. dust, rain, clean_kwh: (days, years) for the next 365 days.
    lost: one function per year, daily loss -> money, when a lost kWh is not simply worth `price`.
    Returns money saved by washing today and never again, and yearly cost (dust plus washing) for each interval in `every`, one row per plausible history."""
    rng = np.random.default_rng(seed); g = rng.choice(len(f["p"]), picks, p=f["p"] / f["p"].sum()); h = f["hand"][g]; now, plans = [], {v: [] for v in every or ()}
    for y in range(dust.shape[1]):
        a = f["mult"][g] * np.exp(VARY * rng.standard_normal(picks)), f["wash"][g], f["left"][g]; cash = lost[y] if lost else (lambda L, e=clean_kwh[:, y:y + 1] * price: (L * e).sum(0)); no = histories(dust[:, y], rain[:, y], *a, start=f["end"][g], cap=f["cap"])[0]; yes = histories(dust[:, y], rain[:, y], *a, start=f["end"][g] * h, cap=f["cap"])[0]; now.append(cash(no) - cash(yes))
        for v in plans: c = np.zeros(len(dust), bool); c[::v] = v < 365; L = histories(dust[:, y], rain[:, y], *a, c, f["end"][g], f["cap"], h)[0] if v < 365 else no; plans[v].append(cash(L) + c.sum() * cost)
    return np.array(now), {v: np.array(x) for v, x in plans.items()}

def analyse(text, lat, lon, kwp, price=None, cost=None, tilt=None, azimuth=None, tracking=False, roof=False, tariff=None, dc_ac=1.2):
    """Everything from an owner's file to an answer. The file stays on this computer: only the location and dates are used to fetch weather."""
    from . import chain, learned, point, readcsv, weather; from .model import INTERVALS
    r = readcsv.read(text); day = r["date"]; one = np.timedelta64(1, "D"); s = chain.System(lat, lon, kwp, tilt, azimuth, tracking, "roof" if roof else "ground", dc_ac=dc_ac); tariff = tariff or (money.Tariff(price) if price is not None else None); price = tariff.buy if tariff else None; notes = list(r["notes"])
    if np.isfinite(r["kwh"]).sum() < MIN_DAYS: raise readcsv.BadFile(f"The file has {int(np.isfinite(r['kwh']).sum())} usable days. I need at least {MIN_DAYS}, and 90 or more is better.")
    if len(day) > 1500: notes.append("Used the most recent 1,500 days."); r = {k: v[-1500:] if k in ("date", "kwh", "cleaned", "sun") and v is not None else v for k, v in r.items()}; day = r["date"]
    if day[0] < np.datetime64("2001-02-01"): raise readcsv.BadFile("Weather records start in 2001; the file starts earlier.")
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(2) as pool: x, w = pool.submit(point.load_point, lat, lon, s.tilt), pool.submit(weather.hourly, lat, lon, day[0] - one, day[-1] + one); x, w = x.result(), w.result()
    h = chain.run(w, s); grab = lambda k: chain.daily(h, s, k).reindex(day).values; e = grab("downtime")
    if r["sun"] is not None:
        t = w["temp"].tz_localize(None).resample("D").mean().reindex(day).values; k = np.isfinite(r["sun"]); e = np.where(k, r["sun"] * kwp * .8 * (1 - .0035 * (np.nan_to_num(t, nan=20) - 5)), np.nan); notes.append("Used your own irradiance readings instead of satellite sunlight.")
    if not np.isfinite(e).any(): raise readcsv.BadFile("No satellite weather is available for these dates yet. It runs a few weeks to months behind.")
    late = int(np.isnan(e).sum()); notes += [f"{late} days have no sunlight data and were skipped."] if late else []
    y = np.where(np.isfinite(e), r["kwh"], np.nan); q = np.nanmedian(y / np.where(e > 0, e, np.nan))
    if r["sun"] is not None and np.isfinite(e).sum() < MIN_DAYS: raise readcsv.BadFile(f"The irradiance column covers only {int(np.isfinite(e).sum())} days. Remove it to use satellite sunlight instead.")
    if not .25 < q < 2.5: raise readcsv.BadFile(f"Your output is {q:.2g} times what a {kwp:g} kW system should make here. Please check the size (--kwp), the location and the energy unit.")
    dust, rain, real = point.daily_range(lat, lon, s.tilt, day[0] - 365 * one, day[-1], x); c = learned.curves(x, lat, lon, INTERVALS)[:, -1]; sd = float(np.log(c[2] / c[0]) / 2 / learned.Z90); cap = float(np.median(learned.weights()["cap"]))
    if not real[365:].all(): notes.append(f"Satellite dust was not available on {int((~real[365:]).sum())} days, so those use the usual dust for the time of year.")
    doy = (day - day.astype("datetime64[Y]")).astype(int) + 1; clean = r["cleaned"]
    table = money.hourly_table(h, s, day); whole = table.sum(2); part = np.where(whole[0] > 0, whole / np.where(whole[0] > 0, whole[0], 1), 1 - money.GRID[:, None]); hides = float(np.nanmax(np.nansum((part - 1 + money.GRID[:, None])[:17] * whole[0], 1)) / max(np.nansum(whole[0]), 1e-9))
    if hides <= .002: part = None; table = np.nan_to_num(table[0]) * (1 - money.GRID)[:, None, None]      # no clipping: output falls as fast as light
    cut = (lambda L: L) if part is None else (lambda L: 1 - money._at(part, L))      # light lost -> output lost
    f = fit(y, e, dust[365:], rain[365:], match_yearly(x["dust"][:, 0], x["rain"][:, 0], c[1], cap=cap), sd, clean, (dust[:365], rain[:365]), doy, cap, through=part)
    scale = np.where(f["ok"] & (whole[0] > 0), e * f["size"] / np.where(whole[0] > 0, whole[0], 1), 0); meter = money.Meter(np.nan_to_num(table) * np.nan_to_num(scale)[None, :, None], tariff, day, f["loss"] @ f["p"]) if tariff else None
    worth = []      # each marked wash: the same record without it
    for i in np.flatnonzero(clean): c2 = clean.copy(); c2[i] = False; L2 = histories(dust[365:], rain[365:], f["rate"], f["wash"], f["left"], c2, f["m0"], cap, f["hand"])[0]; worth.append((day[i], quantiles(np.where(f["ok"], e * f["size"], 0) @ (cut(L2) - cut(f["loss"])), f["p"]), quantiles(meter.lost(L2) - meter.lost(f["loss"]), f["p"]) if meter else None))
    base = np.where(f["ok"], e * f["size"], 0); O = cut(f["loss"]); kwh = base @ O; share = lost(dict(loss=O, p=f["p"]), base); before = lost(dict(loss=cut(f["prior"]), p=f["p"]), base); mid = O @ f["p"]; D = np.array([quantiles(v, f["p"]) for v in O])
    out = dict(date=day, ratio=y / np.where(e > 0, e, np.nan) / f["size"], daily=D, share=share, before=before, kwh=quantiles(kwh, f["p"]), days=int(f["ok"].sum()), size=f["size"], today=D[-1], cleaned=clean, rain=rain[365:], ok=f["ok"], fault_days=int(f["fault"].sum()),
        fault_kwh=float(np.nansum((e * f["size"] * (1 - mid) - y)[f["fault"]])), learned=1 - (share[2] - share[0]) / max(before[2] - before[0], 1e-9), notes=notes, actual=float(np.nansum(y)), price=price, cost=cost, lat=lat, lon=lon, kwp=kwp, fit=f, worth=worth, measured_total=float(np.nansum(y[f["ok"]])), drivers=[(chain.LABELS[k], float(np.nansum(grab(k)[f["ok"]]) - (np.nansum(grab(chain.STEPS[j - 1])[f["ok"]]) if j else 0))) for j, k in enumerate(chain.STEPS[:-1])])
    if meter:
        cash = meter.lost(f["loss"]); used, sold, refused = (float(v @ f["p"]) for v in meter.where(f["loss"])); out.update(cash=quantiles(cash, f["p"]), split=(used, sold, refused), tariff=tariff, each=float(cash @ f["p"]) / max(float(kwh @ f["p"]), 1e-9), hides=hides)
        if tariff.netting == "year" and len(day) < 330: notes.append("The file covers less than a year, so the yearly netting was worked out on the days you gave.")
        if tariff.limit is not None: notes.append("With an export limit, money figures are rougher: in tests on real customers the typical error was about 7% when the self-use share was known, 14% from daily use alone, and 24% with no export at all.")
    if price is not None and cost is not None:
        k0 = int((doy[-1]) % 365); ix = (k0 + np.arange(365)[:, None] + 365 * np.arange(3)) % len(x["dust"]); p = x["poa"][ix, 0]; year = float(np.nanmean(e) / max(np.mean([x["poa"][(np.arange(3) * 365 + d - 1) % len(x["poa"]), 0].mean() for d in doy[np.isfinite(e)]]), 1e-9))
        future = None
        if part is not None or not tariff.simple:      # next year hour by hour, with the same daily use
            from dataclasses import replace
            hw = chain.run(weather.hourly(lat, lon), s); t2 = tariff if tariff.simple else replace(tariff, self_use=None, use_kwh=float(meter.load.sum(1).mean())); fix = f["size"] * float(np.nansum(e) / max(np.nansum(whole[0][np.isfinite(e)]), 1e-9)); future = []
            for j in range(3): dd = x["dates"][ix[:, j]]; future.append(money.Meter(money.hourly_table(hw, s, dd) * fix, t2, dd).lost)
        now, plan = after(f, x["dust"][ix, 0], x["rain"][ix, 0], p * year * f["size"], price, cost, INTERVALS, lost=future); m = {v: float(z.mean()) for v, z in plan.items()}; best = min(m, key=m.get); out.update(now=np.quantile(now, (.1, .5, .9)), pays=float((now.mean(0) > cost).mean()), plan=m, best=best, saves=m[365] - m[best])
    return out

def say(a, money=""):
    """The answer in plain words, most useful first."""
    m = lambda v: f"{v:,.0f}{' ' + money if money else ''}"; R = lambda v, f: f"{f(v[1])} (80% range {f(v[0])} to {f(v[2])})"; L = []; p = a["price"]
    if p is not None: L.append(f"Dust cost you about {R(a['cash'], m)} over the {a['days']} days I could use.")
    if p is not None and a["each"] < .98 * p:
        t = a["tariff"]; tot = max(sum(a["split"]), 1e-9); u, e, z = (v / tot for v in a["split"]); unit = f" {money}" if money else ""
        L.append(f"A kWh lost to dust cost you {a['each']:.3f}{unit} on average, not the {t.buy:g}{unit} you pay for one. " + (f"You would have used {u:.0%} of the lost energy yourself and exported {e:.0%}" + (f"; the grid would have refused {z:.0%}" if z > .005 else "") + "." if t.netting == "hour" else f"Your exports earn full-price credits only up to what you use in a {t.netting}."))
    if a.get("hides", 0) > .002: L.append("Your inverter runs full in some hours. Dust in those hours costs nothing, and that is taken into account.")
    L.append(f"Energy lost to dust: {R(a['kwh'], lambda v: f'{v:,.0f} kWh')}, or {R(a['share'], lambda v: f'{v:.1%}')} of clean output."); L.append(f"On the last day of the file: {R(a['today'], lambda v: f'{v:.1%}')} of output was being lost.")
    if a["worth"]:
        v = sum(w[1][1] for w in a["worth"]); n = len(a["worth"]); c = sum(w[2][1] for w in a["worth"]) if p is not None else 0; L.append(f"Your {n} marked wash{'es' if n > 1 else ''} won back about {v / n:,.0f} kWh each during this record" + (f", worth {m(c / n)}" + (f" against a cost of {m(a['cost'])}." if a['cost'] is not None else ".") + f"" if p is not None else "."))
    if "pays" in a:
        L.append(f"Washing once now would save about {R(a['now'], m)} over the next year and costs {m(a['cost'])}. Chance that it pays: {'over 95%' if a['pays'] > .95 else 'under 5%' if a['pays'] < .05 else format(a['pays'], '.0%')}, if the coming year is typical.")
        L.append("Cheapest routine: " + (f"leave it to the rain. No regular washing schedule I tried beats that." if a["best"] >= 365 else f"wash about every {a['best']} days, saving about {m(a['saves'])} a year compared with never washing."))
    o = a["size"] - 1; L.append(f"Not dust: once dust is removed, your system makes {abs(o):.0%} {'less' if o < 0 else 'more'} than the standard estimate for its size. " + ("Shade, wiring, tilt, faults or a wrong size entry can cause this." if o < -.08 else "That is within the normal spread." if o < .15 else "Check that the size you entered is right."))
    if a["fault_days"]: L.append(f"Likely faults or outages: {a['fault_days']} days, about {a['fault_kwh']:,.0f} kWh. These are not counted as dust.")
    if a["learned"] < .25: L.append("Your file narrowed the global estimate only a little. A record with rain or a marked wash day in it would help most; washing one row and comparing it with its neighbour is better still.")
    return L + ["Note: " + n for n in a["notes"]]
