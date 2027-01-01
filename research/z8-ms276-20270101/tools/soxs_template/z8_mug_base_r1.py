"""MS233-236. Symmetric integration on the two historical mothers."""
from .z8_mua_fit import *
from . import z8_mua_fit as ua,z8_mtv_fit_r1 as wf,z8_mtz_fit as lateZ,z8_mtt_fit as dcore,z8_jms108_design as hist,z8_jms108_model as btcModel
from . import z8_muf_fit_r1 as priorC,z8_muc_fit_r2 as oldC,z8_mud_model as original
home=R/'z8-ms233-236-blend_20270101';cat=R.parent/'backtest_catalog'/home.name
planC,coverageC,*rest=[home/q for q in ['00-plan','00b-input','01-reserve','02-center','03-joint','04-lean','05-match','06-pressure','07-metrics','08-checks','09-family','10-audit','11-delay','12-attribution']]
stages=rest[:4];fitC,pressC,metricsC,testsC,familyC,auditC,lagC,attrC=rest[4:]
D='D06';J='R010';W='195WF';L='210L'
T='213A';G='231J'
anchors=[B,T,G]
groups=[['233P'],['234A'],['235C','235J'],['236L']]
variants=sum(groups,[]);subjects=anchors+variants
labels=dict(zip(variants,['仅预留半导体风险','仅滚动抵扣','收盘联合','收盘联合与订单复核','只约束既有增强']))
parent=lambda k:k if k in anchors else G
ids={k:(ua.ids[k] if k==T else priorC.ids[k])for k in anchors}|{k:'Z8.MS'+k+'@0.1.0'for k in variants}
extra={k+'-'+x:'Z8.MS236-'+k+'-'+x+'@0.1.0'for k in subjects for x in ['risk','low','high','expand','roll','remove1-main','remove3-main','remove1-stress','remove3-stress','reserve','off']}
modes=['raw','risk'];limit200=2.;alarm=1.
host={k:priorC for k in anchors}
def folder(k):return ua.fire if k==T else priorC.folder(k)if k in anchors else stages[int(k[:3])-233]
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
    code={f.name:digest(f)for t in ('z8_mug_*.py','z8_muf_*.py','z8_mue_*.py','z8_mts_core.py','z8_mts_model.py','z8_mud_*.py','z8_muc_*.py','z8_mub_*.py','z8_mua_*.py','z8_mtz_*.py','z8_mty_*.py','z8_mtx_*.py','z8_mtw_base.py','z8_mtv_*.py','z8_hype_floor.py','z8_mtu_*.py','z8_mtt_*.py','z8_jms117_*.py','z8_jms112_*.py','z8_mts_*.py','z8_jms108_*.py','z8_jms111x_book.py','z2_robustness.py','z8_msy_math.py','z8_msz_capital.py')for f in Path(__file__).parent.glob(t)}
    z.freeze(p,dict(strategy_id='Z8.MS236-'+p.name,strategy_version='0.1.0',variants=ids|extra,baseline=ids[B],capital=S,costs={'main':.001,'stress':.003},windows={q:[dates[i],dates[l],l-i]for q,(i,l)in phases.items()},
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
    assert ids[B]==read(Path('runbooks/official-portfolio-review.json'))['strategy']
    for v,k0,h0 in [(priorC,'MS232','6ef17557937ffbea2bae4dfb1b01e07066010ed413cccff657df63efa1901a43'),(ua,'MS214','47eb56bd1dce0653476e656710ba7beeffae0aba208579f29784130a4b579a6a')]:
        src=v.cat/(k0+'.binding.json')
        assert digest(src)==h0
        q=read(src)
        for key,h in q['seals'].items():assert verify(v.home/key)==h
        for key,p in [('state',v.home/'state.json'),('report',v.home/'report.md'),('html',v.cat/(k0+'.html'))]:assert q[key]==digest(p)
    refs=[ua.coverage,ua.metrics,ua.stress,priorC.coverageC,priorC.fitC,priorC.home/'09b-family',priorC.pressC,priorC.attrC,*[folder(k) for k in anchors]]
    freeze(coverageC,refs,dict(first=digest(home/'00-input/failed_run.json'),note='首次检查把短市可见加密日期当成纽约日期。按冻结行情逐日核对实际时差，早收盘沿用上一可见加密日，不挪动收盘。未运行候选。',scope='复核MS231J与MS213A输入及开发覆盖。两版篮子必须逐期相等，原先的原申请加权方向票仅使用过去最多63期。'))
    try:
        rows=[]
        for c in costs:
            x=raw(c,G);y=raw(c,T);f=priorC.inputsD(c);u=ua.features(c)
            import datetime as dt
            assert np.array_equal(u['ok'],f['ok'])
            short=set('2021-11-26 2022-11-25 2023-07-03 2023-11-24 2024-07-03 2024-11-29 2024-12-24 2025-07-03 2025-11-28 2025-12-24 2026-11-27'.split())
            assert list(u['ds'])==[(dt.date.fromisoformat(s)-dt.timedelta(days=int(s in short))).isoformat()for s in dates[cut:-1]]
            vote=np.array([np.sign(v).mean(1)[ok].mean()if ok.any()else 0. for v,ok in zip(u['eff'],u['ok'])])
            np.testing.assert_allclose(vote,u['vote'],atol=1.e-12)
            weights=f['base'][cut:-1,1:].sum(1)
            mean=np.array([sum((weights*vote)[max(0,i-63):i])/max(sum(weights[max(0,i-63):i]),1.e-12)for i in range(1300)])
            np.testing.assert_allclose(mean,y['reviewA'][:,6],atol=1.e-10)
            plus=x['mixture'][:,:,4].sum(1)>weights*1.075+1.e-10
            active=weights>1.e-10;rs=vote-mean;price=y['reviewA'][:,2]
            for tag,mask in [('positive',rs>0.),('negative',rs<0.),('expand',plus),('cool',plus&(rs<0.)),('warm',plus&(rs>0.)),('capacity',price<.85),('blocked',price>=.85),('heavy',(price>.75)&(price<.95)),('sector',np.abs(y['reviewA'][:,-3:]).sum(1)>1.e-9)]:
                for side in (0,1):
                    ix=np.flatnonzero(active&(mask==bool(side)))
                    rows.append(dict(cost=c,condition=tag,side=side,n=len(ix),tr=sum(ix<813),pre=sum(ix<982),post=sum(ix>=982),clusters=int(len(ix)>0)+sum(np.diff(ix)>21)))
            z.store(coverageC/(c+'.npz'),**f,observed=u['ds'],vote=vote,mean=mean,eff=u['eff'])
        csvout(coverageC,'support',rows);end(coverageC,targets={c:float(targetVol(c))for c in costs})
    except Exception:fail(coverageC);raise
if __name__=='__main__':run()