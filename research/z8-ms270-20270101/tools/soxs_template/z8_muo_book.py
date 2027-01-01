"""MS266–269. Shared original instructions, no change to economic eligibility, no live orders."""
from .z8_muo_base import *
from . import z8_muf_model as lower,z8_muk_model as old,z8_mun_model as limits,z8_mul_book as led
from types import SimpleNamespace
from contextlib import ExitStack
@lru_cache(1)
def signal():
    return load(coverageC/'signal.npz')['state'],float(read(coverageC/'results.json')['results']['matched'])
def initial():
    if sealed(planC):return
    assert sealed(coverageC)
    freeze(planC,[coverageC,previous.planC,priorC.familyC,priorC.pressC],dict(groups=groups,roles=labels,support=table(coverageC,'support'),
        question='修复中的第一步与第二步分开记账。若确认后的第二步不优于首步，或仅因投入更多名义而高于固定强度对照，不能认定其独立价值。先用当时信号，再以随后状态作事后反证。绝不以修复最终时长或转入扩张作为盘中或当日信号。',
        setup='MS185EM 原倍率1.075，加密与半导体基础规则、第三仓、资金回收、在途、未平、BTC轮换、币种资格和原保护保留。按原有双核可用名义空间同比分配增量，只在原有非零方向内，加密和半导体倍率上限1.25及1.25加0.20乘余量。增加前核实旧仓、在途、反向、第三仓义务，原85%压力上限及后续审批取严。',
        one='MS266P 仅修复期内最多增加账户1.25个名义百分点。逐日贴着当前允许目标，不累加。指数高于21期线且21期线不高于63期线为修复，其余一律停止该试探。资格与已持量独立。',
        receipt='同一次修复中，基于前次收盘价格，将本次同向已持量和上期最终批准目标取小，再扣除上期原申请与同向旧库存的较大值。不超过第一档名义。保存有凭据的增持数量，清除转向、已卖或不再有同向原需求部分。保守用库存净减少先抵已确认数量，不因涨价新增凭据。加密按模拟成交，半导体沿用日结持仓代理。存量与再次批准不重复授信。换阶段不借用确认。',
        two='MS267C 在首步已部分执行且修复延续时，第二档上限为确认首步与1.25点中的较小值，按确认强度缩放。强度为入段以来正对数推进除以绝对变动之和，与近5个完成共同期正负收益平方差的正部占平方和比例相乘开方，再乘已获准成分币成交额相对前21日均量的中位数，封顶1。空篮无确认。仅用当时可见日线。MS267M 用开发期112个后续修复日的平均信号替代动态强度，保留同样成交门槛。平均实际额度残差另报，绝不按后段调平。',
        fixed=signal()[1],
        three='MS268F 保留动态第二档。只有前一期确有二档额外批准且紧接扩张才延续，开头最多五个共同期，按100/80/60/40/20%乘修复起点以来浮动涨幅对峰值涨幅保留率，最多上期增量。退出扩张、原需求失效或回到起点即止，期间不加码。',
        lean='MS269L 用入段以来正向价格推进效率同时代替第二档的量能与上下行确认及延续期的峰值留存率，保留原五期时限。对MS268F和开发优选，双成本主窗年化少不超0.5点、日历回撤加深不超0.1点、Calmar保留99.5%。',
        lock='原主窗首813期开发，后487与2025-09-05开始318期只反证。优化代表在266P、267C、268F内按先200%上限和等风险匹配，再比对正式与254C原倍率双成本年化及日历回撤同时不退格数、最差年化差、最差回撤改善、原与配平较低Calmar。不得用后段重选。实质改善按两成本年化各增20点或日历回撤减5点。',
        tests='固定正式前813收益波动，半导体1.075不变，仅调加密0.8至1.25六次内，0.24%停0.5%验收。双成本与两倍率入篮后逐格终值、共同Calmar不退且日历回撤不加深。独立价值用267C对266P及267M净增、共同Calmar、日历回撤与入篮后、撤贡献前三段、延迟同窗核验。0.8及1.2步长、年度、事件、首尾126及252、504滚动和扩展隔21每126重选、5000次同步抽样、全八情景与200%压力线。历史1569条加261至265的20条完整干预、当轮5条及10邻档，去重6/8块PBO，DSR另计六次旧中断。无独立前瞻分。所有结果历史模拟不自动晋升。'))
    end(planC,versions=ids)
