import numpy as np, pandas as pd, pytest
import dustcost as dc
from dustcost.model import daily_dust

def test_matches_pvlib_daily():
    pvlib = pytest.importorskip("pvlib"); rng = np.random.default_rng(1); n = 400
    p10 = rng.uniform(30, 300, n); p25 = p10 * .4; rain = np.where(rng.random(n) < .03, 5., 0.)
    ours = dc.simulate(daily_dust(p25, p10, 25), rain)
    t = pd.date_range("2024", periods=n, freq="D"); s = lambda x: pd.Series(x, t)
    ref = 1 - pvlib.soiling.hsu(s(rain), 1., 25, s(p25 * 1e-6), s(p10 * 1e-6), rain_accum_period=pd.Timedelta("1D"))
    # pvlib counts the first day as already clean; compare after the first wash
    k = np.flatnonzero(rain > 0)[0]
    assert np.abs(ours[k:] - ref.values[k:]).max() < 1e-4

def test_cleaning_more_never_loses_more_and_rain_helps():
    d = np.full((730, 1), .05); r = np.zeros((730, 1)); poa = np.full((730, 1), 6.)
    c = dc.loss_curve(d, r, poa)[:, 0]; assert (np.diff(c) > 0).all()
    r[::20] = 10; assert dc.loss_curve(d, r, poa)[-1, 0] < c[-1]

def test_poa_close_to_horizontal_when_flat():
    doy = np.arange(1, 366); g = np.full((365, 1), 5.)
    assert np.allclose(dc.plane_of_array(g, np.array([20.]), doy, np.array([0.])), g, rtol=.01)
    tilted = dc.plane_of_array(g, np.array([45.]), doy, np.array([40.]))
    assert tilted[350, 0] > 1.4 * g[350, 0]

def test_economics_free_and_expensive_cleaning():
    c = np.array([.01, .02, .04, .08, .11, .18, .25])
    assert dc.economics(c, 1700, 100, .1, 0)["best_days"] == 7
    assert dc.economics(c, 1700, 100, .1, 1e6)["best_days"] == 365
    assert dc.economics(c, 1700, 100, .1, 1e6)["saving"] == 0

def test_calibration_recovers_known_factor():
    rng = np.random.default_rng(0); n = 365; d = rng.gamma(2, .025, n); r = np.zeros(n); poa = rng.uniform(4, 7, n)
    days = list(range(0, n, 45)); y = 80 * poa * (1 - dc.simulate(d, r, factor=1.7, clean_days=days)) * rng.normal(1, .02, n)
    f, lo, hi = dc.fit_dust_factor(y, poa, d, r, days); assert lo <= 1.7 <= hi and abs(f - 1.7) < .25

def _site(dust=.02, rain_every=0):
    d = np.full((400, 1), dust, "f4"); r = np.zeros((400, 1), "f4"); poa = np.full((400, 1), 6., "f4")
    if rain_every: r[::rain_every] = 25
    return dc.learned.mass_quantiles(d, r, poa, dc.INTERVALS, thin=4)

def test_learned_ranges_are_ordered_and_rise_with_interval():
    X = np.array([[0., .45, 2.7, .4, .1]]); c = dc.learned.summarise(*dc.learned.posterior(X, _site())[:2])[:, 0]
    assert (c[0] < c[1]).all() and (c[1] < c[2]).all() and (np.diff(c[1]) > 0).all() and 0 < c[0, 0] and c[2, -1] <= .95

def test_learned_model_reproduces_its_training_climate_better_than_nothing():
    W = dc.learned.weights(); far = W["mu"] + 40 * W["sd"]; far[0] = 0
    s = dc.learned.posterior(np.array([W["mu"], far]), np.repeat(_site(), 2, 0))[2]
    assert s[0] > .5 and s[1] < .01                              # knows when a climate is unlike anything it was trained on

def test_one_measurement_narrows_and_moves_the_range():
    X = np.array([[0., .45, 2.7, .4, .1]]); c = dc.learned.summarise(*dc.learned.posterior(X, _site())[:2])[:, 0]
    truth = c[2, 2]; u = dc.learned.update(c, dc.INTERVALS, 30, truth)
    assert np.log(u[2, 2] / u[0, 2]) < .6 * np.log(c[2, 2] / c[0, 2]) and u[1, 2] > c[1, 2]


def test_low_dust_warning_line():
    """Dry US roofs sit near 0.0026 g/m2 a day and must be flagged; a typical training place (0.017) must not."""
    from dustcost import learned
    assert np.log(.0026 / .02) < learned.LOW_DUST < np.log(.017 / .02)


def test_us_correction_stays_in_the_us():
    from dustcost import learned
    c = np.random.default_rng(0).random((3, 4, 7)).cumsum(0) / 9; la, lo = [33.45, 25.2, 21.9, 14.7], [-112.07, 55.3, -102.3, -17.4]      # Phoenix, Dubai, Aguascalientes, Dakar
    assert list(learned.us_weight(la, lo)) == [1, 0, 0, 0]
    n = learned.local(c, la, lo); assert (n[:, 1:] == c[:, 1:]).all() and np.allclose(n[1, 0], c[1, 0] * learned.US_FACTOR)
    assert (n[2, 0] / n[1, 0] > c[2, 0] / c[1, 0]).all() and 0 < learned.us_weight(29.1, -111)[0] < 1      # wider range; fades across the border
