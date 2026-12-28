"""Post-screen simplification frontier. Limit changes to a full module at a time."""
from .z8_jpl_small import *
from . import z8_jpl_small as previous
Y=folder('third')
Q=folder('flat')
grid={}
for i,(tag,entry,catch,vote) in enumerate([
    ('noWood',1,1,1),('noV',1,1,1),('direct',1,1,1),('credit',1,1,1),
    ('fire',1,1,1),('spark',1,1,1),('winner',1,1,1),('cash',1,1,1),('profit',1,1,1),
    ('lever',1,1,1),('simple',1,1,1),('noV',0,1,1),('noV',1,0,1),
    ('noV',1,1,0),('fire',0,1,1),('spark',0,1,1)]):
    grid[f'JPL{46+i}']=('simpleM','trim',tag,catch,12,vote,entry)
flat={}
for i,(cc,v,t,h) in enumerate([
 ('dualM','cut','park',14),('dualM','cut','park',10),('dualM','high','park',14),('dualM','high','park',10),
 ('dualM','risk','park',12),('dualM','mod','park',12),('dualM','cut','parkBoost',12),('dualM','high','parkBoost',12),
 ('nonersi','middle','park',12),('relOnly','middle','park',12),('volOnly','middle','park',12),
 ('relOnly','cut','four',14),('relOnly','cut','four',10),('relOnly','high','four',14),('relOnly','high','four',10)]):
    flat[f'JPL{62+i}']=(cc,v,t,0,h,0,0)
def compile_slim():
    src=inspect.getsource(prior.simulate)
    src=only(src,"if third=='simple':","if third in ('simple','four','park','lever','parkBoost'):")
    src=only(src,'range(6) if inp.score','range(6 if third=="simple"else 4) if inp.score')
    src=only(src,"leverage=1.","leverage=1.5 if third in ('lever','parkBoost','fire','winner','spark')else 1.")
    src=only(src,"v[idx]=cap*np.tanh(inp.score[self.i0,idx])","v[idx]=min(ceiling,self.leverage*cap*np.tanh(inp.score[self.i0,idx]))")
    src=only(src,"            self.info=dict(out,returning=1,refund=cap,", """                if third in ('fire','spark','winner') and idx>=0 and profits[idx]>0. and not(out['cut']or out['pause']or out['hot']):
                    allow=True
                    if third=='fire':
                        z=j.first96.signals()
                        allow=z['age21'][i,idx]>=2 and z['week'][i,idx] and z['month'][i,idx]
                    if allow:
                        add=.5*v[idx] if third=='winner'else .5*v[idx]*np.tanh(max(0.,j.first96.signals()['velocity21'][i,idx]))
                        self.extra=min(max(0.,ceiling-sum(v)),max(old[idx]-v[idx],add),self.extra+.025)
                        v[idx]+=self.extra
                    else:self.extra=0.
                elif third in ('fire','spark','winner'):self.extra=0.
            self.info=dict(out,returning=int(third not in ('park','parkBoost')),refund=cap if third not in ('park','parkBoost')else 0.,""")
    src=only(src,"self.i0=-1","self.i0=-1;self.extra=0.")
    src=only(src,"if third=='full':return super().start", "if third=='full':return super().start")
    src=only(src,"ax=j if third=='full'else","ax=j if third in ('full','noWood','noV','direct','credit')else")
    src=only(src,"if third!='full':","if third not in ('full','noWood'):")
    src=only(src,'    def source0():',"""    if not vote:
        m0=ax.src53.m
        both={k:p|dict(vote=False,kind='equal')for k,p in m0.cfg.items()}
        def fixed_axis(fn):return d.locally(fn,cfg=both)
    else:fixed_axis=lambda fn:fn
    def source0():""")
    src=only(src,'        return code',"""        if third in ('direct','credit'):
            code=code.replace('            q=self.info','            q=self.info; q.update(returning=1,refund=cap)')
            code=code.replace("anchor={'X109':j.flow}", "anchor={'X109':j.j93 if mode0=='direct' else j.j57}")
        return code.replace("    axis=SimpleNamespace","    ax=fixed_axis(ax)\\n    axis=SimpleNamespace")""")
    src=only(src,'wat=SimpleNamespace(source=source0)','wat=SimpleNamespace(source=source0),fixed_axis=fixed_axis,mode0=third')
    src=only(src,"2 if third=='full'else 1","2 if third in ('full','noWood')else 1")
    ns=dict(globals(),coins=newcoin,sector=d.locally(sector.__wrapped__,stages=stages|{'middle':'SV39-middle'}))
    ns['sector']=lru_cache(None)(ns['sector'])
    exec(compile(src,'<JPL reduced branches>','exec'),ns)
    return ns['simulate']
layer=compile_slim()
def run(f):
    out,plans=(Y,grid) if f=='third'else (Q,flat)
    detail=dict(first=verified(home),second=verified(G),half=verified(H),source=verify(N),
       note='首轮叠加收益损失大。JPL37为保收益对照，46至61用简单层替代第三仓规则。noWood删除多周期让位，noV再删除V7现金归还。direct保留93、credit仅57，均无条件退闲置；fire仅按原195和扩张，spark只要求盈利和速度，winner固定按盈利目标半数，仍用原额度与分步上限。小样本维持原有节奏。另对严格减半对照24、20、21做仓龄邻域10/14、第三仓恒定1.5倍限额、半导体方向恢复和进攻档的反证。非晋级实验。',support='沿用原有仓龄10/12/14与上游模式，平滑中心原有12期。对相同信号版本不增加阈值搜索。')
    seal(out,f,plans,detail)
    boot();idx=[]
    for k,p in plans.items():
        for c in cost:
            x=layer(c,p);name=f'{c}-{k}.npz';store(out/name,**x)
            rr=funds.core.stats(x,read5(c,base),0,1300)
            print(k,c,round(rr['cagr'],4),round(rr['dd'],5),sum(x['limits'][:,4]>=1),flush=True)
            idx.append(dict(key=k,cost=c,file=name))
    rowsave(out,'index.csv',idx);finish(out,dict(orders=False,forward=0));print(verified(out))
if __name__=='__main__':run(sys.argv[1])

