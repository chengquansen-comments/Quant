"""JF29-32. Freeze the hypothesis family; aggregate full sessions before feature extraction."""
import sys
sys.setrecursionlimit(max(sys.getrecursionlimit(),5000))
from collections import Counter
from . import z8_jf21_efficiency as f21,z8_jf22_outcomes as f22,z8_jf23_follow as prior
from .z8_jf21_efficiency import (root,coins,states,spans,registration,st,verified,digest,verify,Path,np,read_json,atomic_write,
    freeze,finish,rowsave,store,j1,up,cost,cat,canonical,jd)
from datetime import date,datetime,timedelta,timezone
from itertools import product
import json,hashlib,csv
panel=root.with_name('z8-jf29-forces_20261226')
failed=panel
panel=root.with_name('z8-jf29-forces-r2_20261226')
trial=root.with_name('z8-jf30-32-paths_20261226')
audit=root.with_name('z8-jf32-audit_20261226')
tape=root.with_name('z8-embed-tape_20261224')
receipt=root.with_name('z8-embed-inputs_20261224')
grids=[(21,5),(16,5),(26,5),(21,3),(21,7)]
tasks={'fire':5,'bottom':10,'fade':5}
models=['rate','base','update','effort','flow','full']
comparisons={'JF29':('fire','base','update'),'JF30':('fire','update','full'),'JF31':('bottom','base','full'),'JF32':('fade','base','full')}
def protocol():
    assert registration.configuration()['strategy']==j1
    prev=read_json(f21.study/'protocol.json')
    assert digest(st.diagnostic.prices)==prev['data_visibility']['price']
    sources={q.name:verified(q)for q in (f21.study,f22.events,prior.proof,prior.result,prior.speed,jd.runpath,jd.inp)}
    sources[receipt.name]=verify(receipt)
    cache=read_json(receipt/'results.json')['results']['cache']
    for key in ('prices.npy','clock.json'):assert digest(tape/key)==cache[key]
    variants={f'Z8.{j}-n{n}g{g}@0.1.0':list(comparisons[j])for j in comparisons for n,g in grids}
    return dict(strategy_id='Z8.JF29-32-forces',strategy_version='0.1.0',baseline='Z8.JF21-21-5-distribution@0.1.0',controls=[j1,up],variants=variants,
       windows=['2021-10-06','2025-09-05','2026-12-10'],capital=75000,costs={'main':.001,'stress':.003},
       parameters=dict(grids=grids,models=models,comparisons=comparisons,horizons=[5,10,21],primary=tasks,lookback=21,lag=5,split=982,
         dates='纽约共同收盘使用当时已收的UTC20日线。分钟数据只汇总至已完成的日线，20时以后的记录不参与当日计算。HYPE入篮才有资格。相同特征和模型跨币共享，不设币种虚拟变量。预热不完整同窗排除。',
         efficiency='原 E 为累计对数变化除绝对对数变化总和。以共同部分 C，移出 B，新入 A，两种次序平均。新贡献=[E(C+A)−E(C)+E(B+C+A)−E(B+C)]/2，移出贡献=总差减新贡献。绝对贡献较大者主导。原四状态完全继承JF21。',
         volume='币安U本位永续基础币数量按日汇总。近期g日均量除此前不重叠n日均量为相对量。净推进与波动尺度用此前日均方根及根号g归一。推进除相对量为量价效率，另做主动买卖量差占比。用分钟均价近似名义量复核，不作为真实成交金额。',
         fire='两窗同涨且上行波动增加。未来5共同期收益为正定义延续。原旺火虚火另列，保留未定型。新贡献、移出贡献、成交量和效率按层增量检验。',
         bottom='近n根收跌且近g根收涨进入反弹样本。锚为包括当前日的最近g+1根最低收盘。随后10个共同期所有可见原生日收盘未破锚且期末高于信号日为确认；任一原生收盘破锚为再破；其余为待定。主评确认对全部，另排除待定。另比较5、21期及5期后初步反弹。仅历史标签。',
         fade='近g个共同决策有旺火、当前n期仍涨，比较转虚与未转虚。预测5共同期末为负。另看从强转弱的子组，不依据未来状态选起点。',
         validation='预测输入含近期与窗口动量、总波动、涨跌日差、均线、偏离前高与反弹幅度、上下行波动及变化、E及变化、原状态和先前旺火。加入拆解，再加量价，另列主动方向。日期等权岭线性概率，训练内标准化，惩罚系数0.05，0.02/0.10扰动，预测截断0至1。首504共同期后每126更新，训练标签截止测试前一收盘，扩展及滚动504，标签不得跨阶段。全样本观察用状态首日、币内同条件去重，同日等权；滚动预测按全部合格日评价并复核去重。',
         uncertainty='日期同步63/126期循环块各5000次，随机种子2932。按阶段、年度、剔除单币、去最有利三个日期，保留失败。使用已有J01和JV01净贡献仅作历史诊断。'),
       execution='历史状态识别，不下单、不改变既有策略。用原JF21价格和决策日，周末计入日线历史、预测跨度按共同收盘。价格收益并非组合收益。',
       scoring='主检验21/5。四项分别要求扩展窗全期及两阶段、滚动全期Brier分数下降且AUC上升；63和126日块Brier改善95%区间下界均正；邻域至少3/4、逐年逐币撤回、去前三日、仅状态首日、名义量复核均改善。检验不通过不进入仓位设计。无独立前瞻，不对预测研究套用交易PBO或DSR。不根据已见结果换标签。',
       data_visibility=dict(sources=sources,cache={k:cache[k]for k in ['prices.npy','clock.json']},prices=digest(st.diagnostic.prices),code=digest(Path(__file__))))
