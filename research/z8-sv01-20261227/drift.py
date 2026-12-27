"""SV03. A prospectively specified follow-up on V7's original 2pp maintenance band."""
import outer as o
from outer import v,eng,gate,R,HOME,B,costs,source,calc,np,io,defaultdict,write_frozen,atomic_write,json
out=R/'z8-sv03_20261227'
def ident(tag):return 'Z8.SV03-'+tag+'@0.1.0'
K=ident('drift')
params={B:('off',21,.01),K:('both',21,.01),ident('up'):('up',21,.01),ident('down'):('down',21,.01),
        ident('unconditional'):('always',21,.01),ident('short'):('both',16,.01),ident('long'):('both',26,.01),
        ident('near'):('both',21,.005),ident('far'):('both',21,.015)}
keys=list(params);neighbors=keys[-4:]
def trends(px,n):
    level=np.exp(px)
    ma=np.full_like(level,np.nan);ma[n-1:]=np.lib.stride_tricks.sliding_window_view(level,n,axis=0).mean(2)
    direction=np.where((level>ma).all(1),1,np.where((level<=ma).all(1),-1,0))
    count=0;prev=0;out=[]
    for x in direction:
        if x==0:count=0
        elif x==prev:count+=1
        else:count=1
        out.append(count*x);prev=x
    return np.asarray(out)

