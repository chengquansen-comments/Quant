"""One state transition for the ETH/SOL normal sleeve, with separate BTC selection."""
from .z8_jlv_source import *
from .z8_jlc_checks import minimal_panel
from collections import deque
# 0 normal, 1 attack, -1/-2 one remaining low decision (normal/attack),
# 2..5 active pause with 1..4 future decisions. No extra per-asset timer.
modes=dict(same='保留原规则，一个有符号状态兼记热度、暂停和弱势。',
    pivot='背离暂停到热度消退或新突破确认，取消5日倒计时与分币价格。',
    fresh='背离终止趋势许可，回到普通基准，首次恢复必须重新突破且不再背离。',
    cap='背离终止趋势并转原两日弱势额度，不独立暂停。',
    watch='背离冷却合用原弱势计时，第一日暂停，次日弱势，重新突破才能进攻。',
    noedge='沿用5日时限与价格解锁，持续背离不要求新边沿。',
    rel='仅相对弱势降低普通额度，保留独立背离暂停。',
    breakonly='仅放量破位降低普通额度，保留独立背离暂停。')
def unified(data,mode,remove=()):
    code=[0,0];prev=[False]*2;ref=[0.,0.];ranks=deque()
    stop=None;clears=0;last=False;result={}
    for i,(day,r) in enumerate(data.items()):
        k='same'if any(a<=day<b for a,b in remove)else mode
        on=r['state']=='normal';m=[];paused=[];low=[];att=[];full=[]
        for j,q in enumerate(r['legs']):
            state=code[j];prior=state not in (0,-1)
            hit=q['z']>2 and q['expand']
            heat=on and (hit or(prior and q['z']>0))
            div=heat and q['div'];pause=False;left=0
            warning=on and ((k!='breakonly'and q['weak'])or(k!='rel'and q['break']))
            if k in ('fresh','cap','watch'):
                if div:
                    heat=False;warning=k!='fresh' or warning;pause=k=='watch'
            elif k=='pivot':
                pause=bool(div or (heat and state>1 and not hit))
                if pause:left=1
            elif heat:
                left=max(state-1,0)
                if left and q['price']>ref[j]:left=0
                elif not left and div and (not prev[j]or k=='noedge'):
                    left=5;ref[j]=q['price']*(1.03 if j==0 else 1.05)
                pause=left>0
                if pause:left-=1
            prev[j]=div
            soft=on and not pause and (warning or state<0)
            code[j]=1+left if left else (-1-int(heat)if warning and (not pause or k=='watch')else int(heat))
            f=1.5 if heat else .7;att.append(heat);full.append(f);paused.append(pause);low.append(soft)
            m.append(0. if pause else .25 if soft else f)
        if not ((on and any(m))or r['spot']):stop=None;clears=0
        elif stop is not None:
            clears=clears+1 if r['recovered']else 0
            if i-stop>=20 or clears>=2:stop=None;clears=0
        elif r['warning']and not last:stop=i
        last=r['warning']
        if not on:
            result[day]=dict(block=stop is not None)
            continue
        target=m if stop is None else [0.,0.]
        amount=sum(target);rotate=False;gate=edge=absolute=0.
        if amount>0:
            now,then=r['logs']
            absolute=sum(w*x for w,x in zip(target,now))/amount-sum(w*x for w,x in zip(target,then))/amount
            edge=absolute-r['btc10']
            gate,rotate=jm.kr.route(ranks,day,edge,absolute,('noAbsolute',))
        result[day]=dict(block=stop is not None,attack=att,retreat=False,pulse=paused,relative=low,volume=[False,False],
            gross0=full,mother=m,parent=target,rotate=rotate,eligible=amount>0,edge=edge,gate=gate,absolute=absolute,
            target=[amount*.85,0.,0.]if rotate else [0.,*target])
    return result
def run():
    lock8(cy,'crypto',{'JLC57-'+k:v for k,v in modes.items()},dict(intent='背离暂停仅6/3段。合用原弱势延续一期，保留原整体止险和底部恢复、HYPE独立打分、BTC轮换、345与成交引擎。新状态只读取已完成日线，旧协议完全复算。风控移除仅作反证。'),[support,C7,S7,T2])
    daily=minimal_panel();ref=asset7.compact(daily);rows=[]
    for k in modes:
        sig=unified(daily,k)
        if k=='same':
            for day in daily:assert ref[day]==sig[day],(day,ref[day],sig[day])
        for c in cost:
            w=asset7.targets(c,sig);orig=base7.coin(c,'exact')
            if k=='same':np.testing.assert_array_equal(w,orig)
            flag=np.max(abs(w[:-1]-orig[:-1]),axis=1)>1e-10
            store(cy/f'{c}-{k}.npz',w=w)
            rows.append(dict(key=k,cost=c,days=len(daily),changed=sum(sig[t]!=ref[t]for t in daily),pre=sum(flag[:982]),post=sum(flag[982:]),**count(flag)))
            print(k,c,flag.sum(),flush=True)
    rowsave(cy,'index.csv',rows);finish(cy,dict(orders=False,forward=0));print(verified(cy))
if __name__=='__main__':
    try:run()
    except Exception as e:record_failure(cy,e);raise

