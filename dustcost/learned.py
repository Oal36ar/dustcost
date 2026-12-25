"""The learned model: Coello-Boyle dust physics whose parameters, and whose errors, were learned from field measurements.

log(loss) = log physics(dust; a, b, cap, rain) + g(climate),   g ~ Gaussian process over (dust, humidity, wind, fine share, rain days)
Every prediction averages over posterior draws, so it comes with a range. Plain numpy; trained by scripts/train.py."""
import os, numpy as np
from .model import _erf
RAIN = np.array([0.3, 1, 2, 5, 10, 20.0]); K = 24
FEATS = ("log_dust", "humidity", "wind", "fine_share", "rain_days")
LOW_DUST = np.log(.008 / .02)
LOW_DUST_NOTE = "Caution: satellites show modest dust here. In the US, at this dust level, the global model read about 5 times too high. Other places like this have few readings to check against (docs/3-dust-check.md)."
_W = None
def weights():
    global _W
    if _W is None: _W = {k: v for k, v in np.load(os.path.join(os.path.dirname(__file__), "weights.npz")).items()}
    return _W

def climate(dust_flat, temp, dew, wind, pm25, pm10, rain):
    """Site climate from daily (days, sites) arrays; dust_flat is daily_dust(..., tilt=0)."""
    es = lambda x: np.exp(17.625 * x / (243.04 + x))
    return np.stack([np.log(np.maximum(dust_flat.mean(0), 1e-3) / .02), np.minimum(es(dew) / es(temp), 1).mean(0), wind.mean(0), pm25.mean(0) / np.maximum(pm10.mean(0), 1), (rain >= 1).mean(0)], -1)

