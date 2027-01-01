"""Preserve all candidate paths and use the prior search population once."""
from .z8_mua_metrics import *
from . import z8_mtu_fit_r1 as previous
def population(tab):
    past=load(old.lineage.L/'families.npz');o=load(old.first/'05-audit/matrix.npz')
    base112=load(old.oldAudit/'local.npz');current=load(old.A/'local.npz')
    names=list(past['keys'])+list(o['keys'])[1:]+['old/'+k for k in base112['keys'][1:]]+list(current['keys'][1:])
    assert len(names)==1296 and len(set(names))==len(names)
    daily=lambda x:np.diff(x['nav'])/x['nav'][:-1]
    both={c:np.column_stack([past[c],o[c][:,1:],base112[c][:,1:],current[c][:,1:]])for c in costs}
    assert all(q in names for q in ['D06',J])
    for k in ['D06',J]:
        for c in costs:np.testing.assert_allclose(both[c][:,names.index(k)],daily(studyZ.path(c,k)),atol=1.e-12)
    for c in costs:
        parent=[daily(previous.path(c,k))for k in previous.active]+[daily(load(fp(previous.tests,c,k)))for k in ['low','high']]
        both[c]=np.column_stack((both[c],np.stack(parent,axis=1)))
    names+=[*previous.active,'193low','193high']
    assert len(names)==1307
    for c in costs:
        last=[daily(archive.path(c,k))for k in archive.active]+[daily(load(fp(archive.tests,c,k)))for k in ['low','high']]
        both[c]=np.column_stack((both[c],np.stack(last,axis=1)))
    names+=[*archive.active,'197low','197high']
    assert len(names)==1318
    for c in costs:
        before=[daily(lastStudy.path(c,k))for k in [E]+lastStudy.active]+[daily(load(fp(lastStudy.tests,c,k)))for k in ['low','high']]
        both[c]=np.column_stack((both[c],np.stack(before,axis=1)))
    names+=[E,*lastStudy.active,'202low','202high']
    assert len(set(names))==1330
    for c in costs:
        lastY=[daily(studyY.path(c,k))for k in studyY.active]+[daily(load(fp(studyY.tests,c,k)))for k in ['low','high']]
        both[c]=np.column_stack((both[c],np.stack(lastY,axis=1)))
    names+=[*studyY.active,'206low','206high']
    assert len(set(names))==1340
    for c in costs:
        lastZ=[daily(studyZ.path(c,k))for k in studyZ.active]+[daily(load(fp(studyZ.tests,c,k)))for k in ['low','high']]
        both[c]=np.column_stack((both[c],np.stack(lastZ,axis=1)))
    names+=[*studyZ.active,'210low','210high']
    assert len(set(names))==1350
    additions=active+['low','high']
    for c in costs:
        allnew=[daily(path(c,k))for k in active]+[daily(load(fp(tests,c,k)))for k in ['low','high']]
        both[c]=np.column_stack((both[c],np.stack(allnew,axis=1)))
    names+=additions
    assert len(set(names))==1350+len(additions)
    for scope in ('union','risk','raw'):
        cols=names if scope=='union'else keys
        mat=both if scope=='union'else {c:np.column_stack([daily(book(c,k,scope))for k in keys])for c in costs}
        for ph in ['full','actual','late','pre','dual','post']:
            if scope=='clean'and ph in ('full','pre'):continue
            l,h0=phases[ph]
            used={};indices=[];slots=[]
            for i,lab in enumerate(cols):
                code=tuple(np.rint(mat[c][l:h0,i]*1.e10).astype('i8').tobytes() for c in costs)
                if code not in used:used[code]=len(indices);indices.append(i)
                slots.append(used[code])
                tab['family'].append(dict(scope=scope,phase=ph,key=lab,first=cols[indices[slots[-1]]]))
            arr={c:mat[c][l:h0,indices]for c in costs}
            for n in (6,8):
                res=rb.audit.pbo(arr,n,[cols[i]for i in indices])
                tab['pbo'].append(dict(scope=scope,phase=ph,n=n,records=len(cols),unique=len(indices),pbo=res['pbo'],ties=sum(v['rank_fraction']==.5 for v in res['splits'])))
                for item in res['splits']:tab['splits'].append(dict(scope=scope,phase=ph,n=n,**item))
            if scope=='union':
                for k in active:
                    for c in costs:
                        q=rb.dsr(arr[c],slots[cols.index(k)],len(names)+2)
                        tab['dsr'].append(dict(key=k,cost=c,phase=ph,trials=len(names)+2,**(q or {})))

