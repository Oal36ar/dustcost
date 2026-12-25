"""python -m dustcost at 13.51 2.11 --kwp 100 --price 0.17 --clean-cost 60
python -m dustcost at 13.51 2.11 --price 0.17 --clean-cost 60 --measured 30 9     (you measured 9% average loss on a 30-day cycle)
python -m dustcost yield 25.2 55.3 --kwp 10 --tilt 20 --azimuth 180 --clean-every 30     (from sunlight to kWh, one driver at a time)
python -m dustcost mine plant.csv 13.51 2.11 --kwp 100 --price 0.17 --wash-cost 60 --sell-price 0.05 --self-use 40     (your own daily readings; CSV: date,kwh and, if you have them, cleaned and irradiance)
python -m dustcost calibrate plant.csv 13.51 2.11     (older and simpler; CSV: date,kwh,irradiance_kwh_m2,cleaned)"""
import argparse, sys, csv
import numpy as np
from . import learned, scenario_curves, economics, fit_dust_factor, INTERVALS
from .model import PR
from .point import load_point

def show_yield(o, p):
    from . import chain, weather
    try: s = chain.System(o.lat, o.lon, o.kwp, o.tilt, o.azimuth, o.tracking, "roof" if o.roof else "ground", o.heat / 100, o.dc_ac, age=o.age)
    except ValueError as e: p.error(str(e))
    if o.dust is not None and not 0 <= o.dust < 100: p.error("--dust must be between 0 and 100")
    if not INTERVALS[0] <= o.clean_every <= INTERVALS[-1]: p.error("--clean-every must be between 7 and 365 days")
    low = False
    if o.dust is not None: d = [o.dust / 100] * 3
    else:
        x = load_point(o.lat, o.lon, s.tilt); low = learned.note(x, o.lat, o.lon); c = learned.curves(x, o.lat, o.lon, INTERVALS)
        d = [float(np.interp(np.log(o.clean_every), np.log(INTERVALS), k)) for k in c]
    w = weather.hourly(o.lat, o.lon); lo, mid, hi = (chain.waterfall(chain.run(w, s, k), s) for k in d); prev = None
    how = "one-axis tracker" if o.tracking else f"tilt {s.tilt:.0f}, facing {s.azimuth:.0f} degrees"
    print(f"{o.kwp:g} kW at {o.lat:g}, {o.lon:g} ({how}). Average year, 2023-2025 weather.\n\n{'':27s}{'kWh per kW':>11s}{'change':>9s}")
    for n, _, left in mid: print(f"{chain.LABELS[n]:27s}{left:11,.0f}" + ("" if prev is None else f"{left / prev - 1:+9.1%}")); prev = left
    clean = mid[-2][2]; print(f"\nOutput {prev * o.kwp:,.0f} kWh a year. Dust takes {(clean - prev) * o.kwp:,.0f} kWh" + ("." if o.dust is not None else f" (80% range {(clean - lo[-1][2]) * o.kwp:,.0f} to {(clean - hi[-1][2]) * o.kwp:,.0f}), cleaning every {o.clean_every:g} days."))
    if low: print(low)
    print("Model estimate. Real plants also lose output to faults, shade and snow that this does not see.")

def show_mine(o, p):
    from . import owndata, readcsv, report
    if o.price is None and o.wash_cost is not None: p.error("give --price too")
    if o.wash_cost is not None and o.wash_cost < 0: p.error("--wash-cost cannot be negative")
    t = tariff(o, p)
    try: a = owndata.analyse(open(o.csv, encoding="utf-8-sig", errors="replace").read(), o.lat, o.lon, o.kwp, o.price, o.wash_cost, o.tilt, o.azimuth, o.tracking, o.roof, t, o.dc_ac)
    except (ValueError, OSError) as e: sys.exit(f"Could not use this file. {e}")
    lines = owndata.say(a, o.currency); print("\n".join(lines))
    if o.report: open(o.report, "w", encoding="utf-8").write(report.html(a, lines)); print(f"Report saved to {o.report}")

