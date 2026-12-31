"""Fixed chronological group counterfactuals. Change only enhancement eligibility."""
from .z8_mtp_select import *
nearM={'176N1':.225,'176N2':.275}
mays=['2026-05-12','2026-05-15']
def pathM(c,k):return bank(c,k)
def maskM(ref=B):
    out={f'176E{n+1:02}':[(i,j)]for n,(i,j)in enumerate(breaks)}
    for c in costs:
        diff=np.diff(np.log(pathM(c,subject())['nav']/pathM(c,ref)['nav']))
        best=sorted([(i,j)for i,j in breaks if i>=cut and diff[i:j].sum()>1.e-10],key=lambda p:-diff[slice(*p)].sum())
        for n in [1,3]:
            if len(best)>=n:out[c+str(n)]=sorted(best[:n])
    return out

def validation(c):
    key=subject()
    x=bank(c,key);y=bank(c,B);mother=bank(c,P)
    reports=[];cache={((key,)*1300,.25):(x,key),((B,)*1300,.25):(y,B),((P,)*1300,.25):(mother,P)}
    def solve(label,typ,seq,reference=B,cap=.25):
        sig=(tuple(seq),cap)
        if sig not in cache:
            v=branch(c,label,minute=False,route=seq,cap=cap)[0]
            ix=next((i for i,s0 in enumerate(seq)if s0!=key),1300)if cap==.25 else 0
            np.testing.assert_allclose(v['nav'][:cut+ix+1],x['nav'][:cut+ix+1],rtol=1.e-10)
            storepath(tests,c+'-'+label,v)
            cache[sig]=(v,label)
            print(c,label,flush=True)
        v,name=cache[sig]
        base=bank(c,reference)
        for ph,(l,r)in segments.items():
            info=metric(v,base,l,r);other=metric(base,base,l,r)
            reports.append(dict(cost=c,case=label,typ=typ,path=name,ref=reference,vs168=(v["nav"][r]/v["nav"][l])/(mother["nav"][r]/mother["nav"][l])-1.,cm168=metric(mother,mother,l,r)["calmar"],phase=ph,steps=sum(u!=key or cap!=.25 for u in seq),baseDD=other['dd'],refCM=other['calmar'],refCAGR=other['cagr'],**info))
    for label,w in nearM.items():solve(label,'neighbor',[key]*1300,cap=w)
    solve('176May','may',[B if d in mays else key for d in dates[cut:-1]])
    for ref in [B,P]:
        for label,pairs in maskM(ref).items():
            if ref==P and label.startswith('176E'):continue
            seq=[key]*1300
            for i,j in pairs:
                l=max(i,cut);r=max(j,cut)
                seq[l-cut:r-cut]=[ref]*(r-l)
            kind='parent'if ref==P else 'event' if label.startswith('176E')else 'best'
            solve(('parent-'if ref==P else '')+label,kind,seq,ref)
    save(tests,'test-'+c,reports)
def run():
    if check(tests):return
    assert check(lock)
    freeze(tests,'176-restore',[lock,grid],dict(selected=subject(),groups=maskM(),mother=maskM(P),near=nearM,ids={k:diag('176-'+k)for k in ['main1','stress1','main3','stress3','parent-main1','parent-stress1','parent-main3','parent-stress3']},notes='原倍率各成本实际逐段撤回与交叉撤前三，保持原账户连续。主线在14个事件区间切回正式版。母版另测撤最佳及前三。'))
    try:
        with ProcessPoolExecutor(2)as pool:list(pool.map(validation,costs))
        end(tests,'承接审批、费用、实际模拟成交及库存。',selected=subject())
    except Exception as e:failed(tests,e);raise
if __name__=='__main__':run()
