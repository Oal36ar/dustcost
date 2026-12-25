"""Daily sun, rain and dust for every land cell, cut into small files the web page loads one at a time.   usage: build_tiles.py DATA_DIR SITE_DIR
DATA_DIR: fetch_global.py output for 2023-2025, with the later days in DATA_DIR/2026 (see its usage line). Days follow the local sun, not UTC, so that one day's light is not split in two.
One file per 10 x 10 degree square, one cell per degree. A visitor downloads about 0.2 MB, once, and their own file never has to leave their device."""
import sys, os, json, base64, shutil; from pathlib import Path; sys.path[:0] = [str(Path(__file__).parents[1]), str(Path(__file__).parent)]
import numpy as np
D, SITE = map(Path, sys.argv[1:3]); START, END = np.datetime64("2023-01-01"), np.datetime64("2026-09-30"); N = int((END - START).astype(int)); SOUTH, NORTH = -50, 65
RAIN = np.array([0, .2, .5, 1, 1.75, 2.5, 3.5, 5, 7, 10, 14, 20, 28, 40, 60, 90])      # lower edges, mm; the wash thresholds in owndata.py sit exactly on edges
SUN = .04; DUST = (5e-4, 5.0); BLOCK = 3                                              # kWh/m2 per step; g/m2/day on flat glass, log steps, 3-day means

def lst(product, var, name):
    f = D / f"{name}_local.npy"
    if not f.exists():
        import fsspec, xarray as xr, dask
        d = xr.open_zarr(fsspec.filesystem("s3", anon=True).get_mapper(f"nasa-power/{product}"), consolidated=True)[var].sel(time=slice(str(START), str(END - np.timedelta64(1, "D"))))
        with dask.config.set(scheduler="threads", num_workers=16): np.save(f, d.transpose("time", "lat", "lon").load().values.astype("f4"))
    return np.load(f, mmap_mode="r")
def sun_byte(x): x = np.asarray(x, "f8"); return np.where(np.isfinite(x) & (x >= 0), np.clip(np.rint(np.nan_to_num(x) / SUN), 0, 254), 255).astype("u1")
def rain_level(x): return np.searchsorted(RAIN, np.nan_to_num(np.maximum(x, 0)), side="right") - 1
def dust_byte(x): return np.where(x < DUST[0], 0, 1 + np.clip(np.rint(254 * np.log(np.maximum(x, DUST[0]) / DUST[0]) / np.log(DUST[1] / DUST[0])), 0, 254)).astype("u1")
def blocks(x): n = len(x) // BLOCK + (len(x) % BLOCK > 0); return np.stack([np.nanmean(x[i * BLOCK:(i + 1) * BLOCK], 0) for i in range(n)])

if __name__ == "__main__":
    from dustcost.model import daily_dust
    from global_land_mask import globe
    ghi = lst("syn1deg/temporal/power_syn1deg_daily_temporal_lst.zarr", "ALLSKY_SFC_SW_DWN", "ghi"); rain = lst("merra2/temporal/power_merra2_daily_temporal_lst.zarr", "PRECTOTCORR", "rain"); assert len(ghi) == len(rain) == N
    la, lo = np.meshgrid(np.arange(SOUTH, NORTH) + .5, np.arange(-180, 180) + .5, indexing="ij"); land = np.zeros(la.shape, bool)
    for a in (-.45, -.2, 0, .2, .45):
        for b in (-.45, -.2, 0, .2, .45): land |= globe.is_land(la + a, np.clip(lo + b, -180, 179.99))
    r, c = np.nonzero(land); la, lo = la[r, c], lo[r, c]; print(len(r), "land cells", flush=True)
    g = np.array(ghi[:, r + SOUTH + 90, c]) * .024; w = np.array(rain[:, np.rint((la + 90) / .5).astype(int), np.rint((lo + 180) / .625).astype(int) % 576])
    i, j = np.rint((la + 90) / .4).astype(int), np.rint((lo + 180) / .4).astype(int) % 900
    pm = [np.concatenate([np.array(np.load(p / f"{v}.npy", mmap_mode="r")[:, i, j], "f4") for p in (D, D / "2026")])[:N] for v in ("pm2_5", "pm10")]; dust = blocks(daily_dust(*pm, 0.)); print("dust gaps", np.isnan(dust).mean(), flush=True)
    k = np.nonzero(np.isnan(dust)); dust[k] = np.nanmean(dust, 0)[k[1]]
    T = np.load(D / "temp.npy", mmap_mode="r")[:, np.rint((la + 90) / .5).astype(int), np.rint((lo + 180) / .625).astype(int) % 576]; mon = (np.arange("2023-01-01", "2026-01-01", dtype="datetime64[D]").astype("datetime64[M]").astype(int) % 12); T = np.stack([T[mon == m].mean(0) for m in range(12)])
    S, R, U, Q = sun_byte(g), rain_level(w).astype("u1"), dust_byte(dust), np.clip(np.rint((T + 60) * 2), 0, 255).astype("u1"); R = np.concatenate([R, np.zeros((N % 2, R.shape[1]), "u1")]); R = R[::2] * 16 + R[1::2]
    out = SITE / "weather"; shutil.rmtree(out, ignore_errors=True); out.mkdir(parents=True); b = lambda x: base64.b64encode(np.ascontiguousarray(x.T).tobytes()).decode(); size = []
    tr, tc = r // 10, c // 10
    for t in sorted(set(zip(tr.tolist(), tc.tolist()))):
        k = np.flatnonzero((tr == t[0]) & (tc == t[1])); f = out / f"{SOUTH + 10 * t[0]}_{-180 + 10 * t[1]}.json"
        json.dump(dict(start=str(START), days=N, cells=[[float(la[q]), float(lo[q])] for q in k], sunStep=SUN, rainEdges=RAIN.tolist(), dustRange=DUST, block=BLOCK, sun=b(S[:, k]), rain=b(R[:, k]), dust=b(U[:, k]), temp=b(Q[:, k])), open(f, "w"), separators=(",", ":")); size.append(f.stat().st_size)
    print(len(size), "files,", round(sum(size) / 1e6, 1), "MB, biggest", max(size))
