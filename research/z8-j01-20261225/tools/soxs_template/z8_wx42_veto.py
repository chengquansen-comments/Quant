"""WX44C. Post hoc falsification: signed opportunity veto and separate response by sleeve."""
from .z8_wx42_validate import *
C44=dest('wx44-veto')
extra44=['both-veto','crypto-veto','v7-veto','crypto-rank','v7-rank','base-veto']
def spec44c():
    p=read_json(S44/'protocol.json')
    p.update(strategy_id='Z8.WX44C-veto',variants={f'Z8.WX44C-{k}@1.0.0':k for k in extra44+['flat-veto']},
      data_visibility=dict(parent=verified(F44),source=verified(S44),script=digest(Path(__file__))))
    p['parameters'].update(why='已见联合版未稳胜，重点验证分位次序掩盖绝对上涨空间，或同一信号错误覆盖另一核心。追加反证，禁止追认。联合模型双成本平均的原始下行幅度大于上行、期末对数预测为负的前后段共179和50天、17与10个连续区间，简单模型170与1天。不是独立行情。按经济零点判定，不校准阈值。',
      rule='维持原连续分位差与20%上限，另要求两成本平均原始下行预测大于上行且净变动为负，否则将折扣目标置零。按原2.5点与确认规则恢复。比较联合模型两核心、仅加密、仅V7，另拆原分位和简单模型双核心。延迟半量积压及均值匹配仅附加于联合两核心。对照同成本同执行。三仓一直连续。按16项干预加J01重算族统计，仅作诊断。')
    return p
def veto(o,key):
    if key.endswith('rank'):return schedule(o,'joint')
    model='base'if key.startswith('base')else 'joint'
    x=np.mean([o[c+'21'+model]for c in cost],axis=0)
    ok=(x[:,0]>x[:,1])&(x[:,2]<0)
    z={}
    for c in cost:
        t=c+'21'+model;z[t]=o[t].copy();z[t][~ok,3:5]=0
    return schedule(z,model)
def path44(c,s,k,cut):
    src=inspect.getsource(book44)
    if k.startswith('crypto'):src=src.replace('k*=1-cut[t]','k*=1')
    if k.startswith('v7'):src=src.replace('common[:4]*=1-cut[t]','common[:4]*=1')
    env=dict(globals());exec(compile(src,'<WX44C>','exec'),env)
    return env['book44'](c,s,cut)
def run():
    C44.mkdir(exist_ok=True);freeze(C44,spec44c());print('sealed',flush=True)
    o=dict(np.load(P42/'paths.npz'));ds=o['ds'].tolist()
    d.boot(d.state());result=[];ret={};tests=[];checks=[]
    family=['J']+trials+extra44
    for c in cost:
        books={k:load44(c,k)['nav']for k in family if k not in extra44}
        for case in ['normal','delay','half','stuck']:
            b=load44(c,'J',case)
            mean=lambda a:a['book'][504:,8].mean()/size
            for key in extra44+['flat-veto'] if case=='normal'else ['both-veto']:
                if key=='flat-veto':
                    frac=np.clip(1-goal/mean(b),0,.3)
                    for j in range(3):
                        cut=np.r_[np.zeros(504),np.full(796,frac)]
                        x=path44(c,case,key,cut);err=mean(x)-goal
                        if abs(err)<=.001:break
                        frac=np.clip(frac+err/mean(b),0,.3)
                else:
                    cut=veto(o,key);x=path44(c,case,key,cut)
                    if key=='both-veto':goal=mean(x)
                    if case=='normal':books[key]=x['nav']
                store(C44/f'{c}-{case}-{key}.npz',nav=x['nav'],cal=x['cal'],book=x['book'],cut=cut,peak=x['peak'])
                np.testing.assert_allclose(x['nav'][:505],b['nav'][:505],rtol=1.e-9)
                for ph,l,h in periods0+[('history',0,1300)]:
                    v=x['book'][l:h];r=np.diff(np.log(b['nav'][l:h+1]));u=np.diff(np.log(x['nav'][l:h+1]))-r
                    result.append(dict(cost=c,case=case,key=key,phase=ph,**funds.core.stats(x,b,l,h),gross=v[:,8].mean()/size,peak=x['peak'][l:h,2].max(),newFirst=x['peak'][l:h,3].max(),turn=v[:,10].sum(),fees=v[:,14].sum(),fund=v[:,15].sum(),up=u[r>=0].sum(),down=u[r<0].sum(),active=sum(cut[l:h]>1.e-10)))
                print(c,case,key,flush=True)
        ret[c]=np.column_stack([np.expm1(np.diff(np.log(books[k][504:])))for k in family])
        for j,k in enumerate(family):
            u=books[k][504:];ref=books['J'][504:];w={}
            for n,t in product([126,252],[False,True]):
                t0=rb.windows(ds[504:],u,ref,n,t)
                w[str(n)+('T'if t else 'H')]=t0['wins']/t0['count']
            v=np.diff(np.log(books[k]/books['J']))
            g={str(i):v[i:min(h,i+21)].sum()for ph,l,h in periods for i in range(l,h,21)}
            checks.append(dict(cost=c,key=k,**w,**rb.dsr(ret[c],j,len(family)),**rb.concentration(g),ex3=np.expm1(sum(g.values())-sum(sorted([max(0,x)for x in g.values()])[-3:]))))
    for n in [6,8]:tests.append(dict(blocks=n,pbo=rb.audit.pbo(ret,n,family)['pbo']))
    for k,v in [('metrics',result),('audit',checks),('pbo',tests)]:rowsave(C44,k+'.csv',v)
    finish(C44,dict(orders=False,forward=0,qualified=[]));print(verified(C44))
if __name__=='__main__':run()
