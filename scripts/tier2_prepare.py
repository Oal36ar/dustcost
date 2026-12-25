"""Daily table for the plant-inferred dust check: measured kWh, clean prediction, sunlight, rain, and the dust model's own daily loss.
    python scripts/tier2_prepare.py DATA_DIR     (DATA_DIR holds the global grids and pvdaq/)
Satellite dust starts in 2022, so earlier years use each calendar day's 2023-2025 average dust with that year's real rain."""
import sys; from pathlib import Path; from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd
ROOT = Path(__file__).parents[1]; sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]; D = sys.argv[1]; sys.argv = ["x", D, "/tmp"]
import dustcost as dc; from dustcost import chain, weather, learned; from dustcost.model import daily_dust, simulate; from build_grid import near, doy
P = pd.read_csv(f"{D}/pvdaq/rooftops.csv"); P = P[P.has_data].reset_index(drop=True); Y = pd.read_csv(f"{D}/pvdaq/rooftop_daily.csv", parse_dates=["date"])
la, lo = P.lat.values, P.lon.values; tilt = np.clip(P.tilt.values, 0, 60); i = np.rint((la + 90) / .4).astype(int); j = np.rint((lo + 180) / .4).astype(int) % 900
pm = [np.nan_to_num(np.array(np.load(f"{D}/{v}.npy", mmap_mode="r")[:, i, j], "f4")) for v in ("pm2_5", "pm10")]; dust = daily_dust(*pm, tilt); flat = daily_dust(*pm, 0.)
clim = np.array([dust[np.abs((doy - k + 182) % 365 - 182) <= 7].mean(0) for k in range(1, 367)])       # two-week window
W = learned.weights(); med = lambda k: float(np.median(W[k])); wash, cap = np.exp(med("lr")), med("cap"); f = np.exp(med("a") + med("b") * np.log(np.maximum(flat.mean(0), 1e-3) / .02))
G = np.load(ROOT / "build/grid.npz"); gl, gm = (G["row"] + 85) * .4 - 90, G["col"] * .4 - 180; C = G["curve"].reshape(3, 7, -1)[1, 6]
yr = np.array([C[np.argmin((gl - a) ** 2 + ((gm - b) * np.cos(np.radians(a))) ** 2)] for a, b in zip(la, lo)]) / np.exp(learned.us_weight(la, lo) * np.log(learned.US_FACTOR))      # undo the US correction: this table holds the global model
s0 = simulate(dust, np.nan_to_num(near("rain", la, lo)), rain_mm=wash, factor=f, cap=cap); scale = yr / np.maximum(s0[60:].mean(0), 1e-5)   # so the yearly loss equals the shipped map's
def one(n):
    p = P.iloc[n]; y = Y[Y.system_id == p.system_id].set_index("date")["kwh"]; y = y[~y.index.duplicated()].asfreq("D"); a, b = y.index[0] - pd.Timedelta("200D"), y.index[-1]
    w = weather.hourly(p.lat, p.lon, a.date(), (b + pd.Timedelta("1D")).date()); s = chain.System(p.lat, p.lon, p.kwp, p.tilt, p.azimuth, mount="roof"); h = chain.run(w, s)
    r = weather._archive("nasa-power/merra2/temporal/power_merra2_daily_temporal_utc.zarr")["PRECTOTCORR"].sel(lat=p.lat, lon=p.lon, method="nearest").sel(time=slice(str(a.date()), str(b.date()))).to_series().clip(lower=0).fillna(0)
    loss = np.minimum(simulate(clim[r.index.dayofyear.values - 1, n][:, None], r.values[:, None], rain_mm=wash, factor=f[n], cap=cap)[:, 0] * scale[n], .95)
    d = pd.DataFrame(dict(kwh=y)).join(chain.daily(h, s, "clipping").rename("clean")).join(chain.daily(h, chain.System(p.lat, p.lon), "sunlight").rename("ghi")).join(r.rename("rain")).join(pd.Series(loss, r.index, name="model"))
    d["temp"] = w["temp"].tz_localize(None).resample("D").mean().reindex(d.index); d["system_id"] = p.system_id; d["climate"] = str(p.climate)[:2].upper(); return d.rename_axis("date").reset_index()
with ThreadPoolExecutor(8) as ex: T = pd.concat(ex.map(one, range(len(P))))
T.to_parquet(ROOT / "build/tier2.parquet"); print(len(T), T.system_id.nunique(), "wash mm", round(wash, 1)); print(T.groupby("climate")[["model", "rain"]].mean().round(3))