def add_money(q):
    from .money import SHAPES, PERIODS
    g = q.add_argument_group("what a kWh is worth, if you export to the grid"); g.add_argument("--sell-price", type=float, help="what the grid pays for one exported kWh; leave out if it equals --price")
    g.add_argument("--self-use", type=float, metavar="PCT", help="%% of your solar you use on site, from your inverter app"); g.add_argument("--use-per-day", type=float, metavar="KWH", help="or: electricity used on site per day")
    g.add_argument("--use-shape", choices=list(SHAPES), default="mixed", help="when you use it"); g.add_argument("--export-limit", type=float, metavar="KW", help="most the grid accepts; 0 = no export allowed")
    g.add_argument("--netting", choices=PERIODS, default="hour", help="exports cancel imports within the same hour, month or year (net metering)"); g.add_argument("--dc-ac", type=float, default=1.2, help="panel kW per inverter kW")

def tariff(o, p):
    from .money import Tariff
    if o.dc_ac <= 0: p.error("--dc-ac must be more than 0")
    if o.price is None:
        if o.sell_price is not None or o.export_limit is not None: p.error("give --price too")
        return None
    if o.price == 0 and o.sell_price is None: p.error("--price must be more than 0")
    try: return Tariff(o.price, o.sell_price, None if o.self_use is None else o.self_use / 100, o.use_per_day, o.use_shape, o.export_limit, o.netting)
    except ValueError as e: p.error(str(e))

