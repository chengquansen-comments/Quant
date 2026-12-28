"""JLC56-60. Source parity, coverage and immutable contract."""
from .z8_jlc_audit_r1 import *
from . import z8_jlc_audit_r1 as last7,z8_jlc_semi as sector7,z8_jlc_crypto as asset7
from . import z8_durable_run as durable,z8_jlc_ledger as base7
from functools import lru_cache
mother='JLC38'
refs=[*ctrl,mother]
def path8(tag):return R/('z8-jlv-'+tag+'_20261228')
support=path8('support')
cy=path8('coin')
sm=path8('semi')
rules8=account7|dict(base='JLR96正式基线，JLC38精简母版，另列JPL37与JYP06。目标18组28项，保留功能计数，不把内部重写当成盈利证据。',
  context='沿用JLR96所用日历、350系列上游与实际模拟成交，JLC38第三仓按当期核准本金分步，保留原月度正分、旧仓未平及80/95两道压力审批。同一笔资金只计一次。年度与前后段分别看，按较低Calmar排名。独立前瞻为零。')
def lock8(f,tag,m,detail,links):
    registry.identity();f.mkdir(exist_ok=True)
    p=read_json(last7.auditdir/'protocol.json')
    for loc in [engine.L,engine.X,SV/'inside',JM/'02-targets']:
        assert verify(loc)==p['data_visibility']['sources'][str(loc.relative_to(R))]
    p.update(strategy_id='Z8.JLV-'+tag,strategy_version='0.1.0',variants={k:version(k)for k in [*refs,*m]},baseline=registry.ID,controls={k:version(k)for k in refs},parameters=dict(models=m,events=old.blocks,windows=spans,details=detail,rules=rules8),scoring=account7['score'])
    p['data_visibility'].update(official96=digest(registry.RECORD),links8={a.name:verified(a)for a in sorted(set(links))},scripts8={a.name:digest(a)for a in Path(__file__).parent.glob('z8_jlv*.py')})
    freeze(f,p);print(f.name,flush=True)
def run():
    lock8(support,'support',{'JLC56-R':'母版覆盖与分歧核对'},dict(why='只用既有状态与三个原窗口，先检查投票分歧、切换与两侧支持。'),[last7.auditdir,last7.reportdir,D7,S7,C7,V7,P7,D5])
    stats=[]
    for c in cost:
        inv,r,sh=durable.signals(c)
        ds0=read_json(durable.signal.raw/'ledger.json')[c]['dates']
        j0=ds0.index(d34[0]);z=r[j0:j0+1300]
        assert ds0[j0:j0+1300]==d34[:-1] and z.shape==(1300,3)
        votes=(z>.5)+.5*(z==.5)
        x=last7.look(c,mother)
        eligible=x['book'][:,4]<=size*1e-10
        active=np.any(x['trace'][:,9:11]>1+1.e-8,axis=1)
        for ph,l,h in spans:
            for tag,flag in [('eligible',eligible),('enhanced',active),('disagree',np.ptp(votes,axis=1)>0),
                ('eligibleDisagree',eligible&(np.ptp(votes,axis=1)>0)),('allCrypto',votes.sum(1)==3),('allV',votes.sum(1)==0),
                ('short',z[:,0]>.5),('middle',z[:,1]>.5),('long',z[:,2]>.5)]:
                stats.append(dict(cost=c,phase=ph,signal=tag,**count(flag[l:h])))
        store(support/f'{c}.npz',dates=np.array(d34[:-1]),vote=z,eligible=eligible,active=active)
    rowsave(support,'support.csv',stats)
    finish(support,dict(orders=False,forward=0));print(verified(support))
if __name__=='__main__':
    try:run()
    except Exception as e:record_failure(support,e);raise

