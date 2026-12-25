import numpy as np, pytest
from dustcost import owndata as od

def world(T=365, rate=1.0, noise=.05, washes=(120, 240), seed=0, size=.9):
    rng = np.random.default_rng(seed); dust = rng.gamma(4, .003, T); rain = np.where(rng.random(T) < .01, 12., 0.); clean = np.zeros(T, bool); clean[list(washes)] = True
    L = od.histories(dust, rain, np.array([rate]), np.array([5.]), np.zeros(1), clean)[0][:, 0]; e = 40 + 10 * np.sin(2 * np.pi * np.arange(T) / 365); return e * size * (1 - L) * np.exp(noise * rng.standard_normal(T)), e, dust, rain, clean, L

def run(w, prior, **k): kwh, e, dust, rain, clean, L = w; return od.fit(kwh, e, dust, rain, prior, .6, clean, **k), e

def test_finds_known_dust_when_the_global_estimate_is_wrong():
    w = world(rate=1.0); f, e = run(w, .4); truth = (w[5] * e).sum() / e.sum(); lo, mid, hi = od.lost(f, e); start = od.lost(dict(loss=f["prior"], p=f["p"]), e)[1]
    assert lo < truth < hi and abs(mid - truth) < .67 * abs(start - truth) and .8 < f["size"] < 1.0

def test_little_dust_stays_little(): w = world(rate=.02); f, e = run(w, .3); assert od.lost(f, e)[1] < .02

def test_outage_is_a_fault_not_dust():
    w = world(rate=.2); w[0][50:60] = 0; f, e = run(w, .2); assert f["fault"][50:60].all() and f["fault"].sum() == 10

def test_same_file_same_answer(): w = world(); assert np.array_equal(od.lost(*run(w, .5)), od.lost(*run(w, .5)))

def test_too_short_is_refused():
    with pytest.raises(ValueError, match="usable days"): run(tuple(x[:30] for x in world(washes=())), .5)

def test_washing_pays_only_when_worth_it():
    w = world(rate=1.0); f, e = run(w, 1.0); d, r, k = np.full((365, 2), .012), np.zeros((365, 2)), np.full((365, 2), 40.)
    now, plan = od.after(f, d, r, k, .2, 1., (30, 365)); assert (now >= -1e-6).all() and plan[30].mean() < plan[365].mean()
    _, plan = od.after(f, d, r, k, .2, 1e6, (30, 365)); assert plan[30].mean() > plan[365].mean()
