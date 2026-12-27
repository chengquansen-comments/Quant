"""WX27/28. Equal-turnover historical paths. Research only."""
from .z8_wx26_flow_r2 import *
from . import z8_wx26_volume_r2 as v26,z8_wx26_flow_r2 as prev
def folder27(x):return R/('z8-'+x+'_20261227')
raw27=folder27('wx27-equal');events27=folder27('wx27-fire');events28=folder27('wx28-absorb');walk27=folder27('wx27-walk');report27=folder27('wx27-review')
grids=['money','small','large','units','whole','fixed','sell']
cols27='now old delta days priorDays speed rel flow earlierFlow same5 past5'.split()
def protocol27():
    assert registration.configuration()['strategy']==j1 and not registration.configuration()['orders_enabled']
    p=read_json(prev.D/'protocol.json')
    p.update(strategy_id='Z8.WX27A-volume-clock',strategy_version='1.0.0',variants={f'Z8.WX27A-{k}@1.0.0':k for k in grids},data_visibility=dict(sources={s.name:verified(s)for s in [A25,C25,v26.P,v26.T,prev.Q,prev.D,cash,source]},stock={f.name:digest(f)for f in files},script=digest(Path(__file__))))
    p['parameters']=dict(cases=grids,fields=cols27,
     question='在相同成交投入下，价格推进比上一段加快是否预示旺火延续？高位放量却无法推进是否预示反转？下跌推动减缓能否预示修复而不是下跌中继？假如只在局部行情好、时间尺度或原有敞口能够解释，就不立项。',
     exposure='按腿取截至观察日最近63个原生日的日均成交额乘5作为一份，从当日收盘向前累计一份和两份。边界日按其成交额占比线性分摊该日对数涨跌和耗时，绝不由此产生交易点。两段共用63日收益均方根乘根号5为分母。设推进为每份标准化有向涨幅，差为本份减前份，速度为前段天数与本段天数之比取对数。当前较慢上涨与负向减速不等价。另用4、6份日均、股数币数、整日到边界并按超量折算、始终三币和四种老资产、主动卖出币数复核。成交额用近五日均对前21日均，按腿再等权；主动差用同窗主动买入占比的两倍减一。',
     clock='加密原生UTC20永续成交量及合约收盘，比对同日可见时点，信号与未来篮子仍按冻结WX25指数。HYPE入篮前不参与，到首日仅用当时已有完整63个原生日预热，不回填历史收益。美股归档日量乘收盘，半导体SOXX与SMH至2026-11-30，第三仓量价仅四老标的代理，组合结果沿用实际篮子。日线历史已见，不声称归档量为当时首次发布。无小时级买卖点。',
     fire='63共同期上涨且近5共同期正，为火区。等额前后两段都涨且单位推进提高为旺火，仍涨但效率降低为虚火；其余单列。顶部检验独立从前5期正、63期向上、价格在本轮5期开始时处于当时63期价格区间上半部、近五个原生日放量出发，分仍正加速、仍正减速、当期等额推进转负。顶部是事前风险背景，不用未来峰值。',
     bottom='近5共同期跌、此前5期也跌分为持续回落，63期涨跌分列。前后两等额段均负且跌幅缩小为候选承接，扩大为候选中继，其他不强判。加密另按主动卖出币数两段等量，及近5期净主动卖出没有减弱复核。真正修复以未来收复旧高且守正为主，另用对称上界和期末收益。不可把过去少跌直接叫作触底。',
     target='沿用WX25。t+1收盘起再看21期，对称上下各63期样本标准差乘根号跨度，先上且终正为延续，先下且终负为破坏。先收复t时过去21期高点且终正为修复。保留未决。另看5、63期和多等一期。五行沿用WX25的实收、净增、正贡献、峰值保留与计划收缩，按未来五期重算，V7名义为代理。',
     tests='第504期起每126期扩窗，首批训练从252起，训练标签严格早于测试。不跨入篮划分。主要三项为旺火减虚火的延续率差、放量减速相对加速的破坏率差、承接相对中继的修复率差。按同日聚合，63与126期块翻转，校正三个方向及三个增量；三市场和双核心、单市场、无HYPE与有HYPE、邻域、去重、撤前三块分别列示。加入后对既有价格、量比、固定期推进、波动率、MACD、五行及等额耗时的增量单独评价。主压两段、邻域、延迟、去重及撤回须同向，校正p与126块p均低于0.05。独立前瞻为零。')
    p['execution']=p['parameters']['clock'];p['scoring']=p['parameters']['tests']
    return p
