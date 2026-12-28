"""Common-position withdrawal. Both module states observe the same positions. No PnL splicing."""
from .z8_jpl_extra import *
from . import z8_jpl_layer as lab
from unittest.mock import patch
def balance(c,k,mask):
    spec=plans[k];cc,sv,kind,catch,h,vote,entry=spec
    assert cc=='simpleM'and sv=='trim'and catch and vote
    # Retain the frozen master's native transaction schedule. Switch upstream
    # opening and closing series together, then recompute all actual orders.
    def leg(c,mode):
        w,u=sector(c,'trim');t,r=sector(c,'full')
        w=np.where(mask[:,None],w,t);w[mask,:4]=coins(c,cc)[mask]
        return w,np.where(mask[:-1],u,r)
    def crypto(c):
        raw,px,_=wood.input0(c);a=raw.copy();a[mask,:4]=coins(c,cc)[mask]
        return a,px,wood.rules.state(a[:,1:4],px)
    capture=[]
    def keeper(s,*a,**kw):
        capture.append(s);return compile(s,*a,**kw)
    d.locally(compile_slim,compile=keeper)()
    lean=capture[0].split('    class Lean:')[1].split('    observed=[]')[0]
    env=dict(globals(),third=kind,s='normal')
    import textwrap
    exec('class Lean:\n'+textwrap.indent(textwrap.dedent(lean),'    '),env)
    def plan_code():
        src=wat.source()
        start=src.index('        def decide(self,i,old,cap')
        stop=src.index('            if not rule',start)
        src=src[:start]+"""        def __init__(self,*args):
            super().__init__(*args)
            self.other=Lean() if tag0 in ('spark','cash')else j.first96.Rule('normal',j.j93 if tag0=='direct'else j.j57,c)
            self.parentlev=self.leverage
            if active[0] and tag0!='full':self.leverage=self.other.leverage
        def decide(self,i,old,cap,ceiling,bank,pnl,need,gross,profits):
            args=(i,old,cap,ceiling,bank,pnl,need,gross,profits)
            a=super().decide(*args)
            q=self.info
            if tag0!='full':
                w=self.other.decide(*args)
                self.leverage=self.other.leverage if active[i+1]else self.parentlev
                if active[i]:
                    a=w;q=self.info=self.other.info.copy()
                    q.update(returning=1,refund=cap)
                    gate.wood=0.
""" +src[stop:]
        src=src.replace("v=signal['v']if rule==2 else 0.","v=signal['v']if rule==2 and (tag0=='full' or not active[i]) else 0.")
        if not entry:src=src.replace("        if s=='block3':","        g=d.locally(g,volatility=np.where(active[:len(j.inputs().sd),None],100.,j.inputs().sd))\n        if s=='block3':")
        return src
    oldh=inspect.getsource(hook)
    oldh=oldh.replace('age/h-.5','age/(hday if active[i]else 12)-.5')
    prep=d.locally(prep34,active=mask,hday=h,tag0=kind,Lean=env['Lean'],wat=SimpleNamespace(source=plan_code),newsemi=leg,wood=proxy(wood,input0=crypto))
    ns=dict(globals(),prep34=prep);exec(compile(oldh,'<locked centers>','exec'),ns)
    # Preserve all source substitutions, including pre-call inventory, in the actual age helper.
    via=d.locally(prep5,hook=ns['hook'])
    return d.locally(run34,prep34=via,Budget=Valve)(c,'JYP06')
def omit(k):
    f=folder('drop-'+k.lower())
    seal(f,'drop-'+k,{k:plans[k]},dict(parent=verified(dir0(k)),purpose='对照与候选各自完整经济路径核对后，撤去13段中任一成本的最佳段和两成本各自前三段合并。双核固定上游轨迹同时切换，实际订单及仓内余量延续，第三仓两条策略共享已成交库存。上游许可和内部预热保留，不能视为全实盘迁移。'))
    boot();rows=[];ordering={}
    for c in cost:
        z=edge(load0(k,c),load0(base,c));ordering[c]=sorted(old.blocks,key=lambda x:-z[x[0]:x[1]].sum())
    blocks=sorted(set(v[0][0]for v in ordering.values()))
    for c in cost:
        b=load0(base,c);y=load0(k,c)
        schedule={str(l):[(l,h)]for l,h in old.blocks if l in blocks}
        for d0 in cost:
            intervals=ordering[d0][:3]
            if not any(sorted(v)==sorted(intervals) for v in schedule.values()):schedule['top3'+d0]=intervals
        for label,group in [('base',[(0,1300)]),('all',[]),*schedule.items()]:
            mask=np.ones(1301,bool)
            for l,h in group:mask[l:h]=False
            if label=='base':mask[:]=False
            x=balance(c,k,mask)
            if label in ('base','all'):
                ref=b if label=='base'else y
                for field in ['book','nav','goal']:np.testing.assert_allclose(x[field],ref[field],atol=1e-7,rtol=1e-10)
            else:
                a=min(l for l,h in group)
                np.testing.assert_allclose(x['nav'][:a+1],y['nav'][:a+1],rtol=1e-10)
            z=funds.core.stats(x,b,0,1300);r=funds.core.stats(b,b,0,1300)
            name=f'{c}-{label}.npz';store(f/name,nav=x['nav'],cal=x['cal'],book=x['book'])
            rows.append(dict(cost=c,key=k,label=label,intervals=json.dumps(group),file=name,relative=z['relative'],dd=z['dd']-r['dd'],cm=z['calmar']-r['calmar']))
            print(c,k,label,z['relative'],flush=True)
    rowsave(f,'results.csv',rows);finish(f,dict(orders=False,forward=0));print(verified(f))
if __name__=='__main__':omit(sys.argv[1])