def main():
    p = argparse.ArgumentParser(prog="dustcost", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); s = p.add_subparsers(dest="cmd", required=True)
    a = s.add_parser("at"); a.add_argument("lat", type=float); a.add_argument("lon", type=float); a.add_argument("--kwp", type=float, default=100)
    a.add_argument("--price", type=float, required=True, help="value of one kWh"); a.add_argument("--clean-cost", type=float, required=True, help="cost of one full cleaning")
    a.add_argument("--tilt", type=float); a.add_argument("--dust-factor", type=float, help="from `calibrate`; replaces the learned model with your plant's own factor")
    a.add_argument("--measured", nargs=2, type=float, metavar=("DAYS", "PCT"), help="one reading from this site: average %% lost when cleaned every DAYS days")
    add_money(a)
    c = s.add_parser("calibrate"); c.add_argument("csv"); c.add_argument("lat", type=float); c.add_argument("lon", type=float); c.add_argument("--tilt", type=float)
    y = s.add_parser("yield"); y.add_argument("lat", type=float); y.add_argument("lon", type=float); y.add_argument("--kwp", type=float, default=1)
    y.add_argument("--tilt", type=float, help="degrees from flat"); y.add_argument("--azimuth", type=float, help="direction faced: 90 east, 180 south, 270 west")
    y.add_argument("--tracking", action="store_true", help="one-axis tracker"); y.add_argument("--roof", action="store_true", help="panels on a roof run hotter")
    y.add_argument("--heat", type=float, default=-.35, help="%% power change per degree C, from the panel datasheet"); y.add_argument("--dc-ac", type=float, default=1.2, help="panel kW per inverter kW")
    y.add_argument("--age", type=float, default=0, help="years since installation")
    y.add_argument("--clean-every", type=float, default=365, help="days between cleanings (7 to 365)"); y.add_argument("--dust", type=float, help="%% lost to dust, if you know it; skips the model")
    m = s.add_parser("mine", help="your own daily kWh in, the money dust cost you out"); m.add_argument("csv", help="date,kwh and, if you have them, cleaned (yes on wash days) and irradiance (kWh/m2 on the panels)"); m.add_argument("lat", type=float); m.add_argument("lon", type=float)
    m.add_argument("--kwp", type=float, required=True, help="size of the panels, kW"); m.add_argument("--price", type=float, help="value of one kWh"); m.add_argument("--wash-cost", type=float, help="cost of washing the whole system once"); m.add_argument("--currency", default="")
    m.add_argument("--tilt", type=float); m.add_argument("--azimuth", type=float); m.add_argument("--tracking", action="store_true"); m.add_argument("--roof", action="store_true"); m.add_argument("--report", help="save a one-page HTML report here")
    add_money(m); o = p.parse_args()
    if o.cmd == "mine": return show_mine(o, p)
    if o.cmd == "yield": return show_yield(o, p)
    t = tariff(o, p) if o.cmd == "at" else None; x = load_point(o.lat, o.lon, o.tilt)
    if o.cmd == "at":
        y = float(x["poa"].sum() / 3 * PR); lost = meter = None
        if o.dust_factor: q = scenario_curves(x["dust"], x["rain"], x["poa"], o.dust_factor)
        else:
            c = learned.curves(x, o.lat, o.lon, INTERVALS)
            if o.measured: c = learned.update(c, INTERVALS, o.measured[0], o.measured[1] / 100)
            q = {k: v[:, None] for k, v in zip(("low", "mid", "high"), c)}
        if not t.simple or o.dc_ac > 1.25:      # price every hour of three years
            from . import chain, money, weather
            try: sy = chain.System(o.lat, o.lon, o.kwp, o.tilt, dc_ac=o.dc_ac)
            except ValueError as er: p.error(str(er))
            G = money.hourly_table(chain.run(weather.hourly(o.lat, o.lon), sy), sy, x["dates"]); half = float(q["mid"][-1, 0]) / 2; meter = money.Meter(G, t, x["dates"], np.full(len(x["dates"]), half)); y = float(G[0].sum() / len(x["dates"]) * 365.25 / o.kwp); lost = lambda v: float(meter.lost(np.full(len(x["dates"]), v))) / len(x["dates"]) * 365.25
        e = {k: economics(v[:, 0], y, o.kwp, o.price, o.clean_cost, lost=lost) for k, v in q.items()}; r = lambda f: f"{f('mid')}  (range {f('low')} to {f('high')})"
        print(f"Clean output         {y * o.kwp:,.0f} kWh/year")
        print("Lost if left a year ", r(lambda k: f"{q[k][-1, 0]:.0%}"), " worth", r(lambda k: f"{e[k]['uncleaned_loss']:,.0f}"))
        if meter:
            v = np.full(len(x["dates"]), q["mid"][-1, 0]); u, sold, no = meter.where(v); tot = max(u + sold + no, 1e-9); gone = float((meter.out[0] - money._at(meter.out, v)).sum()); print(f"A lost kWh is worth  {float(meter.lost(v)) / max(gone, 1e-9):.3f} on average, not {t.buy:g}" + (f"  ({u / tot:.0%} you would have used, {sold / tot:.0%} exported, {no / tot:.0%} refused by the grid)" if t.netting == "hour" and not t.simple else ""))
        if t.limit is not None: print("With an export limit, money figures are rougher: typically 7% off when the self-use share is known, 14% from daily use, 24% with no export at all.")
        print("Cheapest schedule    every", r(lambda k: f"{e[k]['best_days']}"), "days"); print("Net saving per year ", r(lambda k: f"{e[k]['saving']:,.0f}"))
        for i, n in enumerate(INTERVALS): print(f"  cleaned every {n:3d} days: {q['mid'][i, 0]:5.1%} lost")
        n = learned.note(x, o.lat, o.lon)
        if n and not o.dust_factor and not o.measured: print(n)
        print("Ranges are 80% intervals. Model estimate, not a measurement: add one with --measured before signing anything.")
    else:
        r = list(csv.DictReader(open(o.csv))); d = np.array([np.datetime64(i["date"]) for i in r]); k = (d - x["dates"][0]).astype(int)
        if k.min() < 0 or k.max() >= len(x["dates"]): sys.exit("CSV dates must fall in 2023-2025 (the bundled weather period).")
        n = k.max() - k.min() + 1; kwh = np.full(n, np.nan); poa = np.zeros(n); kwh[k - k.min()] = [float(i["kwh"] or "nan") for i in r]; poa[k - k.min()] = [float(i["irradiance_kwh_m2"] or 0) for i in r]
        w = [int(q - k.min()) for q, i in zip(k, r) if i["cleaned"].strip() in ("1", "true", "yes")]; sl = slice(k.min(), k.max() + 1)
        f, lo, hi = fit_dust_factor(kwh, poa, x["dust"][sl, 0], x["rain"][sl, 0], w); print(f"Dust factor {f:.2f} (90% range {lo:.2f} to {hi:.2f}). Use it with: at ... --dust-factor {f:.2f}")
if __name__ == "__main__":
    main()
