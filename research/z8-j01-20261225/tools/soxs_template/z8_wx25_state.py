"""WX25A. Daily multiscale measurements, no portfolio changes."""
import sys
sys.setrecursionlimit(max(5000,sys.getrecursionlimit()))
from . import z8_wx20_opportunities as old,z8_wx24_confirm as last
from .z8_wx20_opportunities import *
from functools import lru_cache
def out25(s):return R/('z8-wx25-'+s+'_20261227')
A25=out25('state');B25=out25('flow');C25=out25('paths');D25=out25('review')
names=['crypto','v7','third','three','four']
cycles=[5,21,63,252];words='水木火土金'
edges=[(j,(j+h)%5,1 if h==1 else -1)for h in [1,2]for j in range(5)]
params=[(5,21,63,21,1),(4,16,48,21,1),(6,26,78,21,1),(5,21,63,5,1),(5,21,63,63,1),(5,21,63,21,2)]
phases=['all','pre','post']
def spec25():
    assert registration.configuration()['strategy']==j1 and not registration.configuration()['orders_enabled']
    return dict(strategy_id='Z8.WX25A-state',strategy_version='1.0.0',baseline=j1,controls=[j1],capital=size,costs=du.u.COST,
     variants={'Z8.WX25A-'+str(k)+'@1.0.0':list(t)for k,t in enumerate(params)},windows=['2021-10-06','2023-10-09','2025-09-05','2026-12-10'],
     data_visibility=dict(parents={p.name:verified(p)for p in [source,rolesdir,panel,cycle,last.T]},script=digest(Path(__file__))),
     parameters=dict(cycles=cycles,edges=edges,states=words,grids=params,dates='t是纽约共同收盘，读取截至当时已完成的UTC20加密日线和当期已结算模拟账。一级信号全部按共同交易日，周末不加决策。价格含真实入篮变化，另核始终三币与第三仓固定四老资产，只替换外部行情。2025-09-05收盘后计算有HYPE收益。每币同规则。',
     theory='五行是并存的可观察功能。假设相生提高目标功能随后出现概率，相克降低。允许逆向、跳转与不成立。用全新未来窗口测后果。价格势能与账户实际活动并列，避免把价格上涨当成真实盈利。已查看WX18、19、20和WX24，无新策略或交易。',
     elements='每个L窗口内水为已实现的净缩量累计且末期无未完成卖出，第三仓按确认回款，V7以目标名义缩减代理，不能等同到账现金。木为窗口净增，火为分仓净对数贡献为正，土为窗口正峰值至少保留一半，金为计划净缩。金额容差1e-5，盈利容差1e-10。连续保存兑现、缺口、净增、净利、保留率与计划净缩。无正峰不判留存。',
     energy='日收益为对数差。正负半轴各取全窗均方根，总量取平方和开根，阴阳B为差除和，效率E为净推进除绝对路程，变化为B较前一个等长窗口的差；252仅作长状态，其变化需504期。保留未预热空值。势能用63期累计收益除以63期总波动尺度、距高与长短力量差表征，不拟合总分。',
     tags='先看63期方向向上。5期上涨时，B5为正且高于B21、E5高于E21为旺火；B5低于B21且E5低于E21为虚火，其他未定。5期下跌时，两项均较前5期改善为缓和，均恶化为加压。主观察t+1收盘到其后21期。上行先触一单位且期末仍正为延续；下行先触且期末仍负为反转代理；回调后先收复t已知21期高点且期末为正为修复。风险线为观察起点减t时已知63期日波动乘根号跨度。其余路径单列，边界同时满足不强判，收盘不作为真实成交。另测相邻周期、5/63期和多等一期。',
     flow='来源5/21/63/252到目标5/21/63，共120条。目标从t+1后全新窗口生成，禁止沿用已有状态历史。基准含仓别、目标功能当前值、当前名义、5/21/63/252动量与波动；增量组只加来源功能。全仓按日等权，按同一天聚合误差。每126期扩窗重估，首个测试504期，训练自252起，训练终点严格早于测试。主检验来源21到未来5，完整120项一起Holm。保留同周期、跨周期、相反符号和无效结果。双成本只作复验，不算独立行情。',
     forecasts='路径用同一历史时间外推，趋势和波动基准，再加上下行力量及其变化、效率、五行实际功能、全组；比较旺火与虚火的延续、回调缓和与加压的反转。之前先排查正负方向计数，不按结果选择阈值。相邻设置和固定篮子为反证。'),
     execution='历史日线研究，小时数据不作决策。双成本J01账本只读，金额固定7.5万U，原净值复合。没有另建仓位。',
     scoring='所有回归标准化只用训练集，固定岭强度0.2，Brier越低越好。正向必须同时满足预期符号、主压两段误差改善、去重和去最大三块仍同向、按63期日期块配对翻转Holm校正后小于0.05，126块反证。市场分类另要求分段方向及不重叠一致、相邻尺度和延迟同向。稀少事件不晋级。均为已见历史。')
