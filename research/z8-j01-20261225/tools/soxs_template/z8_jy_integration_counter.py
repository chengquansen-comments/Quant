"""Controlled interventions and nested temporal counterfactuals."""
from .z8_jy_integration_stress import *
near={'price25':dict(chg=25),'price75':dict(chg=75),'age3':dict(age=3),'age10':dict(age=10),'entry25':dict(level=.25),'entry100':dict(level=1.)}
ds0=lambda:np.load(study/'clock.npz')['dates'].tolist()
def plan(k,base):
    return sorted(old.blocks,key=lambda v:-min(sum(np.diff(np.log(readp(c,k)['nav']/readp(c,base)['nav']))[v[0]:v[1]]) for c in cost))
def schedule(k,base):
    b={c:readp(c,base)for c in cost};x={c:readp(c,k)for c in cost}
    sw=[False]*1301;logs=[];ds=ds0()
    for i in range(504,1300,126):
        calc=lambda u:min(funds.core.stats(u[c],b[c],0,i-1)['calmar']for c in cost)
        one,two=calc(x),calc(b);n=min(i+126,1300);sw[i:n]=[one>two]*(n-i)
        logs.append(dict(key=k,base=base,first=ds[i],last=ds[n],trainEnd=ds[i-1],on=int(one>two),joint=one,baseline=two))
    return sw,logs
def run():
    stage(N,'counter',dict(source=verified(F),extra='追加反证。双成本同段撤销，根据相对J01双成本较低对数贡献降序，撤最高1或3段。相对自身第三仓单项另撤前三段的报价、SV12和协调规则。用已冻结的两条V7信号路径按日期替换，复算资金库存，不声称重训V7内部。移除首次挂价特例的已知三日。504期后按过去较低Calmar在联合与第三仓单项间滚动，首端隔离一期。JY15R额外保留，按93无入场上限。',variants={k+'-'+n:'Z8.'+k+'-'+n+'@0.1.0'for k in primary for n in [*near,'drop1','drop3','core3','walk','dates']}))
    boot();idx=[];logs=[];ds=ds0()
    for k in ['JY15R','JY15','JY13','X93+C+V','JY14']:
        t=grid[k][0];a=plan(k,'J01');b=plan(k,t);sw,ll=schedule(k,t);logs+=ll
        dates=[ds.index(s)for s in ['2023-12-27','2024-11-25','2026-08-27']]
        param=dict(drop1=dict(off=a[:1]),drop3=dict(off=a[:3]),core3=dict(off=b[:3],remove='core'),walk=dict(switch=sw,remove='core'),dates=dict(off=[(i,i+1)for i in dates],remove='C'))
        # core = keep third unchanged but remove the coordination, C and V changes together.
        src=inspect.getsource(play).replace("('all','C')","('all','C','core')").replace("('all','V')","('all','V','core')")
        env=dict(globals());exec(compile(src,'<JY withdraw>','exec'),env)
        for label,p in (param|near).items():
            if label.startswith('entry') and t!='X109':continue
            for c in cost:
                x=env['play'](c,k,**p)
                if label=='walk':np.testing.assert_allclose(x['nav'][:505],readp(c,t)['nav'][:505],rtol=1.e-9)
                f=f'{c}-{k}-{label}.npz';store(N/f,**{n:x[n]for n in ['nav','cal','book']})
                idx.append(dict(key=k,cost=c,case=label,file=f,mask=p.get('off',[])))
            print(k,label,flush=True)
    rowsave(N,'index.csv',idx);rowsave(N,'training.csv',logs);finish(N,dict(paths=len(idx),orders=False,forward=0));print(verified(N))
if __name__=='__main__':run()
