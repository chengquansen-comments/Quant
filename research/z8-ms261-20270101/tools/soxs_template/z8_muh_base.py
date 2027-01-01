"""MS237-240. Symmetric integration on the two historical mothers."""
from .z8_mua_fit import *
from . import z8_mua_fit as ua,z8_mtv_fit_r1 as wf,z8_mtz_fit as lateZ,z8_mtt_fit as dcore,z8_jms108_design as hist,z8_jms108_model as btcModel
from . import z8_mug_fit as priorC,z8_muc_fit_r2 as oldC,z8_mud_model as original
home=R/'z8-ms237-240-limits_20270101';cat=R.parent/'backtest_catalog'/home.name
planC,coverageC,*rest=[home/q for q in ['00-plan','00-input','01-fade','02-room','03-joint','04-lean','05-match','06-pressure','07-metrics','08-checks','09-family','10-audit','11-delay','12-attribution']]
stages=rest[:4];fitC,pressC,metricsC,testsC,familyC,auditC,lagC,attrC=rest[4:]
D='D06';J='R010';W='195WF';L='210L'
T='231J';G='234A'
anchors=[B,T,G]
groups=[['237F'],['238R'],['239J','239D'],['240L']]
variants=sum(groups,[]);subjects=anchors+variants
labels=dict(zip(variants,['火势转弱','实际剩余额度','转弱与承载力联合','按下行贡献约束增强','单次压力与共同趋势']))
parent=lambda k:k if k in anchors else G
ids={k:priorC.ids[k]for k in anchors}|{k:'Z8.MS'+k+'@0.1.0'for k in variants}
extra={k+'-'+x:'Z8.MS240-'+k+'-'+x+'@0.1.0'for k in subjects for x in ['risk','low','high','expand','roll','remove1-main','remove3-main','remove1-stress','remove3-stress','reserve','off']}
modes=['raw','risk'];limit200=2.;alarm=1.
host={k:priorC for k in anchors}
def folder(k):return priorC.folder(k)if k in anchors else stages[int(k[:3])-237]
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
    code={f.name:digest(f)for t in ('z8_muh_*.py','z8_mug_*.py','z8_muf_*.py','z8_mue_*.py','z8_mts_core.py','z8_mts_model.py','z8_mud_*.py','z8_muc_*.py','z8_mub_*.py','z8_mua_*.py','z8_mtz_*.py','z8_mty_*.py','z8_mtx_*.py','z8_mtw_base.py','z8_mtv_*.py','z8_hype_floor.py','z8_mtu_*.py','z8_mtt_*.py','z8_jms117_*.py','z8_jms112_*.py','z8_mts_*.py','z8_jms108_*.py','z8_jms111x_book.py','z2_robustness.py','z8_msy_math.py','z8_msz_capital.py')for f in Path(__file__).parent.glob(t)}
    z.freeze(p,dict(strategy_id='Z8.MS240-'+p.name,strategy_version='0.1.0',variants=ids|extra,baseline=ids[B],capital=S,costs={'main':.001,'stress':.003},windows={q:[dates[i],dates[l],l-i]for q,(i,l)in phases.items()},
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
    src=priorC.cat/'MS236.binding.json'
    assert digest(src)=='b3da22fce4db0b2e8a540e20af5048f35090063a09303138d8957f7d04bd852e'
    q=read(src)
    for key,h in q['seals'].items():assert verify(priorC.home/key)==h
    for key,p in [('state',priorC.home/'state.json'),('report',priorC.home/'report.md'),('html',priorC.cat/'MS236.html')]:assert q[key]==digest(p)
    refs=[ua.coverage,priorC.coverageC,priorC.fitC,priorC.home/'15-expanded',priorC.pressC,priorC.attrC,*[folder(k)for k in anchors]]
    freeze(coverageC,refs,dict(scope='复用MS234A同窗输入及63个可见自然日的负对数收益二阶矩。只从母版检验增强日期的中长趋势、短期效率、压力与集中度两侧覆盖。'))
    try:
        rows=[]
        for c in costs:
            x=raw(c,G);f=priorC.inputsD(c);u=ua.features(c)
            assert np.array_equal(u['ds'],f['observed']) and np.array_equal(u['ok'],f['ok'])
            sigma=u['cov'];assert np.isfinite(sigma).all() and sigma.min()>=0
            base=x['overlay'];active=base[:,5]>1.e-10;w=x['mixture'][:,:,4]
            long=(np.maximum(0.,f['eff'][:,:,1])+np.maximum(0.,f['eff'][:,:,2]))/2
            cooling=(long>0)&(f['eff'][:,:,0]<long)&(w>1.e-10)
            contribution=w*np.einsum('nij,nj->ni',sigma,w)
            rc=contribution/np.maximum(1.e-14,contribution.sum(1,keepdims=True))
            for tag,flag in [('plus',active),('long',((long>0.)&(w>0.)).any(1)),('fade',cooling.any(1)),('fadeHigh',((rc*cooling).sum(1)>.5)),('heavy',base[:,6]>=.85),('heavy80',base[:,6]>=.8),('heavy90',base[:,6]>=.9),('dominant',rc.max(1)>.5),('overlap',(base[:,6]>=.85)&cooling.any(1)),('net',base[:,10]>base[:,0]+1.e-10)]:
                for side in [0,1]:
                    idx=np.flatnonzero((flag==bool(side))&((w.sum(1)>1.e-10)if tag=='plus'else active))
                    rows.append(dict(cost=c,condition=tag,side=side,n=len(idx),tr=sum(idx<813),pre=sum(idx<982),post=sum(idx>=982),clusters=int(len(idx)>0)+sum(np.diff(idx)>21)))
            z.store(coverageC/(c+'.npz'),**f,sigma=sigma)
        csvout(coverageC,'support',rows);end(coverageC,targets={c:float(targetVol(c))for c in costs})
    except Exception:fail(coverageC);raise
if __name__=='__main__':run()