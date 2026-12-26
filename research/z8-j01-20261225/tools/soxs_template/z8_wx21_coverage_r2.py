"""WX21E. Invert the conditioning: could any prior notice have covered actual drawdown events?"""
from .z8_wx21_attribution import *
invalid21=dest21('coverage')
coverage21=dest21('coverage-r2')
def protocolE():
    p=read_json(audit21/'protocol.json')
    p.update(strategy_id='Z8.WX21E-coverage-r2',strategy_version='1.0.1',data_visibility=dict(source=verified(tape21),prior=verified(audit21),superseded=verified(invalid21),ledger=verified(ledger.out),script=digest(Path(__file__))),
       variants={'Z8.WX21E-'+q+'@1.0.1':q for q in ['crypto','semi','either','both','third','any']})
    p['parameters'].update(correction='首版边界检查发现有HYPE段第22期即索引1004被误当成预热期。纳入该日有效覆盖，所有窗口逐日按起点正向重建交叉核对。旧版只留审计，未改动标准。',scope='WX21D后反向验证。按J01连续组合净值高水位计算；净值回到前高才结束一轮。取每轮首次跌到5/10/15/20%的共同收盘，四档是嵌套观察不相加，另列样本最差5%共同单期收益。需有完整22期预警历史，起点分别为504和982后第22期，保留边界前的净值峰值。无跨阶段挪用信号。跨阶段事件可有不同档位的首次穿越，按首次越线日分段。',
        response='取所有可见首报，含不足未来22期或跨段的首报，因为当时都有预警资格。考察首次越线日之前第2至第22期内是否出现过预警，当日与前一日另列不能算有效。分开看首次越线时处在预警窗、最早预警在本轮下跌前或起点、中途才报、完全漏掉。覆盖只是潜在影响上限。先全收预警，不筛分数。比较所有日期覆盖比例、事件命中和尾损。双核心任一、同时处于两个预警观察窗、第三仓、三仓任一个分列。阈值沿用WX15。各阶段独立旋转整个覆盖序列10000次，时间内相关性存在，探索性检验。')
    return p
def drawdowns(nav,days):
    peak=0;events=[];now=None
    for i in range(1,len(nav)):
        if nav[i]>=nav[peak]-1.e-12:
            if now is not None:
                now['recovery']=i;events.append(now);now=None
            peak=i;continue
        draw=-np.expm1(nav[i]-nav[peak])
        if now is None:now=dict(peak=peak,trough=i,depth=draw,recovery=None,hits={})
        if draw>now['depth']:now.update(trough=i,depth=draw)
        for m in [5,10,15,20]:
            if draw>=m*.01:now['hits'].setdefault(m,i)
    if now:events.append(now)
    return events
def run():
    coverage21.mkdir(exist_ok=True);freeze(coverage21,protocolE());print('sealed',flush=True)
    Z=dict(np.load(tape21/'clock.npz'));ds=Z['dates'][:1301];sums=[];cross=[];records=[]
    scenarios=['crypto','semi','either','both','third','any']
    for c in cost:
        L=Z[c+'Power'];nav=L.sum(1);a=inputs(c)[1];np.testing.assert_allclose(np.log(a['nav']/a['nav'][0]),nav,atol=1.e-10)
        events=drawdowns(nav,ds)
        for n,e in enumerate(events):
            for m,t in e['hits'].items():
                p=e['peak'];v=e['trough'];end=e['recovery']
                records.append(dict(cost=c,episode=n,level=m,i=t,day=ds[t],peak=ds[p],trough=ds[v],recovered=ds[end]if end else None,
                 depth=e['depth'],draw=-np.expm1(nav[t]-nav[p]),crypto=L[t,0]-L[p,0],semi=L[t,1]-L[p,1],third=L[t,2]-L[p,2]))
        for k in ks:
            raw=np.zeros((len(ds),3),bool)
            for j,name in enumerate(names21[:3]):raw[notices21(side21(Z,name,k)[:len(ds)]),j]=True
            index=np.arange(len(ds));earliest=np.full(raw.shape,-1,int);late=np.zeros_like(raw)
            for t in range(22,len(ds)):
                if 983<=t<1004:continue
                part=raw[t-22:t-1]
                earliest[t]=np.where(part.any(0),t-22+part.argmax(0),-1);late[t]=raw[t-1:t+1].any(0)
            hits=earliest>=0
            for ph,l,h in ph21[:3]:
                seg=[np.arange(x+22,y+1)for u,x,y in ph21[1:3]if ph=='all'or u==ph]
                pool=np.concatenate(seg);rr=np.diff(nav,prepend=nav[0])
                audit=np.zeros_like(raw)
                for v,w in np.argwhere(raw):
                    audit[v+2:v+23,w]=True
                np.testing.assert_array_equal(audit[pool],hits[pool])
                rng=np.random.default_rng(260121)
                rot=[rng.integers(0,len(s),10000)for s in seg]
                for m in [5,10,15,20,'tail']:
                    if m=='tail':t=pool[np.argsort(rr[pool])[:int(np.ceil(.05*len(pool)))]]
                    else:t=np.array([e['hits'][m] for e in events if m in e['hits']and e['hits'][m]in pool],int)
                    for scope in scenarios:
                        both=scope=='both';legs=dict(crypto=[0],semi=[1],third=[2],either=[0,1],both=[0,1],any=[0,1,2])[scope]
                        mask=hits[:,legs].all(1)if both else hits[:,legs].any(1)
                        base=mask[pool].mean();yes=mask[t].sum();early=0;during=0;tooLate=0
                        if m!='tail':
                            for u in t:
                                event=next(e for e in events if e['hits'].get(m)==u)
                                p=event['peak'];seen=mask[u]
                                previous=earliest[u,legs];ok=previous[previous>=0]
                                signal=int((np.max if both else np.min)(ok))if seen else None
                                when='prior'if seen and signal<=p else 'inside'if seen else 'late'if (late[u,legs]|hits[u,legs]).all()and both or (not both and late[u,legs].any())else 'miss'
                                early+=when=='prior';during+=when=='inside';tooLate+=when=='late'
                                if ph=='all':cross.append(dict(cost=c,k=k,scope=scope,level=m,day=ds[u],when=when,notice=ds[signal]if seen else None,
                                    lead=u-signal if seen else None,atSignal=-np.expm1(nav[signal]-nav[p]) if seen and signal>p else None))
                        cnt=np.zeros(10000)
                        for s,r in zip(seg,rot):
                            pos=t[np.isin(t,s)]-s[0]
                            if len(pos):cnt+=mask[s[(pos[None,:]+r[:,None])%len(s)]].sum(1)
                        sums.append(dict(cost=c,phase=ph,k=k,scope=scope,level=m,days=len(pool),active=int(mask[pool].sum()),base=base,n=len(t),hits=yes,
                            share=ratio(yes,len(t)),prior=early,inside=during,late=tooLate,miss=len(t)-yes-tooLate if m!='tail'else None,
                            p=(1+np.sum(cnt>=yes))/10001 if len(t)else None))
    for n,v in [('coverage',sums),('crossings',cross),('drawdowns',records)]:rowsave(coverage21,n+'.csv',v)
    finish(coverage21,dict(rows=len(sums),forward=0));print(verified(coverage21))
if __name__=='__main__':run()
