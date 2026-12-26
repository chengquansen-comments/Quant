"""WX13/14. Joint daily scenarios and out-of-event dependence. Market labels never enter the trade clock."""
from .z8_wx11_reserve import *
from . import z8_wx11_reserve as core,z8_wx12_eval as twelve,z8_wx12_strict as exits,z8_wx11_velocity as sync
from itertools import combinations
market=R/'z8-wx13-market_20261226'
refs=['J01','X50-110','Y50-110','T95']
widths=[10,21,42,63]
levels13=[1.,.75,1.25]
def off(c):
    return float(c[np.triu_indices(len(c),1)].mean())
def cosine(x):
    b=np.maximum(-x,0.)
    v=b.T@b;d=np.sqrt(v.diagonal())
    norm=np.outer(d,d)
    return np.divide(v,norm,out=np.eye(v.shape[0]),where=norm>1.e-16)
def prices():
    ds,tapes=source21.raw()
    with np.load(source21.study/'inputs.npz')as z:
        assert ds==z['dates'].tolist()
        cut=z['cut'][0];valid=z['log'][:4].T
    days=tapes[0][0];days=days[(days>=str(date.fromisoformat(ds[0])-__import__('datetime').timedelta(days=130)))&(days<=ds[-1])]
    assert np.all(np.diff(days.astype('datetime64[D]').astype(int))==1)
    px=np.full((len(days),4),np.nan)
    for j,(dates,v,idx)in enumerate(tapes[:4]):
        ix=np.searchsorted(days,dates);ok=(ix<len(days))&(dates>=days[0]);ix=ix[ok]
        assert (days[ix]==dates[ok]).all()
        px[ix,j]=v[ok]
    at=np.searchsorted(days,cut)
    assert (days[at]==cut).all()and np.all(cut<=np.array(ds))
    np.testing.assert_allclose(px[at,:3],valid[:,:3])
    np.testing.assert_allclose(px[at[982:],3],valid[982:,3])
    assert np.isfinite(px[:,:3]).all()and np.isfinite(px[at[982]-65:,3]).all()
    return ds,days,at,np.r_[np.full((1,4),np.nan),np.diff(px,axis=0)]
def moment(x):
    return [off(np.corrcoef(x.T)),off(cosine(x)),np.mean((x<0).all(1)),np.std(x.mean(1),ddof=1)]
def group_episodes(days,r,loc,ds,cohort):
    start=loc[0]+1;split=np.searchsorted(days,ds[982])
    events=[];summary=[];calendar=[];pairs=[]
    for scenario in ['actual','three']:
        for phase,lo,hi in [('pre',start,split),('post',split,len(days))]:
            n=4 if scenario=='actual'and phase=='post'else 3
            R0=r[:,:n]
            # A common basket throughout each event's background, including HYPE pre-listing warmup when available.
            indexes=np.arange(lo,hi);den=np.array([R0[t-63:t].std(0,ddof=1)for t in indexes])
            z=-R0[indexes]/den
            assert np.isfinite(z).all()
            for a in levels13:
                hit=(z>=a).sum(1)*3>=n*2
                date_ix=indexes[hit]
                keep=[]
                for t in date_ix:
                    if not keep or t-keep[-1]>=21:keep.append(t)
                records=[]
                for t in keep:
                    if t+21>=hi or t<lo+21:continue
                    bg=moment(R0[t-21:t])
                    q=dict(basket=scenario,phase=phase,n=n,a=a,day=days[t],i=int(t),loss=-float(np.expm1(R0[t]).mean()),co=int(sum(-R0[t]/R0[t-63:t].std(0,ddof=1)>=a)))
                    for tag,l,h in [('ago21',-41,-20),('ago5',-25,-4),('before',-21,0),('incl',-20,1),('plus5',-15,6),('after',1,22)]:
                        for m,v in zip(['rho','down','joint','vol'],moment(R0[t+l:t+h])):q[tag+'_'+m]=v
                    q.update(pre_drift=q['before_rho']-q['ago21_rho'],jump=q['incl_rho']-q['before_rho'],persistence=q['after_rho']-q['before_rho'])
                    records.append(q);events.append(q)
                base=dict(basket=scenario,phase=phase,n=n,a=a,days=len(hit),hit=int(sum(hit)),separate=len(keep),usable=len(records),years=len(set(days[t][:4]for t in keep)))
                if records:
                    for name in list(records[0])[6:]:base[name]=np.mean([q[name]for q in records])
                    base['prior_up']=np.mean([q['pre_drift']>0 for q in records])
                    base['same_up']=np.mean([q['jump']>0 for q in records])
                    base['after_up']=np.mean([q['persistence']>0 for q in records])
                    for j,k in combinations(range(n),2):
                        for tag,l,h in [('before',-21,0),('incl',-20,1),('after',1,22)]:
                            pair=[np.corrcoef(R0[t+l:t+h,j],R0[t+l:t+h,k])[0,1]for t in [q['i']for q in records]]
                            pairs.append(dict(basket=scenario,phase=phase,a=a,pair=coins[j]+'-'+coins[k],window=tag,rho=np.mean(pair),n=len(pair)))
                summary.append(base)
                if a==1.:
                    for t,row,yes in zip(indexes,z,hit):
                        calendar.append(dict(basket=scenario,phase=phase,day=days[t],i=t,co=sum(row>=a),crisis=int(yes),start=int(t in keep),
                             loss=-float(np.expm1(R0[t]).mean()),previous=moment(R0[t-21:t])[0],now=moment(R0[t-20:t+1])[0],
                             prior_down=off(cosine(R0[t-21:t])),now_down=off(cosine(R0[t-20:t+1]))))
    return events,summary,calendar,pairs
