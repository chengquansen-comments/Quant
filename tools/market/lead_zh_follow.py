"""Post-hoc robustness and follow-through diagnostics, no live execution."""
from tools.market.lead_zh_study import (np, json, Path, RUN, freeze, data, values, paid, clock, N,
                                        summary,sha,datetime,timezone,syms)
ID='ZHfollow'
VERSION='0.1.0'


def events(x,p,params):
    width,z,h,grid=params
    t=np.arange(60,N-90,grid)
    change=p[t]/p[t-width]-1
    b=change[:,2:].mean(1)
    mask=(change[:,0]>=z)&(change[:,1]>=h)&(change[:,0]>b)&(change[:,1]>b)
    out=[]
    for i in t[mask]:
        if not out or i>=out[-1]+90:
            out.append(int(i))
    return out


def confirm(x,p,at,window):
    high=x[at-5:at,2:,2].max(0)
    for i in range(at+5,at+window+1,5):
        if (p[i,2:]>high).sum()>=2 and max(p[i,:2]/p[at,:2])>=1:
            return i
    return None


def run():
    x,meta=data()
    parent=json.loads((RUN/'protocol.json').read_bytes())
    parent_r=json.loads((RUN/'results.json').read_bytes())
    assert parent['source_sha256']==meta and parent_r['protocol_sha256']==sha(RUN/'protocol.json')
    assert sha(RUN/'events.json')==parent_r['artifacts_sha256']['events.json']
    p=values(x)[0]
    fund=paid()
    variants={'grid':[5,.01,.005,5],'rolling':[5,.01,.005,1],'minute':[1,.01,.005,1],
              'rollingExtreme':[5,.05,.01,1],'trend':[35,.05,.01,1],'trendExtreme':[35,.10,.02,1]}
    starts={name:events(x,p,v) for name,v in variants.items()}
    proto=dict(strategy_id=ID,strategy_version=VERSION,variants=variants,confirm=[30,40,45],
        code_sha256=sha(Path(__file__)),parent=sha(RUN/'results.json'),frozen=datetime.now(timezone.utc).isoformat(),
        evidence_class='已见历史的事后诊断，单独于日线策略，不选优、不晋升。',windows=parent['windows'],
        parameters='参数依次为观察分钟、ZEC阈值、HYPE阈值、步长。双币各自跑赢三币均值，去重90分钟。grid上确认要求信号后每五分钟至少两币收盘严格超过各自信号五分钟最高价，且至少一个领先币不低于信号收盘。',
        execution='触发后等一分钟，三币等名义开盘价代理，计实际资金费及双边单次10、30基点。确认最多等30、40、45分钟。无盘口，不能当作成交。',
        scoring='直跟和等待确认的15、30、35分钟路径。未确认计空仓。日期聚类。极端事件只展示，统计不独立。另报固定窗口价格波动。')
    freeze(RUN/'follow_protocol.json',proto)
    def observe(signal,enter):
        row={'signal':clock(signal),'confirmed':clock(enter) if enter else None}
        if enter is None:
            return row
        t=enter+1
        for h in (15,30,35):
            gross=(x[t+h,2:,1]/x[t,2:,1]-1).mean()
            pay=((fund[t+h]-fund[t])/x[t,2:,1]).mean()
            row[str(h)]=float(gross)
            for cost in (10,30):
                row[f'{h}net{cost}']=float(gross-pay-cost/10000*(2+gross))
        return row
    rows={k:[observe(i,i) for i in v] for k,v in starts.items()}
    for w in proto['confirm']:
        rows[f'wait{w}']=[observe(i,confirm(x,p,i,w)) for i in starts['grid']]
    result={}
    for k,v in rows.items():
        active=[t for t in v if t['confirmed']]
        dates=[row['signal'][:10] for row in active]
        su={name:summary([row[name] for row in active],dates) for name in active[0] if name not in ['signal','confirmed']} if active else {}
        result[k]=dict(total=len(v),filled_proxy=len(active),stats=su,
            all_signals_net10=float(np.mean([row.get('35net10',0.) for row in v])) if v else None)
    day=observe(N+235,confirm(x,p,N+235,40))
    changes=[]
    for row in json.loads((RUN/'events.json').read_bytes()):
        if 'diff' not in row:
            continue
        i=row['i']
        controls=[int((datetime.fromisoformat(u)-datetime.fromisoformat(clock(0))).total_seconds()/60) for u in row['controls']]
        z=[float((x[t+36,2:,1]/x[t+1,2:,1]-1).mean()) for t in controls]
        assert abs(np.mean(z)-row['control'])<1e-10
        changes.append((row['date'],abs(row['h35']),float(np.mean(np.abs(z)))))
    vol={k:summary(vals,[row[0] for row in changes]) for k,vals in
        [('event',[y for _,y,z in changes]),('control',[z for _,y,z in changes]),('diff',[y-z for _,y,z in changes])]}
    freeze(RUN/'follow_events.json',rows)
    freeze(RUN/'follow_results.json',dict(strategy_id=ID,strategy_version=VERSION,protocol_sha256=sha(RUN/'follow_protocol.json'),
         events_sha256=sha(RUN/'follow_events.json'),stats=result,today=day,posthoc_abs=vol))
    for k,v in result.items():
        print(k,v['filled_proxy'],[(n,round(v['stats'][n]['mean']*100,3)) for n in ['15','30','35','35net10']] if v['stats'] else None)
    print(day,vol['diff'])


if __name__=='__main__':
    run()
