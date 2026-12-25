"""Does money.py price lost kWh correctly when all it knows is a self-use share or a daily total?   usage: money_check.py electricity.txt.gz [even]     (even = the customers used to set the shapes)
Truth: 160 real customers (odd-numbered; the shapes came from the even ones), their real hourly use, solar at Lisbon in 2013 with real weather, sized to 50, 100 or 200% of their yearly use.
The tool gets one typical shape and the self-use share rounded to 5%, or the average daily use. Prices: buy 0.20, sell 0.05. Dust: 0.3% of light a day, washed off by 5 mm of rain.
Set before looking: middle error 10% or less, and better than the usual average-price method (lost kWh x average earned per kWh)."""
import sys; from pathlib import Path; sys.path.insert(0, str(Path(__file__).parents[1]))
import numpy as np; from dustcost import chain, money, weather, point
la, lo = 38.72, -9.14; a = np.loadtxt(sys.argv[1], delimiter=",", dtype="f4")[366 * 24:731 * 24, (0 if "even" in sys.argv else 1)::2].T.reshape(-1, 365, 24); a = a[a.sum((1, 2)) > 0]
days = np.arange("2013-01-01", "2014-01-01", dtype="datetime64[D]"); s = chain.System(la, lo, 1.0); G = money.hourly_table(chain.run(weather.hourly(la, lo, "2012-12-31", "2014-01-02"), s), s, days)
import fsspec, xarray as xr
rain = xr.open_zarr(fsspec.filesystem("s3", anon=True).get_mapper("nasa-power/merra2/temporal/power_merra2_daily_temporal_utc.zarr"), consolidated=True)["PRECTOTCORR"].sel(lat=la, lon=lo, method="nearest").sel(time=slice("2013-01-01", "2013-12-31")).values
L = np.zeros(365); m = 0.
for d in range(365): m = 0. if rain[d] >= 5 else min(m + .003, .4); L[d] = m
print(f"{len(a)} customers. Average dust loss {np.average(L, weights=G[0].sum(1)):.1%}, highest {L.max():.0%}")
for limit in (None, "a third of the panel size", 0.0):
    E = {k: [] for k in ("self-use share, hour by hour", "daily use, hour by hour", "average price", "buy price for every kWh")}; S = []
    for u in a:
        for size in (.5, 1, 2):
            k = u.sum() * size / G[0].sum(); g = G * k; lim = limit if limit is None or limit == 0 else k / 3; T = money.Meter(g, money.Tariff(.20, .05, use_kwh=1, limit=lim), days, load=u); true = float(T.lost(L)); r = (T.used[0], T.sold[0]); from_u, from_e = money._at(T.used, L).sum(), money._at(T.sold, L).sum(); sh = from_u / (from_u + from_e)
            kwh = float((T.out[0] - money._at(T.out, L)).sum()); S.append(sh)
            for n, t in ((() if limit == 0 else (("self-use share, hour by hour", money.Tariff(.20, .05, self_use=round(sh * 20) / 20, limit=lim)),)) + (("daily use, hour by hour", money.Tariff(.20, .05, use_kwh=float(u.sum(1).mean()), limit=lim)),)): E[n].append(float(money.Meter(g, t, days, dusty=L).lost(L)) / true - 1)
            E["average price"].append(kwh * (.20 * sh + .05 * (1 - sh)) / true - 1); E["buy price for every kWh"].append(kwh * .20 / true - 1)
    print(f"\nExport limit: {'none' if limit is None else 'no export' if limit == 0 else limit}. Self-use share 10/50/90%: {np.quantile(S, (.1, .5, .9)).round(2)}")
    for n, e in E.items():
        if not e: continue
        e = np.array(e); print(f"  {n:30s} middle error {np.median(abs(e)):6.1%}, 9 in 10 within {np.quantile(abs(e), .9):6.1%}, bias {np.median(e):+6.1%}")