def div(a,b):
    return np.divide(a,b,out=np.zeros_like(a,dtype=float),where=np.abs(b)>1.e-12)
def moves(p,L):
    r=np.diff(p,axis=0);u=np.lib.stride_tricks.sliding_window_view(r,L,axis=0)
    pos=np.sqrt((u.clip(min=0)**2).mean(-1));neg=np.sqrt((u.clip(max=0)**2).mean(-1))
    vol=np.hypot(pos,neg);b=div(pos-neg,pos+neg)
    eff=div(u.sum(-1),abs(u).sum(-1))
    a=np.stack([pos,neg,vol,b,eff,div(u.sum(-1),vol*np.sqrt(L)),u.std(-1,ddof=1),u.sum(-1)],2)
    z=np.full((*p.shape,9),np.nan);z[L:,:,:8]=a
    z[2*L:,:,8]=b[L:]-b[:-L]
    return z
def roles25(b,z,L):
    net=b['add']-b['reduce'];withdraw=(-net).clip(min=0);withdraw[:,2]=z['confirmed'][1:].clip(min=0)
    gap=(b['exits']-b['closed']).clip(min=0)
    cum=lambda x:np.vstack([np.zeros(3),x.cumsum(0)])
    win=lambda x:cum(x)[L:]-cum(x)[:-L]
    cash=win(withdraw);g=gap[L-1:];growth=win(net);fire=win(b['log']);metal=win(b['exits']-b['bids'])
    p=cum(b['log']);peak=np.lib.stride_tricks.sliding_window_view(p,L+1,axis=0).max(-1)-p[:-L];keep=div(fire,peak).clip(0,1)
    flags=np.stack([(cash>1.e-5)&(g<1.e-5),growth>1.e-5,fire>1.e-10,(peak>1.e-10)&(keep>=.5),metal>1.e-5],2)
    raw=np.stack([cash/size,g/size,growth/size,fire,keep,metal/size],2)
    R0=np.full((len(p),3,11),np.nan);R0[L:]=np.concatenate([flags,raw],2)
    return R0
def run():
    A25.mkdir(exist_ok=True);freeze(A25,spec25());print('sealed')
    with np.load(source/'features.npz')as z:p=z['px'][:,:5];ds=z['dates']
    out=dict(px=p,dates=ds);counts=[]
    for L in sorted(set(cycles)|{4,16,48,6,26,78}):
        a=moves(p,L);out['v'+str(L)]=a
        for n in [505,982,1191]:np.testing.assert_allclose(moves(p[:n],L),a[:n],equal_nan=True)
        np.testing.assert_allclose(a[L:,:,2]**2,a[L:,:,0]**2+a[L:,:,1]**2)
        if L in cycles:
            for j,nm in enumerate(names):
                for ph,l,h in spans:
                    i=np.arange(max(l,504),h)
                    counts.append(dict(name=nm,L=L,phase=ph,n=len(i),positive=sum(a[i,j,3]>0),negative=sum(a[i,j,3]<0),up=sum(a[i,j,4]>0),separate=len(disjoint(i,L))))
    for c in cost:
        b=dict(np.load(panel/(c+'.npz')));z=dict(np.load(rolesdir/(c+'.npz')))
        assert np.array_equal(ds,z['ds'])and np.array_equal(ds,b['dates'])
        for k in ['gross','power']:out[c+k]=z[k]
        for L in cycles:
            a=roles25(b,z,L);out[c+str(L)]=a
            for n in [505,982,1191]:
                np.testing.assert_allclose(roles25({k:x[:n-1]for k,x in b.items()},{'confirmed':z['confirmed'][:n]},L),a[:n],equal_nan=True)
        assert np.allclose(out[c+'5'][21:,:,0],z['D'][21:,:,0])
    store(A25/'state.npz',**out);rowsave(A25,'support.csv',counts)
    finish(A25,dict(dates=len(ds),forward=0));print(verified(A25))
if __name__=='__main__':run()