def sim(c,k,scale=1.075,sc='normal',minute=True,route=None,strength=1.):
    if route is None and k in anchors:return priorC.sim(c,k,scale,sc,minute)
    seq=tuple(route) if route is not None else (k,)*(N+1)
    assert len(seq)==N+1
    state,fixed=signal();mark=SimpleNamespace();lag=int(sc=='single')
    ledger=led.funds.stock.Inventory;close=ledger.close
    policy=engine.a.policy;room0=policy.room;oldpace=lower.pace
    alloc=engine.a.F.Allocation;snap0=alloc.snapshot
    log=np.zeros((1300,20));proof=np.zeros((1300,5,7))
    # native, first, approved, confirmed, additional authorization
    def closing(self,*args,**kw):
        ret=close(self,*args,**kw);mark.i=len(self.data)-1;mark.stock=self
        if mark.i==0:log.fill(0.);proof.fill(0.)
        return ret
    def snapshot(self,i,total,snap):
        v=snap0(self,i,total,snap)
        if i:proof[i-1,2]=self.water.prev[2]
        return v
    def observe(*args):
        mark.room=args
        return room0(*args)
    def pace(key,base,granted,trend,room,profit,mult):
        native=oldpace(key,base,granted,trend,room,profit,mult)
        i=mark.i;t=max(0,i-lag);row=state[t]
        active=seq[cut+t] if i>=lag else B
        eligible=active in variants and strength>0.
        args=mark.room
        common=args[0]*(1.-args[6])
        nplan=common*np.repeat(native,[4,3])
        proof[i,0]=nplan
        sameEpisode=eligible and i>0 and row[1]>=0 and log[i-1,0]==row[1] and log[i-1,19]>0.
        new=np.zeros(7);hold=new.copy()
        if sameEpisode:
            last=mark.stock.data[i-1];now=mark.stock.data[i]
            px=last[1]/S;before=last[0]*px;after=now[0]*px
            if row[0]==0:
                new=rule.receipts(before,after,*proof[i-1,:3])
            carry=proof[i-1,3]
            side=np.sign(carry)
            released=np.maximum(0.,side*(before-after))
            kept=side*np.maximum(0.,abs(carry)-released)
            hold=np.minimum(abs(kept+new),abs(after))*np.sign(after)
            hold=np.where((nplan*after>0.)&((kept+new)*after>0.),hold,0.)
            proof[i,3]=hold*np.minimum(1.,np.divide(now[1],last[1],out=np.ones(7),where=last[1]>0))
        # No credit for repricing: do not let current marks increase the certified budget.
        certified=min(sum(abs(hold)),(log[i-1,4]if sameEpisode else 0.)+sum(abs(new)))
        cap=.0125*strength
        certified=min(cap,certified)
        prev=log[i-1,10]if sameEpisode else 0.
        peak=0.
        if sameEpisode and row[3]>=1:
            peak=(prev if log[i-1,9]>1.e-10 else 0.)if row[3]==1 else log[i-1,11]
        first,second,carry=rule.request(active,row,certified,cap,fixed,prev,peak) if eligible else (0.,0.,0.)
        amount=first+second+carry
        if amount>1.e-12:
            y,record=limits.resize('262M',native,room,args,amount,old.envelope)
        else:y=native;record=[0.]*5
        used=record[0];primary=min(used,first);secondary=min(second,max(0.,used-primary))
        delta=common*np.repeat(y-native,[4,3])
        proof[i,1]=delta*(primary/used if used>1.e-12 else 0.)
        proof[i,4]=delta
        log[i]=[row[1],row[0],row[2],row[3],certified,sum(abs(new)),first,second,primary,secondary,used,peak,carry,row[7],*record[1:],row[4],float(eligible)]
        return y
    with ExitStack()as stack:
        for cls,n,fn in [(ledger,'close',closing),(policy,'room',observe),(alloc,'snapshot',snapshot),(lower,'pace',pace)]:
            stack.enter_context(patch.object(cls,n,fn))
        x,m=led.sim(c,B,scale,sc,minute,route=[B]*(N+1))
    proof[-1,2]=x['goal'][-1]
    np.testing.assert_allclose(proof[:,2],x['goal'],atol=1e-8,rtol=1e-10)
    assert np.max(log[:,9]-log[:,4])<1.e-9
    assert np.max(log[:,10])<=.025*strength+1.e-9
    assert not np.any((log[:,9]>1e-10)&(log[:,2]<2.))
    assert not x['goal'][:982,3].any()
    assert np.max(abs(x['rows'][:,:3].sum(1)-np.diff(x['nav'])/x['nav'][:-1]))<1.e-9
    x['stage']=log;x['receipt']=proof
    return x,m
def evaluate(c,k,x,m,l=cut,r=train):
    res=a.metric(x,x,l,r)
    _,p,h=j.checks.stress(x,m);sl=slice(l-cut,r-cut)
    return dict(cost=c,key=k,cagr=res['cagr'],dd=res['dd'],cm=res['calmar'],sortino=res['sortino'],vol=vol(x,l,r),peak=max(p[sl]),heavy=max(h[sl]),alerts=sum(p[sl]>=alarm),over=sum(np.maximum(p[sl],h[sl])>limit200))
def work(job0):
    c,k=job0
    x,m=sim(c,k);j.checks.invariant(x)
    storex(folder(k),c,k,x,m)
    q=evaluate(c,k,x,m);full=evaluate(c,k,x,m,cut,N)
    print(k,c,full['cagr'],full['dd'],flush=True)
    return dict(**q,**{'after_'+v:n for v,n in full.items()if v not in ('key','cost')})
def run():
    initial();assert sealed(planC)
    for d,g in zip(stages,groups):
        if sealed(d):continue
        freeze(d,[planC,coverageC],dict(group=g,source=[ids[B],ids[G]],description=[labels[k]for k in g]))
        try:
            csvout(d,'screen',list(serial(work,[(c,k)for k in g for c in costs])))
            end(d,group=g)
        except Exception:fail(d);raise
if __name__=='__main__':run()
