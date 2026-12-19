from .z3_marginal_attribution import *
CHECK=ROOT/'z3-marginal-offsets_20261220'
def run():
    CHECK.mkdir(exist_ok=True)
    with catalog_lock(CHECK):
        proto=read_json(RUN/'protocol.json')
        proto.update(strategy_id='z3-marginal-offsets',scoring='事后验证所有7个上限相对Z2、无空头及66的全部起点敏感性，预热126收益后逐窗重置高水位。逐切法不重叠，切法互相重叠，不能当作独立验证。')
        proto['data_visibility'].update(source=z.pool.shared.old.verified(RUN),diagnostic=digest(Path(__file__)))
        p.jm8_v11.write_frozen(CHECK/'protocol.json',proto)
        l=read_json(RUN/'ledger.json')
        dates=l['dates'][126:]
        out={};ledger={}
        lines=['# Z3.73 全起点敏感性','','|成本|基准|上限版|窗口|首端|尾端|滚动胜率|达标切法比例|最低胜率|最高胜率|','|---|---|---|---|---|---|---|---|---|---|']
        for c,t in l['paths'].items():
            out[c]={};ledger[c]={}
            for width in (126,252):
                curves={}
                for k in (*CTRL,*(cap(i) for i in range(0,60,10))):
                    nav=np.array(t[k]['nav'][126:])
                    m=np.lib.stride_tricks.sliding_window_view(nav,width+1)
                    draw=np.max(1-m/np.maximum.accumulate(m,axis=1),axis=1)
                    dt=np.diff(np.array(dates,dtype='datetime64[D]')).astype(int)
                    dd=np.convolve(dt,np.ones(width),mode='valid')
                    curves[k]=((m[:,-1]/m[:,0])**(365.25/dd)-1)/draw
                for ctrl in CTRL:
                    for i in range(0,61,10):
                        k=cap(i)
                        if k==ctrl:continue
                        wins=curves[k]>curves[ctrl]+1e-10
                        rates=np.array([wins[j::width].mean() for j in range(width)])
                        paired=[gate.windows(dates,np.array(t[k]['nav'][126:]),np.array(t[ctrl]['nav'][126:]),width,tail) for tail in (False,True)]
                        np.testing.assert_allclose([a['wins']/a['count'] for a in paired],rates[[0,(len(dates)-1)%width]])
                        label=f'{ctrl}-{i}-{width}'
                        ledger[c][label]=rates.tolist()
                        vals=[wins.mean(),(rates>=.6).mean(),rates.min(),rates.max()]
                        out[c][label]=vals
                        lines.append(f"|{c}|{ctrl}|{k}|{width}|"+''.join(f"{a['wins']}/{a['count']}|" for a in paired)+''.join(f'{v:.1%}|' for v in vals))
                        if ctrl==BASE:print(lines[-1])
        d.save(CHECK,proto,dict(results=out),dict(dates=dates,offsets=ledger),lines)
if __name__=='__main__':run()
