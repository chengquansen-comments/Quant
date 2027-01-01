"""MS276–279. Interactions of layered requests and core funding."""
from .z8_mua_fit import *
from . import z8_mua_fit as ua,z8_mtv_fit_r1 as wf,z8_mtz_fit as lateZ,z8_mtt_fit as dcore,z8_jms108_design as hist,z8_jms108_model as btcModel
from . import z8_muq_fit as priorC,z8_muc_fit_r2 as oldC,z8_mud_model as original
home=R/'z8-ms276-279-upstream_20270101';cat=R.parent/'backtest_catalog'/home.name
planC,coverageC,*rest=[home/q for q in ['00-plan','00-input','01-down','02-up','03-funding','04-lean','05-match','06-pressure','07-metrics','08-checks','09-family','10-audit','11-delay','12-attribution']]
stages=rest[:4];fitC,pressC,metricsC,testsC,familyC,auditC,lagC,attrC=rest[4:]
D='D06';J='R010';W='195WF';L='210L'
G='275E';A='276D';U='277R';C='278W';H='278P';F='278J';L0='279L'
anchors=[B,G]
groups=[[A],[U],[C,H,F],[L0]]
variants=sum(groups,[]);subjects=anchors+variants
labels=dict(zip(variants,['同向折扣抵扣','正增强抵扣','按修正后需求回收','双端抵扣','双端与回收联合','篮子净额精简']))
parent=lambda k:{A:G,U:G,C:G,H:A,F:H,L0:F}.get(k,k)
ids={k:priorC.ids[k]for k in anchors}|{k:'Z8.MS'+k+'@0.1.0'for k in variants}
extra={k+'-'+x:'Z8.MS279-'+k+'-'+x+'@0.1.0'for k in subjects for x in ['risk','low','high','expand','roll','remove1-main','remove3-main','remove1-stress','remove3-stress','off']}
modes=['raw','risk'];limit200=2.;alarm=1.
host={k:priorC for k in anchors}
def folder(k):return priorC.folder(k)if k in anchors else stages[int(k[:3])-276]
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
    code={f.name:digest(f)for t in ('z8_mur_*.py','z8_muq_*.py','z8_mup_*.py','z8_muo_*.py','z8_mun_*.py','z8_mum_*.py','z8_mul_*.py','z8_muk_*.py','z8_muj_*.py','z8_mui_*.py','z8_mtf_proof.py','z8_mtq_model.py','z8_jx43_guard.py','z8_jx124_engine.py','z8_muh_*.py','z8_mug_*.py','z8_cw08_stock_r2.py','z8_mtf_model.py','z8_mtf_run.py','z8_muf_*.py','z8_mue_*.py','z8_mts_core.py','z8_mts_model.py','z8_mud_*.py','z8_muc_*.py','z8_mub_*.py','z8_mua_*.py','z8_mtz_*.py','z8_mty_*.py','z8_mtx_*.py','z8_mtw_base.py','z8_mtv_*.py','z8_hype_floor.py','z8_mtu_*.py','z8_mtt_*.py','z8_jms117_*.py','z8_jms112_*.py','z8_mts_*.py','z8_jms108_*.py','z8_jms111x_book.py','z2_robustness.py','z8_msy_math.py','z8_msz_capital.py')for f in Path(__file__).parent.glob(t)}
    z.freeze(p,dict(strategy_id='Z8.MS279-'+p.name,strategy_version='0.1.0',variants=ids|extra,baseline=ids[B],capital=S,costs={'main':.001,'stress':.003},windows={q:[dates[i],dates[l],l-i]for q,(i,l)in phases.items()},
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



from .z8_mul_serial import serial



from . import z8_mup_compat_check as mother,z8_mup_compat as saleRule
from . import z8_mup_model as riskRule,z8_muk_model as gate,z8_muf_model as paceRule,z8_mui_model as floor,z8_jy_recombine_r3 as funds,z8_msy_math as soft,z8_mug_book as upstream
from . import z8_mue_model as blend,z8_mug_model as confirm

from . import z8_muq_book_r1 as sourceBook,z8_muq_handoff as sourcePressure
def run():
    if sealed(coverageC):return
    assert read(Path('runbooks/official-portfolio-review.json'))['strategy']==ids[B]
    rec=read(priorC.cat/'MS275.binding.json')
    for tag,h in rec['seals'].items():assert verify(priorC.home/tag)==h
    assert rec['report']==digest(priorC.home/'report.md')
    assert all(priorC.sealed(p)for p in (priorC.fitC,priorC.familyC,sourcePressure.pressC))
    freeze(coverageC,[priorC.coverageC,priorC.fitC,priorC.familyC,sourcePressure.pressC],dict(source=rec['report'],scope='修订后的MS275E。只统计现有申请、仓内重复调节、资金让位和上限支持度，不取未来收益。'))
    try:
        counts=[]
        for c in costs:
            f=sourceBook.features(c)
            z.store(coverageC/(c+'.npz'),**f)
            for md in modes:
                x=priorC.book(c,G,md)
                b,w,q,t=x['mix'].transpose(2,0,1);a=x['capitalTest'];r=x['priority']
                pressure=x['transfer'][:,4]
                down=np.minimum(np.maximum(b-q,0.),np.maximum(q-t,0.)).sum(1)
                up=np.minimum(np.maximum(t-b,0.).sum(1),np.maximum(a[:,10]-1.,0.)*t.sum(1))
                altered=abs(t-w).sum(1)
                for name,v,levels in [('down',down,[0.,.0125,.025,.05]),('up',up,[0.,.0125,.025,.05]),('claim',altered,[0.,.025,.05]),('jointGap',np.minimum(r[:,1],r[:,2]),[0.,.025,.05]),('passive',a[:,5],[0.]),('active',r[:,8],[0.]),('load',pressure,[.8,.85,.9])]:
                    for level in levels:
                        for side in (0,1):
                            ix=np.flatnonzero((v>level+1.e-10)==side)
                            counts.append(dict(cost=c,mode=md,role=name,level=level,side=side,n=len(ix),dev=sum(ix<813),dual=sum(ix<982),post=sum(ix>=982),clusters=int(len(ix)>0)+sum(np.diff(ix)>21),avg=v.mean(),peak=v.max()))
        csvout(coverageC,'support',counts);end(coverageC,targets={c:float(targetVol(c))for c in costs})
    except Exception:fail(coverageC);raise
if __name__=='__main__':run()
