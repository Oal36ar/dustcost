"""What does a dirty solar array cost here? Physics + money, daily steps, plain numpy.

Dust landing on glass and light blocked: Coello & Boyle (2019), doi 10.1109/JPHOTOV.2019.2919628 (pvlib's soiling.hsu).
Arrays are (days, ...) so one site and the whole planet use the same code.
"""
import numpy as np
from math import pi

INTERVALS = (7, 14, 30, 60, 90, 180, 365)      # days between cleanings; 365 = "left for a year"
V25, V10 = 0.0009, 0.004                        # deposition velocities, m/s (pvlib defaults)
PR = 0.80                                       # performance ratio of a CLEAN system

def _erf(x):  # Abramowitz & Stegun 7.1.26, |error| < 1.5e-7, x >= 0
    t = 1 / (1 + 0.3275911 * x)
    return 1 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * np.exp(-x * x)

def hsu_loss(mass, cap=0.3437):
    """Fraction of light lost for dust mass in g/m2. Published model is validated to about 10 g/m2 (31% loss)."""
    return cap * _erf(0.17 * np.maximum(mass, 0) ** 0.8473 * 0.3437 / cap)       # cap: most light dust can block; same slope at low mass

def default_tilt(lat):
    return np.clip(np.abs(lat), 10, 35)

def daily_dust(pm25, pm10, tilt):
    """g/m2 landing per day. pm in ug/m3."""
    return (pm25 * V25 + np.maximum(pm10 - pm25, 0) * V10) * 86400e-6 * np.cos(np.radians(tilt))

FIT_A, FIT_B = 2.67, 0.3                        # field correction, scripts/validate2.py: 12 places, leave-one-out error x/1.55
SCENARIOS = dict(low=dict(k=0.5, rain_mm=1.0), mid=dict(k=1.0, rain_mm=1.0), high=dict(k=2.0, rain_mm=5.0))

def site_factor(dust):
    """Satellite-model dust gives far too little soiling, and exaggerates the contrast between dusty and clean regions.
    This correction, fitted to field measurements, multiplies the daily dust by A * (site mean / 0.02)^(b-1)."""
    return FIT_A * (np.maximum(np.asarray(dust).mean(0), 1e-3) / 0.02) ** (FIT_B - 1)

def scenario_curves(dust, rain, poa, local_factor=None, **kw):
    """Loss curves for low / mid / high. local_factor (from fit_dust_factor) replaces the global correction."""
    f = site_factor(dust) if local_factor is None else local_factor
    return {n: loss_curve(dust, rain, poa, factor=f * c["k"], rain_mm=c["rain_mm"], **kw) for n, c in SCENARIOS.items()}

def simulate(dust, rain, every=None, phase=0, rain_mm=1.0, factor=1.0, clean_days=None, cap=0.3437):
    """Daily light-loss fraction. Rain >= rain_mm in a day washes the array; cleaning resets it."""
    m = np.zeros(dust.shape[1:]); out = np.empty(dust.shape, "f4"); clean = set(clean_days or ())
    for d in range(len(dust)):
        if (every and (d + phase) % every == 0) or d in clean: m = np.zeros_like(m)
        m = np.where(rain[d] >= rain_mm, 0, m + factor * dust[d])
        out[d] = hsu_loss(m, cap)
    return out