def mass_quantiles(dust, rain, poa, intervals, phases=4, thin=1):
    """(sites, intervals, rain thresholds, K): energy-weighted quantiles of piled-up dust, the summary the model was trained on."""
    T, n = dust.shape; days = np.arange(0, T, thin); out = np.empty((n, len(intervals), len(RAIN), K), "f4"); q = (np.arange(K) + .5) / K; w = np.tile(poa[days], (phases, 1)).astype("f4")
    for t, r in enumerate(RAIN):
        wet = rain >= r
        for i, v in enumerate(intervals):
            M = np.empty((phases, len(days), n), "f4")
            for p in range(phases):
                m = np.zeros(n, "f4"); ph = int(p * v / phases)
                for d in range(T):
                    m = np.where(wet[d], 0, (0 if (d + ph) % v == 0 else m) + dust[d])
                    if d % thin == 0: M[p, d // thin] = m
            M = M.reshape(-1, n); o = M.argsort(0); c = np.cumsum(np.take_along_axis(w, o, 0), 0); c /= np.maximum(c[-1], 1e-9); s = np.take_along_axis(M, o, 0)
            for k, u in enumerate(q): out[:, i, t, k] = s[np.minimum((c < u).sum(0), len(s) - 1), np.arange(n)]
    return out

def posterior(X, Q):
    """Mean and variance of log(loss), one row per posterior draw. X (n, 5) climate; Q (n, intervals, rain, K). Returns m (draws, n, intervals), v (draws, n), support (n)."""
    W = weights(); Z = (X - W["mu"]) / W["sd"]; n = len(Z); D = len(W["a"]); m = np.empty((D, n, Q.shape[1]), "f4"); v = np.empty((D, n), "f4"); sup = np.zeros(n); g = np.log(RAIN)
    for d in range(D):
        lf = W["a"][d] + W["b"][d] * X[:, 0]; cap = W["cap"][d]; i = int(np.clip(np.searchsorted(g, W["lr"][d]) - 1, 0, len(g) - 2)); u = np.clip((W["lr"][d] - g[i]) / (g[i + 1] - g[i]), 0, 1)
        L = (cap * _erf(.17 * np.maximum(Q[:, :, i:i + 2] * np.exp(lf)[:, None, None, None], 1e-7) ** .8473 * .3437 / cap)).mean(-1); base = np.log((1 - u) * L[..., 0] + u * L[..., 1])
        ks = W["g"][d] ** 2 * np.exp(-(((Z[:, None] - W["Z"][None]) / W["ell"][d]) ** 2).sum(-1) / 2); m[d] = base + (ks @ W["alpha"][d])[:, None]
        e = np.maximum(W["g"][d] ** 2 - ((ks @ W["iC"][d]) * ks).sum(-1), 0); v[d] = e + W["tau"][d] ** 2; sup += 1 - e / W["g"][d] ** 2
    return m, v, sup / D

Z90 = 1.2816
def summarise(m, v):
    """10th, 50th, 90th percentiles of loss for a site. Draws are pooled as one normal in log space; loss is capped at 95%."""
    mu = m.mean(0); sd = np.sqrt(m.var(0) + v.mean(0)[:, None]); return np.minimum(np.exp(np.stack([mu - Z90 * sd, mu, mu + Z90 * sd])), .95)

US_FACTOR, US_SD, FADE_KM = np.exp(-1.60), 0.40, 500      # scripts/us_correction.py. FADE_KM is an assumption: dust does not stop at a border
US = np.array([[-124.7,48.4],[-123.0,48.3],[-122.8,49],[-95.2,49],[-94.6,48.7],[-89.6,48.0],[-88.4,48.3],[-84.8,46.8],[-82.5,45.3],[-82.4,43.0],[-83.1,42.1],[-82.7,41.6],[-79.0,42.7],[-79.1,43.4],[-76.8,43.6],[-75.0,45.0],[-71.5,45.0],[-70.3,46.0],[-69.2,47.4],[-68.3,47.3],[-67.8,45.7],[-67.0,44.8],[-70.6,43.0],[-69.9,41.6],[-74.0,40.4],[-75.5,35.2],[-81.2,31.5],[-80.0,26.8],[-80.4,25.1],[-81.8,25.9],[-82.9,27.8],[-84.0,30.0],[-89.4,29.0],[-94.0,29.6],[-97.1,27.8],[-97.2,25.9],[-99.2,26.4],[-101.4,29.8],[-103.2,29.0],[-104.7,30.1],[-106.5,31.8],[-108.2,31.8],[-108.2,31.3],[-111.1,31.3],[-114.8,32.5],[-117.1,32.5],[-118.5,34.0],[-120.6,34.5],[-122.5,37.5],[-124.4,40.4],[-124.6,43.0]])     # rough outline of the 48 contiguous states, lon lat
def us_weight(lat, lon):
    """1 inside the contiguous US, falling to 0 at FADE_KM outside it."""
    la, lo = np.atleast_1d(np.asarray(lat, "f8")), np.atleast_1d(np.asarray(lon, "f8")); x, y = US.T; X, Y = np.roll(x, -1), np.roll(y, -1); w = np.zeros(len(la)); near = np.flatnonzero((la > 15) & (la < 58) & (lo > -135) & (lo < -55))
    f = np.linspace(0, 1, 20, endpoint=False)[:, None]; ex, ey = np.radians((x + f * (X - x)).ravel()), np.radians((y + f * (Y - y)).ravel())
    for i in near:
        cross = (y > la[i]) != (Y > la[i]); hit = lo[i] < (X - x) * (la[i] - y) / np.where(Y == y, 1e-9, Y - y) + x
        if (cross & hit).sum() % 2: w[i] = 1; continue
        a, o = np.radians(la[i]), np.radians(lo[i]); w[i] = max(0, 1 - 6371 * np.arccos(np.clip(np.max(np.sin(a) * np.sin(ey) + np.cos(a) * np.cos(ey) * np.cos(o - ex)), -1, 1)) / FADE_KM)
    return w
def local(c, lat, lon):
    """Correct (3, sites, intervals) curves for the US, where three independent sources read about a fifth of what the global model says. Widens the range."""
    w = us_weight(lat, lon)[None, :, None]; l = np.log(np.maximum(c, 1e-6)); extra = (Z90 * US_SD * w) ** 2; m = l[1:2]
    return np.where(w > 0, np.minimum(np.exp(np.concatenate([m - np.sqrt((m - l[:1]) ** 2 + extra), m, m + np.sqrt((l[2:] - m) ** 2 + extra)]) + w * np.log(US_FACTOR)), .95), c)
def curves(x, lat, lon, intervals):
    """Low, middle and high loss at one site for each cleaning interval, from point.load_point output."""
    return local(summarise(*posterior(x["climate"], mass_quantiles(x["dust"], x["rain"], x["poa"], intervals))[:2]), lat, lon)[:, 0]
def note(x, lat, lon):
    if us_weight(lat, lon)[0] > .5: return "Includes a US correction: readings from three US sources were about a fifth of the global model's estimate (docs/3-dust-check.md)."
    return LOW_DUST_NOTE if x["climate"][0, 0] < LOW_DUST else None

def update(curves, intervals, days, loss, noise=0.15):
    """Bayesian update from one measurement on site: loss (fraction) averaged over cycles of `days`. curves: (3, intervals) from summarise.
    Returns new (3, intervals) curves. noise: measurement error in log units (0.15 is about 15%)."""
    z = np.linspace(-5, 5, 1001); lc = np.log(np.maximum(curves, 1e-5)); at = lambda n: np.array([np.interp(np.log(n), np.log(intervals), c) for c in lc])
    f = lambda q: q[1] + z * np.where(z < 0, q[1] - q[0], q[2] - q[1]) / Z90; p = np.exp(-z ** 2 / 2 - ((f(at(days)) - np.log(loss)) / noise) ** 2 / 2); c = np.cumsum(p) / p.sum()
    zq = np.interp([.1, .5, .9], c, z); return np.minimum(np.exp(np.array([[q[1] + y * ((q[1] - q[0]) if y < 0 else (q[2] - q[1])) / Z90 for q in lc.T] for y in zq])), .95)
