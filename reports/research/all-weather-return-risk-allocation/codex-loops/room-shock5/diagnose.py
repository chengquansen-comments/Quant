"""既有账本核对。按原急跌日期隔离二档及再平衡效应，不生成新交易。"""
import argparse
import numpy as np
import pandas as pd
from episode import ROOT,read,ASSETS,spans,decompose,inventory,same

def main(out):
    px=read(ROOT/'parent/engine/data/etf_prices.csv')
    book=read(out/'ledger.csv.gz')
    g={k:v for k,v in book.groupby('key',sort=False)}
    dates=g['L02c'].date.to_numpy()
    start=px.date.tolist().index(dates[0])
    op=px[['open_'+s for s in ASSETS]].to_numpy()[start:]
    cl=px[['close_'+s for s in ASSETS]].to_numpy()[start-1:]
    keys=['L02c','SHAM','P06','S01','S09d','S09']
    inv={k:inventory(g[k],dates,op/cl[:-1],cl[1:]/op) for k in keys}
    states=read(out/'states.csv.gz')
    # 独立从归档净资产读信号，仅依赖截至当日的前缀。
    nav=np.r_[1e5,g['L02c'].nav.values[:-1]]
    s=pd.Series(nav)
    panel=pd.DataFrame(dict(decision=px.date.to_numpy()[start-1:-1],execution=dates,
        shadow=nav,drawdown=1-nav/s.cummax(),ret5=s.pct_change(5),ret10=s.pct_change(10),ret20=s.pct_change(20)))
    panel['pre_sigma5']=s.pct_change().shift(5).rolling(63).std()*np.sqrt(5)
    panel['threshold3x']=(3*panel.pre_sigma5).clip(.02,.04).fillna(.03)
    fast=(panel.ret5<-.03)&(panel.index>=10)
    deep=(fast.rolling(3).sum()==3).to_numpy()
    for k,raw,cuts in [('P06',fast,2),('S01',fast,1),('S03b',(panel.ret5<-panel.threshold3x)&(panel.index>=10),2)]:
        multiple=(raw.rolling(3).sum()==3).to_numpy()
        recovering=(~raw & panel.ret10.gt(0)).to_numpy()
        level=prev=0;trace=[]
        for i,hit in enumerate(raw):
            if hit:
                level=max(level,min(cuts,1+int(multiple[i])));prev=0
            elif level and recovering[i] and prev:
                level-=1;prev=0
            else:prev=int(recovering[i])
            trace.append(level)
        same(trace,states[states.key==k].new_level)
        panel[k]=trace
    for k in ['S07c','S08','S09a','P07c']:
        panel[k]=states[states.key==k].new_level.values
    assert len(spans(fast.to_numpy()))==31 and len(spans(deep))==7
    panel['shock']=fast.astype(int)
    panel['deep_confirm']=deep.astype(int)
    panel.to_csv(out/'signal_audit.csv',index=False)
    events=[]
    for j,(l,h) in enumerate(spans(panel.P06.to_numpy()>0),1):
        z={k:decompose(inv[k],inv['L02c'],l,h) for k in keys}
        record=dict(event=j,entry=dates[l],end=dates[h] if h<len(nav) else '',complete=int(h<len(nav)),
                    deep=int(deep[l:h].any()),days=h-l)
        for tag,x,y in [('clock','SHAM','L02c'),('sizing','P06','SHAM'),('total','P06','L02c'),
                        ('skip_deep','S01','P06'),('sizing80','S09','S09d')]:
            for f in ['net','up','down','cost']:
                record[tag+'_'+f]=z[x][f]-z[y][f]
        same(record['clock_net']+record['sizing_net'],record['total_net'])
        events.append(record)
    d=pd.DataFrame(events)
    d.to_csv(out/'event_decomposition.csv',index=False)
    on=d[(d.complete==1)&(d.deep==1)]
    assert len(on)==6
    same(d.total_net,read(out/'episode_cases.csv').query("key=='P06'").net_log)
    same(d.skip_deep_net,read(out/'episode_paired.csv').query("key=='S01'").vs_P06_log)
    assert len(read(out/'checks.csv').dropna(subset=['anchor_error']))==50
    print('PASS',len(panel),len(events),len(on))
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--out',type=type(ROOT),default=ROOT/'evidence')
    main(parser.parse_args().out)
