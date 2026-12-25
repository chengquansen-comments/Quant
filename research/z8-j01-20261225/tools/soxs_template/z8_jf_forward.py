"""Non-trading J portfolio forward log. No receipt time override, no late catch-up."""
from .z8_jf_paper import *
from . import z8_jf_paper as sim
from .backtest_catalog import catalog_lock
import sys
PLAN=JF/'plan.json'
BOOK=JF/'receipts'
START=legacy.following(WARM)
def code():
    mods=[source,sim,jrun,du,du.guard,du.settled,du.parent,du.signal,jt,quotes,clock,clock.model,arc,pc,pc.rule,style0,style0.logic,style0.alloc,six,legacy,legacy.bridge,tape_source,gate]
    fs={Path(m.__file__)for m in mods}|{Path(__file__),Path(jrun.parent.__file__),Path(du.guard.original_goals.__code__.co_filename)}
    return {f.name:digest(f)for f in sorted(fs)}
def register():
    JF.mkdir(exist_ok=True);BOOK.mkdir(exist_ok=True)
    now=datetime.now(UTC)
    if PLAN.exists():
        p=read_json(PLAN)
        require(p['code']==code() and p['clock']==clock.CLOCK and p['paths']==paths and p['start']==START and p['costs']==du.u.COST,'frozen model changed')
        require(p['parents']=={f.name:digest(f/'results.json')for f in (root,home,arc.out,OUT)},'changed history')
        require(p['anchor']==digest(clock.HOME/(WARM+'.json')) and p['ticks']==digest(du.inputs.raw/'clock.json'),'anchor mismatch')
        return p
    require(sys.argv[-1]=='freeze' and now.timestamp()*1000<clock.times(START)[2],'must register before first decision')
    require(clock.review()['outputs']['main']['day']==WARM,'bad checkpoint')
    m=market_day(WARM);v=crypto(WARM);marks(WARM)
    p=dict(id='Z8.JF01@0.1.0',registered=now.isoformat(),start=START,warm=WARM,clock=clock.CLOCK,
        baseline=style,paths=paths,variants={k:k.split('@')[0]+'-F01@0.1.0'for k in paths},seed=SEED,costs=du.u.COST,
        anchor=digest(clock.HOME/(WARM+'.json')),ticks=digest(du.inputs.raw/'clock.json'),code=code(),
        parents={f.name:verified(f)for f in (root,home,arc.out,OUT)},signals=v,market=m,live=False,promotion=False,
        parameters=dict(cap=[0,.15,.15,.15],split=['none','vote','vote','equal'],inventory=[False,False,True,True],center=25,votes=[63,126,252],reference=du.Q,offset=jt.lead,config={k:jrun.cfg[k] for k in paths}),
        timing='纽约常规收盘和 UTC 20:00 加密截点均完成后登记，当日 UTC 24:00 前封存；小时线仅聚合已完成数据用于报价。只接连续共同交易日，缺日即停止，禁止回填。首日从现金开账，以预热末日波动投票，首日无损益。',
        settlement='原篮子第三仓按次日开盘代理，V7 依正式日净损益按前日份额×1.05及预算缩放，加密于北京时间08时依345报价，分钟量参与上限主1%压0.5%，含资金费与积压。报价按20时锚，价格与成交待下次对账。主压单边10/30基点。仅模拟，非实单或全合约成交。',
        test='主检验 J01 对195＋355。J10/J11分别对J01和195＋355。收益来源假设为第三仓未占用时调剂双核心风险。若依赖集中事件、同敞口不占优或库存保护丢掉收益，维持否定。按原规则不再寻优。每126个收益日复核，252日整段核查，1008个收益日结束。非重叠正倒排Calmar胜率均≥60%，预先固定126收益日贡献组及相邻同一行情合并敏感性；最大及前三正贡献≤30%和60%。PBO≤20%、DSR≥95%、邻域≥70%、双成本去最佳事件、一天延迟及匹配平均敞口后仍改善。累计历史失败保留。缺证不可晋级。',stop_returns=1008)
    write_frozen(PLAN,p)
    return p