def daily():
    a=np.load(tape/'prices.npy',mmap_mode='r');o=read_json(tape/'clock.json')['origin']
    anchor=datetime.fromtimestamp(o/1000,timezone.utc)
    assert anchor.hour==20 and anchor.minute==0 and anchor.second==0
    m=len(a)//1440
    days=np.array([str(anchor.date()+timedelta(days=i+1))for i in range(m)])
    assert days[-1]=='2026-12-10'
    out={};quality=[]
    for j,name in enumerate(coins):
        x=a[:1440*m,j].reshape(m,1440,6)
        assert np.isfinite(x).all()and (x[:,:,4:]>=0).all()and (x[:,:,5]<=x[:,:,4]+1.e-7).all()
        first=int(np.flatnonzero(x[:,:,4].ravel()>0)[0])
        begin=(first+1439)//1440
        # A single zero-volume minute at the listing boundary can only delay inclusion.
        v=x[:,:,4].sum(1);t=x[:,:,5].sum(1);close=x[:,-1,3]
        amount=(((x[:,:,0]+x[:,:,3])*.5)*x[:,:,4]).sum(1)
        assert min(v[begin:])>0 and min(amount[begin:])>0
        out[name]=(days[begin:],v[begin:],t[begin:],amount[begin:],close[begin:])
        quality.append(dict(asset=name,origin=str(anchor.date()),first=days[begin],last=days[-1],days=m-begin,partial_minutes=len(a)%1440,zero_total_days=sum(v[begin:]==0),zero_minutes=int((x[begin:,:,4]==0).sum())))
    return out,quality
def eff(r):
    return r.sum()/max(abs(r).sum(),1.e-14)
def feature(r,v,t,q,n,g):
    old=r[:-g];now=r[g:];core=r[g:-g];fresh=r[-g:]
    e0=eff(old);e=eff(now)
    first=e-eff(core);last=eff(r)-e0
    added=(first+last)/2;gone=e-e0-added
    vol0=np.sqrt(np.mean(old**2))
    push=fresh.sum()/max(1.e-12,vol0*np.sqrt(g))
    U=lambda x:np.sqrt(np.mean(x.clip(0)**2))
    u=U(now);d=U(-now);a=U(old);b=U(-old)
    result=dict(E=e,de=e-e0,fresh=added,removed=gone,fresh_first=first,fresh_last=last,
        driver=int(abs(added)>abs(gone)),momentum=now.sum(),recent=fresh.sum(),vol=np.sqrt(np.mean(now**2)),rv=np.sqrt(np.mean(fresh**2)),
        breadth=np.sign(now).mean(),bias=(u-d)/max(u+d,1.e-12),du=u-a,dd=d-b,push=push,impulse=eff(fresh))
    for val,tag in [(v,''),(q,'q')]:
        ratio=val[-g:].mean()/val[:-g].mean()
        result.update({tag+'ratio':ratio,tag+'progress':push/ratio,tag+'turn':eff(fresh)/ratio,tag+'load':np.log(ratio)*e})
    result['flow']=2*t[-g:].sum()/v[-g:].sum()-1
    result['flow_change']=result['flow']-(2*t[:-g].sum()/v[:-g].sum()-1)
    result['resist']=result['flow']-eff(fresh)
    return result
