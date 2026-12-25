"""Fixed interval vs "clean when loss reaches X%", on real 2023-25 weather. Rules chosen on 2023-24, scored on 2025.   usage: threshold_cleaning.py DATA_DIR
Assumes the dust model is exact, so real savings would be smaller. The threshold idea follows An 2025, arXiv 2603.07518."""
import sys; sys.path[:0]=['.','scripts']; sys.argv=['x',sys.argv[1],'/tmp']
import numpy as np, dustcost as dc; from dustcost.model import daily_dust, hsu_loss; from dustcost import learned; from build_grid import load
C={'Abu Dhabi':(24.45,54.38),'Riyadh':(24.7,46.7),'Dakar':(14.7,-17.4),'Niamey':(13.5,2.1),'Cairo':(30,31.2),'Jodhpur':(26.3,73),'Nairobi':(-1.29,36.8),'Johannesburg':(-26.2,28)}
la,lo=(np.array([c[i] for c in C.values()]) for i in(0,1)); p25,p10,rain,poa,tilt=load(la,lo); dust=daily_dust(p25,p10,tilt); W=learned.weights(); med=lambda k:np.median(W[k])
f=np.exp(med('a')+med('b')*np.log(daily_dust(p25,p10,0.).mean(0)/.02)); wash=np.exp(med('lr')); cap=med('cap')
def cost(i,a,b,kind,x,price,clean,peek=0):
    m=0.;days=0;c=0.;n=0
    for t in range(a,b):
        m=0. if rain[t,i]>=wash else m+f[i]*dust[t,i]; L=hsu_loss(m,cap); days+=1
        go=days>=x if kind=='fixed' else L>=x and not(peek and (rain[t+1:t+1+peek,i]>=wash).any())
        if go: m=0.;days=0;L=0.;c+=clean;n+=1
        c+=L*poa[t,i]*.8*price*.4   # one 400 W panel
    return c,n
print('saving on 2025 vs best fixed interval; [with perfect 3-day rain forecast]')
for price,clean in((.073,.0583),(.018,.0583),(.15,.3)):
    print(f'\nprice {price}/kWh, {clean}/panel/clean')
    for i,k in enumerate(C):
        fx=[(cost(i,0,731,'fixed',d,price,clean)[0],d) for d in(*range(5,61,3),*range(70,731,30))]; d=min(fx)[1]; band=[q for c,q in fx if c<=min(fx)[0]*1.05]
        o=[]
        for pk in(0,3):
            th=min((cost(i,0,731,'th',x,price,clean,pk)[0],x) for x in np.geomspace(.01,.5,28))[1]; o.append((th,1-cost(i,731,1096,'th',th,price,clean,pk)[0]/cost(i,731,1096,'fixed',d,price,clean)[0]))
        print(f'{k:13s} fixed every {d:3d} days (within 5%: {min(band)}-{max(band)}) | clean at {o[0][0]:.1%} loss: {o[0][1]:+.1%} [{o[1][1]:+.1%}]',flush=True)
