"""Cross-check the optimistic ceiling against a non-look-ahead persistence diagnostic."""
from .z8_mun_analysis import *
def run():
    if sealed(checkC):return
    assert sealed(analysisC)
    freeze(checkC,[analysisC],dict(scope='归因反证，非可交易路径。按不重叠63期块对照，上一完整块对两个成本都更好的动作能否延续，使用两档较弱的对数改善择优，没赢则关。起始块无动作。四个基准成本组合共用动作再核一次。未补交易费用或重建交接库存。保留同阶段固定动作和已见历史标识。',limit='每个分段与参照仅使用已定轻重两档及关闭。按期间重新归一。上限不得当作预测。主窗双成本四格分别与正式组合及本身对照。'))
    try:
        const=table(analysisC,'constant');bounds=table(analysisC,'frontier')
        block=table(analysisC,'blocks');fixedRows=table(analysisC,'basic')
        fit=table(matchC,'summary');tab=defaultdict(list)
        for mode in modes:
          for el in elements:
            for phase in windowsP:
                rows=pick(block,mode=mode,element=el,phase=phase)
                order0=sorted({q['start']for q in rows})
                for b in [*anchors,'both']:
                    selected=anchors if b=='both' else [b]
                    mats=[]
                    for base in selected:
                        for c in costs:
                            q=sorted(pick(rows,ref=base,cost=c),key=lambda u:u['start'])
                            assert [u['start']for u in q]==order0
                            mats.append(np.array([[0.,float(t['light']),float(t['full'])]for t in q]))
                    mats=np.stack(mats)
                    conservative=mats.min(0)
                    best=conservative.argmax(1)
                    prev=np.r_[0,best[:-1]];ix=np.arange(len(prev))
                    use=prev!=0
                    payoff=conservative[ix,prev]
                    pos=conservative[ix,best]
                    harmonic=mats[:,ix,prev].sum(1)
                    after=sorted(pos,reverse=True)[3:]
                    tab['persistence'].append(dict(mode=mode,element=el,phase=phase,ref=b,n=len(prev),agree=sum(pos>1.e-10),oracle=np.expm1(pos.sum()),oracleNo3=np.expm1(sum(after)),attempts=sum(use),wins=sum(payoff>1.e-10),winsRate=sum(payoff>1.e-10)/max(1,sum(use)),pastFloor=np.expm1(harmonic.min()),pastBest=np.expm1(harmonic.max())))
            for b in anchors:
                for c in costs:
                    front=one(bounds,ref=b,cost=c,mode=mode,element=el,phase='actual')
                    fixed0=pick(const,ref=b,cost=c,mode=mode,phase='actual')
                    for suffix in ('1','2'):
                        v=one(fixed0,key=el+suffix)
                        assert float(front['bestAnn'])>=float(v['d_cagr'])-1.e-8
                        for label,field,coef in [('tailRoom','d_es',-1.),('rmsRoom','d_rms',-1.),('exitRoom','d_exit',1.)]:
                            assert float(front[label])+1e-8>=coef*float(v[field]),(b,c,el,label)
                        if float(v['d_dd'])<0:assert float(front['protectedAnn'])+1.e-8>=float(v['d_cagr'])
                        if float(v['d_cagr'])>0:assert float(front['floorDD'])+1.e-8>=-float(v['d_dd'])
        for b in anchors:
            for k in variants:
                pool=[]
                for mode in modes:
                    for c in costs:
                        y=one(fixedRows,mode=mode,cost=c,phase='post',key='base',ref=B)
                        x=one(fixedRows,mode=mode,cost=c,phase='post',key=k,ref=b)
                        ok=mode=='raw'or int(one(fit,key=k,ref=b,cost=c)['match'])==1
                        rel=float(x['multiple'])/float(y['multiple'])-1.
                        cm=float(x['calmar'])-float(y['calmar']);dd=float(x['dd'])-float(y['dd'])
                        passed=ok and rel>=0 and cm>=0 and dd<=0
                        pool.append(passed)
                        tab['floor'].append(dict(ref=b,key=k,cost=c,mode=mode,match=ok,terminal=rel,calmar=cm,calendarDD=dd,ok=passed))
                for r in tab['floor'][-4:]:r['complete']=all(pool)
        for tag,items in tab.items():csvout(checkC,tag,items)
        end(checkC,roles=elements,forecast='no',strategySearch=False)
    except Exception:fail(checkC);raise
if __name__=='__main__':run()
