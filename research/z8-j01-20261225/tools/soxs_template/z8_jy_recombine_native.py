"""JY28 native panel. Initial core inventory and third ranking follow the frozen native convention."""
from .z8_jy_recombine_stress import *
from . import z8_jy_integration_native_r2 as nt0
nt=nt0.nt
nativekeys=['J01','S31','CW','JY16','JY16D','X109','X138',*focus28,'size16','age5','age21']
def nc(c,x,s,ref):
    def snapshot(cc,ss):
        a,t,trigger=ref;core=a['chosen']/size;orders={}
        for i,day,f,tier,eq,_,_,_,_,px,held,planned in a['bounds']:
            add=planned-d.du.settled.p.overlap(held,planned)
            v=guard.cleared(held,add,f,eq)
            v[4:]=guard.stack(held[4:]*eq/size,core[i][4:])
            orders[i,day]=(px,v,guard.stress(v,max(t[i]['prior'],t[i]['goal'])),f)
        return core,orders
    class Control(guard.Control):
        __init__=d.locally(guard.Control.__init__,reference=snapshot)
        def state(self,i):return super().state(1206+i)
    return d.locally(controller28,guard=SimpleNamespace(**(vars(guard)|dict(Control=Control))))(c,x,s)
def path_native(c,k,ref=None):
    mk=inspect.getsource(build).split('    src=src.split(')[0]
    mk=mk.replace('omit=omit)','native=True,omit=omit)')
    mk=mk.replace('src=src.replace("runner=d.locally(j.src53.bind,","runner=d.locally(j.src53.bind,du=du28,")','pass')
    mk+='    return src,env,alias\n'
    env=dict(globals(),controller28=lambda c0,x,s:nc(c0,x,s,ref))
    exec(compile(mk,'<JY28 native prep>','exec'),env)
    js,e,alias=env['build'](c,k)
    js=js.replace('        g=price28(\'entry\',level,late,s in (\'half3\',\'block3\'))','        g=j.localguard.bind')
    code=inspect.getsource(nt0.native).replace("src=inspect.getsource(play).split","src=js0.split")
    e.update(nt=nt,js0=js)
    exec(compile(code,'<JY28 native>','exec'),e)
    return e['native'](c,alias)
def run():
    start(L28,'native',dict(parent=verified(P),window='2026-07-29至12-10，94个共同收益期，七合约与第三仓原生成交模拟，沿用原档初始预置核心、第三仓空、195月内排名，非实盘。CW按真实模拟余额年龄记账。JX138仅限新增以94期内独立JX109原生委托同一时刻的持仓与已审批量为影子，信号时钟按全局日期。'))
    nt.prepare_native();boot();table=[]
    for c in cost:
        ref=None
        for k in nativekeys:
            a,t,flags=path_native(c,k,ref)
            if k=='X109':ref=(a,t,flags)
            v=a['nav'];cal=a['calendar'];total=v[-1]/size-1
            if k in ['J01','JY16','JY16D','X109']:
                f=prev.L/f'{c}-{k}.npz'if k in ['J01','X109']else (prev.Y if k=='JY16'else prev.YD)/f'{c}-{k}-native.npz'
                np.testing.assert_allclose(v,np.load(f)['nav'],rtol=1.e-8)
            if k=='CW':assert abs(total-float(next(r['total']for r in data(cw.Z,'native')if r['key']=='neutral'and r['cost']==c)))<1.e-8
            if k=='S31':
                i=next(r['i']for r in read_json(linked/'index.json')if r['key']==sv31id and r['case']=='native'and r['cost']==c)
                np.testing.assert_allclose(v,np.load(linked/'paths.npz')[str(i)+'_nav'],rtol=1.e-8)
            if k=='J01':b=v
            store(L28/f'{c}-{k}.npz',nav=v,cal=cal,raw=a['raw'],trig=flags[:94])
            table.append(dict(key=k,cost=c,total=total,dd=max(1-cal/np.maximum.accumulate(cal)),relative=v[-1]/b[-1]-1))
            print(k,c,total,flush=True)
    rowsave(L28,'metrics.csv',table);finish(L28,dict(paths=len(table),forward=0,orders=False));print(verified(L28))
if __name__=='__main__':run()
