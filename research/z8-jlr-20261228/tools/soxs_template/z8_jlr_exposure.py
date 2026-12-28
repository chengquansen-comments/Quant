"""Separate diagnostic: charge approved V7 plus its marked inventory. Retain the uncut envelope."""
from .z8_jlr_shared import *
K1=outp('authorized');K2=outp('strict')
def change(y,**kw):
    ks=['cr','v','t','vote','catch','age','line','r','hard']
    return tuple(kw.get(k,x)for k,x in zip(ks,y))
a54=thirdset['JLR54']
recs={'JLR65':a54,'JLR66':thirdset['JLR43'],'JLR67':change(a54,age=14),'JLR68':change(a54,age=10),
      'JLR69':change(a54,line=.85),'JLR70':change(a54,line=.95),'JLR71':change(a54,v='unchanged'),
      'JLR72':change(a54,v='firm'),'JLR73':thirdset['JLR41'],'JLR74':thirdset['JLR53'],'JLR75':thirdset['JLR62'],'JLR76':thirdset['JLR61']}
# The strict comparison keeps the pre-approval reservation in both checkpoints.
stricts={'JLR77':change(a54,age=14),'JLR78':change(a54,age=10),'JLR79':change(a54,line=.85),'JLR80':change(a54,line=.95),
 'JLR81':change(a54,v='unchanged'),'JLR82':change(a54,v='firm'),'JLR83':change(a54,t='park',age=14),'JLR84':change(a54,t='park',age=10),
 'JLR85':change(a54,r='both'),'JLR86':change(a54,r='both',age=14),'JLR87':change(a54,t='park',r='both'),'JLR88':change(a54,t='park',r='both',age=14)}
def simulate4(c,p,s='normal',scale=None,authorized=False,mask=None):
    history=[];initial=inspect.getsource
    def source(fn):
        body=initial(fn)
        if fn is ages:
            body=only(body,"        r['vratio']*=fv;", """        audit_raw.append(priorV.copy()/total)
        if use_approved and (allow_on is None or allow_on[i]) and not native:
            priorV=common[4:]*share*total
            memo['priorV']=priorV
        r['vratio']*=fv;""")
        return body
    q0=d.locally(prep34,audit_raw=history,use_approved=authorized,allow_on=mask)
    q1=d.locally(hook,prep34=q0)
    q2=d.locally(prep5,hook=q1)
    sk=choices|{'JYP06':choices['JYP06']|dict(line=p[6])}
    impl=d.locally(layer,prep5=q2,choices=sk)
    fn=d.locally(route3,layer=impl)
    with patch.object(inspect,'getsource',source):
        x=fn(c,p,s,scale)
    q=x['decision'];assert len(q)==len(history)
    if s!='native':
        a=np.vstack([q[0,19:22],history[:-1]])
        top=np.maximum(guard.stack(q[:,16:19],q[:,13:16]),guard.stack(a,q[:,13:16]))
        x['uncut']=guard.pressures(np.c_[q[:,6:10],top]*np.sign(-guard.g.SEVERE),q[:,22],*guard.scenes[-1][1:])
        src=x['goal'][:-1,4:]if authorized and mask is None else a[1:]
        if mask is None:np.testing.assert_allclose(q[1:,19:22],src,rtol=1e-9,atol=1.e-8)
    return x
def run4(auth):
    g=recset=recs if auth else stricts;f=K1 if auth else K2
    freeze0(f,'origin' if auth else 'keep',g,dict(why='在54的申报压力中观察到前一日未获准的V7申请继续占用。核准分支只把获批目标传给下一日，仍逐腿与实际标记持仓取严，撤销前申请额另作上界诊断。未模拟上游实际委托不可视为已证实取消。严格组保持母版原义务。相同正常路径先逐项复核54。只在原10/12/14均龄及85/90/95预算做预定反证。附加同时保留加密主动减额和投票，超组数只供解释。',counts={k:complexity(p)for k,p in g.items()},neighbors=['JLR67','JLR68','JLR69','JLR70']if auth else ['JLR77','JLR78','JLR79','JLR80']),[M1,M2])
    boot();rows=[]
    for c in cost:
        q=simulate4(c,a54)
        with np.load(M2/f'{c}-JLR54.npz')as src:np.testing.assert_allclose(q['nav'],src['nav'],rtol=1e-10)
        for k,p in g.items():
            x=simulate4(c,p,authorized=auth);name=f'{c}-{k}.npz';store(f/name,**x)
            rows.append(dict(key=k,cost=c,file=name))
            print(k,c,round((x['nav'][-1]/size)**(365.25/1891)-1,4),round(max(1-x['cal']/np.maximum.accumulate(x['cal'])),5),sum(x['limits'][:,4]>=1.),sum(x['uncut']>=1),flush=True)
    rowsave(f,'index.csv',rows);finish(f,dict(orders=False));print(verified(f))
if __name__=='__main__':run4(sys.argv[1]=='auth')

