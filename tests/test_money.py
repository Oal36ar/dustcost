import numpy as np, pytest
from dustcost import chain, money, owndata as od
from dustcost.money import Tariff, Meter, GRID
DAYS = np.arange("2024-01-01", "2024-12-31", dtype="datetime64[D]"); N = len(DAYS)
SUN = np.array([0] * 7 + [1, 3, 5, 7, 8, 8, 7, 5, 3, 1] + [0] * 7, float); OUT = (1 - GRID)[:, None, None] * SUN * np.ones((1, N, 1)); DUST = np.full(N, .1); GONE = SUN.sum() * N * .1
lost = lambda **k: float(Meter(OUT, Tariff(.2, **k), DAYS).lost(DUST))

def test_one_price_is_price_times_kwh(): assert np.isclose(lost(), .2 * GONE) and np.isclose(lost(sell=.2, use_kwh=10), .2 * GONE)
def test_everything_used_or_everything_exported():
    assert np.isclose(lost(sell=.05, use_kwh=1e5), .2 * GONE) and np.isclose(lost(sell=.05, use_kwh=0), .05 * GONE) and np.isclose(lost(sell=.05, self_use=0.), .05 * GONE)
def test_lost_kwh_is_worth_less_than_the_average_kwh():
    m = Meter(OUT, Tariff(.2, .05, self_use=.4), DAYS); average = float(m.value0) / m.out[0].sum(); assert .05 <= float(m.lost(DUST)) / GONE < average
def test_self_use_share_is_matched(): m = Meter(OUT, Tariff(.2, .05, self_use=.4), DAYS); assert np.isclose(m.used[0].sum() / (m.used + m.sold)[0].sum(), .4, atol=1e-3)
def test_order_of_rules(): assert lost(sell=.05, use_kwh=20, limit=0) <= lost(sell=.05, use_kwh=20, limit=2) <= lost(sell=.05, use_kwh=20) <= lost(sell=.1, use_kwh=20) <= lost()
def test_refused_energy_costs_nothing():
    m = Meter(OUT, Tariff(.2, .05, use_kwh=0, limit=2), DAYS); u, e, z = m.where(DUST); assert u == 0 and z > 0 and np.isclose(u + e + z, GONE) and np.isclose(float(m.lost(DUST)), .05 * e)
def test_net_metering():
    year = dict(sell=.05, netting="year"); assert np.isclose(lost(use_kwh=100, **year), .2 * GONE) and np.isclose(lost(use_kwh=10, **year), .05 * GONE)     # credits all used / surplus sold cheaply
    hour, month = (lost(sell=.05, netting=k, use_kwh=50) for k in ("hour", "month")); assert hour < month
def test_many_histories_match_one_by_one():
    m = Meter(OUT, Tariff(.2, .05, use_kwh=20, limit=3), DAYS); L = np.random.default_rng(0).uniform(0, .3, (N, 4)); assert np.allclose(m.lost(L), [m.lost(L[:, i]) for i in range(4)])
@pytest.mark.parametrize("k,word", [(dict(sell=.05), "self-use"), (dict(sell=.05, self_use=1.4), "between"), (dict(sell=-1), "negative"), (dict(limit=0, self_use=.5), "no export"), (dict(sell=.05, self_use=.5, netting="year"), "netting"), (dict(sell=.05, self_use=.5, use_kwh=3), "not both")])
def test_clear_errors(k, word):
    with pytest.raises(ValueError, match=word): Tariff(.2, **k)
def test_full_inverter_hides_dust_and_matches_the_chain():
    s = chain.System(25, 55, 1, dc_ac=2.0); dc = np.array([.1, .3, .6, 1.0]); a, b = chain.inverter_out(dc, s), chain.inverter_out(dc * .9, s); assert a[3] == b[3] and np.allclose(b[:2] / a[:2], .9, atol=.02)
def test_fit_sees_dust_through_a_full_inverter():
    rng = np.random.default_rng(1); dust = rng.gamma(4, .003, N); rain = np.where(rng.random(N) < .01, 12., 0.); clean = np.zeros(N, bool); clean[[120, 240]] = True; L = od.histories(dust, rain, np.array([1.]), np.array([5.]), np.zeros(1), clean)[0][:, 0]
    through = np.minimum((1 - GRID) / .9, 1)[:, None] * np.ones(N); y = 40 * money._at(through, L) * np.exp(.03 * rng.standard_normal(N)); e = np.full(N, 40.); truth = L.mean(); f = od.fit(y, e, dust, rain, .7, .6, clean, through=through); g = od.fit(y, e, dust, rain, .7, .6, clean)
    lo, mid, hi = od.lost(f, e); assert lo < truth < hi and abs(mid - truth) < abs(od.lost(g, e)[1] - truth)
