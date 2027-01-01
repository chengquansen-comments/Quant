"""MS253-256. Symmetric integration on the two historical mothers."""
from .z8_mua_fit import *
from . import z8_mua_fit as ua,z8_mtv_fit_r1 as wf,z8_mtz_fit as lateZ,z8_mtt_fit as dcore,z8_jms108_design as hist,z8_jms108_model as btcModel
from . import z8_muk_fit as priorC,z8_muc_fit_r2 as oldC,z8_mud_model as original
home=R/'z8-ms253-256-transmission_20270101';cat=R.parent/'backtest_catalog'/home.name
planC,coverageC,*rest=[home/q for q in ['00-plan','00-input','01-source','02-link','03-recall','04-lean','05-match','06-pressure','07-metrics','08-checks','09-family','10-audit','11-delay','12-attribution']]
stages=rest[:4];fitC,pressC,metricsC,testsC,familyC,auditC,lagC,attrC=rest[4:]
D='D06';J='R010';W='195WF';L='210L'
T='252L';G='251B';F0='246S'
anchors=[B,F0,T,G]
groups=[['253P'],['254C'],['255J','255R'],['256L']]
variants=sum(groups,[]);subjects=anchors+variants
labels=dict(zip(variants,['按退出来源分流','同步下跌和半导体趋势','来源和传导联合','同步恶化收回增强','单期额度精简']))
parent=lambda k:k if k in anchors else G
ids={k:priorC.ids[k]for k in anchors}|{k:'Z8.MS'+k+'@0.1.0'for k in variants}
extra={k+'-'+x:'Z8.MS256-'+k+'-'+x+'@0.1.0'for k in subjects for x in ['risk','low','high','expand','roll','remove1-main','remove3-main','remove1-stress','remove3-stress','reserve','off']}
modes=['raw','risk'];limit200=2.;alarm=1.
host={k:priorC for k in anchors}
def folder(k):return priorC.folder(k)if k in anchors else stages[int(k[:3])-253]
def raw(c,k,mm=False):
    if k in (B,D,J):return load(fp(dcore.raw,c,k,'normal-mm'if mm else 'normal'))
    return load(fp(folder(k),c,k,'normal-mm'if mm else 'normal'))
def targetVol(c):return vol(raw(c,B),cut)

def sealed(p):
    if not(p/'results.json').exists():return False
    h=verify(p)
    assert read(cat/p.name/'backtest_record.json')['artifacts_sha256']==dict(protocol=digest(p/'protocol.json'),results=h)
    info=read(p/'protocol.json')['data_visibility']
    for n,sha in info['code'].items():assert digest(Path(__file__).with_name(n))==sha,n
    for n,sha in info['parents'].items():assert digest(R/n/'results.json')==sha,n
    return True
