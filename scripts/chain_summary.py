"""Second look at build/chain_*.csv, made after seeing the test result, so treat it as explanation and not as proof."""
import pandas as pd, numpy as np, sys
D = sys.argv[1]; T = pd.read_csv("build/chain_test.csv"); P = pd.read_csv(D + "/rooftops.csv").set_index("system_id")
A = T.groupby("name")[["clean", "working", "old", "daily_r", "dust"]].mean(); A["face"], A["tilt"], A["clim"], A["kwp"] = (P[c].reindex(A.index) for c in ("azimuth", "tilt", "climate", "kwp"))
L = np.log1p(A[["clean", "working", "old"]]); rng = np.random.default_rng(0); I = rng.integers(0, len(L), (2000, len(L)))
spread = lambda x: np.median(np.abs(x - np.median(x)))
for c in L: v = L[c].values; print(f"{c:8s} typical error {np.expm1(np.median(np.abs(v))):.1%}; after correcting its average {np.expm1(spread(v)):.1%}")
g = [spread(L["old"].values[i]) - spread(L["working"].values[i]) for i in I]; print(f"bootstrap: new chain has the smaller spread in {np.mean(np.array(g) > 0):.0%} of resamples")
m = [np.expm1(np.median(L["working"].values[i])) for i in I]; print(f"middle error 90% range {np.percentile(m, 5):+.1%} to {np.percentile(m, 95):+.1%}")
f = A.face; A["dir"] = np.select([f.between(135, 225), f.between(45, 134.9) | f.between(225.1, 315)], ["south", "east/west"], "north")
print(A.groupby("dir")[["working", "old"]].agg(["median", "size"]).round(3).to_string()); print(A.groupby(A.clim.str[:2].str.upper())[["working", "clean", "old", "dust"]].median().join(A.groupby(A.clim.str[:2].str.upper()).size().rename("n")).round(3).to_string())
print("median daily correlation", A.daily_r.median().round(3))
M = pd.read_csv("build/chain_metered.csv"); print("\nmetered plant-years within 10%:", (M.working.abs() < .1).sum(), "of", len(M)); print(M.groupby("name").working.agg(["size", "median", "min", "max", lambda v: (v.abs() < .1).sum()]).round(3).to_string())
r = T.pivot_table(index="name", columns=T.groupby("name").cumcount(), values="working").dropna(); print("error in year 1 vs year 2, same roof: correlation", r[0].corr(r[1]).round(2), "| typical change", (np.log1p(r[1]) - np.log1p(r[0])).abs().median().round(3))

t = T.groupby("name").agg(first_year=("year", "min"), years=("year", "size"), measured_kwh_per_kw=("measured", "mean"), error=("working", "mean"), error_without_dust=("clean", "mean"), error_flat_080=("old", "mean"), modelled_dust=("dust", "mean")).round(4)
t.insert(0, "climate", P.climate.reindex(t.index)); t.index.name = "pvdaq_system"; t.to_csv("data/chain_rooftops.csv")
M[["name", "year", "days", "stopped", "measured", "working", "clean", "old", "daily_r"]].rename(columns=dict(measured="measured_kwh_per_kw", working="error", clean="error_without_dust", old="error_flat_080")).round(4).to_csv("data/chain_metered.csv", index=False)
