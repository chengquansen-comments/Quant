"""Outside the crypto signal: observe the same frozen V7 and satellite execution tape in the 94-period native intersection."""
from .z8_wx11_reserve import *
from . import z8_j31_verify as verifier
short=R/'z8-wx12-native-exits_20261226'
def venue(c,log):
    src=inspect.getsource(nt.exec_fn)
    def change(a,b):
        nonlocal src
        assert src.count(a)==1,a
        src=src.replace(a,b)
    change('        confirmed=0.', '        confirmed=0.;sold_journal={j:[]for j in sell}')
    change('                    pos[j]-=amt;', '                    sold_journal[j].append((b,amt,px));pos[j]-=amt;')
    change('        filled=abs(pos-qty)@opening;', '''        for j in sell:
            events=sold_journal[j]
            complete=abs(pos[j]-target[j])<.5*steps[j]
            at=(events[-1][0]+1)*5 if events and complete else None
            elapsed=(tape[2][i][2]-tape[2][i][0]+at)/60 if at is not None else None
            pending=max(0.,pos[j]-target[j])
            result=sum(amt*(px*(1.-fee)-start[j])for b,amt,px in events)+pending*(end[j]-start[j])
            log.append(dict(sleeve='third',i=i,signal=dates[i],asset=assets[j],kind='clear'if target[j]==0 else 'cut',
                value=-changed[j]*start[j],done=int(complete),filled=sum(amt*start[j]for b,amt,px in events),hours=elapsed,
                active=at/60 if at is not None else None,cash=result,adverse=None))
        filled=abs(pos-qty)@opening;''')
    env=dict(vars(nt),log=log)
    exec(src,env);fn,fees=env['exec_fn']('liquid');fees[0]=nt.ctx[c].fee
    return fn
def run():
    short.mkdir(exist_ok=True)
    p=read_json(native/'protocol.json')
    p.update(strategy_id='Z8.WX12-native-exits',data_visibility=dict(parent=verified(native),script=digest(Path(__file__)),venue=digest(Path(nt.__file__))))
    p['parameters'].update(rule='补充归因。原生94期固定7.5万。分笔按单次请求，只把本窗口全部完成者计入时间分位。V7按分钟盯市且计资金费；第三仓首个常规开盘后按5分钟段末确认，从估值到退出计等待。第三仓仅有成交代理，价格差扣费、剩余按收盘估值、此处不分摊资金费，不伪造盘中最大浮亏。不可与全期跨日批次相加。')
    freeze(short,p)
    verifier.prepare_native()
    rr=[];stats=[];vref=data(native,'compare')
    for c,k in product(cost,refs+['D90','P90']):
        journal=[]
        fn=venue(c,journal)
        a,t=execute(c,k,native=(nt.sl,nt.dates,nt.tape,nt.ctx[c],fn,size))
        check=next(q for q in vref if q['group']=='fixed'and q['cost']==c and q['key']==k)
        np.testing.assert_allclose(float(check['total']),a['nav'][-1]/size-1,atol=1.e-10)
        tape,funding,terms,tick,lot=nt.tape[:5];fee=nt.ctx[c].fee
        fills=defaultdict(list)
        for oid,j,at,px,q in a['fills']:fills[oid].append((at,px,q))
        for oid,r in enumerate(a['requests']):
            i,d,j,buy,red,flat,amt,anchor,filled=r[:9]
            if j<4 or not red:continue
            start,sub,op,stop=terms[i][:4];last=start;units=-amt;cash=-units*anchor;worst=0.
            done=abs(abs(amt)-filled)<lot[j]*.01
            end=fills[oid][-1][0]if done else stop
            for at,px,q in fills[oid]+[(end,0.,0.)]:
                if at>last:
                    series=cash+units*(tape[last:at,j,3]-np.cumsum(funding[last:at,j]))
                    worst=max(worst,-min(series))
                cash-=units*funding[last:at,j].sum()+px*q+abs(px*q)*fee
                units+=q;last=at;worst=max(worst,-cash-units*tape[at-1,j,3])
            journal.append(dict(sleeve='V7',i=i,signal=d,asset=G.SYMS[j],kind='clear'if flat else 'cut',value=abs(amt)*anchor,done=int(done),
                filled=filled*anchor,hours=(end-start)/60 if done else None,active=(end-sub)/60 if done else None,cash=cash+units*tape[end-1,j,3],adverse=worst))
        rr.extend(dict(cost=c,key=k,**q)for q in journal)
        for sleeve,kind in product(['V7','third'],['clear','cut']):
            sample=[q for q in journal if q['kind']==kind and q['sleeve']==sleeve]
            if not sample:continue
            vals=[q['hours']for q in sample if q['done']]
            stats.append(dict(key=k,cost=c,sleeve=sleeve,kind=kind,n=len(sample),complete=len(vals),
                fill=sum(r['filled']for r in sample)/sum(r['value']for r in sample),median=np.median(vals)if vals else None,p95=np.quantile(vals,.95)if vals else None,
                max_loss=max(q['adverse']for q in sample)if sleeve=='V7' else None,terminal=min(q['cash']for q in sample)))
    rowsave(short,'journal.csv',rr);rowsave(short,'stats.csv',stats)
    finish(short,dict(rows=len(rr),forward=0));print(verified(short))
if __name__=='__main__':run()