def review(tab):
    k=selected()
    def checkit(title,value,note):
        tab['gates'].append(dict(key=k,gate=title,status=rb.gate(value),rule=note))
    def allof(rows,fn,count=2):return all(fn(q)for q in rows)if len(rows)==count else None
    def pos(q):return float(q['relative'])>1.e-10 and float(q['excessCM'])>1.e-10
    def col(p,title):return pick(table(p,title),key=k)
    fitrows=col(matched,'fit');data=col(metrics,'metrics');win=col(metrics,'windows')
    ex0=col(metrics,'concentration');union=table(stress,'union');sc=table(stress,'compare');controls0=table(tests,'replay')
    checkit('HYPE-floor',allof(col(metrics,'hype'),lambda v:v['status']=='通过',4),'原与配平四组终值、Calmar不低，日历最大回撤不增。缺项不得通过')
    for comp in [B,D,J,E]:
        checkit('pre-'+comp,one(col(metrics,'dual'),ref=comp)['passBoth']=='True','无HYPE执行段原和配平在两个成本下均保住终值和Calmar、回撤不升')
    checkit('match',allof(fitrows,lambda q:int(q['match'])==1),'训练波动与正式、母版误差均不超过0.5%')
    ref0=pick(data,phase='actual',mode='raw',ref=B)
    checkit('material',all(float(q['cagr'])-float(q['refYear'])>=.20 for q in ref0)or all(float(q['refDD'])-float(q['dd'])>=.05 for q in ref0),'原倍率双档年化至少加20点或回撤至少少5点')
    for u in modes:
        for g in (B,D):
            for ph in ('actual','dual','post','late'):
                label=u+'-'+g+'-'+ph
                r=pick(data,phase=ph,mode=u,ref=g)
                checkit(label,allof(r,lambda q:pos(q)and float(q['dd'])<=float(q['refDD'])+1.e-10 and float(q['sortino'])>=float(q['refSort'])-1.e-10),'净年化和共同收盘Calmar双胜，最大回撤及索提诺不退')
                for w in [126,252]:
                    rows=pick(win,phase=ph,mode=u,ref=g,width=w)
                    checkit(label+'-'+str(w),allof(rows,lambda r:r['status']==rb.PASS,4)if rows and min(int(q['n'])for q in rows)>=4 else None,'首尾不重叠完整窗口至少四个，主压均赢60%')
                for basis in ('events','fixed63'):
                    rows=pick(ex0,phase=ph,mode=u,ref=g,group=basis)
                    checkit(label+'-'+basis,allof(rows,lambda q:float(q['top1'])<=.3 and float(q['top3'])<=.6)if rows and min(int(q['positive'])for q in rows)>=5 else None,'至少5正段，最大和前三不超过30%和60%')
                def delay(q):
                    v=one(sc,key=g,cost=q['cost'],case='single',mode=u,phase=ph)
                    return float(q['multiple'])>float(v['multiple']) and float(q['calmar'])>float(v['calmar'])
                checkit(label+'-delay',allof(pick(sc,key=k,case='single',mode=u,phase=ph),delay),'延迟一期收益与Calmar均胜')
            checkit(u+'-heavy-'+g,allof(pick(union,key=k,n=6,phase='actual',mode=u),lambda q:int(q['heavy'])<=int(one(union,key=g,n=6,phase='actual',mode=u,cost=q['cost'])['heavy'])),'1.5倍固定本金六情景超限日期并集不增')
        checkit(u+'-eight',allof(pick(union,key=k,n=8,phase='actual',mode=u),lambda q:int(q['hits'])==0),'1.3倍八情景均无资金缺口')
    for g in (B,D):
        for ph in ('actual','late'):
            rr=pick(controls0,ref=g,phase=ph)
            for n in (1,3):
                lab=['remove-'+g+'-'+c+str(n)for c in costs]
                checkit(g+'-'+ph+'-remove'+str(n),allof([v for v in rr if v['case']in lab],pos,4),'按主压成本分别撤去相对参照最佳或前三，终值与Calmar仍高')
            checkit(g+'-'+ph+'-near',sum(allof(pick(rr,case=i),lambda q:float(q['excessCM'])>1.e-10)for i in ['low','high'])/2>=.7,'新增机制强弱邻档双成本Calmar胜率至少70%')
        for meth in ('expand','roll','expandSafe','rollSafe'):
            checkit(g+'-'+meth,allof(pick(controls0,ref=g,phase='late',case=meth),lambda q:float(q['excessCM'])>1.e-10),'按时间重选后两成本Calmar均提高')
    for ph in ('actual','late','post','dual'):
        checkit('PBO-'+ph,float(one(tab['pbo'],scope='union',phase=ph,n=8)['pbo'])<=.20,'八块累计PBO至多20%')
        checkit('DSR-'+ph,allof(pick(tab['dsr'],phase=ph,key=k),lambda r:min(float(r['adjusted']),float(r['iid']))>=.95),'自相关修正与原DSR均达95%')
    checkit('family',None,'累计家族含事后诊断，前期中断无完整路径，不能认作独立样本。前瞻不作否决。')
    return rb.verdict({q['gate']:q['status']for q in tab['gates']})
def run():
    if sealed(audit):return
    completed=[plan,*stages,matched,stress,tests,metrics]
    assert all(sealed(p) for p in completed)
    freeze(audit,completed+[archive.audit,prior.robust,lastStudy.audit,lastStudy.tests,studyY.audit,studyY.tests,studyZ.audit,studyZ.tests],dict(winner=selected(),count=1350+len(active)+2,description='1350原路径加8个新方案及2个邻档，按主压收益共同去重。历史中断的两项额外计入DSR罚项，实际1362。'))
    try:
        tab=defaultdict(list);population(tab);result=review(tab)
        for name,rr in tab.items():csvout(audit,name,rr)
        end(audit,winner=selected(),verdict=result,qualified=bool(result==rb.PASS))
    except Exception:fail(audit);raise
if __name__=='__main__':run()
