"""Typical daily electricity-use shapes from real customers, for dustcost/money.py.   usage: load_shapes.py electricity.txt.gz
321 customers in Portugal, hourly, 2012-2014 (UCI ElectricityLoadDiagrams20112014, hourly version by Lai et al., arXiv:1703.07015). Only even-numbered customers are used; money_check.py tests on the odd ones."""
import sys, numpy as np
a = np.loadtxt(sys.argv[1], delimiter=",", dtype="f4")[:, ::2]; b = a.reshape(-1, 24, a.shape[1]).mean(0).T; b = b[b.mean(1) > 0]; b /= b.sum(1, keepdims=True)
day, eve = b[:, 9:17].sum(1), b[:, 18:24].sum(1); G = dict(home=(eve >= np.quantile(eve, .75)) & (day < np.median(day)), business=day >= np.quantile(day, .75), mixed=np.ones(len(b), bool))      # home: evening-heavy quarter; business: daytime-heavy quarter
for n, k in G.items(): m = b[k].mean(0); print(f"    {n}=({', '.join(f'{v * 24:.2f}' for v in m)}),   # {k.sum()} customers")
print("    constant=(1.0,) * 24,")
u = a.reshape(-1, 24, a.shape[1]).transpose(2, 0, 1); r = np.array([np.std((x[x.sum(1) > 0] / np.maximum(x[x.sum(1) > 0].mean(0), 1e-9))[:, 9:16]) for x in u if x.sum() > 0]); print(f"# day-to-day spread of midday use, as a share of its average: 25/50/75% of customers {np.quantile(r, (.25, .5, .75)).round(2)}")