def run():
    from tools.market.jm8_v11 import write_frozen
    write_frozen(failed/'failed_run.json',dict(protocol=digest(failed/'protocol.json'),error='汇总样本年度时未导入Counter。未生成标签和预测。新入口补齐导入及深层依赖加载，保留全部预设。'))
    panel.mkdir(exist_ok=True);p=protocol()
    p['data_visibility']['previous']=digest(failed/'failed_run.json')
    p['strategy_id']+='-r2'
    freeze(panel,p)
    V,checks=daily()
    P=st.diagnostic.load()
    with np.load(f21.study/'inputs.npz')as z:
        ds=z['dates'].tolist();cuts=z['cut'][:4];prices=z['log'][:4]
        old={k:z[k][:4]for k in z.files if k.startswith(('E_','strict_'))}
    assert ds[982]=='2025-09-05' and len(ds)==1301
    store0={};quality=[];inputs=[];pre=[]
    for j,name in enumerate(coins):
        days,v,t,q,close=V[name]
        raw=P[name+'USDT'];logs=np.log([raw[d]for d in days])
        assert np.max(abs(close/np.exp(logs)-1))<.01
        checks[j].update(p99_gap=np.percentile(abs(close/np.exp(logs)-1),99),max_gap=np.max(abs(close/np.exp(logs)-1)))
        for i,d in enumerate(days):inputs.append(dict(asset=name,day=d,log=logs[i],volume=v[i],buy=t[i],approx=q[i],contract_close=close[i]))
        for n,g in grids:
            key=f'{n}_{g}';pos=np.searchsorted(days,cuts[j],side='right')-1
            valid=np.where((pos>=n+g)&np.isfinite(prices[j]))[0]
            assert (days[pos[valid]]==cuts[j,valid]).all()
            assert np.all(cuts[j,valid]<=np.array(ds)[valid])
            np.testing.assert_allclose(prices[j,valid],logs[pos[valid]],atol=1.e-12)
            for i in valid:
                k=pos[i];l=k-n-g;seg=logs[l:k+1];r=np.diff(seg)
                f=feature(r,v[l+1:k+1],t[l+1:k+1],q[l+1:k+1],n,g)
                np.testing.assert_allclose(f['E'],old['E_'+key][j,i],atol=1.e-11)
                anchor=min(seg[-g-1:])
                state=old['strict_'+key][j,i]
                prior=old['strict_'+key][j,i-g:i]
                f.update(state=state,moving=seg[-g:].mean()-seg[-n:].mean(),draw=seg[-1]-max(seg[-n:]),rebound=seg[-1]-anchor,prior_fire=int(np.any(prior==1)),
                    fire=int(f['momentum']>0 and sum(r[:-g])>0 and f['du']>0),
                    bottom=int(f['momentum']<0 and f['recent']>0),fade=int(f['momentum']>0 and np.any(prior==1)))
                for col,value in f.items():
                    ident=key+'_'+col
                    if ident not in store0:store0[ident]=np.full(prices.shape,np.nan)
                    store0[ident][j,i]=value
                if (n,g)==grids[0]:pre.append(dict(asset=name,i=i,date=ds[i],cut=days[k],**f))
            for tag,left,right in spans:
                flag=valid[(valid>=left)&(valid<right)]
                if not len(flag):continue
                val=lambda col:store0[key+'_'+col][j,flag]
                for task in tasks:
                    eligible=val(task)>0
                    yes=flag[eligible]
                    quality.append(dict(asset=name,n=n,g=g,phase=tag,task=task,first=ds[flag[0]],count=len(flag),eligible=len(yes),
                     episodes=sum(np.diff(np.r_[-2,yes])>1),rest=len(flag)-len(yes),higher=sum(val('ratio')[eligible]>1),lower=sum(val('ratio')[eligible]<=1),years=dict(Counter(ds[i][:4]for i in yes))))
        store0['pos'+name]=pos;store0['daily'+name]=logs
    store(panel/'features.npz',dates=ds,cut=cuts,log=prices,**store0)
    for file,arr in [('volume',inputs),('quality',checks),('features',pre),('support',quality)]:rowsave(panel,file+'.csv',arr)
    finish(panel,dict(days=len(ds),forward=0));print(verified(panel))
if __name__=='__main__':run()
