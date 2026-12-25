import sys,os; sys.path.insert(0,os.path.join(os.path.dirname(__file__),".."))
import numpy as np, dustcost as dc
from concurrent.futures import ThreadPoolExecutor
from dustcost.point import load_point
S={"Niamey":(13.51,2.11),"Doha":(25.3,51.5),"Dubai":(25.2,55.3),"Cairo":(30.0,31.2),"Dakar":(14.7,-17.4),"Jodhpur":(26.3,73.0),"Arica":(-18.5,-70.3),"Santiago":(-33.45,-70.65),"Calama":(-22.45,-68.9)}
def f(k):
    x=load_point(*S[k]); m=x["dates"].astype("datetime64[M]").astype(int)%12
    mm=lambda v:[round(float(np.nanmean(v[m==i])),1) for i in range(12)]
    dry=dc.simulate(x["dust"],x["rain"]*0,1)[:,0].mean()*100
    return f"{k:9s} PM10 by month {mm(x['pm10'][:,0])}\n   wet days/yr {int((x['rain']>=1).sum()/3)}  first-day dry soiling {dry:.2f} %/day  factor-of-year loss {float(dc.loss_curve(x['dust'],x['rain'],x['poa'])[-1,0]):.1%}"
with ThreadPoolExecutor(3) as p:
    for r in p.map(f,S): print(r,flush=True)
