"""Validate finalists without changing the prespecified threshold winners."""
from tools.market.all_weather_awrr_band7 import *
f.init()
r=pd.read_csv(O/'results.csv')
reg=r.query("bps==10 and mode=='regular'")
best=[]
for tag in ('prior','limited'):
    win=reg.query("tag==@tag and clock=='D' and meets").nlargest(1,'cagr').iloc[0]
    best.append(win)
checks=[]
for row in best:
    for gap in (row.pp-.5,row.pp-.25,row.pp+.25,row.pp+.5):
        checks+=replay(row[NAMES].values.astype(int),gap,'D',row.tag)
save(O/'neighbors.csv',pd.DataFrame(checks))
annual=[]
for name in reg.version.unique():
    data=pd.read_csv(O/'daily'/(name+'.csv.gz'))
    pnl=metrics.returns(data)
    for year in data.date.str[:4].unique():
        use=data.date.str.startswith(year).values
        annual.append(dict(version=name,year=year,net=np.prod(1+pnl[use])-1))
save(O/'annual.csv',pd.DataFrame(annual))
for gap in range(1,6):
    with np.load(O/f'D{gap}.npz') as z:
        assert np.all(z['weights'].sum(1)==100)
        feasible=(z['mdd']<=DD)&(z['es95']<=f.es)
        check=reg.query("tag=='limited' and pp==@gap").iloc[0]
        assert abs(check.cagr-z['cagr'][feasible].max())<1e-10
        print(gap,len(feasible),feasible.sum())
print(pd.DataFrame(checks).query("bps==10 and mode=='regular'")[['tag','pp','cagr','max_drawdown','meets']])
