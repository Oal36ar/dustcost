import numpy as np, pandas as pd, pytest
pytest.importorskip("pvlib")
import pvlib
from dustcost import chain

def sky(lat, lon=0.0, temp=25.0, days=365):
    """Cloudless year from pvlib's Ineichen model, so no download is needed."""
    t = pd.date_range("2023-01-01", periods=24 * days, freq="h", tz="UTC")
    c = pvlib.location.Location(lat, lon).get_clearsky(t + pd.Timedelta("30min"), linke_turbidity=3.0); c.index = t
    return pd.DataFrame(dict(ghi=c["ghi"], dni=c["dni"], dhi=c["dhi"], albedo=.2, temp=temp))

def end(w, step="dust", dust=0.0, **k): return dict((n, v) for n, _, v in chain.waterfall(chain.run(w, chain.System(**k), dust), None))[step]

W = sky(30)
def test_steps_add_up():
    f = chain.waterfall(chain.run(W, chain.System(30, 0), .1), None)
    assert [n for n, *_ in f] == list(chain.STEPS) and sum(c for _, c, _ in f) == pytest.approx(f[-1][2])
def test_flat_panel_sees_flat_sunlight(): assert end(W, "tilt", lat=30, lon=0, tilt=0) == pytest.approx(end(W, "sunlight", lat=30, lon=0), rel=.01)
def test_tilt_matches_pvlib():
    """Our direct light is rebuilt from horizontal parts; it must agree with pvlib fed the true direct beam."""
    m = W.index + pd.Timedelta("30min"); s = pvlib.solarposition.get_solarposition(m, 30, 0)
    p = pvlib.irradiance.get_total_irradiance(30, 180, s.apparent_zenith.values, s.azimuth.values, W.dni.values, W.ghi.values, W.dhi.values, dni_extra=pvlib.irradiance.get_extra_radiation(m).values, albedo=.2, model="haydavies")
    assert end(W, "tilt", lat=30, lon=0, tilt=30) == pytest.approx(np.nansum(p["poa_global"]) / 1000 * 8766 / 8760, rel=.02)
def test_facing_the_equator_wins(): 
    assert end(W, lat=30, lon=0, tilt=30, azimuth=180) > end(W, lat=30, lon=0, tilt=30, azimuth=90) > end(W, lat=30, lon=0, tilt=30, azimuth=0)
    S = sky(-30); assert end(S, lat=-30, lon=0, tilt=30) == pytest.approx(end(S, lat=-30, lon=0, tilt=30, azimuth=0)) and chain.System(-30, 0).azimuth == 0
def test_tracking_gains(): assert 1.10 < end(W, "tilt", lat=30, lon=0, tracking=True) / end(W, "tilt", lat=30, lon=0, tilt=28) < 1.40
def test_heat_costs_more_when_hot_and_on_roofs():
    loss = lambda t, m: 1 - end(sky(30, temp=t), "heat", lat=30, lon=0, mount=m) / end(sky(30, temp=t), "reflection", lat=30, lon=0, mount=m)
    assert loss(40, "ground") - loss(20, "ground") == pytest.approx(20 * .0035, rel=.02) and loss(30, "roof") > loss(30, "ground")
def test_dust_on_a_full_inverter_is_free():
    lost = lambda r: 1 - end(W, "dust", .1, lat=30, lon=0, dc_ac=r) / end(W, "dust", 0, lat=30, lon=0, dc_ac=r)
    assert lost(1.0) == pytest.approx(.10, abs=.01) and lost(2.0) < .06
def test_missing_weather_stays_missing():
    w = W.copy(); w.iloc[12, 0] = np.nan; h = chain.run(w, chain.System(30, 0)); assert h.iloc[12].isna().all() and h.iloc[13].notna().all()
def test_daily_uses_local_days():
    w = sky(30, 150, days=10); d = chain.daily(chain.run(w, chain.System(30, 150)), chain.System(30, 150)); assert d.dropna().std() / d.mean() < .05
@pytest.mark.parametrize("bad", [dict(lat=95), dict(kwp=0), dict(tilt=120), dict(mount="boat")])
def test_bad_input_is_refused(bad):
    with pytest.raises(ValueError): chain.System(**{**dict(lat=10, lon=0), **bad})
