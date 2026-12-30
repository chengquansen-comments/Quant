"""MS88. Financing diagnostic on identical frozen turnover. Not a trading candidate."""
from .z8_msx_run import *
F=H/'06-cash'
def balance(x,mode,cap0):
    r=np.diff(x['nav'])/x['nav'][:-1]
    total=np.empty(len(r)+1);total[0]=cap0 if mode=='fixed'else 0.
    for i,pnl in enumerate(r):
        total[i+1]=np.clip(total[i]+pnl,0.,cap0) if mode=='carry'else total[i]
    return total
def restate(x,extra):
    # Cash is unavailable to increase orders. Returns reflect total encumbered capital.
    start=extra[:-1];r=np.diff(x['nav'])/x['nav'][:-1]
    y=np.r_[1.,np.cumprod(1+r/(1+start))]
    cal=np.empty_like(x['cal'])
    for i,(l,t)in enumerate(zip(days,days[1:])):
        cal[l:t]=y[i]*(1+(x['cal'][l:t]/x['cal'][l]-1)/(1+start[i]))
    cal[-1]=y[-1]
    t=x['rows'].copy()
    t/=1+start[:,None]
    np.testing.assert_allclose(np.diff(y)/y[:-1],t[:,:3].sum(1),atol=1.e-9)
    return dict(nav=y,cal=cal,rows=t,turn=x['turn']/(1+start))
def run():
    valid(P);valid(E)
    controls={'carry':'Z8.MS88-carry@0.1.0','fixed':'Z8.MS88-fixed@0.1.0'}
    lock(F,'MS88',[P,E,D],dict(note='独立资金占用诊断，不把额外抵押当作收益来源。固定执行规模照原版，模拟结余先弥补损失，最多暂留原90%风险线对应的10%现金；固定增加同量抵押为对照。两者都以占用本金计收益，按同一现金与盈亏逐日归一，不抵扣应付资金费，缓冲不计息。仍依赖原固定规模每日补差，无法代替实盘。',modes=controls),controls)
    out=[];risk=[]
    for c in COST:
        for k in ['69L','69J',champion()]:
            normal=get(c,k)
            for mode in controls:
                reserve=balance(normal,mode,.1)
                v=restate(normal,reserve)
                h.store(F/f'{c}-{mode}-{k}.npz',**v,reserve=reserve)
                for ph in ['full','pre','post']:
                    l,r=spans[ph]
                    out.append(dict(key=k,cost=c,mode=mode,extra=S*reserve[l:r].mean(),**compare(v,normal,ph)))
                for scene in scenes[:-1]:
                    x=points(c,k,scene);s=sheet(x,1.3)
                    # Separate 1300-period restarts. Submitted and held figures still use original cash/tier marks.
                    b=balance(x,mode,.1)
                    for stage in ('decision','submission','fixed','equity'):
                        den=1.+(b[1:]if stage=='fixed' else b[:-1])
                        alt=s[stage]/den
                        if stage=='equity':
                            alt=s['fixed']/(1.+b[:-1]+x['book'][:,0]/S)
                        risk.append(dict(key=k,cost=c,case=scene,stage=stage,mode=mode,**conditioned(alt,s[stage])))
    tab(F/'capital.csv',out);tab(F/'protection.csv',risk);done(F,diagnostic=True)
if __name__=='__main__':
    try:run()
    except Exception as e:fail(F,e);raise
