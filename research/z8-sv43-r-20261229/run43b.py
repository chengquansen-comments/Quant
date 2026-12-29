"""Frozen R-only research fork. No writes to official or upstream directories."""
from pathlib import Path
import sys,hashlib,inspect,json,csv,time
import numpy as np
from state43 import *
from tools.soxs_template import z8_jlc60r_replay as origin,z8_jlc60r_official as official,z8_jlv_ledger as motor,z8_jlv_semi as semi,z2_robustness as gate
from tools.market.jm8_v11 import write_frozen
s=origin.sim;sv=semi.sv;R=s.R;ds=s.d34;D=Path(__file__).resolve().parent;root=R/'z8-sv43-r_20261229'
inside=root/'inside2';combo=root/'combo';check=root/'check';history=R/'z8-jla-audit_20261228'
def read(f):return json.loads(f.read_bytes())
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def freeze(folder,kind,parents,detail=None):
    root.mkdir(exist_ok=True);folder.mkdir(exist_ok=True)
    cfg=read(s.sm/'protocol.json')
    assert official.ID==version(REF) and origin.SPEC==('same','cool','ends','face')
    assert s.cost==['main','stress']and (ds[0],ds[982],ds[-1])==('2021-10-06','2025-09-05','2026-12-10')
    if folder==inside:
        rec=official.identity()
        assert rec['orders_enabled'] is False and rec['parameters']['counts']['items']=='8|15|1|5'
    src=[D/'state43.py',D/'support43.py',Path(__file__),Path(sv.__file__),Path(motor.__file__),Path(semi.__file__),Path(semi.sector7.__file__),Path(origin.__file__),Path(gate.__file__)]
    src.append(D/'run43.py')
    if folder==check:src.append(D/'stress43.py')
    info={str(f.relative_to(R)):s.verify(f)for f in parents}
    if folder==inside:
        assert info[s.sm.name]=='6c1545c94cb45b059deb652f74f649947398e3dd20dedd1d3b0a082390186f92'
        assert info[s.follow.name]=='2da15276c47ac2fd77076db0c89e5b9058322ed6e1ab361ab7ae24aa71415f20'
    plan=dict(strategy_id='Z8.SV43-R-'+kind,strategy_version='0.1.0',baseline=version(REF),variants={k:version(k)for k in SPECS},
        controls=[version(REF),'Z8.JLC56-cool@0.1.0','Z8.JLR96@0.1.0'],capital=75000,costs=cfg['costs'],windows=s.spans,
        data_visibility=dict(inputs=info,scripts={f.name:sha(f)for f in src},official=sha(official.RECORD),history=official.HISTORY_HASH,cutoff='R 独立历史，原冻结预测、日线和上游审批，既有预热不变，不读私有衔接或实盘。'),
        parameters=dict(specs=SPECS,primary=K,neighbors=NEAR,events=s.old.blocks,old=history.name,detail=detail,
            basis='沿用R的9组15项，删除按功能净额。固定30/30/40三账、原短模块和顶部锁、深跌、压力与恢复。原外层进攻1.4/名义门槛0.95/减档0.5，flat均停，cut仅减，boost仅加。',
            idea='若20日线价格位置与斜率重复，复用恢复信号可减条件并保留净复利。若弱区假反弹、过早退出或挤压双核使两成本恶化则否定。只改半导体，其他三仓引擎输入按原R复现。禁止新币或新分配规则。',
            support='主窗顶部触发6日锁4段。弱区非深跌站上20日线84日19段、斜率上升78日15段。两尺全窗分歧216日。ADD只3日2段，额外熊市等待独有1日。保留0.33/0.66/0.99分步和深跌原许可。月内遗留弱势40日11段。'),
        execution=cfg['execution']+' 所有交易信号只用截至纽约共同日决策收盘的日线，次窗口执行，半导体外层上限170%。原币和第三仓锁定，保持63/252票、原仓龄、在途净额、80/95与原始资金费。delay仅方向和外层信号推迟一期。single为原成交压力。',
        scoring='R为基准。先单仓再重建组合。按双成本较低共同日Calmar排。保全须两档年化均不降、日历回撤不加深。等价不作超额。选主项、双成本保全且有真实变化并净删项者之中较低Calmar最高者，若无则在有真实变化且净删中取最高者。示例变体只作诊断。补双成本原6场景、方向与外层延迟、实际等敞口4轮目标误差0.001，正段最佳交叉与前三切回。有同轨删项另做延迟与提前窗口。在504之后每126期隔离一期用已见段选较低Calmar最高者再续算。累计663条与当轮6/8块PBO、DSR、126/252首尾、事件、年度、集中、邻域按z2-robustness@1.0.0。无前瞻、无晋级、无交易。')
    s.freeze(folder,plan);print('frozen',kind,sha(folder/'protocol.json'),flush=True)
def finish(f,**kw):
    s.finish(f,dict(orders=False,promotion=False,forward=0,**kw));print('sealed',f.name,s.verify(f),flush=True)
