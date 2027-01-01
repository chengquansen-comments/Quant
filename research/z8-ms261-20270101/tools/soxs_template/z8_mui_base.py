"""MS241-244. Symmetric integration on the two historical mothers."""
from .z8_mua_fit import *
from . import z8_mua_fit as ua,z8_mtv_fit_r1 as wf,z8_mtz_fit as lateZ,z8_mtt_fit as dcore,z8_jms108_design as hist,z8_jms108_model as btcModel
from . import z8_muh_fit as priorC,z8_muc_fit_r2 as oldC,z8_mud_model as original
home=R/'z8-ms241-244-protect_20270101';cat=R.parent/'backtest_catalog'/home.name
planC,coverageC,*rest=[home/q for q in ['00-plan','00-input','01-profit','02-decay','03-exit','04-lean','05-match','06-pressure','07-metrics','08-checks','09-family','10-audit','11-delay','12-attribution']]
stages=rest[:4];fitC,pressC,metricsC,testsC,familyC,auditC,lagC,attrC=rest[4:]
D='D06';J='R010';W='195WF';L='210L'
T='239J';G='234A'
anchors=[B,T,G]
groups=[['241P'],['242F'],['243W','243J'],['244L']]
variants=sum(groups,[]);subjects=anchors+variants
labels=dict(zip(variants,['浮盈回吐','利润与趋势双确认','利润与退出迟滞','回吐衰减与实际退出','单时钟回吐保护']))
parent=lambda k:k if k in anchors else G
ids={k:priorC.ids[k]for k in anchors}|{k:'Z8.MS'+k+'@0.1.0'for k in variants}
extra={k+'-'+x:'Z8.MS244-'+k+'-'+x+'@0.1.0'for k in subjects for x in ['risk','low','high','expand','roll','remove1-main','remove3-main','remove1-stress','remove3-stress','reserve','off']}
modes=['raw','risk'];limit200=2.;alarm=1.
host={k:priorC for k in anchors}
def folder(k):return priorC.folder(k)if k in anchors else stages[int(k[:3])-241]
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
    code={f.name:digest(f)for t in ('z8_mui_*.py','z8_muh_*.py','z8_mug_*.py','z8_cw08_stock_r2.py','z8_mtf_model.py','z8_mtf_run.py','z8_muf_*.py','z8_mue_*.py','z8_mts_core.py','z8_mts_model.py','z8_mud_*.py','z8_muc_*.py','z8_mub_*.py','z8_mua_*.py','z8_mtz_*.py','z8_mty_*.py','z8_mtx_*.py','z8_mtw_base.py','z8_mtv_*.py','z8_hype_floor.py','z8_mtu_*.py','z8_mtt_*.py','z8_jms117_*.py','z8_jms112_*.py','z8_mts_*.py','z8_jms108_*.py','z8_jms111x_book.py','z2_robustness.py','z8_msy_math.py','z8_msz_capital.py')for f in Path(__file__).parent.glob(t)}
    z.freeze(p,dict(strategy_id='Z8.MS244-'+p.name,strategy_version='0.1.0',variants=ids|extra,baseline=ids[B],capital=S,costs={'main':.001,'stress':.003},windows={q:[dates[i],dates[l],l-i]for q,(i,l)in phases.items()},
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



def run():
    if sealed(coverageC):return
    assert read(Path('runbooks/official-portfolio-review.json'))['strategy']==ids[B]
    src=priorC.cat/'MS240.binding.json'
    assert digest(src)=='e38971d9f1b8eaff159b6957c431a54aa3466c71e2f9386df44c509fd5ef04c7'
    q=read(src)
    for key,h in q['seals'].items():assert verify(priorC.home/key)==h
    for key,p in [('state',priorC.home/'state.json'),('report',priorC.home/'report.md'),('html',priorC.cat/'MS240.html')]:assert q[key]==digest(p)
    refs=[priorC.coverageC,priorC.fitC,priorC.familyC,priorC.pressC,priorC.attrC,*[folder(k)for k in anchors]]
    freeze(coverageC,refs,dict(scope='只复算MS234A。先取得实际成本、未平浮盈峰值及前一收盘批准目标，核验与封存订单一致，统计同向持仓与减仓未完成的独立时段。'))
    try:
        rr=[]
        for c in costs:
            f=priorC.inputsD(c);xs=raw(c,G);alloc=engine.a.F.Allocation
            original=alloc.permission;snap0=alloc.snapshot
            tape=np.zeros((1300,8,7));per=np.zeros((1300,7));pre=per.copy();amps=np.zeros((1300,2))
            def observe(self,i,total,snap):
                tape[i]=snap
                return snap0(self,i,total,snap)
            def record(self,cfg,held,pending,carry,goal,owed,boost,memory,stress,net):
                out=original(self,cfg,held,pending,carry,goal,owed,boost,memory,stress,net)
                i=memory[0];per[i]=out[0];pre[i]=goal;amps[i]=boost
                return out
            with patch.object(alloc,'permission',record),patch.object(alloc,'snapshot',observe):
                x,_=priorC.sim(c,G,minute=False)
            for key in ('nav','cal','goal','order','core'):np.testing.assert_allclose(x[key],xs[key],atol=1.e-8,rtol=1.e-10)
            print(c,'approval',np.max(abs(per[:,:4]-xs['goal'][:,:4])),flush=True)
            z.store(coverageC/(c+'.npz'),**f,stock=tape,grant=per,pregrant=pre,boost=amps)
            np.testing.assert_allclose(per[:,:4],xs['goal'][:,:4],atol=1.e-9,rtol=1.e-10)
            qty,price,basis,age,pnl,high,clock,pending=tape.transpose(1,0,2)[:,:,1:4]
            np.testing.assert_allclose(qty*(price-basis),pnl,atol=1.e-8)
            w=qty*price/S
            np.testing.assert_allclose(w,xs['mixture'][:,:,6],atol=1.e-8)
            base=f['base'][cut:-1,1:]*1.075;grant=per[:,1:4]
            over=(np.minimum(w,grant)>base+1.e-9)&(base>1.e-10)
            peak=(high>1.e-7);dip=pnl<high-1.e-7
            wd=np.r_[np.zeros((1,3)),np.maximum(0.,w[:-1]-grant[:-1])]
            sold=np.r_[np.zeros((1,3)),(qty[:-1]-qty[1:])*price[:-1]/S]
            fail0=wd>np.maximum(0.,sold)+1.e-7
            eff=f['eff'];m=np.maximum(0.,eff[:,:,1:]).mean(2);weak=(m>eff[:,:,0])&(m>0.)
            for tag,mask,domain in [('over',over,w>1.e-10),('peak',peak,over),('pull',dip,over&peak),('positive',pnl>0.,over&peak&dip),('fade',weak,over&peak&dip),('reduce',wd>1.e-7,w+wd>1.e-7),('miss',fail0,wd>1.e-7),('joint',fail0,over&peak&dip),('half',pnl<.5*high,over&peak),('profit',peak&dip&(pnl>0.),w>1.e-10)]:
                for side in [0,1]:
                    ix=np.flatnonzero((domain&(mask==bool(side))).any(1))
                    rr.append(dict(cost=c,condition=tag,side=side,n=len(ix),tr=sum(ix<813),pre=sum(ix<982),post=sum(ix>=982),clusters=int(len(ix)>0)+sum(np.diff(ix)>21)))
        csvout(coverageC,'support',rr);end(coverageC,targets={c:float(targetVol(c))for c in costs})
    except Exception:fail(coverageC);raise
if __name__=='__main__':run()