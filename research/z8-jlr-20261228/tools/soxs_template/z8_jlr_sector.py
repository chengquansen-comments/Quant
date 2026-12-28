"""Two-stage deep recovery inside the unchanged three-account semiconductor engine."""
from .z8_jlr_core import *
sys.path.insert(0,str(SVD.resolve()))
import replay37 as sv
schemes={
 'confirm':(.15,2,True,'settle'), 'lo':(.10,2,True,'settle'),'hi':(.20,2,True,'settle'),
 'early':(.15,1,True,'settle'),'slow':(.15,3,True,'settle'),
 'rebound':(.15,2,True,'deep'), 'slope':(.15,2,True,'slope'),
 'simple':(.15,2,False,'settle'),'bare':(.15,2,False,'bare'),
 'cycle':(.15,2,True,'cycle')}
def direction(k,r,weak,prev,age):
    level,days,rel,style=schemes[k]
    above=r['above200'];bull=r['bull'];defense=.90 if bull else .50
    if (prev=='TOP' and above) or r['top']:return 'TOP','SPY',.90
    if not above and r['dd']<level:return 'CASH',None,0.
    if rel and bull and weak:return ('RELATIVE','SMH',.99) if above else ('RELATIVE_CASH',None,0.)
    if above:
        if not bull and r['dd']<level:return 'NORMAL','SMH',.50
        if style!='bare' and age and not r['rising20']:return 'WAIT','SMH',defense
        tag,sym,amt=('ATTACK'if r['dd']>=level else 'NORMAL'),'SOXL',.99
    else:
        deep=r['dd']>=(.20 if bull else .40)
        enabled=(deep or r['above20']) if style in ('deep','cycle')else r['above20']
        if style=='slope':enabled=enabled and r['rising20']
        if not enabled:return 'DEFENSE','SMH',defense
        if prev=='DEEP':step=days+1
        elif str(prev).startswith('REC'):step=int(prev[3:])+1
        else:step=1
        if step<=days:
            return 'REC'+str(step),'SOXL',.99*step/(days+1)
        tag,sym,amt='DEEP','SOXL',.99
    if r['bubble']:return ('BUBBLE','SMH',.5) if above and r['above50'] else ('BUBBLE',None,0.)
    return tag,sym,amt
def vector(policy):
    src=inspect.getsource(sv.core33.decisions)
    a=src.index("        if (previous=='TOP'");b=src.index('        cold=0',a)
    oldblock=''.join('    '+row+'\n'for row in src[a:b].splitlines())
    src=src[:a]+"""        if selected(d)['mode'] in schemes:
            state,target,size=direction(selected(d)['mode'],r,weak,previous,age)
        else:
"""+oldblock+src[b:]
    ns=dict(globals(),selected=policy);exec(compile(src,'<deep-phase>','exec'),ns)
    return ns['decisions']
def run():
    sv.boot37()
    facts=sv.prev.compiled[0];ds=list(facts)[-1301:];assert ds==d34
    rows=[]
    for ph,l,h in spans:
        for dd in [.10,.15,.20,.30,.40]:
            v=[facts[t]['SMH'] for t in ds[l:h]]
            rows.append(dict(phase=ph,dd=dd,**count([not a['above200']and a['dd']>=dd for a in v])))
    config={k:sv.design('middle',up=1.25,down=.75)|dict(mode=k)for k in schemes}
    config['cycle'].update(up=1.50,gross=.95,down=.50)
    freeze0(V,'semis',{'JLR-V-'+k:v for k,v in schemes.items()},dict(support=rows,premise='保留SOXX与SMH两短模块的周度、急震、天气、相对和模型五项。方向模块优先顶部锁定，跌破长均线后先留现，达到原深度后等站上20日线，先三分之一再三分之二，持续确认后回到原上限，失守回防。只用当日收盘。深跌区首次恢复失败须重新站回20日线。对照按原牛20熊40允许及斜率。上期状态不做涨跌预测。若损失来自少数反转或缺原保护系数，拒绝。',params=config,clock='与既有SV37相同，2017起预热，到共同日始才替换。保留原三账户、上游时钟及成本，若某日原V7在新工具上无授权系数，整条否决。',source={x.name:digest(x)for x in [SVD/'replay37.py',SVD/'core37.py',SVD.parent/'z8-sv33-20261228/core33.py']}))
    sv.rules.update(config)
    runner=sv.bind(sv.runone,vector=vector)
    checks=[];ix=[]
    for c in cost:
        with np.load(SV/'inside/paths.npz')as z:
            idx={q['key']:str(q['i'])+'_'for q in read_json(SV/'inside/index.json')if q['cost']==c and q['case']=='normal'}
            mask=abs(z[idx[sv.v7]+'exp'][-1301:])<1e-11
            ref=runner((c,'Z8.SV37-restore@0.1.0','normal',None))
            for a in ['x','exp','levels']:np.testing.assert_allclose(ref[a],z[idx['Z8.SV37-restore@0.1.0']+a],atol=1e-10,rtol=1e-10)
        for k in schemes:
            a=runner((c,k,'normal',None));e=a['exp'][-1301:];missing=mask&(abs(e)>1e-10)
            for i,j in zip(*np.where(missing)):checks.append(dict(key=k,cost=c,day=ds[i],asset=['SOXS','SOXL','SPY'][j]))
            f=f'{c}-{k}.npz'
            store(V/f,x=a['x'][-1301:],e=e)
            ix.append(dict(cost=c,key=k,file=f,missing=int(missing.sum()),multiple=a['x'][-1,0]/a['x'][-1301,0]))
            print(k,c,int(missing.sum()),ix[-1]['multiple'],flush=True)
    rowsave(V,'support.csv',rows);rowsave(V,'index.csv',ix)
    if checks:rowsave(V,'missing.csv',checks)
    finish(V,dict(verified='SV37-restore',orders=False,forward=0));print(verified(V))
if __name__=='__main__':run()