def run():
    out.mkdir(exist_ok=True)
    old=o.prepare()
    p=dict(old,strategy_id='Z8.SV03',variants=params,controls=[B],
       parameters=dict(primary=K,neighbors=neighbors,family=keys,events=old['parameters']['events'],
          premise='SV01和SV02已看。趋势持续时，未补的自然漂移可能损失参与；转弱时可先退高于目标的部分。若交易摩擦抵消毛利，或保护/恢复只由个别日期解释则否定。原样保留历史回放。',
          support='已核原拟跳过的开盘。21日均线双强、低于原目标1至2点主压23/22日各17段，0至1点23/23日；双弱反向超额5/5日且集中一年。16和26日双强各17段。首步0.5点，双弱首步仅0.25点。'),
       execution='V7独立外层。2017原初始化，2019-09-03起均线预热。每天收盘按两尺与各自21日均线形成资格。次开盘仅当目标至少1、原档未变、原开盘限制和2点免调仍准许保持、差至少1点，才执行已获准方向的小步归位。连续双强两日补最多0.5点、三日后1点；连续双弱两日减最多0.25点、三日后0.5点。不得越目标或原硬上限。仅动外层，不修改内层普通长腿的周首补差。always是机械归位对照，直接用相同首步。旧仓、借款、费用逐日重算。',
       scoring='主窗同SV02。双成本须同时改善原版Calmar与终值且回撤不升；全族PBO、DSR、窗口、邻域、年度和事件撤回、扩展与滚动真实切换、一个额外日级确认延迟。按相同平均收盘名义等比缩放净收益，事后归因。额外每笔外层调拨成本增加10bp。无新前瞻。')
    p['data_visibility'].update(earlier=v.digest(o.out/'results.json'),sv03=v.digest(HOME/'drift.py'))
    write_frozen(out/'protocol.json',p)
    print('SV03 frozen',v.digest(out/'protocol.json'),flush=True)
    ds,start,cut,px,spy,original,tails=source()
    dts=ds[cut:];loc={d:i for i,d in enumerate(ds)}
    scores={n:np.r_[np.zeros(start),trends(px,n)]for n in (16,21,26)}
    for n,z in scores.items():np.testing.assert_array_equal(z[start:start+1000],trends(px[:1000],n))
    planner=eng.frequency.with_globals(eng.frequency.outer_path,local_variant=o.modified)(eng.RULE)
    tab=defaultdict(list);aux=dict(ds=ds,px=px);paths={}
    high=p['parameters']['events']
    def replay(c,k,case='normal',schedule=None):
        b=original[c]['book']['ledger']+tails[c]['book'][1:]
        market=original[c]['market']|tails[c]['market']
        plans=v.read_json(v.root/(c+'_targets.json'))
        terms=p['costs'][c]
        changed=[]
        def resize(day,prior,amount,held,limit):
            if prior is None:return amount
            t=loc[prior];variant=(schedule or {}).get(t,k)
            mode,n,band=params[variant]
            wanted=plans[prior]
            if mode=='off' or t<start or wanted<1. or wanted!=plans.get(ds[t-1]) or held>limit or abs(held-amount)>1.e-12:return amount
            diff=min(wanted,limit)-held
            if abs(diff)<band or abs(diff)>=.02:return amount
            state=scores[n][t-int(case=='delay')]
            if state>=2 and diff>0 and mode in ('both','up'):step=.005 if state==2 else .01
            elif state<=-2 and diff<0 and mode in ('both','down'):step=.0025 if state==-2 else .005
            elif mode=='always':step=.005 if diff>0 else .0025
            else:return amount
            new=held+np.clip(diff,-step,step)
            assert min(held,wanted)-1e-10<=new<=min(limit,max(held,wanted))+1.e-10
            changed.append((t,held,wanted,new,state))
            return float(new)
        fn=eng.frequency.with_globals(planner,decision=resize)
        x=fn(ds,market,plans,trade_fee=terms['external_trade_fee']+.001*int(case=='extra'),borrow_rate=terms['external_borrow'],
              gross_cap=1.7,initial_equity=1.,base_seed=1.,previous_day=None)
        assert x['status']=='ok'
        ledger=x['ledger']
        if k==B and case=='normal':assert v.clean(ledger)==b
        nav=np.array([z['nav']for z in ledger]);gross=np.array([z['gross_close']for z in ledger])
        assert max(z['gross_post_open']for z in ledger)<=1.7000001
        turn=np.zeros(len(ds)-1)
        for event in x['events']:
            i=loc[event['date']]
            if i>0:turn[i-1]+=event['gross_turnover']/nav[i-1]
        paths[c,k,case]=(nav,gross)
        ix=len(tab['drift_index']);tab['drift_index'].append(dict(i=ix,cost=c,key=k,case=case))
        aux[f'n{ix}']=nav[start:];aux[f'g{ix}']=gross[start:]
        ref=paths[c,B,'extra'if case=='extra' else 'normal'][0]
        if case=='normal':
            for t,old,target,new,state in changed:
                tab['drift_actions'].append(dict(cost=c,key=k,signal=ds[t],day=ds[t+1],carried=old,target=target,new=new,streak=state,
                   fee=ledger[t+1]['overlay_fee']/nav[t],return1=nav[t+1]/nav[t]-1,base=ref[t+1]/ref[t]-1))
        for name,l,h in [('early',start,cut),('main',cut,len(ds)-1),('all',start,len(ds)-1)]:
            met=calc.performance(ds[l:h+1],nav[l:h+1],nav[l:h+1],ref[l:h+1],turn[l:h])
            tab['drift'].append(dict(cost=c,key=k,case=case,period=name,**met,gross=gross[l:h].mean(),
                  fee=sum(ledger[j]['overlay_fee']/nav[j-1] for j in range(l+1,h+1)),
                  borrow=sum(ledger[j]['borrow_cost']/nav[j-1] for j in range(l+1,h+1)),
                  adds=sum(l<=t<h and new>old for t,old,_,new,_ in changed),cuts=sum(l<=t<h and new<old for t,old,_,new,_ in changed)))
    def nav(c,k=K,tag='normal'):return paths[c,k,tag][0][cut:]
    def cmp(a,b,d=dts):
        x=gate.engine.nav_stats(a,d);y=gate.engine.nav_stats(b,d)
        return dict(relative=(a[-1]/a[0])/(b[-1]/b[0])-1,calmar_diff=x['calmar']-y['calmar'])
    for c in costs:
        for k in keys:replay(c,k)
        replay(c,K,'delay');replay(c,B,'extra');replay(c,K,'extra')
        for j,(l,h)in enumerate(high):replay(c,K,'omit'+str(j),dict.fromkeys(range(cut+l,cut+h),B))
        for yr in sorted(set(t[:4]for t in dts[:-1])):replay(c,K,'year'+yr,{j:B for j in range(cut,len(ds)-1)if ds[j][:4]==yr})
    M={c:np.stack([np.expm1(np.diff(np.log(nav(c,k))))for k in keys],1)for c in costs}
    for n in (6,8):tab['drift_tests'].append(dict(test='PBO',n=n,value=gate.audit.pbo(M,n,keys)['pbo']))
    for c in costs:
        d=np.log(nav(c)/nav(c,B));effect=[d[h]-d[l]for l,h in high]
        q=gate.concentration({dts[l]:float(e) for (l,h),e in zip(high,effect)})
        tab['drift_tests'].append(dict(test='concentration',cost=c,**q))
        for other in costs:
            x=np.log(nav(other)/nav(other,B));seq=[x[h]-x[l]for l,h in high]
            best=sorted([i for i,e in enumerate(seq)if e>0],key=lambda i:-seq[i])[:3]
            replay(c,K,'remove3_'+other,{t:B for i in best for t in range(cut+high[i][0],cut+high[i][1])})
        for count in [len(keys),2808+len(keys)]:
            tab['drift_tests'].append(dict(test='DSR',cost=c,n=count,**gate.dsr(M[c],1,count)))
        for n in (126,252):
            for tail in (False,True):
                w=gate.windows(dts,nav(c),nav(c,B),n,tail)
                tab['drift_tests'].append(dict(test='windows',cost=c,n=n,tail=tail,win=w['wins'],count=w['count'],status=w['status']))
        gross=np.array([paths[c,k,'normal'][1][cut:-1].mean()for k in (K,B)])
        match=[np.r_[1.,np.cumprod(1+np.expm1(np.diff(np.log(nav(c,k))))*min(gross)/g)]for k,g in zip((K,B),gross)]
        tab['drift_tests'].append(dict(test='matched',cost=c,**cmp(*match)))
    for length in (0,504):
        route=dict.fromkeys(range(cut+631),B)
        for i in range(631,len(dts)-1,126):
            a=max(126,i-1-length)if length else 126;b=min(len(dts)-1,i+126)
            score=lambda k:min(gate.engine.nav_stats(nav(c,k)[a:i],dts[a:i])['calmar'] for c in costs)
            k=max(keys,key=score)
            route.update(dict.fromkeys(range(cut+i,cut+b),k))
            tab['drift_tests'].append(dict(test='selection',n=length,start=dts[i],end=dts[b],key=k))
        for c in costs:
            case='walk'+str(length);replay(c,K,case,route)
            tab['drift_tests'].append(dict(test='walk',cost=c,n=length,**cmp(nav(c,K,case)[631:],nav(c,B)[631:],dts[631:])))
    for name,rr in tab.items():atomic_write(out/(name+'.csv'),calc.encode(rr))
    buf=io.BytesIO();np.savez_compressed(buf,**aux);atomic_write(out/'drift.npz',buf.getvalue())
    write_frozen(out/'results.json',dict(strategy_id='Z8.SV03',strategy_version='0.1.0',protocol_sha256=v.digest(out/'protocol.json'),
        artifacts_sha256={p.name:v.digest(p)for p in out.iterdir()if p.suffix in ('.csv','.npz')},results=dict(paths=len(paths),forward=0,orders=False)))
    print('SV03 done',len(paths))
if __name__=='__main__':
    try:run()
    except Exception as e:
        if (out/'protocol.json').exists()and not(out/'failed_run.json').exists():
            write_frozen(out/'failed_run.json',dict(protocol_sha256=v.digest(out/'protocol.json'),error=str(e)[:300]))
        raise