def run():
    market.mkdir(exist_ok=True)
    p=read_json(core.out/'protocol.json')
    p.update(strategy_id='Z8.WX13-market',variants={k:core.ids[k]for k in refs},controls=[core.ids[k]for k in refs],
        data_visibility=dict(parent={v.name:verified(v)for v in (source21.study,core.out,twelve.final,twelve.addendum,exits.strict)},script=digest(Path(__file__)),price=digest(source21.st.diagnostic.prices)))
    p['parameters']=dict(windows=widths,spans=spans,sigma=levels13,clock='已完成的UTC20原生加密日线计算指标，周末只入历史。共同日仅用JF21原可见日，HYPE于第982期起才入篮。入篮前已有历史只供当时可见的预热。组合下期结果完全隔离。实际与同步剔除HYPE的三币篮子分别计。',
        crisis='至少三分之二可用币的日对数跌幅达到自身此前63个完整日样本标准差1倍。0.75和1.25仅作敏感性。每21个自然日最多取第一天。剔除跨阶段及后21天未完成窗口。比较21日滚动相关在事件前21天、前5天、前一天、含事件当天、后5天及完全移出当天的后21天。普通相关取两两Pearson，下行同向取负部半向量余弦，不当作Pearson。',
        risk='独立测试分散、同步下跌及退出损失。每期构造截至当天的过去63条对齐日收益场景，近10/21/42/63日相关变化，按当时已知成分处理。危机事件仅描述，不直接交易。')
    p['scoring']='事前特征及危机事件分布。检验相关性是领先、当期共变还是事后滞留。后续规则须用独立编号与已冻结执行体系。'
    freeze(market,p)
    ds,days,at,r=prices()
    ev,su,calendar,pair=group_episodes(days,r,at,ds,None)
    for tag,rows0 in [('events',ev),('summary',su),('calendar',calendar),('pairs',pair)]:rowsave(market,tag+'.csv',rows0)
    losses=np.zeros((len(ds),63,4));corr=np.zeros((len(ds),len(widths),4,4));down=corr.copy();values=[]
    for i,t in enumerate(at):
        n=3 if i<982 else 4
        sample=r[t-62:t+1,:n]
        assert sample.shape==(63,n)and np.isfinite(sample).all()
        losses[i,:,:n]=np.maximum(-np.expm1(sample),0.)
        for j,w in enumerate(widths):
            part=sample[-w:];rho=np.corrcoef(part.T);co=cosine(part)
            corr[i,j]=down[i,j]=np.eye(4)
            corr[i,j,:n,:n]=rho;down[i,j,:n,:n]=co
            assert np.linalg.eigvalsh(co).min()>-1.e-7
            values.append(dict(i=i,day=ds[i],cut=days[t],n=n,w=w,rho=off(rho),down=off(co),allneg=np.mean((part<0).all(1))))
    rowsave(market,'asof.csv',values);store(market/'matrix.npz',ds=ds,days=days,at=at,r=r,loss=losses,rho=corr,down=down)
    finish(market,dict(records=len(calendar),forward=0));print(verified(market))
if __name__=='__main__':run()
