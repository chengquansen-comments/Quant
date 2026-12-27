"""SV02. Exact V7 outer opening account, with frozen underlying sleeves and visible closes."""
from pathlib import Path
import sys,json,inspect,io
sys.setrecursionlimit(5000)
sys.path.insert(0,str(Path.cwd()))
from tools.soxs_template import z6_v7_machine as v,z2_robustness as gate
from tools.market.jm8_v11 import write_frozen
from tools.data_center.storage import atomic_write
import signal_sv as sig
import calculate as calc
from collections import defaultdict
import numpy as np
eng=v.eng;R=v.root.parent;HOME=Path(__file__).resolve().parent
out=R/'z8-sv02_20261227'
feat=R/'z8-wx20-opportunity_20261226'
market=R/'z8-third34-35_20261223'
first=R/'z8-sv01-r2_20261227'
old=v.s.OLD.parent/'etf_market_inputs.json'
B=eng.VERSION
def ident(s):return 'Z8.SV02-'+s+'@0.1.0'
P=ident('increment')
C=ident('matched')
F={B:('off',sig.BASE),P:('buy',sig.K),ident('all'):('full',sig.K),ident('half'):('half',sig.K)}
for t in ['new','stock','no-market','unit-beta','no-energy','repair','slow','short15','long30','watch3','watch7','step2','step3','SOXX','SMH']:
    F[ident(t)]=('buy',sig.ident(t))
near=[ident(t)for t in ['short15','long30','watch3','watch7','step2','step3']]
span=['2019-09-03','2021-10-06','2025-09-05','2026-12-10']
costs=['main','stress']

def prepare():
    upstream=v.read_json(v.root/'protocol.json')
    assert v.digest(v.Path(eng.__file__))==upstream['data_visibility']['engine']
    assert v.digest(v.s.OLD)==upstream['data_visibility']['original'] and v.digest(v.s.TAIL)==upstream['data_visibility']['tail']
    assert v.digest(old)==v.read_json(old.parent/'results.json')['artifacts_sha256'][old.name]
    for p in [v.root,market,feat]:
        res=v.read_json(p/'results.json')
        assert v.digest(p/'protocol.json')==res['protocol_sha256']
        for n,h in res['artifacts_sha256'].items():assert v.digest(p/n)==h
    src=[v.s.OLD,v.s.TAIL,old,market/'market.npz',feat/'features.npz',first/'protocol.json',HOME/'signal_sv.py',
         HOME/'calculate.py',Path(__file__),Path(eng.__file__),Path(eng.frequency.__file__),Path(eng.v5.v4.account.__file__)]
    terms=eng.v5.v4.PARAMETERS['costs']
    return dict(strategy_id='Z8.SV02',strategy_version='0.1.0',baseline=B,variants=F,controls=[B,C],capital=1,windows=span,
        costs={c:terms[c]for c in costs},
        data_visibility=dict(sources={str(p.name):v.digest(p) for p in src},book=v.digest(v.root/'results.json'),
            targets={c:v.digest(v.root/(c+'_targets.json'))for c in costs}),
        parameters=dict(primary=P,neighbors=near,family=list(F),events=v.read_json(first/'protocol.json')['parameters']['events'],
            support='只读原V7订单与已见SV01。在完整两尺与大盘价格期，原开盘增购与信号重合主压31/33日，2021年10月起26/28日。预期缩窄误伤但可能仍错失反弹。'),
        execution='原V7降频版本的四腿市场路径、存量、周首补差与既有成交原样。2017初始化，信号从2019-09-03起预热85个共同期。只用当日收盘，下一正常开盘按已有规则和上限计算可调整的净额。保留原2点免调带与170%上限。独立V7，不接入J01。原信号读取原V7影子收盘，不取新策略未来成交。',
        scoring='看过SV01后独立冻结，评估2021-10-06后净复利、风险与作用日，2019-09-03至该日单列。buy只在原拟增购时把折扣截于增量，half至多拦一半增量，full全部乘折扣。原版、单项、邻域、延一日、按独立13段与逐年撤回，业务规则不变。恒定对照只配平均收盘名义。双成本较低Calmar，PBO 6/8、DSR、126/252正反与时序，独立前瞻0。仅限研究。')
