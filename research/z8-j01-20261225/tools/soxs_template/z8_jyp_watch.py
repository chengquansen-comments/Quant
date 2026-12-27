"""Independent input evidence for JYP01. Never read account positions or submit orders."""
from datetime import datetime,timezone
from pathlib import Path
import json,sys,hashlib
from .backtest_catalog import read_json,catalog_lock
from tools.market.jm8_v11 import write_frozen
from . import z8_jf_forward as source
from . import z8_j01_official as reg
root=source.JF.parent
folder=root/'z8-jyp-preregister_20261228'
work=root/'z8-jyp-combine_20261228'
plan=folder/'plan.json'
check=source.require
digest=source.digest
def config():
    s=read_json(work/'protocol.json')
    key=s['parameters']['primary']
    check(key=='JYP01'and s['variants'][key]=='Z8.JYP01@0.1.0','观察对象不一致')
    check(reg.pointer()==read_json(reg.ACTIVE)and digest(reg.RECORD)==reg.pointer()['sha256'],'登记变动')
    check(digest(source.PLAN)==read_json(reg.RECORD)['forward'],'上游协议变动')
    for files in ('inputs_code','overlay','scripts'):
        for name,h in s['data_visibility'][files].items():
            check(digest(Path(__file__).with_name(name))==h,'代码变动 '+name)
    return dict(id=s['variants'][key],baseline=reg.ID,reference=['Z8.JY33L@0.1.0','Z8.JY34-C@0.1.0'],status='RESEARCH_OBSERVATION_PREREGISTERED',
        strategy_protocol=digest(work/'protocol.json'),watcher=digest(Path(__file__)),source=digest(source.PLAN),clock=source.clock.CLOCK,
        qualified=False,orders_enabled=False,auto_promote=False,review_enabled=False,paper_enabled=False,seed=75000,
        first=source.START,max_returns=1008,checkpoints=[126,252,504,1008],
        primary=s['parameters']['family'][key],review='保留J01正式流程。独立观察预登记，只有可复核的同期决策、成交、资金费和库存才能进入策略净值。不得把JF01收益记在JYP01名下。观察源不取私有实仓。输入封存不代表已生成候选决策，当前无连续运行服务。',
        rule='只读上游已封存共同收盘数据。每个新交易日在纽约收盘与UTC20两者都完成至北京次日08时前留档，缺日即停。不得补填。JYP01历史模拟需扩展SV12、X109与实际库存的逐日输入，完成独立复算前不记验证期。后续单独建账，固定7.5万和双成本，同样开账、禁止事后换版。',
        gates=s['scoring'],protocol='z2-robustness@1.0.0')
def utc():return datetime.now(timezone.utc)
def act(mode):
    check(__debug__ and mode in ['register','status','capture'],'使用 register、status 或 capture')
    expected=config()
    if not plan.exists():
        check(mode=='register','预登记文件缺失')
        now=utc()
        check(now.timestamp()*1000<source.clock.times(source.START)[2],'本期不可追溯登记')
        write_frozen(plan,dict(registered=now.isoformat(),**expected))
    p=read_json(plan);started=source.legacy.ts(p.pop('registered'))
    check(p==expected and started.timestamp()*1000<source.clock.times(p['first'])[2],'预登记不一致')
    jf=source.register();rows,_,_=source.readlog(jf)
    dst=folder/'inputs'
    prev=source.WARM;head=digest(plan);n=0
    for f in sorted(dst.glob('*.json')):
        r=read_json(f);day=f.stem
        check(len(rows)>n and rows[n]['day']==day==r['day'] and r['parent']==head,'上游和本地日期或摘要链不符')
        check(digest(source.BOOK/f.name)==r['public_source'],'数据变动')
        source.allowed(day,source.legacy.ts(r['sealed']),prev,dict(registered=started.isoformat()))
        n+=1;prev=day;head=digest(f)
    day=source.legacy.following(prev)
    t=utc();cl,cut,decision=source.clock.times(day)
    state='complete'if n>=1009 else 'gap'if t>=source.legacy.cutoff(day)else 'waiting'if t.timestamp()*1000<decision else 'source_missing'if len(rows)<=n else 'ready'
    if mode=='capture' and state=='ready':
        check(rows[n]['day']==day,'上游非相邻日')
        dest=dst/(day+'.json');dst.mkdir(exist_ok=True)
        data=dict(day=day,parent=head,public_source=digest(source.BOOK/dest.name),close=cl,cut=cut,clock=decision,orders=False)
        now=utc()
        source.allowed(day,now,prev,dict(registered=started.isoformat()))
        write_frozen(dest,dict(sealed=now.isoformat(),**data))
        return act('status')
    return dict(candidate=p['id'],registration=p['status'],state=state,next=day,clock_ms=decision,inputs=n,candidate_decisions=0,qualified=False,returns=0,orders=False,pointer_unchanged=True)
if __name__=='__main__':
    folder.mkdir(exist_ok=True)
    with catalog_lock(folder):
        print(json.dumps(act(sys.argv[1]),ensure_ascii=False))