def freeze(p,refs,detail):
    assert __debug__ and not (p/'protocol.json').exists()
    p.mkdir(exist_ok=True,parents=True)
    code={f.name:digest(f)for t in ('z8_mul_*.py','z8_muk_*.py','z8_muj_*.py','z8_mui_*.py','z8_mtf_proof.py','z8_mtq_model.py','z8_jx43_guard.py','z8_jx124_engine.py','z8_muh_*.py','z8_mug_*.py','z8_cw08_stock_r2.py','z8_mtf_model.py','z8_mtf_run.py','z8_muf_*.py','z8_mue_*.py','z8_mts_core.py','z8_mts_model.py','z8_mud_*.py','z8_muc_*.py','z8_mub_*.py','z8_mua_*.py','z8_mtz_*.py','z8_mty_*.py','z8_mtx_*.py','z8_mtw_base.py','z8_mtv_*.py','z8_hype_floor.py','z8_mtu_*.py','z8_mtt_*.py','z8_jms117_*.py','z8_jms112_*.py','z8_mts_*.py','z8_jms108_*.py','z8_jms111x_book.py','z2_robustness.py','z8_msy_math.py','z8_msz_capital.py')for f in Path(__file__).parent.glob(t)}
    z.freeze(p,dict(strategy_id='Z8.MS256-'+p.name,strategy_version='0.1.0',variants=ids|extra,baseline=ids[B],capital=S,costs={'main':.001,'stress':.003},windows={q:[dates[i],dates[l],l-i]for q,(i,l)in phases.items()},
      parameters=dict(crypto=codes,events=breaks,base=1.075,scenarios=scenes,detail=detail),
      data_visibility=dict(code=code,parents={str(q.relative_to(R)):digest(q/'results.json')for q in refs},registration='3f469be15e39657cd4f83e5ba0383cd25bfd5bd0efa20b42e38876f7e5942dcc',calendar='按冻结共同日和UTC20加密截止、短市可见时间，分钟只用于执行与压力。首109代理，2021-10-06起1300期原启动库存，原生94期另列。'),
      execution='固定75000 U，净收益复合。正式MS185EM原调拨前参考净值、资金份额时钟和基础申请，在正式MS185EM之上分别重走持有资格、仓龄、增强、三仓预留、半导体净额、资金费、借贷、调拨、345模拟挂单与在途。保留所有硬限制，原持有资格与新增预算分开，统一压力去重计量。',
      scoring='z8-risk-review@1.1.0。先列1.075原倍率净年化和日历回撤。固定正式训练波动。配平双成本共同收盘Calmar各自严格优于正式，较低值另列。日历回撤含周末，等名义只归因。历史已见，无自动晋升或委托。'))
def end(p,**kw):
    z.finish(p,dict(promoted=False,orders=False,**kw))
    q=cat/p.name/'backtest_record.json';q.parent.mkdir(exist_ok=True,parents=True)
    z.write_frozen(q,dict(strategy_id=read(p/'protocol.json')['strategy_id'],artifacts_sha256=dict(protocol=digest(p/'protocol.json'),results=verify(p))))
    print('sealed',p.name,flush=True)
def fail(p):
    if not(p/'results.json').exists():z.write_frozen(p/'failed_run.json',dict(error=traceback.format_exc()[-2800:],protocol=digest(p/'protocol.json')))



from contextlib import contextmanager
from . import z8_jy_recombine_r3 as funds,z8_muj_model as permissions
from .z8_wx06_water import du

class Observation:
    def __init__(self,c):
        self.fee=float(du.u.COST[c])
        self.fills=np.zeros((1300,4,5))
        self.protected=np.zeros((1300,4))
        self.pnl=np.zeros((1300,2))
        self.index=-1
    @contextmanager
    def active(self):
        ledger=funds.stock.Inventory
        close0=ledger.close;change0=ledger.change;permission0=permissions.permit
        def close(actor,*args,**kw):
            result=close0(actor,*args,**kw)
            self.actor=actor
            self.index=len(actor.data)-1
            if self.index<1300:
                self.fills[self.index]=0.
                self.protected[self.index]=0.
            return result
        def update(actor,j,new,px):
            old=actor.q[j];i=len(actor.data)-1
            if 0<=i<1300 and j<4:
                if old>new:
                    qty=old-new;basis=actor.basis[j]
                    gain=qty*(px-basis-self.fee*(basis+px))
                    self.fills[i,j]+=np.array([qty,qty*px,gain,qty*(gain>0.),0.])
                elif new>old:self.fills[i,j,4]+=new-old
            return change0(actor,j,new,px)
        def regulate(*args,**kw):
            v=permission0(*args,**kw)
            if 0<=self.index<1300:self.protected[self.index,1:]=v[2][:,11]
            return v
        with patch.object(ledger,'close',close),patch.object(ledger,'change',update),patch.object(permissions,'permit',regulate):
            yield self
    def step(self,i,snap,prior):
        assert i==self.index and len(self.actor.pnls)==i,(i,self.index,len(self.actor.pnls))
        if i==0:
            self.last=snap.copy()
            return np.zeros((4,5))
        self.pnl[i]=self.actor.pnls[i-1]
        prev=self.last;self.last=snap.copy();f=self.fills[i-1]
        q=prev[0,:4];px=prev[1,:4]/S
        sold=np.maximum(0.,q-snap[0,:4])
        assert np.max(abs(snap[0,:4]-q-f[:,4]+f[:,0]))<1.e-6
        aim=np.maximum(0.,q*px-prior[:4])
        ver=np.minimum(aim,sold*px)
        ordinary=np.minimum(ver,np.maximum(0.,aim-self.protected[i-1]))
        positive=ordinary*np.divide(f[:,3],f[:,0],out=np.zeros(4),where=f[:,0]>0.)
        return np.stack([ver,positive,ordinary-positive,ver-ordinary,f[:,2]/S],1)