def source():
    original=v.read_json(v.s.OLD);recent=v.read_json(v.s.TAIL)['scenario']
    ds=[q['date']for q in original['main']['book']['ledger']+recent['main']['book'][1:]]
    begin=ds.index(span[0]);cut=ds.index(span[1]);prices=v.read_json(old)['etf']
    with np.load(feat/'features.npz') as z:
        assert ds[cut:]==z['dates'].tolist()
        px=z['px'][:,9:11]
    syms=['SOXX','SMH']
    prev=np.log(np.array([[prices[s][d][0] for s in syms]for d in ds[begin:cut]]))
    for i,d in enumerate(ds[cut:]):
        if d in prices['SOXX']:
            np.testing.assert_allclose(px[i],np.log([prices[s][d][0]for s in syms]),atol=1e-10)
    px=np.vstack((prev,px))
    with np.load(market/'market.npz')as z:
        assert z['days'][-len(px):].tolist()==ds[begin:] and z['assets'][-1]=='SPY'
        spy=np.log(z['cl'][-len(px):,-1])
    return ds,begin,cut,px,spy,original,recent
def modified(fn,src,changed,extra):
    token="        change, turnover, fee = _funded_order("
    assert changed.count(token)==1
    changed=changed.replace(token,"        multiple = decision(day,prior,multiple,carried,limit)\n"+token)
    return eng.local_variant(fn,src,changed,dict(extra,decision=decision))
