"""按基金份额独立核对训练账户、年度双门槛与最终额度。"""
from pathlib import Path
import pandas as pd,numpy as np,sys,hashlib,json,argparse
from datetime import date
import verify
root=Path(__file__).resolve().parent
def read(f):return pd.read_csv(f,float_precision='round_trip')
def years(r,dates):
    v=np.r_[1,(1+r).cumprod()]
    y=((date.fromisoformat(dates[-1])-date.fromisoformat(dates[0])).days+1)/365.2425
    return v[-1]**(1/y)-1,(1-v/np.maximum.accumulate(v)).max(),-np.sort(r)[:int(np.ceil(.05*len(r)))].mean()
def audit(e,extra):
    for path,h in json.loads((root/'freeze.json').read_text()).items():
        assert hashlib.sha256((root/path).read_bytes()).hexdigest()==h
    sy=verify.ASSETS
    x=read(root/'parent/engine/data/etf_prices.csv')
    period=read(e/'shadow_returns.csv.gz');calendar=period.date.values
    ix=x.date.tolist().index(calendar[0])-1
    op=x[['open_'+s for s in sy]].values[ix:]
    cl=x[['close_'+s for s in sy]].values[ix:]
    fast=x.close_DBC.rolling(20).mean();slow=x.close_DBC.rolling(120).mean()
    guard=(fast-slow).replace(0.,np.nan).ffill().lt(0.).values[ix:]
    sig=np.flatnonzero(x.date.str[:7].values[ix:-1]!=x.date.str[:7].values[ix+1:])
    book=read(e/'shadow_targets.csv.gz')
    structured=[(k,t)for k,t in book.groupby(['family','template'],sort=False)]
    P={k:q[sy+['raw_DBC']].values for k,q in structured}
    matrix=np.stack([data[sy[:6]+['raw_DBC']].values for _,data in structured],axis=1)
    nav=verify.replay(matrix,sig,op,cl,guard)[0]
    r=nav[1:]/nav[:-1]-1
    error=0
    for h,m in [(0,'regular'),(2,'high')]:
        err=abs(r[:,h,:]-period[['.'.join(k)+'.'+m for k,_ in structured]].values).max()
        assert err<1.e-10
        error=max(error,err)
    sel=read(e/'selection.csv')
    opts=read(root/'shadow_versions.csv').template.unique()
    for z in sel.itertuples():
        if z.year<2014:assert z.strict==z.own=='FIRST';continue
        b=(calendar>=str(z.year-5))&(calendar<str(z.year))
        n=admitted=na=0;leader='FIRST';champ='FIRST';lead=-np.inf;top=0.
        for k in opts[1:]:
            risk=True;inc=[];both=[]
            for m in ['regular','high']:
                def q(f,who):return years(period[f+'.'+who+'.'+m].values[b],calendar[b])
                c,d,v=q(z.family,k)
                g=q(z.family,'FIRST')[0];old=q('OLD','FIRST')[0]
                inc.append(c-g);both.append(c-max(old,g));risk &= d<=.1524 and v<=.0125856
            if risk:
                n+=1
                if min(inc)>1e-12:
                    na+=1
                    if min(inc)>lead:lead=min(inc);leader=k
                if min(both)>1e-12:
                    admitted+=1
                    if min(both)>top:top=min(both);champ=k
        assert (z.safe,z.eligible,z.own_ok,z.own,z.strict)==(n,admitted,na,leader,champ)
    picked={(z.family,z.year):z for z in sel.itertuples()}
    targets=read(e/'targets.csv')
    for k,w in targets.groupby('key'):
        if '-' not in k:continue
        f,rule=k.split('-');expected=[]
        for j,d in enumerate(w.execution):
            z=picked[f,int(d[:4])]
            origin=z.original
            if rule=='KEEP' and not z.opened:
                row=P['OLD',origin][j]
            else:
                row=P[f,{'ROLL':z.strict,'FIX':origin,'BASE':'FIRST','KEEP':z.strict,'OWN':z.own}[rule]][j]
            expected.append(row)
        assert abs(w[sy+['raw_DBC']].values-np.array(expected)).max()<2e-9
    direct=read(extra/'targets.csv');results=read(extra/'results.csv')
    hold=np.stack([data[sy[:6]+['raw_DBC']].values for _,data in direct.groupby('key',sort=False)],axis=1)
    chain=verify.replay(hold,sig,op,cl,guard)[0]
    for j,k in enumerate(direct.key.unique()):
        for h,m in enumerate(verify.MODES):
            v=chain[:,h,j];sc=years(v[1:]/v[:-1]-1,calendar)
            row=results[(results.key==k)&(results['mode']==m)].iloc[0]
            assert abs(np.array(sc)-row[['cagr','max_drawdown','daily_es95']].to_numpy(dtype=float)).max()<1e-10
    print('PASS',len(P)*2,'training series',len(sel),'year choices',len(targets),'targets',len(results),'additional cases','max error',error)
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--out',type=Path,default=root/'evidence')
    ap.add_argument('--direct',type=Path,default=root/'direct')
    z=ap.parse_args()
    audit(z.out,z.direct)

