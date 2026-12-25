"""Fetch 2023-2025 daily inputs for one location straight from the public archives (no API key)."""
import numpy as np
from concurrent.futures import ThreadPoolExecutor
from .model import daily_dust, default_tilt, plane_of_array
from .learned import climate
D0, D1 = np.datetime64("2023-01-01"), np.datetime64("2026-01-01")
DATES = np.arange(D0, D1, dtype="datetime64[D]"); STEP = 217

def _dust(fs, var, i, j, D0=D0, D1=D1):
    import omfiles
    h0, h1 = (int((d - np.datetime64("1970-01-01")).astype(int)) * 24 for d in (D0, D1))
    f = lambda k: omfiles.OmFileReader.from_fsspec(fs, f"openmeteo/data/cams_global/{var}/chunk_{k}.om")[i, j, :]
    k0, k1 = h0 // STEP, (h1 - 1) // STEP
    with ThreadPoolExecutor(40) as p: x = np.concatenate(list(p.map(f, range(k0, k1 + 1))))
    return np.nanmean(x[h0 - k0 * STEP:h1 - k0 * STEP].reshape(-1, 24), 1)

def daily_range(lat, lon, tilt, start, end, known):
    """(dust, rain, from_satellite) for each day from start to end. Satellite dust begins in August 2022; other days use that calendar day's 2023-2025 average (known: load_point output)."""
    import fsspec, xarray as xr
    fs = fsspec.filesystem("s3", anon=True); days = np.arange(start, end + np.timedelta64(1, "D")); dn = lambda x: (x - x.astype("datetime64[Y]")).astype(int)
    base, kd = known["dust"][:, 0], dn(DATES); clim = np.array([base[np.abs((kd - k + 182) % 365 - 182) <= 7].mean() for k in range(366)]); dust = clim[dn(days)]; real = np.zeros(len(days), bool)
    a, b = max(start, np.datetime64("2022-08-10")), end + np.timedelta64(1, "D")
    if b > a:
        i, j = round((lat + 90) / .4), round((lon + 180) / .4) % 900; got = daily_dust(_dust(fs, "pm2_5", i, j, a, b), _dust(fs, "pm10", i, j, a, b), tilt); k = (days >= a) & (days < b); ok = np.isfinite(got); at = np.flatnonzero(k)[ok]; dust[at] = got[ok]; real[at] = True
    d = xr.open_zarr(fs.get_mapper("nasa-power/merra2/temporal/power_merra2_daily_temporal_utc.zarr"), consolidated=True)["PRECTOTCORR"].sel(lat=lat, lon=lon, method="nearest").sel(time=slice(str(start), str(end))).values.astype("f8")
    return dust, np.where(np.isfinite(d) & (d >= 0), d, 0), real

def load_point(lat, lon, tilt=None):
    import fsspec, xarray as xr
    fs = fsspec.filesystem("s3", anon=True); tilt = float(default_tilt(lat)) if tilt is None else tilt
    i, j = round((lat + 90) / .4), round((lon + 180) / .4) % 900
    def nasa(path, var):
        d = xr.open_zarr(fs.get_mapper("nasa-power/" + path), consolidated=True)[var]
        return d.sel(lat=lat, lon=lon, method="nearest").sel(time=slice("2023-01-01", "2025-12-31")).values.astype("f8")
    A, M = "syn1deg/temporal/power_syn1deg_daily_temporal_utc.zarr", "merra2/temporal/power_merra2_daily_temporal_utc.zarr"
    with ThreadPoolExecutor(7) as p:        # all downloads at once
        jobs = [p.submit(_dust, fs, v, i, j) for v in ("pm2_5", "pm10")] + [p.submit(nasa, *v) for v in ((A, "ALLSKY_SFC_SW_DWN"), (M, "PRECTOTCORR"), (M, "T2M"), (M, "T2MDEW"), (M, "WS2M"))]; p25, p10, ghi, rain, t, dew, w = (q.result() for q in jobs)
    ghi = ghi * .024; t, dew, w = (np.nan_to_num(v)[:, None] for v in (t, dew, w))
    doy = (DATES - DATES.astype("datetime64[Y]")).astype(int) + 1
    c = lambda x: np.asarray(x)[:, None]
    P, T, R = c(np.nan_to_num(p25)), c(np.nan_to_num(p10)), c(np.nan_to_num(rain))
    return dict(dates=DATES, climate=climate(daily_dust(P, T, 0.0), t, dew, w, P, T, R), pm25=c(p25), pm10=c(p10), rain=c(np.nan_to_num(rain)), tilt=tilt,
                dust=daily_dust(c(np.nan_to_num(p25)), c(np.nan_to_num(p10)), tilt), poa=plane_of_array(c(np.nan_to_num(ghi)), np.array([lat]), doy, np.array([tilt])))
