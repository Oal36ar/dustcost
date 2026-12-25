"""Download 2023-2025 global inputs from official public archives and reduce to daily means.   usage: fetch_global.py OUT [names]; other dates: FROM=2026-01-01 TO=2026-10-01
Dust: CAMS global forecast/analysis via the Open-Meteo AWS open-data bucket (0.4 deg, hourly).
Sun:  NASA POWER / CERES SYN1deg (1 deg, daily).  Rain, temperature: NASA POWER / MERRA-2 (0.5x0.625 deg)."""
import sys, time, tempfile, os, urllib.request
import numpy as np
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
OUT = sys.argv[1] if len(sys.argv) > 1 else "data"
D0, D1 = np.datetime64(os.environ.get("FROM", "2023-01-01")), np.datetime64(os.environ.get("TO", "2026-01-01"))      # TO is not included
H0, H1 = (int((d - np.datetime64("1970-01-01")).astype(int)) * 24 for d in (D0, D1))
ND, STEP = (H1 - H0) // 24, 217

def chunk(a):
    import omfiles
    var, i = a
    url = f"https://openmeteo.s3.amazonaws.com/data/cams_global/{var}/chunk_{i}.om"
    for k in range(4):
        try: b = urllib.request.urlopen(url, timeout=90).read(); break
        except Exception:
            if k == 3: raise
            time.sleep(2 ** k)
    with tempfile.NamedTemporaryFile(suffix=".om", dir=OUT) as f:
        f.write(b); f.flush(); x = omfiles.OmFileReader(f.name)[:, :, :]
    h = np.arange(i * STEP, (i + 1) * STEP); out = []
    for d in np.unique(h // 24):
        m = (h // 24 == d) & (h >= H0) & (h < H1)
        if m.any():
            y = x[:, :, m]; out.append((d - H0 // 24, np.nansum(y, 2, dtype="f4"), np.isfinite(y).sum(2).astype("u1")))
    return out

def dust(var):
    s = np.zeros((ND, 451, 900), "f4"); n = np.zeros((ND, 451, 900), "u1")
    with ProcessPoolExecutor(4) as p:
        for k, r in enumerate(p.map(chunk, [(var, i) for i in range(H0 // STEP, (H1 - 1) // STEP + 1)])):
            for d, a, c in r: s[d] += a; n[d] += c
            if k % 20 == 0: print(var, k, flush=True)
    print(var, "days with <20 valid hours:", int((n[:, 225, 450] < 20).sum()))
    np.save(f"{OUT}/{var}.npy", np.where(n >= 12, s / np.maximum(n, 1), np.nan).astype("f2"))

def nasa(store, var, name):
    import fsspec, xarray as xr, dask
    d = xr.open_zarr(fsspec.filesystem("s3", anon=True).get_mapper(f"nasa-power/{store}"), consolidated=True)[var].sel(time=slice(str(D0), str(D1 - 1)))
    with dask.config.set(scheduler="threads", num_workers=16): x = d.load()
    np.save(f"{OUT}/{name}.npy", x.transpose("time", "lat", "lon").values.astype("f4")); np.savez(f"{OUT}/{name}_grid.npz", lat=x.lat, lon=x.lon)
    print(name, x.shape, x.attrs.get("units"), flush=True)

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    jobs = {"pm10": lambda: dust("pm10"), "pm2_5": lambda: dust("pm2_5"),
      "ghi": lambda: nasa("syn1deg/temporal/power_syn1deg_daily_temporal_utc.zarr", "ALLSKY_SFC_SW_DWN", "ghi"),
      "rain": lambda: nasa("merra2/temporal/power_merra2_daily_temporal_utc.zarr", "PRECTOTCORR", "rain"),
      "wind": lambda: nasa("merra2/temporal/power_merra2_daily_temporal_utc.zarr", "WS2M", "wind"),
      "temp": lambda: nasa("merra2/temporal/power_merra2_daily_temporal_utc.zarr", "T2M", "temp"),
      "dew": lambda: nasa("merra2/temporal/power_merra2_daily_temporal_utc.zarr", "T2MDEW", "dew")}
    for k in (sys.argv[2:] or jobs): t = time.time(); jobs[k](); print(k, "done", round(time.time() - t), "s", flush=True)
