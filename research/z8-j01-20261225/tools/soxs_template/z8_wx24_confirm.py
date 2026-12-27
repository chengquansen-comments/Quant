from .z8_wx24_check import *
T=P.with_name('z8-wx24-confirm_20261227')
def run():
    T.mkdir(exist_ok=True)
    p=w.read_json(Q/'protocol.json')
    p.update(strategy_id='Z8.WX24-confirm',data_visibility=dict(check=w.verified(Q),base=w.verified(P),script=w.digest(Path(__file__))))
    p['parameters']['extra']='追加反证。VD和VE相对J01按正贡献最大一、三段双成本重跑，另测试三项组合仅在JD03没有减仓时允许E新减，重叠时每期恢复5点，不再新增保护。后验诊断，不作新冠军。逐档复核14至16%回撤计数。'
    p['variants']['exclusive']='Z8.WX24-exclusive@0.1.0'
    w.freeze(T,p);print('sealed',flush=True)
    d.boot(d.state());rows=[];cuts=[];audit=[]
    for c in w.cost:
        b=load(c,'J');bank=arrays(c);original=bank['VDE'];v7=original['v7'].copy()
        for t in range(len(v7)):
            prev=v7[t-1]if t else 1.
            if original['lim'][t,0]<1:v7[t]=min(1.,prev+.05)
            else:v7[t]=np.clip(v7[t],prev-.025,prev+.05)
        bank['exclusive']=dict(original,v7=v7)
        for case in cases:
            a=replay(c,'exclusive',case)
            w.store(T/f'{c}-{case}.npz',**a)
            for phase,l,h in w.spans:rows.append(dict(cost=c,case=case,phase=phase,**stats(a,load(c,'J',case),l,h)))
        for k in ['J','V','VD','VE','VDE','VDElo','VDEhi','exclusive']:
            a=load(c,k)if k!='exclusive'else dict(np.load(T/f'{c}-normal.npz'))
            x=a['cal'];dd=1-x/np.maximum.accumulate(x);idx=np.flatnonzero(dd<1.e-13);depth=np.maximum.reduceat(dd,idx)
            cuts.append(dict(cost=c,key=k,**{'n'+str(n):int(sum(depth>n/100))for n in (10,14,15,16,18,20)},jan=depth[np.flatnonzero(idx==(date(2026,1,29)-date.fromisoformat(ds[0])).days)[0]]if (date(2026,1,29)-date.fromisoformat(ds[0])).days in idx else None))
        for k in ['VD','VE']:
            for rank in w.cost:
                g=groups(load(rank,k),load(rank,'J'));order=sorted(g,key=g.get,reverse=True)
                for n in [1,3]:
                    route=[k]*1301
                    for u in order[:n]:
                        l,h=blocks[int(u)];route[l:h]=['J']*(h-l)
                    a=replay(c,k,route=route)
                    audit.append(dict(cost=c,key=k,rank=rank,omit=n,relative=rel(a,b),dd=review.risk(a['cal'])['dd']))
    for n,a in [('counter',rows),('cuts',cuts),('drops',audit)]:w.rowsave(T,n+'.csv',a)
    w.finish(T,dict(forward=0));print(w.verified(T))
if __name__=='__main__':run()