# This hook lives only in a private copy of the historical outer sizing function.
def execute():
    profile=prepare()
    out.mkdir(exist_ok=True)
    def freeze(path,obj):
        if path.exists():assert v.read_json(path)==json.loads(json.dumps(obj))
        else:write_frozen(path,obj)
    freeze(out/'protocol.json',profile)
    print('SV02 frozen',v.digest(out/'protocol.json'),flush=True)
    ds,start,cut,px,spy,oldbooks,tails=source()
    planner=eng.frequency.with_globals(eng.frequency.outer_path,local_variant=modified)(eng.RULE)
    idx={d:i for i,d in enumerate(ds)}
    tab=defaultdict(list);arch=dict(ds=ds,prices=px,spy=spy)
    curves={};g=profile['parameters']['events'];paths={}
    for c in costs:
        b=oldbooks[c]['book']['ledger']+tails[c]['book'][1:]
        mk=oldbooks[c]['market']|tails[c]['market']
        assert [q['date']for q in b]==ds
        share=np.array([[mk[d]['close_signed_notional'][t]*q['units']/q['nav']for t in ('SOXS','SOXL','SPY')]for d,q in zip(ds,b)])
        plans=v.read_json(v.root/(c+'_targets.json'))
        terms=profile['costs'][c]
        scale={k:np.r_[np.ones(start),sig.policy(px,spy,share[start:],params[1])['mult']] for k,params in F.items()}
        arch[c+'_share']=share;arch[c+'_factors']=np.stack(list(scale.values()))
        def path(k,sc='normal',schedule=None,fixed=None):
            original=F.get(k,('flat',None))[0];changes=[]
            def adjust(day,prior,amount,held,limit):
                if prior is None:return amount
                t=idx[prior];chosen=(schedule or {}).get(t,k)
                mode=F[chosen][0] if fixed is None else 'flat'
                q=scale[chosen][max(0,t-int(sc=='delay'))] if fixed is None else fixed if t>=cut else 1.
                if mode=='off' or q==1.:return amount
                if mode=='buy':final=max(amount*q,min(held,amount))
                elif mode=='half':final=max(amount*q,amount-.5*max(0.,amount-held))
                else:final=amount*q
                assert final<=amount+1.e-12 and final>=0
                if mode in ('buy','half'):assert final>=min(held,amount)-1e-12
                if final<amount-1.e-12:changes.append((prior,day,amount,held,final))
                return final
            fn=eng.frequency.with_globals(planner,decision=adjust)
            a=fn(ds,mk,plans,trade_fee=terms['external_trade_fee'],borrow_rate=terms['external_borrow'],gross_cap=1.7,initial_equity=1.,base_seed=1.,previous_day=None)
            assert a['status']=='ok'
            if k==B:assert v.clean(a['ledger'])==b
            y=a['ledger'];nav=np.array([r['nav']for r in y]);gross=np.array([r['gross_close']for r in y])
            turnover=np.zeros(len(ds)-1)
            for event in a['events']:
                i=idx[event['date']]
                if i>0:turnover[i-1]+=event['gross_turnover']/nav[i-1]
            if k==B:curves[c,B,'normal']=nav
            ref=curves[c,B,'normal']
            paths[c,k,sc]=nav[cut:]
            ix=len(tab['index_open'])
            tab['index_open'].append(dict(i=ix,cost=c,key=k,case=sc,constant=fixed))
            arch[f'n{ix}']=nav[start:];arch[f'g{ix}']=gross[start:]
            if sc=='normal' and k in [P,B,ident('all')]:
                for prior,day,want,held,actual in changes:
                    i=idx[day]
                    tab['orders_open'].append(dict(cost=c,key=k,signal=prior,day=day,original=want,carried=held,adjusted=actual,
                        fee=y[i]['overlay_fee'],net=nav[i]/nav[i-1]-1,ref=ref[i]/ref[i-1]-1))
            for period,l,h in [('early',start,cut),('main',cut,len(ds)-1),('all',start,len(ds)-1)]:
                met=calc.performance(ds[l:h+1],nav[l:h+1],nav[l:h+1],ref[l:h+1],turnover[l:h])
                tab['outer'].append(dict(cost=c,key=k,case=sc,period=period,**met,gross=gross[l:h].mean(),
                   fee=sum(r['overlay_fee']/nav[i-1]for i,r in enumerate(y)if l<i<=h),
                   borrow=sum(r['borrow_cost']/nav[i-1]for i,r in enumerate(y)if l<i<=h),
                   altered=sum(l<idx[t[1]]<=h for t in changes)))
            return gross[cut:-1].mean()
        gross={k:path(k) for k in F}
        factor=min(1.,gross[P]/gross[B])
        for j in range(3):
            got=path(C,'match'+str(j),fixed=factor)
            if abs(gross[P]-got)<1e-4:break
            factor=min(1.,factor*gross[P]/got)
        path(P,'delay')
        for j,(l,h) in enumerate(g):path(P,'omit'+str(j),dict.fromkeys(range(cut+l,cut+h),B))
        for yr in sorted(set(t[:4] for t in ds[cut:-1])):
            path(P,'year'+yr,{i:B for i in range(cut,len(ds)-1) if ds[i][:4]==yr})
        print(c,'checked',len(paths),flush=True)
    dates=ds[cut:];names=list(F)
    matrices={c:np.stack([np.diff(np.log(paths[c,k,'normal']))for k in names],axis=1) for c in costs}
    M={c:np.expm1(x) for c,x in matrices.items()}
    for n in (6,8):
        obj=gate.audit.pbo(M,n,names);tab['tests_open'].append(dict(test='PBO',n=n,value=obj['pbo']))
    for c in costs:
        v0=paths[c,B,'normal'];v1=paths[c,P,'normal'];delta=np.log(v1/v0)
        q=gate.concentration({dates[a]:float(delta[b]-delta[a])for a,b in g})
        tab['tests_open'].append(dict(test='concentration',cost=c,**q))
        for size in [len(names),2808+len(names)]:
            q=gate.dsr(M[c],1,size)
            tab['tests_open'].append(dict(test='DSR',cost=c,n=size,**q))
        for w in (126,252):
            for side in ('head','tail'):
                q=gate.windows(dates,v1,v0,w,side=='tail')
                tab['tests_open'].append(dict(test='windows',cost=c,n=w,side=side,win=q['wins'],count=q['count'],gate=q['status']))
        for i,(a,b)in enumerate(g):
            tab['tests_open'].append(dict(test='omit',cost=c,n=i,value=paths[c,P,'omit'+str(i)][-1]/v0[-1]-1,
               effect=float(delta[b]-delta[a])))
    for length in (0,504):
        for i in range(631,len(dates)-1,126):
            a=max(126,i-1-length) if length else 126;b=min(len(dates)-1,i+126)
            score=lambda k:min(gate.engine.nav_stats(paths[c,k,'normal'][a:i],dates[a:i])['calmar']for c in costs)
            k=max(names,key=score)
            for c in costs:
                y=paths[c,k,'normal'];base=paths[c,B,'normal']
                tab['tests_open'].append(dict(test='walk_diagnostic',cost=c,n=length,start=dates[i],end=dates[b],key=k,
                     value=(y[b]/y[i])/(base[b]/base[i])-1))
    for name,items in tab.items():atomic_write(out/(name+'.csv'),calc.encode(items))
    buf=io.BytesIO();np.savez_compressed(buf,**arch);atomic_write(out/'exact.npz',buf.getvalue())
    freeze(out/'results.json',dict(strategy_id='Z8.SV02',strategy_version='0.1.0',protocol_sha256=v.digest(out/'protocol.json'),
        artifacts_sha256={p.name:v.digest(p)for p in out.iterdir()if p.suffix in ('.csv','.npz')},
        results=dict(runs=len(paths),independent_forward=0,actual_orders=False)))
    print('SV02 done',len(paths))
def decision(day,prior,amount,held,limit):return amount
if __name__=='__main__':
    try:execute()
    except Exception as e:
        if (out/'protocol.json').exists()and not (out/'failed_run.json').exists():
            write_frozen(out/'failed_run.json',dict(protocol_sha256=v.digest(out/'protocol.json'),error=str(e)[:250]))
        raise

