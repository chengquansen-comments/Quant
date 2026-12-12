"""Seven independent ETF labels. BIL receives zero target risk and zero target capital."""
import json,struct,subprocess,tempfile
from pathlib import Path
import numpy as np
import pandas as pd
from tools.market import all_weather_awrr_fixedweights as fixed
from tools.market.all_weather_awrr_fixedweights import dr,verified,sha,save,years,js,DD,metrics,compositions

O=dr.ROOT/'reports/research/all-weather-return-risk-allocation/codex-loops/constant-risk-2008'
AS=list(dr.ASSETS[:-1])
HIST=O.parent/'history-2008'
def init():
    global m,ts,duration,es,train_es,train_span,cov,dates,packet
    assert sha(O/'protocol.json')=='da13959aea8d614e0e3a8bd3fa4c8e2ea1d59bb7343c3ed64f1319329263910e'
    fixed.init()
    m,ts,duration,es=fixed.m,fixed.ts,fixed.span,fixed.es
    dates=pd.Series(m.dates[m.start:])
    train=dates<'2016'
    train_span=years(dates[train])
    f=pd.read_csv(HIST/'daily/A0.csv.gz').query("bps==10 and mode=='regular'")
    assert dates.tolist()==f.date.tolist()
    train_es=1.05*metrics.risk_metrics(metrics.returns(f)[train],m.cash_returns[m.start:][train],train_span)['daily_es95']
    start=m.start-1
    panel=np.c_[m.opens,m.closes,m.bill_open,m.bill_close][start:]
    cov={t:dr.pipe_a.estimate(m.returns,t) for t in ts}
    assert min(np.linalg.eigvalsh(list(cov.values())).flatten())>0
    packet=struct.pack('<4q',0,len(panel),len(ts),int(train.sum()))+panel.astype('<f8').tobytes()
    for t in ts:packet+=struct.pack('<q',t+1-start)+cov[t].astype('<f8').tobytes()

def neighborhood(w,q,unit=1.):
    x=compositions(q,6)
    moves=np.unique((x[:,None,:]-x[None,:,:]).reshape(-1,6),axis=0)
    z=(w[:,None,:]+unit*moves[None,:,:]).reshape(-1,6)
    return np.unique(z[(z>=0).all(axis=1)],axis=0)
def identify(v):
    return 'RC6-'+'-'.join(f'{k:g}' for k in v)+'@1.0.0' if not np.all(v==v[0]) else 'RC6-EQUAL@1.0.0'
def sweep():
    seen=set()
    table=pd.DataFrame()
    proposed=np.vstack([compositions(20,6)*5,np.full((1,6),100/6)])
    with tempfile.TemporaryDirectory() as tmp:
        exe=Path(tmp)/'screen.exe'
        subprocess.run(['go','build','-o',exe,O/'screen.go'],check=True)
        stage=0
        while True:
            w=np.array([v for v in proposed if tuple(v) not in seen])
            if not len(w):break
            ids=[identify(v) for v in w]
            seen.update(map(tuple,w))
            assert np.allclose(w.sum(1),100) and w.min()>=0
            inp=struct.pack('<q',len(w))+packet[8:]+(w/100).astype('<f8').tobytes()
            result=subprocess.run([exe],input=inp,stdout=subprocess.PIPE,check=True)
            nav,dd,loss,tn,td,te=np.frombuffer(result.stdout,dtype='<f8').reshape(-1,6).T
            frame=pd.DataFrame(w,columns=AS).assign(version=ids,stage=stage,BIL=0,
                cagr=(nav/1e5)**(1/duration)-1,dd=dd,es95=loss,risk_ok=(dd<=DD)&(loss<=es),
                train_cagr=(tn/1e5)**(1/train_span)-1,train_dd=td,train_es=te,train_ok=(td<=DD)&(te<=train_es))
            table=pd.concat([table,frame],ignore_index=True)
            ok=table[table.risk_ok]
            best=table.cagr.idxmax()
            cand=ok.cagr.idxmax() if len(ok) else table.dd.idxmin()
            print('Stage',stage,len(table),'admissible',len(ok),flush=True)
            print(table.loc[[best,cand],['version','cagr','dd','es95']].to_string(index=False),flush=True)
            if stage==0:
                train=table[table.train_ok]
                chosen=train.train_cagr.idxmax() if len(train) else table.train_dd.idxmin()
                coarse=cand
                idx=[best,*ok.nlargest(8,'cagr').index] if len(ok) else [best,cand]
            elif stage==1:
                c=table.query('stage==0 and es95<=.0135 and cagr>=.06')
                idx=c[c.dd<=.165].index.union(c[c.dd<=.175].nlargest(20,'cagr').index)
            elif stage==2:idx=ok.nlargest(6,'cagr').index
            else:idx=[best,cand]
            focus=table.loc[idx,AS].to_numpy(float)
            focus=focus[(focus*4%1==0).all(axis=1)]
            proposed=neighborhood(focus,{0:4,1:3,2:4}.get(stage,2),1 if stage<2 else .25)
            stage+=1
    assert table.version.is_unique
    save(O/'grid.csv.gz',table)
    picks={'unrestricted':best,'risk_limit' if len(ok) else 'min_dd':cand,'coarse':coarse,
           'train_frozen':chosen,'equal':table.index[table.version.str.contains('EQUAL')][0],
           'min_drawdown':table.dd.idxmin()}
    js(O/'picks.json',{k:table.version.at[i] for k,i in picks.items()})
    return table,picks