def plane_of_array(ghi, lat, doy, tilt):
    """Daily kWh/m2 on an equator-facing tilted plane (Erbs daily diffuse + Liu-Jordan). ghi in kWh/m2/day."""
    lat = np.asarray(lat, "f8"); s = np.where(lat >= 0, 1, -1)
    ph, b = np.radians(lat), np.radians(tilt)
    d = np.radians(23.45 * np.sin(2 * pi * (284 + doy) / 365)).reshape((-1,) + (1,) * lat.ndim)
    ws = np.arccos(np.clip(-np.tan(ph) * np.tan(d), -1, 1)); pt = ph - s * b
    wt = np.minimum(ws, np.arccos(np.clip(-np.tan(pt) * np.tan(d), -1, 1)))
    e0 = 1 + 0.033 * np.cos(2 * pi * doy / 365).reshape(d.shape)
    h0 = 24 / pi * 1.3608 * e0 * (np.cos(ph) * np.cos(d) * np.sin(ws) + ws * np.sin(ph) * np.sin(d))
    kt = np.clip(ghi / np.maximum(h0, 0.05), 0, 0.85)
    fd = np.where(kt < 0.17, 0.99, np.clip(1.188 - 2.272 * kt + 9.473 * kt**2 - 21.865 * kt**3 + 14.648 * kt**4, 0.2, 0.99))
    den = np.cos(ph) * np.cos(d) * np.sin(ws) + ws * np.sin(ph) * np.sin(d)
    rb = np.where(den > 0.02, (np.cos(pt) * np.cos(d) * np.sin(wt) + wt * np.sin(pt) * np.sin(d)) / np.maximum(den, 0.02), 1)
    return ghi * ((1 - fd) * np.clip(rb, 0, 5) + fd * (1 + np.cos(b)) / 2 + 0.2 * (1 - np.cos(b)) / 2)

def loss_curve(dust, rain, poa, intervals=INTERVALS, phases=4, **kw):
    """Energy-weighted loss fraction for each cleaning interval, averaged over start dates."""
    e = poa / np.maximum(poa.sum(0), 1e-9)
    return np.array([np.mean([(simulate(dust, rain, n, int(p * n / phases), **kw) * e).sum(0) for p in range(phases)], 0) for n in intervals])

def economics(curve, yield_kwh, kwp, price, clean_cost, intervals=INTERVALS, lost=None):
    """Yearly cost of dust + cleaning. price per kWh; clean_cost for one full cleaning, same currency.
    lost: function, share of light lost -> money a year, when a lost kWh is not simply worth `price` (see money.py)."""
    n = np.arange(intervals[0], intervals[-1] + 1)
    loss = np.interp(np.log(n), np.log(intervals), curve); worth = yield_kwh * kwp * price
    dirt, wash = loss * worth if lost is None else np.interp(loss, np.linspace(0, .8, 81), [lost(v) for v in np.linspace(0, .8, 81)]), np.where(n == 365, 0, 365 / n * clean_cost); tot = dirt + wash; i = int(tot.argmin())
    return dict(best_days=int(n[i]), worth=worth, uncleaned_loss=float(dirt[-1]), uncleaned_kwh=float(loss[-1] * yield_kwh * kwp),
                best_total=float(tot[i]), saving=float(tot[-1] - tot[i]), n=n, dirt=dirt, wash=wash, total=tot)

def fit_dust_factor(kwh, poa, dust, rain, clean_days, grid=np.geomspace(0.2, 5, 65)):
    """Calibrate to one plant: find the dust multiplier that best explains daily kWh, given irradiance and cleaning dates.
    Returns (factor, low, high): bounds from a weekly block bootstrap."""
    ok = np.isfinite(kwh) & (poa > 1); y = np.where(ok, kwh / np.maximum(poa, 1e-9), 0)
    x = np.array([1 - simulate(dust, rain, None, factor=f, clean_days=clean_days) for f in grid])
    def best(w):
        a = (x * y * w).sum(1) / (x * x * w).sum(1)
        return grid[(((y - a[:, None] * x) ** 2) * w).sum(1).argmin()]
    rng = np.random.default_rng(0); wk = np.arange(len(y)) // 7
    bs = [best(ok * np.bincount(rng.integers(0, wk[-1] + 1, wk[-1] + 1), minlength=wk[-1] + 1)[wk]) for _ in range(200)]
    return float(best(ok * 1.0)), float(np.percentile(bs, 5)), float(np.percentile(bs, 95))
