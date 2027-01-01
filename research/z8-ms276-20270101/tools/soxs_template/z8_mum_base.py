"""MS257-260. Symmetric integration on the two historical mothers."""
from .z8_mua_fit import *
from . import z8_mua_fit as ua,z8_mtv_fit_r1 as wf,z8_mtz_fit as lateZ,z8_mtt_fit as dcore,z8_jms108_design as hist,z8_jms108_model as btcModel
from . import z8_mul_fit as priorC,z8_muc_fit_r2 as oldC,z8_mud_model as original
home=R/'z8-ms257-260-density_20270101';cat=R.parent/'backtest_catalog'/home.name
planC,coverageC,*rest=[home/q for q in ['00-plan','00-input','01-hot','02-room','03-joint','04-lean','05-match','06-pressure','07-metrics','08-checks','09-family','10-audit','11-delay','12-attribution']]
stages=rest[:4];fitC,pressC,metricsC,testsC,familyC,auditC,lagC,attrC=rest[4:]
D='D06';J='R010';W='195WF';L='210L'
T='253P';G='254C';F0='246S'
anchors=[B,F0,'251B','252L',T,G]
groups=[['257V'],['258R'],['259J'],['260L']]
variants=sum(groups,[]);subjects=anchors+variants
labels=dict(zip(variants,['高风险时减少正向增强','低风险且趋势确认时多给增强','高低两端联合','正向增量单式配平']))
parent=lambda k:k if k in anchors else G
ids={k:priorC.ids[k]for k in anchors}|{k:'Z8.MS'+k+'@0.1.0'for k in variants}
extra={k+'-'+x:'Z8.MS260-'+k+'-'+x+'@0.1.0'for k in subjects for x in ['risk','low','high','expand','roll','remove1-main','remove3-main','remove1-stress','remove3-stress','reserve','off']}
modes=['raw','risk'];limit200=2.;alarm=1.
host={k:priorC for k in anchors}
def folder(k):return priorC.folder(k)if k in anchors else stages[int(k[:3])-257]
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
    code={f.name:digest(f)for t in ('z8_mum_*.py','z8_mul_*.py','z8_muk_*.py','z8_muj_*.py','z8_mui_*.py','z8_mtf_proof.py','z8_mtq_model.py','z8_jx43_guard.py','z8_jx124_engine.py','z8_muh_*.py','z8_mug_*.py','z8_cw08_stock_r2.py','z8_mtf_model.py','z8_mtf_run.py','z8_muf_*.py','z8_mue_*.py','z8_mts_core.py','z8_mts_model.py','z8_mud_*.py','z8_muc_*.py','z8_mub_*.py','z8_mua_*.py','z8_mtz_*.py','z8_mty_*.py','z8_mtx_*.py','z8_mtw_base.py','z8_mtv_*.py','z8_hype_floor.py','z8_mtu_*.py','z8_mtt_*.py','z8_jms117_*.py','z8_jms112_*.py','z8_mts_*.py','z8_jms108_*.py','z8_jms111x_book.py','z2_robustness.py','z8_msy_math.py','z8_msz_capital.py')for f in Path(__file__).parent.glob(t)}
    z.freeze(p,dict(strategy_id='Z8.MS260-'+p.name,strategy_version='0.1.0',variants=ids|extra,baseline=ids[B],capital=S,costs={'main':.001,'stress':.003},windows={q:[dates[i],dates[l],l-i]for q,(i,l)in phases.items()},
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
from . import z8_mug_model as basket
@lru_cache(2)
def inputsD(c):
    return load(priorC.coverageC/(c+'.npz'))
def measure(target,sigma):
    return np.sqrt(np.maximum(0.,np.einsum('ij,ijk,ik->i',target,sigma,target)))
def features(f):
    base=f['base'][cut:N,1:]*1.075
    assert not np.any((base>1e-10)&~f['ok'])
    v=measure(base,f['sigma'])
    m=np.zeros_like(v)
    for i in range(1,len(v)):
        a=v[max(0,i-63):i]
        a=a[a>1e-12]
        m[i]=a.mean() if a.size else v[i]
    m[0]=v[0]
    return np.column_stack([v,m,f['vote'],f['mean']])
def run():
    if sealed(coverageC):return
    assert read(Path('runbooks/official-portfolio-review.json'))['strategy']==ids[B]
    ref=read(priorC.cat/'MS256.binding.json')
    for label,p in [('report',priorC.home/'report.md'),('html',priorC.cat/'MS256.html'),('state',priorC.home/'state.json')]:assert digest(p)==ref[label]
    for t,h in ref['seals'].items():assert verify(priorC.home/t)==h
    assert ref['report']=='e1b9e14bfea7b2876779ff22938e449512ab1e2f4fc74de1746ce2aaad0b9077'
    freeze(coverageC,[priorC.coverageC,priorC.fitC,priorC.metricsC,priorC.familyC,priorC.pressC,*[folder(k)for k in anchors]],dict(analysis='正式及母版开发期的原倍率和配平分仓贡献。仅按已完成日线与申请核对正向调节在自身风险基准上下的覆盖，不用后验分位挑阈值。'))
    try:
        support=[];rows=[]
        for c in costs:
            f=inputsD(c);feat=features(f)
            v,m,vote,center=feat.T
            active=(v>1e-12)&(vote>center)
            for tag,side in [('positive',active),('above',active&(v>m)),('below',active&(v<m)&(vote>0)),('belowAny',active&(v<m))]:
                for yes in (0,1):
                    ix=np.flatnonzero((v>1e-12)&(side==bool(yes)))
                    support.append(dict(cost=c,condition=tag,side=yes,n=len(ix),train=sum(ix<813),pre=sum(ix<982),post=sum(ix>=982),clusters10=int(len(ix)>0)+sum(np.diff(ix)>10),clusters21=int(len(ix)>0)+sum(np.diff(ix)>21)))
            for md in modes:
                b=priorC.book(c,B,md)['rows'][cut:train,:3]
                for k in anchors:
                    x=priorC.book(c,k,md)['rows'][cut:train,:3]
                    share=np.cov(np.column_stack((x,x.sum(1))).T)[:3,3]*252
                    rows.append(dict(cost=c,mode=md,key=k,annualVar=share.sum(),cryptoVar=share[0],semiVar=share[1],thirdVar=share[2],**dict(zip(['cryptoCash','semiCash','thirdCash'],(x-b).sum(0)*S))))
            z.store(coverageC/(c+'.npz'),features=feat)
        csvout(coverageC,'support',support);csvout(coverageC,'variance',rows)
        end(coverageC,targets={c:float(targetVol(c))for c in costs})
    except Exception:fail(coverageC);raise
if __name__=='__main__':run()