def validate():
    grid=pd.read_csv(O/'grid.csv.gz').set_index('version')
    winners=json.loads((O/'picks.json').read_text())
    summary,targets,segments=[],[],[]
    for key in dict.fromkeys(winners.values()):
        row=grid.loc[key]
        b=row[AS].to_numpy(dtype=float)/100.
        live=b>0
        book={}
        for t,C in cov.items():
            w=np.zeros(6)
            w[live]=dr.erc(C[live][:,live],b[live]/b.sum())
            book[t]=w
            u=w*(C@w)
            rc=u/u.sum()
            assert abs(rc-b).max()<2e-9 and abs(w.sum()-1)<1e-10 and w.min()>=0
            targets.append(dict(version=key,date=m.dates[t],execution=m.dates[t+1],BIL=0,
                **dict(zip(AS,w)),**{'RC_'+k:v for k,v in zip(AS,rc)},error=abs(rc-b).max()))
        tw=np.array(list(book.values()))
        for fee,mode in [(10,'regular'),(5,'regular'),(20,'regular'),(10,dr.MODES[1]),(10,dr.MODES[2])]:
            f,orders,q,error=dr.x1.replay(m,key,book,np.zeros(len(m.dates),bool),fee,mode,None if mode=='regular' else pack)
            r=metrics.returns(f)
            rf=m.cash_returns[m.start:]
            z=metrics.risk_metrics(r,rf,duration)
            summary.append(dict(version=key,role='|'.join(a for a,v in winners.items() if v==key),bps=fee,mode=mode,
                **z,fees=f.cost.sum(),annual_turnover=f.turnover.iloc[1:].sum()/duration,
                terminal=f.nav.iloc[-1],funding_error=error,**{'budget_'+k:v for k,v in zip(AS,b)},budget_BIL=0,
                **{'mean_target_'+k:v for k,v in zip(AS,tw.mean(0))},mean_target_BIL=0,
                **{'mean_actual_'+k:f['w_'+k].mean() for k in dr.ASSETS}))
            if fee==10 and mode=='regular':
                pack=q
                np.testing.assert_allclose([row.cagr,row.dd,row.es95],[z['cagr'],z['max_drawdown'],z['daily_es95']],atol=1e-8,rtol=0)
                save(O/'daily'/(key+'.csv.gz'),f)
                save(O/'orders'/(key+'.csv.gz'),orders)
                for label,i in [('train',dates<'2016'),('post',dates>='2016'),*[(y,dates.str.startswith(y)) for y in dates.str[:4].unique()]]:
                    stat=metrics.risk_metrics(r[i],rf[i],years(dates[i]))
                    if label=='train':
                        np.testing.assert_allclose([row.train_cagr,row.train_dd,row.train_es],[stat['cagr'],stat['max_drawdown'],stat['daily_es95']],atol=1e-8,rtol=0)
                    segments.append(dict(version=key,period=label,**stat))
    save(O/'results.csv',pd.DataFrame(summary))
    save(O/'targets.csv',pd.DataFrame(targets))
    save(O/'segments.csv',pd.DataFrame(segments))

if __name__=='__main__':
    init()
    sweep()
    validate()
