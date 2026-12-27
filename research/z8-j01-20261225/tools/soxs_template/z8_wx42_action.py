"""WX44. Paired counterfactual of the risk and opportunity forecasts in the full ledger."""
from .z8_wx42_forecast import *
from .z8_wx38_challenge import replayX
trials=models+['fast','slow','small','large','risk']
def policy44():
    p=read_json(P42/'protocol.json')
    p.update(strategy_id='Z8.WX44-action',variants={f'Z8.WX44-{k}@1.0.0':k for k in trials+['flat-'+v for v in models]},
        data_visibility=dict(parent=verified(P42),script=digest(Path(__file__)),source=verified(A),engine=digest(Path(active.__file__)),aux=digest(Path(inspect.getfile(replayX)))))
    p['parameters'].update(rule='不按预测历史结果选模型。每个成本分别把未来21期最大下行、上行预测与该模型训练期拟合值比较得分位。两成本平均下行分位减上行分位，正部乘20%为两核心共同目标折扣。首步和每日减、回最多2.5点，同一方向首步后观察一期，第三次连续同向才继续。方向逆转重置。只回到当前许可，保留J01为上限。第三仓原机制，预留不重复分配。以原J01影子更新状态，不读干预后未知未来。第504期开始。另看联合模型5/63期、上限10/30%、仅风险分位高于中位的同尺度对照。',
        control='对每个21期核心模型额外以恒定折扣重跑，对齐第504期后平均总名义。最多三次确定性修正，以0.1个百分点误差为容限，匹配仅作事后归因。所有模型正常双成本，5主模型再做延迟、半量、旧仓积压和新先成峰值。每场景同钟J01逐日核验。主指标双成本较低Calmar，须同时胜过J01、简单基准与匹配。考察净终值、日历回撤、15%次数、上涨捕获与尾损。参数近邻四组。按21期和既有分组撤回、126/252、PBO与DSR诊断，正式门槛不放宽。')
    return p
def schedule(o,key):
    h=dict(fast=5,slow=63).get(key,21);model=key if key in models else 'joint'
    z=np.mean([o[c+str(h)+model][504:,3:5]for c in cost],axis=0)
    edge=2*z[:,0]-1 if key=='risk'else z[:,0]-z[:,1]
    goal=np.r_[np.zeros(504),dict(small=.10,large=.30).get(key,.2)*edge.clip(0,1)]
    path=np.zeros(1300);prior=0;last=0
    for i in range(504,1300):
        delta=goal[i]-path[i-1];s=np.sign(delta)
        if not s or s!=prior:last=0
        change=0. if s==prior and last==1 else np.clip(delta,-.025,.025)
        path[i]=path[i-1]+change
        last+=1;prior=s
    assert abs(np.diff(path)).max()<=.02500001 and path.min()>=0 and path.max()<=.30000001
    return path
def book44(c,s,cut):
    src=inspect.getsource(active.replay)
    a='            k=control.step(i,total,carry,reserve,common)'
    assert src.count(a)==1
    src=src.replace(a,a+"""
            common[:4]*=1-cut[t]
            k*=1-cut[t]""")
    src=src.replace('    return {k:book[k]',"""    book.update(peak=quote.flowdetail(y)[1])
    return {k:book[k]""").replace("'flow','inv']","'flow','inv','peak']")
    env=dict(vars(active),cut=cut)
    exec(compile(src,'<WX44 budget>','exec'),env)
    return env['replay'](c,0,s)
def run():
    S44.mkdir(exist_ok=True);freeze(S44,policy44());print('sealed',flush=True)
    o=dict(np.load(P42/'paths.npz'));plans={k:schedule(o,k)for k in trials}
    store(S44/'rules.npz',**plans);d.boot(d.state());out=[];pair=[]
    mean=lambda x:x['book'][504:,8].mean()/size
    for s,c in product(['normal','delay','half','stuck'],cost):
        ref=read(c,0,s)
        def record(k,x,cut):
            np.testing.assert_allclose(x['nav'][:505],ref['nav'][:505],rtol=1.e-9)
            store(S44/f'{c}-{s}-{k}.npz',**x,cut=cut)
            for ph,l,h in periods0+[('history',0,1300)]:
                v=x['book'][l:h];b=x['peak'][l:h]
                out.append(dict(key=k,cost=c,case=s,phase=ph,**funds.core.stats(x,ref,l,h),gross=v[:,8].mean()/size,turn=v[:,10].sum(),fees=v[:,14].sum(),fund=v[:,15].sum(),old=x['inv'][l:h,4].mean()/size,
                    peak=b[:,2].max(),newFirst=b[:,3].max(),breach=sum(b[:,3]>1),meanCut=cut[l:h].mean(),active=sum(cut[l:h]>1.e-10)))
        zero=np.zeros(1300)
        ref2=book44(c,s,zero)
        for f in ['nav','cal','book']:np.testing.assert_allclose(ref[f],ref2[f],atol=1.e-8)
        record('J',ref2,zero);print(c,s,'baseline',flush=True)
        for k in (trials if s=='normal'else models):
            x=book44(c,s,plans[k]);record(k,x,plans[k]);print(c,s,k,flush=True)
            if s=='normal'and k in models:
                a=mean(ref);target=mean(x);fraction=np.clip(1-target/a,0,.30)
                for j in range(3):
                    path=np.r_[np.zeros(504),np.full(796,fraction)]
                    t=book44(c,s,path);err=mean(t)-target
                    pair.append(dict(cost=c,key=k,iteration=j+1,goal=target,gross=mean(t),diff=err,cut=fraction,ok=int(abs(err)<=.001)))
                    if abs(err)<=.001 or j==2:break
                    fraction=np.clip(fraction+err/a,0,.30)
                record('flat-'+k,t,path)
    rowsave(S44,'metrics.csv',out);rowsave(S44,'match.csv',pair);finish(S44,dict(forward=0,orders=False,paths=len(out)//4));print(verified(S44))
if __name__=='__main__':run()