def allowed(day,now,prev,plan):
    require(day==legacy.following(prev),'noncontiguous')
    dec=clock.times(day)[2]/1000
    require(legacy.ts(plan['registered']).timestamp()<dec<=now.timestamp() and now<legacy.cutoff(day),'late or incomplete')
def readlog(plan):
    arr=[];parent=digest(PLAN);prev=WARM
    for f in sorted(BOOK.glob('*.json')):
        r=read_json(f);day=r['day']
        require(f.stem==day and r['parent']==parent,'broken audit chain')
        allowed(day,legacy.ts(r['recorded']),prev,plan)
        require(digest(clock.HOME/(day+'.json'))==r['quotes']['receipt'],'changed source')
        for n,h in r['six']['hashes'].items():require(digest(JF/'public'/day/n)==h,'market source changed')
        require(set(r['paper'])==set(cost) and all(set(r['paper'][c])==set(paths) for c in cost),'missing accounts')
        parent=digest(f);prev=day;arr.append(r)
    return arr,parent,prev
def status(p,rows,prev,now):
    day=legacy.following(prev);n=max(0,len(rows)-1)
    result='complete' if n>=p['stop_returns'] else 'gap' if now>=legacy.cutoff(day) else 'waiting' if now.timestamp()*1000<clock.times(day)[2] else 'ready'
    out=dict(state=result,next_close=day,decisions=len(rows),returns=n,blocks126=n//126,blocks252=n//252,checkpoint=n>0 and n%126==0,plan=digest(PLAN))
    if rows:
        out['last']=prev
        out['equity']={c:[rows[-1]['paper'][c][k]['equity']for k in paths]for c in cost}
    return out
def capture(p,rows,parent,prev):
    now=datetime.now(UTC);s=status(p,rows,prev,now)
    require(s['state']!='gap','missed first unsealed observation, do not backfill')
    if s['state']!='ready':return s
    day=s['next_close'];allowed(day,now,prev,p)
    output=clock.review()['outputs']
    require(all(output[c]['day']==day for c in cost),'await current official checkpoint')
    prior,cur=[read_json(clock.HOME/(d+'.json'))['inputs']for d in (prev,day)]
    require(all(cur[c]['previous']==prev for c in cost),'wrong predecessor')
    cr=crypto(day);w={c:output[c]['target']for c in cost}
    for c in cost:
        for r in rows:
            np.testing.assert_allclose(cr[c][r['day']],r['weights'][c][:4],atol=1.e-10,rtol=0.)
    q=marks(day);market=market_day(day)
    row=dict(day=day,parent=parent,quotes=q,close=q['clock'][0],six=market,official=w,weights={c:cr[c][day]+w[c][4:]for c in cost},
        semi={c:cur[c]['sleeve_returns'][1]*prior[c]['share'][1]*1.05 for c in cost},bars=pack_interval(prev,day) if rows else None)
    row['paper']=paper(rows+[row],p['market'])
    now=datetime.now(UTC);allowed(day,now,prev,p)
    row['recorded']=now.isoformat()
    write_frozen(BOOK/(day+'.json'),row)
    past,h,last=readlog(p)
    return status(p,past,last,now)
def main():
    require(__debug__ and len(sys.argv)==2 and sys.argv[1] in ['freeze','capture','status','check'],'use freeze/capture/status/check with assertions enabled')
    p=register()
    with catalog_lock(JF):
        a,h,d=readlog(p)
        if sys.argv[1]=='check' and a:require(legacy.sha(paper(a,p['market']))==legacy.sha(a[-1]['paper']),'replay mismatch')
        v=capture(p,a,h,d) if sys.argv[1]=='capture' else status(p,a,d,datetime.now(UTC))
        print(json.dumps(v,ensure_ascii=False))
if __name__=='__main__':main()
