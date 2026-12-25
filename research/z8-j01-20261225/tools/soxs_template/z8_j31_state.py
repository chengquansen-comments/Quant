"""Post-hoc diagnostics. Equal pre-seam inventory and carry at 75k, late order attribution."""
from .z8_j30_robust import *
state31=root.with_name('z8-j31-state_20261225')
def statejob(args):
    c,k,tag=args
    if tag=='same':y=run_engine(c,j1,75000,schedule={982:k})
    elif tag=='reverse':y=run_engine(c,k,75000,schedule={982:j1})
    elif tag=='m16':
        l=du.dates.index('2023-10-12');r=du.dates.index('2024-01-16')
        y=run_engine(c,k,75000,schedule={l:j1,r:k})
    else:raise ValueError(tag)
    return y.nav,y.calendar,y.source['raw'],np.array([v[5][:4]for v in y.source['ledger']])[du.ctx[c,'funded'].ix[1:]-1]
def run():
    state31.mkdir(exist_ok=True)
    idx=inputs()
    p=read_json(root/'protocol.json')
    jobs=list(product(cost,angles,['same','reverse','m16']))
    p.update(strategy_id='Z8.J31-switch',capital=75000,variants={f'Z8.J31-{k[3:6]}-{t}@0.1.0':[k,t]for c,k,t in jobs},
        data_visibility=dict(source=verified(root),script=digest(Path(__file__))),scoring='事后配对诊断，固定7.5万下排除入篮前旧仓和不同成交状态。分别沿用J01与对手的前序状态，在982位置互换SOL规则。额外撤回上轮识别的2023-10-12至2024-01-16期间信号。只作归因，非新的可交易策略。')
    freeze(state31,p)
    rr=[];nav=[];cal=[]
    with ProcessPoolExecutor(4,initializer=boot,initargs=(prepare(),))as pool:
        for (c,k,t),(y,d,legs,q) in zip(jobs,pool.map(statejob,jobs)):
            j=books(idx,75000,c,j1);a=books(idx,75000,c,k)
            l=0 if t=='m16'else 982
            b=j if t=='same'else a
            if t!='m16':
                np.testing.assert_array_equal(y[:983],b['nav'][:983])
                np.testing.assert_allclose(q[:982]*b['hold'][:982,:,12],b['hold'][:982,:,0],atol=1.e-7)
            ref=j if t=='m16'else b
            rel=y[-1]/y[l]/(ref['nav'][-1]/ref['nav'][l])
            cash=legs[l:].sum()-ref['book'][l:,0].sum()
            sign=-1 if t=='reverse'else 1
            rr.append(dict(key=k,cost=c,test=t,relative=rel**sign-1,cash=cash*sign,terminal=y[-1]))
            nav.append(y);cal.append(d)
    rowsave(state31,'matched.csv',rr)
    store(state31/'switch.npz',nav=np.stack(nav),cal=np.stack(cal))
    finish(state31,dict(paths=len(rr),forward=0));print(verified(state31))
if __name__=='__main__':run()
