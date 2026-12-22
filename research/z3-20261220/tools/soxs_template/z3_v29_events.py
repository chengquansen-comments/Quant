"""Event-level reversions for extended time in force. Trades are simulated only."""
from .z3_v29_replay import *
EX=ROOT/'z3-v29-expiry-events_20261223'
def run():
    EX.mkdir(exist_ok=True)
    ds,p0=paths()
    gap={};jobs=[];end=ds.index(HYPE)
    keys=[variant(n) for n in [29,30,31,32,33,34]]
    for k in keys:
        dates=sorted({row[0] for c in COST for row in load0(k,c)['stats']['trace'] if row[3] and row[7]>.01})
        groups=[]
        for i in dates:
            if not groups or i-groups[-1][-1]>5 or groups[-1][0]<end<=i:groups.append([])
            groups[-1].append(i)
        gap[k]=dict(groups=groups)
        for j,g0 in enumerate(groups):
            for c in COST:jobs.append((k,c,'remove'+str(j),[(i,i+1,V18) for i in g0]))
    proto=read_json(ROOT18/'protocol.json')
    proto.update(strategy_id='z3-v29-expiry-events',scoring='针对续挂可能只靠个别成交的事后诊断。实际模拟在24小时后有增量成交的信号日按5个共同收盘内合为一组，跨HYPE分界拆开。重放时将这些日期全部改回V18，重新滚动库存和目标差。逐组按双成本平均现金贡献选最强一组和前三组。另单独撤销双成本平均延长成交持有至下轮08前净差最大和最小的信号日。')
    proto['data_visibility'].update(event_source=digest(Path(__file__)),protocol=digest(ROOT18/'protocol.json'))
    jm.write_frozen(EX/'protocol.json',proto)
    def cash(k,c,tag='fixed'):
        v=np.array(load0(k,c,tag)['path']['nav']);x0=SIZE*np.diff(v)/v[:-1]
        return np.array([x0.sum(),x0[:end].sum(),x0[end:].sum()])
    ledger={}
    with ProcessPoolExecutor(max_workers=5,initializer=init) as pool:
        run_batch(jobs,pool)
        more=[]
        for k,t in gap.items():
            t['effects']=eff=[{c:(cash(k,c)-cash(k,c,'remove'+str(j))).tolist() for c in COST} for j in range(len(t['groups']))]
            def score(j):return sum(eff[j][c][0] for c in COST)
            top=t['top']=sorted([j for j in range(len(eff)) if score(j)>1e-6],key=score,reverse=True)[:3]
            calendar={}
            for c in COST:
                for x0 in load0(k,c)['stats']['trace']:
                    if x0[7]>.01:calendar[x0[0]]=calendar.get(x0[0],0.)+x0[8]/2
            t['peak']=max(calendar,key=calendar.get);t['low']=min(calendar,key=calendar.get)
            for c in COST:
                for n in [1,3]:
                    more.append((k,c,'best'+str(n),[(i,i+1,V18) for j in top[:n] for i in t['groups'][j]]))
                for name in ('peak','low'):more.append((k,c,name,[(t[name],t[name]+1,V18)]))
        run_batch(more,pool)
    lines=['# 新增成交事件撤销 @0.1.0','','保留所有行情，只在指定信号轮回到 '+V18+' 的24小时规则，全部金额为相对V18的现金差 U。','','|版本|成本|组数|净差|撤最佳|撤前三|最大晚成交收益日|撤该日|最差日|撤该日|','|---|---|---|---|---|---|---|---|---|---|']
    for k,t in gap.items():
        for c in COST:
            t[c]=q0={}
            for tag in ('fixed','best1','best3','peak','low'):
                q0[tag]=(cash(k,c,tag)-cash(V18,c)).tolist()
                if tag!='fixed':ledger[k+'/'+c+'/'+tag]=load0(k,c,tag)['path']['nav']
            if t['top']:np.testing.assert_allclose(q0['best1'],np.array(q0['fixed'])-t['effects'][t['top'][0]][c],atol=1e-5)
            lines.append(f"|{k}|{c}|{len(t['groups'])}|{q0['fixed'][0]:+.2f}|{q0['best1'][0]:+.2f}|{q0['best3'][0]:+.2f}|{ds[t['peak']]}|{q0['peak'][0]:+.2f}|{ds[t['low']]}|{q0['low'][0]:+.2f}|")
    d.save(EX,proto,dict(results=gap),dict(dates=ds,paths=ledger),lines)
if __name__=='__main__':run()