def collect(c):
    obs=Observation(c);actor=engine.a.F.Allocation;original=actor.snapshot
    evidence=np.zeros((1300,4,5))
    def see(self,i,total,snap):
        result=original(self,i,total,snap)
        evidence[i]=obs.step(i,snap,self.water.prev[2] if i else np.zeros(7))
        return result
    with obs.active(),patch.object(actor,'snapshot',see):
        x,_=priorC.sim(c,G,minute=False)
    b=raw(c,G)
    for k in ('nav','cal','rows','goal','order','releaseRisk','transfer'):np.testing.assert_allclose(x[k],b[k],atol=1.e-8,rtol=1.e-10)
    np.testing.assert_allclose(evidence[:,:,0].sum(1),x['releaseRisk'][:,0],atol=1.e-9)
    np.testing.assert_allclose(obs.protected[:,1:],x['permits'][:,:,11],atol=1.e-10)
    np.testing.assert_allclose(obs.pnl[1:],x['book'][:-1,1:3]/S,atol=1.e-9)
    f=priorC.inputsD(c)
    z.store(coverageC/(c+'.npz'),**f,evidence=evidence,history=obs.pnl,observedFills=obs.fills)
    a=evidence.sum(1);actual=x['transfer'][:,9]>1.e-10
    joint=np.all(obs.pnl<0.,axis=1)
    five=np.array([np.sum(obs.pnl[max(0,i-4):i+1],0)for i in range(1300)])
    rows=[]
    for tag,flag,domain in [('settled',a[:,0]>1.e-10,actual|~actual),('win',a[:,1]>1.e-10,a[:,0]>1.e-10),('loss',a[:,2]>1.e-10,a[:,0]>1.e-10),('protect',a[:,3]>1.e-10,a[:,0]>1.e-10),('cryptoLoss',obs.pnl[:,0]<0.,actual),('sectorLoss',obs.pnl[:,1]<0.,actual),('joint',joint,actual),('week',np.all(five<0.,axis=1),actual),('sector',five[:,1]>0.,actual),('both',np.all(five>0.,axis=1),actual)]:
        for side in (0,1):
            ix=np.flatnonzero(domain&(flag==bool(side)))
            rows.append(dict(cost=c,condition=tag,side=side,n=len(ix),tr=sum(ix<813),pre=sum(ix<982),post=sum(ix>=982),clusters=int(len(ix)>0)+sum(np.diff(ix)>21)))
    return rows
def run():
    if sealed(coverageC):return
    assert read(Path('runbooks/official-portfolio-review.json'))['strategy']==ids[B]
    src=priorC.cat/'MS252.binding.json'
    assert digest(src)=='adb9cd125edc57dae4f6c4fbbe27dd8bafc5bb583b2ec7c7864da77e26eb0909'
    for name0,h in read(src)['seals'].items():assert verify(priorC.home/name0)==h
    refs=[priorC.coverageC,priorC.fitC,priorC.home/'20-expanded',priorC.pressC,priorC.attrC,*[folder(k)for k in anchors]]
    freeze(coverageC,refs,dict(scope='MS251B母版按原成交与加权单位成本逐笔归类；退出价同时扣双边费用，不分摊资金费。仅按已确认净减量计入释放。同步亏损按已完成区间原账本两核心净收益。'.replace('；','。')))
    try:
        with ProcessPoolExecutor(2)as pool:rows=sum(pool.map(collect,costs),[])
        csvout(coverageC,'support',rows);end(coverageC,targets={c:float(targetVol(c))for c in costs})
    except Exception:fail(coverageC);raise
if __name__=='__main__':run()