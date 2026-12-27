"""JY stress paths, parent-controlled controls and chronological walk-forward."""
from .z8_jy_r1 import *
from . import z8_wx02_cycle as clock
N=dest('jy-near');Z=dest('jy-cash')
def loadp(c,k):return dict(np.load(P/f'{c}-{k}.npz'))
def stage(folder,tag,params):
    folder.mkdir(exist_ok=True)
    p=read_json(P/'protocol.json')
    p.update(strategy_id='Z8.JY-'+tag,data_visibility=dict(parent=verified(P),script=digest(Path(__file__))))
    p['parameters'].update(params);freeze(folder,p);print('sealed',tag,flush=True)
def stress():
    stage(T,'stress',dict(test='同执行对照。第三仓半量减仓同时禁止动用未收回本金，阻塞为首次卖出阻塞一期。加密沿用原成交量折半及旧仓未退。峰值另做新先成压力。'))
    init();idx=[]
    for s in modes[1:]:
        for c,k in product(cost,sets if s=='delay'else focusKeys):
            x=replay(c,k,s);name=f'{s}-{c}-{k}.npz';store(T/name,**x)
            idx.append(dict(cost=c,key=k,case=s,file=name));print(name,flush=True)
    rowsave(T,'index.csv',idx);finish(T,dict(paths=len(idx),orders=False,forward=0));print(verified(T))
neighbors={'w34':dict(window=34),'w50':dict(window=50),'r25':dict(risk=.25),'r75':dict(risk=.75)}
def prepare():
    ds,p,_=jx.family.cy.panel.panel();nd=len(ds)
    dates,v,start=clock.market()
    for h in [42,34,50]:
        a=clock.phase(v[2],h,126)[0][start:-1]
        q=np.array([jx.cy.phases.index(clock.stages[t])for t in a])
        own=jx.cy.classify(p,nd,h,126)
        if h==42:np.testing.assert_array_equal(q,jx.cy.regime()[42][0])
        else:jx.cy.regime()[h]=q,own
def masks(k):
    delta=[np.diff(np.log(loadp(c,k)['nav']/loadp(c,pairs0[k][0])['nav']))for c in cost]
    score=[min(r[l:h].sum()for r in delta)for l,h in old.blocks]
    ix=[i for i in np.argsort(-np.array(score))if score[i]>0]
    return dict(drop1=[old.blocks[i]for i in ix[:1]],drop3=[old.blocks[i]for i in ix[:3]],common=[next(b for b in old.blocks if d.du.dates[b[0]]=='2024-05-20')])
def near():
    stage(N,'near',dict(variants={f'Z8.{k}-{n}@0.1.0':q for k in focal for n,q in neighbors.items()},extra='慢线126不动，仅改变42或利润上限。撤回按相同底座持续重算原195，保留原有库存在途与利润，最大1、3段按两成本较低的正贡献排名，不足三段则全撤正段。滚动从504起每126期只在各自同核心版本与JX40慢联合间择双成本较低Calmar更高者，从开账连续重放，最后40期计入。'))
    init();prepare();idx=[];logs=[]
    for k in focal:
        core=pairs0[k][0];route=[core]*1301;rem=masks(k)
        for t in range(504,1300,126):
            score={v:min(funds.core.stats(loadp(c,v),loadp(c,core),0,t-1)['calmar']for c in cost)for v in [core,k]}
            chosen=max(score,key=score.get);end=min(1300,t+126);route[t:end]=[chosen]*(end-t)
            logs.append(dict(key=k,chosen=chosen,cut=d.du.dates[t],trainEnd=d.du.dates[t-1],end=d.du.dates[end],parent=score[core],joint=score[k]))
        for s,c in product([*neighbors,*rem,'walk'],cost):
            x=replay(c,k,params=neighbors.get(s),omit=rem.get(s,[]),route=route if s=='walk'else None)
            name=f'{s}-{c}-{k}.npz';store(N/name,**x)
            idx.append(dict(key=k,cost=c,case=s,file=name,removed=rem.get(s,[])));print(name,flush=True)
    rowsave(N,'index.csv',idx);rowsave(N,'folds.csv',logs)
    finish(N,dict(paths=len(idx),forward=0,orders=False));print(verified(N))
if __name__=='__main__':
    import sys
    (near if '--near'in sys.argv else stress)()
