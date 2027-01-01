"""MS221-224. Symmetric integration on the two historical mothers."""
from .z8_mua_fit import *
from . import z8_mua_fit as ua,z8_mtv_fit_r1 as wf,z8_mtz_fit as lateZ,z8_mtt_fit as dcore,z8_jms108_design as hist,z8_jms108_model as btcModel
from . import z8_muc_fit_r2 as priorC
home=R/'z8-ms221-224-fusion_20270101';cat=R.parent/'backtest_catalog'/home.name
planC,coverageC,*rest=[home/q for q in ['00-plan','00-coverage','01-combine','02-allocate','03-permit','04-lean','05-match','06-pressure','07-metrics','08-checks','09-family','10-audit','11-delay','12-attribution']]
stages=rest[:4];fitC,pressC,metricsC,testsC,familyC,auditC,lagC,attrC=rest[4:]
D='D06';J='R010';W='195WF';L='210L'
anchors=[B,D,W,J,L];groups=[['221B','221M'],['222T','222P'],['223G','223C'],['224L','224S']];variants=sum(groups,[]);subjects=anchors+variants
labels={'221B':'只用188D订单缓冲','221M':'同腿两申请各半','222T':'195WF总额按188D构成','222P':'188D防守底额与盈利扩张','223G':'只约束弱势腿新增','223C':'仅在趋势共识时扩张','224L':'共识单状态','224S':'单状态加提交缓冲'}
parent=lambda k: k if k in anchors else W
ids={B:ua.ids[B],D:dcore.ids[D],J:dcore.ids[J],W:wf.ids[W],L:lateZ.ids[L]}|{k:'Z8.MS'+k+'@0.1.0'for k in variants}
extra={k+'-'+x:'Z8.MS224-'+k+'-'+x+'@0.1.0'for k in subjects for x in ['risk','low','high','expand','roll','remove1-main','remove3-main','remove1-stress','remove3-stress','reserve','off']}
modes=['raw','risk'];limit200=2.;alarm=1.
host={B:ua,D:dcore,J:dcore,W:wf,L:lateZ}
def folder(k):return host[k].folder(k)if k in anchors and k not in [D,J]else dcore.raw if k in [D,J]else stages[int(k[:3])-221]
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
    code={f.name:digest(f)for t in ('z8_mud_*.py','z8_muc_*.py','z8_mub_*.py','z8_mua_*.py','z8_mtz_*.py','z8_mty_*.py','z8_mtx_*.py','z8_mtw_base.py','z8_mtv_*.py','z8_hype_floor.py','z8_mtu_*.py','z8_mtt_*.py','z8_jms117_*.py','z8_jms112_*.py','z8_mts_*.py','z8_jms108_*.py','z8_jms111x_book.py','z2_robustness.py')for f in Path(__file__).parent.glob(t)}
    z.freeze(p,dict(strategy_id='Z8.MS224-'+p.name,strategy_version='0.1.0',variants=ids|extra,baseline=ids[B],capital=S,costs={'main':.001,'stress':.003},windows={q:[dates[i],dates[l],l-i]for q,(i,l)in phases.items()},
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
    from . import z8_ms185em_official as formal
    assert formal.identity()['strategy']==read(Path('runbooks/official-portfolio-review.json'))['strategy']==ids[B]
    old=ua.home/'state-risk200.json';assert read(old)['ceiling']==2.
    deps=[dcore.raw,lateZ.lean,wf.metal,wf.coverage,hist.U,hist.K,hist.D,ua.home/'20b-review200']
    for q in deps:verify(q)
    freeze(coverageC,deps,dict(protocol='主排名原倍率年化与回撤。核对已有BTC轮换、共同收盘可观测性和日线趋势覆盖，不按后段调阈值。信号取20、63日方向，63及252日下行波动对比，沿用原独立BTC研究压力限制。',policy=digest(old)))
    try:
        rows=[];tape,floors,assets,opens,endday=j.inputs()
        prices={d[0]:d[2]for d in tape};ts=sorted(prices)
        assert all(d in ts for d in j.context('main')[2][cut:])
        signals=btcModel.signals(tape,floors,assets,opens,endday)
        for c in costs:
            old0,cap,ds=j.context(c)
            observed=ds[cut:]
            qq=[];px=[]
            for t,d in enumerate(observed):
                assert d<=dates[cut+t]
                i=ts.index(d);sequence=ts[i-252:i+1]
                assert len(sequence)==253 and (np.datetime64(d)-np.datetime64(sequence[0])).astype(int)==252
                p=np.array([prices[q]for q in sequence]);r=np.diff(np.log(p))
                f=signals[d];down=lambda n:np.sqrt(np.mean(np.minimum(0.,r[-n:])**2))
                qq.append([p[-1],np.log(p[-1]/p[-21]),np.log(p[-1]/p[-64]),down(63),down(252),f['shock'],float(f['blocked']),float(f['bull']),cap[t+cut],old0[t+cut,0]])
                px.append(p[-1])
            x=np.array(qq,dtype=float);base=old0[cut:];np.testing.assert_array_equal(j.intent(c,D)[cut:,0],base[:,0])
            assert np.all((x[:,8]>0)|(base[:,0]==0))
            for title,flag in [('native',x[:,9]>0.),('short',x[:,1]>0),('trend',x[:,2]>0.),('confirm',(x[:,2]>0.)&(x[:,1]>0.)),('cool',x[:,3]>x[:,4]),('hard',x[:,6]>0.),('shock',x[:,5]>1.25),('empty',base.sum(1)==0.),('spare',base.sum(1)<x[:,8])]:
                for side in (0,1):
                    ix=np.flatnonzero(flag[:-1]==bool(side))
                    rows.append(dict(cost=c,tag=title,side=side,days=len(ix),clusters=int(len(ix)>0)+sum(np.diff(ix)>21),runs=int(len(ix)>0)+sum(np.diff(ix)>1),train=sum(ix<813),pre=sum(ix<982),post=sum(ix>=982)))
            z.store(coverageC/(c+'.npz'),panel=x,ds=np.array(observed),request=base)
        csvout(coverageC,'support',rows)
        end(coverageC,targets={c:float(targetVol(c))for c in costs})
    except Exception:fail(coverageC);raise
if __name__=='__main__':run()
def run():
    if sealed(coverageC):return
    from . import z8_ms185em_official as formal
    assert formal.identity()['strategy']==read(Path('runbooks/official-portfolio-review.json'))['strategy']==ids[B]
    src=priorC.cat/'MS220.binding.json'
    assert digest(src)=='9f0523c19a2e31765f16b9851d714e3c9750d55c4b84ee002331bfcd8d35e7d6'
    q=read(src)
    for key,h in q['seals'].items():assert verify(priorC.home/key)==h
    for key,p in [('state',priorC.home/'state.json'),('report',priorC.home/'report.md'),('html',priorC.cat/'MS220.html')]:assert q[key]==digest(p)
    assert read(ua.home/'state-risk200.json')['ceiling']==limit200
    srcs=[dcore.raw,wf.metal,wf.coverage,lateZ.lean,priorC.fitC,priorC.familyC,priorC.pressC,priorC.attrC,ua.home/'20b-review200']
    for d0 in srcs:verify(d0)
    freeze(coverageC,srcs,dict(scope='同一时刻逐币检查两种申请、盈利增强及风险释放覆盖。按原时钟复用当前可见截面，首109期仅沿用正式代理。无收益选点。'))
    try:
        rows=[]
        for c in costs:
            base0=j.intent(c,B);d0=j.intent(c,D)
            assert np.array_equal(base0[:,0],d0[:,0])
            q0=base0[cut:-1,1:]
            d=d0[cut:-1,1:]
            assert np.array_equal(q0>1.e-10,d>1.e-10)
            w0=raw(c,W)['formation']
            np.testing.assert_allclose(w0[:,:,0],q0*1.075,atol=1.e-12)
            w=w0[:,:,1]/1.075
            prev=wf.features(c)
            assert not np.any(prev['admitted'][:982,2])
            allowed=(q0>1.e-10)
            for tag,mask in [('lower',d<q0-1.e-10),('higher',d>q0+1.e-10),('profit',w>q0+1.e-10),('both',(w>q0+1.e-10)&(d>q0+1.e-10)),('conflict',(w>q0+1.e-10)&(d<q0-1.e-10)),('weak',(w<q0-1.e-10)&(d<q0-1.e-10))]:
                for side in (0,1):
                    on=allowed&(mask==bool(side));idx=np.where(on.any(1))[0]
                    rows.append(dict(cost=c,condition=tag,side=side,legs=on.sum(),n=len(idx),tr=sum(idx<813),pre=sum(idx<982),post=sum(idx>=982),clusters=int(len(idx)>0)+sum(np.diff(idx)>21)))
            z.store(coverageC/(c+'.npz'),base=base0,demand=d0,panel=prev['panel'],ok=prev['admitted'])
        csvout(coverageC,'support',rows);end(coverageC,targets={c:float(targetVol(c))for c in costs})
    except Exception:fail(coverageC);raise
if __name__=='__main__':run()