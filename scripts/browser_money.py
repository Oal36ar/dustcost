"""Does the page price a lost kWh like the command line does?   usage: browser_money.py SHARD/OF
12 places x 5 tariffs. The command line has hourly satellite sunlight; the page rebuilds the hours from daily sun. Set before looking: middle difference in the cost of a lost kWh 5% or less."""
import sys, json, subprocess, os, warnings; warnings.filterwarnings("ignore"); H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H + "/..")
import numpy as np; from dustcost import chain, money, weather
P = dict(Dakar=(14.69, -17.44), Dubai=(25.2, 55.3), Niamey=(13.51, 2.11), Nairobi=(-1.29, 36.82), Cairo=(30.04, 31.24), Lagos=(6.45, 3.4), Johannesburg=(-26.2, 28.05), Karachi=(24.86, 67.0), Lima=(-12.05, -77.04), Phoenix=(33.45, -112.07), Berlin=(52.52, 13.4), Manila=(14.6, 121.0))
TAR = {"40% used on site": dict(buy=.2, sell=.05, self_use=.4), "80% used on site": dict(buy=.2, sell=.05, self_use=.8), "250 kWh a day, business": dict(buy=.2, sell=.05, use_kwh=250, shape="business"), "40%, limit a third": dict(buy=.2, sell=.05, self_use=.4, limit=33), "250 kWh, yearly netting": dict(buy=.2, sell=.05, use_kwh=250, netting="year")}
a, of = map(int, sys.argv[1].split("/")); JS = {"self_use": "selfUse", "use_kwh": "useKwh"}; days = np.arange("2023-01-01", "2026-01-01", dtype="datetime64[D]"); V = .15
for n, (la, lo) in list(P.items())[a::of]:
    s = chain.System(la, lo, 100); G = money.hourly_table(chain.run(weather.hourly(la, lo), s), s, days); y = float(np.nansum(G[0]) / 1096 * 365.25)
    js = json.loads(subprocess.run(["node", "-e", "const D=require(process.argv[1]+'/../site/engine.js'),fs=require('fs');const [la,lo,y,T]=JSON.parse(process.argv[2]);const t=JSON.parse(fs.readFileSync(process.argv[1]+'/../site/weather/'+D.tileName(la,lo)));console.log(JSON.stringify(T.map(q=>{const w=D.checkTariff(q);if(w)throw w;const m=D.yearlyMoney(t,la,lo,100,y,q,.15);return [m.each,m.lost(.15)]})))", H, json.dumps([la, lo, y, [{JS.get(k, k): v for k, v in t.items()} for t in TAR.values()]])], capture_output=True, text=True, check=True).stdout)
    for (k, t), (each, lost) in zip(TAR.items(), js):
        m = money.Meter(G, money.Tariff(**t), days, np.full(1096, V / 2)); v = np.full(1096, V); c = float(m.lost(v)); print(f"{n:13s}{k:26s}{c / float((m.out[0] - money._at(m.out, v)).sum()):.4f} {each:.4f} {each / (c / float((m.out[0] - money._at(m.out, v)).sum())) - 1:+.1%}")
