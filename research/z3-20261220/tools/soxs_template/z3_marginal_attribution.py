"""Marginal decomposition of frozen Z3.73 full replays."""
from .z3_marginal_budget import *
OUT=ROOT/'z3-marginal-attribution_20261220'
STATES=['预热','中短期均跌','中跌短涨','中涨短跌','中短期均涨']
PAIRS=[(0,20),(20,40),(40,60),(0,60)]+[(v,v+10) for v in range(0,60,10)]
def cap(i):return OFF if i==60 else key(73,i)

def stats(x):
    win=x[x>1e-12];loss=-x[x< -1e-12]
    w,l=len(win),len(loss)
    return dict(n=len(x),positive=w,negative=l,flat=len(x)-w-l,win=w/(w+l) if w+l else None,
        odds=float(win.mean()/loss.mean()) if w*l else None,avg_win=float(win.mean()) if w else None,
        avg_loss=float(loss.mean()) if l else None,mean=float(x.mean()) if len(x) else None,
        net=float(x.sum()),exclude_best=float(x.sum()-x.max()) if len(x) else None)
def describe(mask,delta,dates):
    ids=np.flatnonzero(mask)
    groups=[g for g in np.split(ids,np.where(np.diff(ids)>1)[0]+1) if len(g)]
    values=np.array([delta[g].sum() for g in groups])
    return dict(day=stats(delta[mask]),episode=stats(values),
      ranges=[[dates[g[0]],dates[g[-1]+1],float(v)] for g,v in zip(groups,values)])
def run():
    OUT.mkdir(exist_ok=True)
    evidence=z.pool.shared.old.verified(RUN)
    proto=read_json(RUN/'protocol.json')
    proto.update(strategy_id='z3-marginal-attribution',scoring='冻结配对回放拆解。原预算超过下界时为有效区间；按前一收盘已知的21和63期篮子方向分组，近零差绝对值不超过1e-12。全路径净值对数差包括非生效期的在途与复利差。13段危机分组内最大正贡献交叉撤销并重放。')
    proto['data_visibility'].update(input_hash=evidence,analysis=digest(Path(__file__)))
    with catalog_lock(OUT):
        p.jm8_v11.write_frozen(OUT/'protocol.json',proto)
        l=read_json(RUN/'ledger.json');dates=l['dates']
        panel=read_json(d.inp.PANEL)
        state=np.r_[-1,regimes(panel)[:-2]]
        _,valid,_=features(panel)
        results={};led={}
        _,ds,data=tape.load(dates)
        assert ds==dates
        t=read_json(qa.src.TARGETS/'ledger.json')['paths']
        lines=['# Z3.73 额外预算边际贡献','', '对照 '+', '.join(CTRL)+'。上限版本 '+', '.join(cap(j) for j in range(0,60,10))+'。','',
        '相对对数净值变化以百分点列示。盈亏比为平均正贡献除以平均负贡献绝对值。状态在预算决定时可见，胜率剔除零差区间。连续段按条件连续满足合并，非独立交易。','',
        '|成本|范围|状态|区间|胜率|盈亏比|均值bp|累计对数点|段数|段胜率|去最佳段对数点|',
        '|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
        def fmt(v,f):return format(v,f) if v is not None else '—'
        for c,paths in l['paths'].items():
            out=results[c]={};led[c]={}
            b=np.array(l['budgets'][c][OFF][:-1])
            years=np.array([day[:4] for day in dates[1:]])
            for lo,hi in PAIRS:
                label=f'{lo}-{hi}'
                low,high=cap(lo),cap(hi)
                nav,ref=[np.array(paths[k]['nav']) for k in (high,low)]
                delta=np.diff(np.log(nav/ref))
                active=b>1+lo/100+1e-9
                idx=active.astype(int)
                ret=(nav[-1]/ref[-1]-1)
                np.testing.assert_allclose(np.expm1(delta.sum()),ret,atol=1e-11)
                masks={'全路径':np.ones(len(b),bool),'生效':active,'残余':~active}
                masks.update({name:active&(state==j-1) for j,name in enumerate(STATES)})
                masks.update({'无HYPE':active&~valid,'有HYPE':active&valid})
                masks.update({year:years==year for year in sorted(set(years))})
                groups={name:describe(mask,delta,dates) for name,mask in masks.items()}
                np.testing.assert_allclose(sum(groups[k]['day']['net'] for k in STATES),groups['生效']['day']['net'],atol=1e-10)
                events={dates[i]:float(delta[i:j].sum()) for i,j in proto['parameters']['events']}
                out[label]=dict(groups=groups,relative=float(ret),events=events,concentration=gate.concentration(events),omit={},
                    matched=d.compare(paths,high,low,dates,x.Z1.FEES[c]))
                led[c][label]=delta.tolist()
                for name,q in groups.items():
                    a=q['day'];g=q['episode']
                    lines.append(f"|{c}|{label}|{name}|{a['n']}|{fmt(a['win'],'.1%')}|{fmt(a['odds'],'.2f')}|{fmt(a['mean']*1e4 if a['n'] else None,'.2f')}|{100*a['net']:+.2f}|{g['n']}|{fmt(g['win'],'.1%')}|{fmt(100*g['exclude_best'] if g['n'] else None,'+.2f')}|")
                    if name in ['生效',*STATES[1:]] and hi-lo>=20:print(lines[-1],flush=True)
            np.testing.assert_allclose(np.sum([led[c][f'{j}-{j+10}'] for j in range(0,60,10)],axis=0),led[c]['0-60'],atol=1e-10)
        for lo,hi in PAIRS[:4]:
            label=f'{lo}-{hi}'
            best={q[label]['concentration']['best'] for q in results.values()}
            for c,paths in l['paths'].items():
                for i,j in proto['parameters']['events']:
                    if dates[i] not in best:continue
                    w=np.array(l['targets'][c][cap(hi)])
                    w[i:j]=l['targets'][c][cap(lo)][i:j]
                    a,_=engine.replay(data,dates,w,np.array(t[c][HIGH]['semi']),x.Z1.FEES[c],cap(hi))
                    results[c][label]['omit'][dates[i]]=dict(relative=a['ending']/paths[cap(lo)]['nav'][-1]-1,stats=a)
        d.save(OUT,proto,dict(results=results),dict(dates=dates,states=state.tolist(),log_delta=led),lines)
if __name__=='__main__':run()
