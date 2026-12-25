"""Hourly sunlight, temperature and albedo for any place, from NASA POWER's public archive (no API key).

Sunlight comes from satellites on a 1 degree grid (about 100 km), so it misses hills, coasts and local haze.
"""
from concurrent.futures import ThreadPoolExecutor
import numpy as np

SUN = "nasa-power/syn1deg/temporal/power_syn1deg_hourly_temporal_utc.zarr"
AIR = "nasa-power/merra2/temporal/power_merra2_hourly_temporal_utc.zarr"
_open = {}

def _archive(path):
    import fsspec, xarray as xr
    if path not in _open:
        _open[path] = xr.open_zarr(fsspec.filesystem("s3", anon=True).get_mapper(path), consolidated=True, chunks=None)
    return _open[path]

def hourly(lat, lon, start="2023-01-01", end="2025-12-31"):
    """DataFrame indexed by UTC, each row the average over the hour that starts there: ghi, dni, dhi (W/m2), temp (C), albedo."""
    import pandas as pd
    lon = (lon + 180) % 360 - 180
    pick = lambda path, v: _archive(path)[v].sel(lat=lat, lon=lon, method="nearest").sel(time=slice(str(start), str(end))).to_series()
    want = dict(ghi=(SUN, "ALLSKY_SFC_SW_DWN"), dni=(SUN, "ALLSKY_SFC_SW_DNI"), dhi=(SUN, "ALLSKY_SFC_SW_DIFF"), albedo=(SUN, "ALLSKY_SRF_ALB"), temp=(AIR, "T2M")); _archive(SUN), _archive(AIR)
    with ThreadPoolExecutor(5) as p: d = pd.DataFrame(dict(zip(want, p.map(lambda v: pick(*v), want.values()))))
    d["albedo"] = d["albedo"].where(d["albedo"].between(0, 1)).fillna(0.2)
    d.loc[(d[["ghi", "dni", "dhi"]] < 0).any(axis=1) | (d["temp"] < -90), ["ghi", "dni", "dhi", "temp"]] = np.nan
    return d.tz_localize("UTC")
