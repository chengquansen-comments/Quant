"""MS270-272. Reduction and equivalence on MS254C."""
from .z8_mua_fit import *
from . import z8_mua_fit as ua,z8_mtv_fit_r1 as wf,z8_mtz_fit as lateZ,z8_mtt_fit as dcore,z8_jms108_design as hist,z8_jms108_model as btcModel
from . import z8_mum_fit as priorC,z8_muc_fit_r2 as oldC,z8_mud_model as original
home=R/'z8-ms270-272-lean_20270101';cat=R.parent/'backtest_catalog'/home.name
planC,coverageC,*rest=[home/q for q in ['00-plan','00-input','01-credit','02-guard','03-collapse','05-match','06-pressure','07-metrics','08-checks','09-family','10-audit','11-delay','12-attribution']]
stages=rest[:3];fitC,pressC,metricsC,testsC,familyC,auditC,lagC,attrC=rest[3:]
D='D06';J='R010';W='195WF';L='210L'
G='254C';E='270E';L2='271L';C='272C';W3='272W';J3='272J'
anchors=[B,G]
groups=[[E],[L2],[C,W3,J3]]
variants=sum(groups,[]);subjects=anchors+variants
labels=dict(zip(variants,['统一传导计算','压缩加密许可','仅保留当期快慢线确认','第三仓只停加','两项联合精简']))
parent=lambda k:{E:G,L2:E,C:L2,W3:L2,J3:L2}.get(k,k)
ids={k:priorC.ids[k]for k in anchors}|{k:'Z8.MS'+k+'@0.1.0'for k in variants}
extra={k+'-'+x:'Z8.MS272-'+k+'-'+x+'@0.1.0'for k in subjects for x in ['risk','low','high','expand','roll','remove1-main','remove3-main','remove1-stress','remove3-stress','off']}
modes=['raw','risk'];limit200=2.;alarm=1.
host={k:priorC for k in anchors}
def folder(k):return priorC.folder(k)if k in anchors else stages[int(k[:3])-270]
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
    code={f.name:digest(f)for t in ('z8_mup_*.py','z8_muo_*.py','z8_mun_*.py','z8_mum_*.py','z8_mul_*.py','z8_muk_*.py','z8_muj_*.py','z8_mui_*.py','z8_mtf_proof.py','z8_mtq_model.py','z8_jx43_guard.py','z8_jx124_engine.py','z8_muh_*.py','z8_mug_*.py','z8_cw08_stock_r2.py','z8_mtf_model.py','z8_mtf_run.py','z8_muf_*.py','z8_mue_*.py','z8_mts_core.py','z8_mts_model.py','z8_mud_*.py','z8_muc_*.py','z8_mub_*.py','z8_mua_*.py','z8_mtz_*.py','z8_mty_*.py','z8_mtx_*.py','z8_mtw_base.py','z8_mtv_*.py','z8_hype_floor.py','z8_mtu_*.py','z8_mtt_*.py','z8_jms117_*.py','z8_jms112_*.py','z8_mts_*.py','z8_jms108_*.py','z8_jms111x_book.py','z2_robustness.py','z8_msy_math.py','z8_msz_capital.py')for f in Path(__file__).parent.glob(t)}
    z.freeze(p,dict(strategy_id='Z8.MS272-'+p.name,strategy_version='0.1.0',variants=ids|extra,baseline=ids[B],capital=S,costs={'main':.001,'stress':.003},windows={q:[dates[i],dates[l],l-i]for q,(i,l)in phases.items()},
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


from . import z8_muo_fit as lastRun,z8_mul_book as original,z8_muj_book as alt,z8_mug_book as core
def run():
    if sealed(coverageC):return
    assert read(Path('runbooks/official-portfolio-review.json'))['strategy']==ids[B]
    checks=[]
    for run,number in [(original,'256'),(priorC,'260'),(lastRun,'269')]:
        binding=read(run.cat/('MS'+number+'.binding.json'))
        for tag,h in binding['seals'].items():assert verify(run.home/tag)==h
        for tag,f in [('report',run.home/'report.md'),('html',run.cat/('MS'+number+'.html')),('state',run.home/'state.json')]:assert digest(f)==binding[tag]
        checks.append(binding['report'])
    freeze(coverageC,[priorC.fitC,lastRun.familyC,lastRun.pressC,original.planC,folder(G)],dict(goal='以MS254C为唯一精简母版。核对五日传导、加密减仓单步和第三仓回收实际覆盖。只看母版分布，不计算新版本收益。',reports=checks))
    try:
        out=[]
        for md in modes:
            for c in costs:
                x=priorC.book(c,G,md);p=x['permits'];f=p[:,:,4];mid=p[:,:,5];last=p[:,:,6]
                eligible=x['preProtect'][:,1:4]<=x['stockTest'][:,:,4]
                full=p[:,:,3]*eligible*(f<0.)
                desired=full*.5*((mid<0).astype(float)+(last<0.))
                q=x['priority'];lend=x['transfer'][:,9]>1e-10
                masks={'sale':p[:,:,11].sum(1)>1.e-10,'extraBuy':p[:,:,10].sum(1)>1.e-10,'over2':desired.sum(1)>.02,'over2half':desired.sum(1)>.025,'over3':desired.sum(1)>.03,'unequalConfirm':np.max(abs(desired-full*(mid<0)),1)>1e-10,'stop':q[:,7]>1e-10,'recall':q[:,8]>1e-10,'second':q[:,7]+q[:,8]>.025+1e-10,'lend':lend}
                for key,cond in masks.items():
                    for side in [1,0]:
                        ix=np.flatnonzero(cond==side)
                        out.append(dict(key=key,cost=c,mode=md,side=side,n=len(ix),train=sum(ix<813),dual=sum(ix<982),post=sum(ix>=982),episodes=int(len(ix)>0)+sum(np.diff(ix)>21),maxDirect=desired.sum(1).max()))
        csvout(coverageC,'support',out);end(coverageC,targets={c:float(targetVol(c))for c in costs})
    except Exception:fail(coverageC);raise
if __name__=='__main__':run()
