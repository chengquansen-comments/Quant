"""Post-hoc attribution. Only switch off the MS102 deletion during original MS98 periods."""
from .z8_msy_proof import *
Q=Y/'17-removal'
def masks():
    def delta(c,k):return np.diff(np.log(view(c,k)['nav']/view(c,'98')['nav']))
    out=m.d.locally(counter.cuts,delta=delta)('102');out.pop('crisis')
    assert len(out)==4
    return out
def evaluate(c):
    table={'98':saved('98'),'102':saved('102')};fn,_=entry(table)
    assert replace(table['98'],crypto='no03B')==table['102']
    x=view(c,'102');y=view(c,'98')
    r=np.diff(np.log(x['nav']/y['nav']))
    top=np.argsort(-r)[:3]
    stats=[];cache={}
    for key,parts in masks().items():
        token=tuple(map(tuple,parts))
        if token not in cache:
            seq=[table['102']]*N
            for i,jj in parts:seq[i:jj]=[table['98']]*(jj-i)
            w=fn(c,'102',route=seq)[0]
            np.testing.assert_allclose(w['nav'][:parts[0][0]+1],x['nav'][:parts[0][0]+1],rtol=1.e-10)
            file=f'{c}-{key}.npz';h.store(Q/file,**w)
            cache[token]=(file,w)
        file,w=cache[token]
        stats.append(dict(cost=c,case=key,ref='98',key='102',file=file,fullDelta=np.expm1(sum(r)),omittedDays=','.join(dates[i+1]for i in top),without3days=np.expm1(sum(r)-sum(r[top])),**compare(w,y,'full')))
    tab(Q/f'restore-{c}.csv',stats)
def review():
    valid(G);valid(dest('98'));valid(dest('102'))
    seal(Q,'MS102-on98',[dest('98'),dest('102'),G,INPUTS],dict(segments=masks(),mode='事后拆解相同风险、加密底部和半导体规则下，删除额外上行倾斜的贡献。只恢复指定区间的98原申请，库存连续。原14段与事后前三正日诊断分开，不参与选模。'))
    try:
        with ProcessPoolExecutor(2)as ex:list(ex.map(evaluate,COST))
        done(Q,ref='98',posthoc=True)
    except Exception as exc:fail(Q,exc);raise
if __name__=='__main__':review()