def datasets():
    O=dict(np.load(A25/'state.npz'));C=np.load(source/'features.npz');ds=O['dates'];meta={};vol=data(cash,'volume')
    for j,name in enumerate(universe[5:15]):
        if j<4:
            rows=[r for r in vol if r['asset']==name];days=np.array([r['day']for r in rows])
            x,v,q,b=[np.array([float(r[k])for r in rows])for k in ['contract_close','volume','approx','buy']]
            end=np.searchsorted(days,C['cut'][:,j],side='right')-1
            assert np.all(days[end[end>=0]]<=C['cut'][end>=0,j])
        else:
            f=files[j-4];assert digest(f)==read_json(v26.T/'protocol.json')['data_visibility']['etf'][str(j-4)]
            a=json.load((gzip.open if f.suffix=='.gz'else open)(f,'rb'))['chart']['result'][0]
            pr=a['indicators']['quote'][0];m={str(datetime.fromtimestamp(t,timezone.utc).date()):i for i,t in enumerate(a['timestamp'])}
            dates=sorted(t for t in m if t<=ds[-1]);ix=[m[t]for t in dates]
            x,v=[np.array(pr[k],float)[ix]for k in ['close','volume']];q=x*v;b=v/2
            end=np.array([np.searchsorted(dates,t) if t in m else -1 for t in ds])
        meta[name]=(np.log(x),v,q,b,end)
    return O,meta
def leg27(row,mode):
    x,v,q,b,end=row;u=v if mode=='units'else v-b if mode=='sell'else q
    n={'small':4,'large':6}.get(mode,5);out=np.full((len(end),len(cols27)),np.nan)
    s=np.flatnonzero(end>=63);t=end[s];i=t[:,None]-np.arange(63)
    vol=u[i];assert (vol>=0).all()and np.isfinite(vol).all()
    ret=x[i]-x[i-1];units=vol.mean(1)*n;den=np.sqrt((ret**2).mean(1)*n)
    acc=vol.cumsum(1)-vol
    def cut(m):
        f=np.divide((m*units[:,None]-acc).clip(min=0),vol,out=np.zeros_like(vol),where=vol>0).clip(max=1.)
        np.testing.assert_allclose((f*vol).sum(1),units*m,rtol=1.e-9)
        if mode=='whole':f=(f>1.e-10).astype(float)
        return f
    w=cut(1);z=cut(2)-w
    def impact(a):return (ret*a).sum(1)/den*units/(a*vol).sum(1).clip(min=1.e-9)
    now=impact(w);old0=impact(z);dur=w.sum(1);days=z.sum(1)
    def flow(k):return 2*b[i[:,k:k+5]].sum(1)/v[i[:,k:k+5]].sum(1)-1
    ratio0=np.log(vol[:,:5].mean(1)/vol[:,5:26].mean(1))
    out[s]=np.c_[now,old0,now-old0,dur,days,np.log(days.clip(min=.01)/dur),ratio0,flow(0),flow(5),ret[:,:5].sum(1)/den,ret[:,5:10].sum(1)/den]
    return out
def run():
    raw27.mkdir(exist_ok=True);freeze(raw27,protocol27());print('sealed',flush=True)
    O,meta=datasets();ds=O['dates'];bank=dict(dates=ds);support=[]
    for key in grids:
        mode='money'if key=='fixed'else key;arr=[]
        for j,row in enumerate(meta.values()):
            a=leg27(row,mode)
            if mode=='money':
                for n in [505,983,1200]:
                    stop=row[-1][n-1]+1
                    if stop<=0:continue
                    test=leg27(tuple(v[:stop]for v in row[:4])+(row[-1][:n],),mode)
                    np.testing.assert_allclose(a[:n],test,equal_nan=True)
            arr.append(a)
        arr=np.stack(arr,1)
        if key=='money':
            bank['legs']=arr
            with np.load(v26.T/'core.npz')as f:np.testing.assert_allclose(arr[252:1293,:,6],f['turn'][252:1293,:,0],atol=1.e-9,equal_nan=True)
        coin=arr[:,:3].mean(1)
        if key!='fixed':coin[982:]=arr[982:,:4].mean(1)
        a=np.stack([coin,arr[:,4:6].mean(1),arr[:,6:].mean(1)],1)
        if key=='sell':a[:,1:]=np.nan
        bank[key]=a
        for j,nm in enumerate(names[:1]if key=='sell'else names[:3]):
            assert np.isfinite(a[252:1293,j]).all()
            for ph,l,h in spans:
                idx=np.arange(max(l,504),min(1293,h))
                v=a[idx,j];support.append(dict(mode=key,name=nm,phase=ph,n=len(idx),faster=sum(v[:,2]>0),slower=sum(v[:,2]<0),heavy=sum(v[:,6]>0),days=np.median(v[:,3]),q10=np.quantile(v[:,3],.1),q90=np.quantile(v[:,3],.9)))
    store(raw27/'state.npz',**bank);rowsave(raw27,'support.csv',support);finish(raw27,dict(forward=0));print(verified(raw27))
if __name__=='__main__':run()