def fail(f,e):
    if (f/'protocol.json').exists() and not (f/'results.json').exists()and not (f/'failed_run.json').exists():
        write_frozen(f/'failed_run.json',dict(reason=str(e)[:480],protocol_sha256=sha(f/'protocol.json')))
def setup():
    global oldfn,decision,warm,signal,run,paths
    oldfn,vc=semi.engine8();signal=sv.prev.compiled[0]
    for k,(_,_,_,gear,_) in SPECS.items():
        sv.rules[k]=sv.design('middle',up=1.4 if gear in ('both','boost')else 1.,gross=.95,down=.50 if gear in ('both','cut')else 1.)|dict(mode=k)
    paths={}
    for start in [ds[0],'2017-01-03']:
        def blend(d):return sv.rules['cool' if d>=start else sv.ref]
        original=oldfn.__globals__['vector'](blend)('SMH',signal,lambda d: () if d<start else ('noRegimeRestore','noShallow'))
        full=vc(blend)('SMH',signal,None)
        alt=direction(signal,full,lambda d:E,start)
        assert full==alt
        paths[start]=(original,full)
def runone(c,k,scenario='normal',plan=None):
    start='2017-01-03' if scenario=='early' else ds[0]
    original,warm=paths[start]
    use=direction(signal,warm,lambda day:(plan or {}).get(day,k),start)
    if k==REF and not plan:assert use==warm
    view=dict(original);last=None
    for day in view:
        if day>=start:
            view[day]=last if scenario=='delay'and last is not None else use[day]
        last=use[day] if day>=start else original[day]
    f=sv.bind(oldfn,vector=lambda policy:lambda *args:view)
    case='normal'if scenario=='normal'else scenario
    z=f((c,k,case,plan))
    if k==REF and scenario=='normal'and not plan:
        b=oldfn((c,'cool','normal',None))
        for n in ('x','exp','levels','flow','turn'):np.testing.assert_array_equal(z[n],b[n])
        with np.load(s.sm/f'{c}-cool.npz')as q:
            np.testing.assert_array_equal(z['x'][-1301:],q['x']);np.testing.assert_array_equal(z['exp'][-1301:],q['e'])
    assert z['layout']==3 and z['x'][:,0].min()>0
    a=-1301 if scenario!='early' else -len(z['x'])
    times=sv.a.history[a:];assert list(times[-1301:])==list(ds)
    book=z['x'][a:]
    assert np.max(book[:,3:5])<=1.700001
    return dict(x=book,e=z['exp'][a:],gear=z['levels'][a:],flow=z['flow'][a+1:],turn=z['turn'][a+1:],
        phase=np.array([view[t][0] for t in times]),symbol=np.array([view[t][1]or 'cash' for t in times]),
        size=np.array([view[t][2:]for t in times]),dates=np.array(times))
def load(f): 
    with np.load(f)as z:return dict(z)
def same(x,y,cols):return all(np.array_equal(x[n],y[n]) for n in cols)
def put(f,x):
    if f.exists():
        old=load(f);assert set(x)==set(old)and same(x,old,x)
    else:s.store(f,**x)
def vfile(c,k):return inside/f'{c}-{k}.npz'
def afile(c,k):return combo/f'{c}-{k}.npz'
def study():
    freeze(inside,'semi',[s.sm,s.follow,s.F,s.linked,s.cy,history,s.tcase(origin.KEY)])
    setup()
    for c in s.cost:
        for k in SPECS:
            x=runone(c,k)
            if k==E:assert same(x,load(vfile(c,REF)),x)
            put(vfile(c,k),x)
            print(c,k,flush=True)
    finish(inside,paths=2*len(SPECS))
def newleg(c,folder,tag):
    return s.d.locally(s.industry.__wrapped__,V=folder)(c,tag)
def account(c,k,case='normal',scale=None,custom=None):
    leg=newleg(c,inside,k) if custom is None else custom
    x=motor.allocate(c,origin.SPEC[:3],case,scale,leg_override=leg)
    if case!='native':np.testing.assert_allclose(np.diff(x['nav'])/x['nav'][:-1],s.money(x).sum(1)/75000,atol=1e-9)
    if k==REF and scale is None and custom is None:
        f=s.follow if case=='normal' else s.tcase(origin.KEY)
        with np.load(f/f'{case}-{c}-{origin.KEY}.npz')as z:origin.compare(x,z)
    return x
def project():
    freeze(combo,'combo',[inside,s.follow,s.F,s.linked,s.cy,s.tcase(origin.KEY),history])
    s.boot()
    aliases={}
    for c in s.cost:
        seen={}
        for k in SPECS:
            w,u=newleg(c,inside,k)
            sig=hashlib.sha256(w.tobytes()+u.tobytes()).hexdigest()
            if sig in seen:
                key=seen[sig];aliases[c+'_'+k]=key
                x=load(afile(c,key))
            else:
                x=account(c,k);seen[sig]=k
            put(afile(c,k),x)
            print('account',c,k,flush=True)
    finish(combo,paths=2*len(SPECS),identical=aliases)
if __name__=='__main__':
    for folder,fn in ((inside,study),(combo,project)):
        try:fn()
        except Exception as ex:fail(folder,ex);raise
