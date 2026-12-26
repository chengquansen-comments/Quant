"""Post hoc attribution: HYPE leg, same exposure, no early restoration, monthly withdrawals."""
from .z8_jd01_run import *
from . import z8_jd01_inputs_r2 as dsig
effects=root.with_name('z8-jd05-effects_20261226')
firsteffects=effects
effects=root.with_name('z8-jd05-effects-r2_20261226')
def replay(c,k,modified):
    path=locally(engine,arrays=lambda c:modified)(c,k)
    b=diagnostics(path,c,size)
    return path.nav,path.calendar,b['book'],b['hold'][:,:,0]
def alt_controls(c,k):
    src=arrays(c);i=allkeys.index(k);w=src['dyn25'][i]
    x=dict(np.load(scan/'features.npz'))
    market={primary[2]:'crypto',primary[3]:'v7',primary[5]:'hype',primary[9]:'hype'}[k]
    mode,grid=specs[k];dates=du.dates if market=='v7'else [u['cut'] for u in data(st.arc.out,'main_frames')][:len(du.dates)]
    original=inspect.getsource(dsig.policy)
    assert original.count("mode!='right'and good[i]")==2
    ns=dict(vars(dsig));exec(original.replace("mode!='right'and good[i]","False "),ns)
    scale=ns['policy'](x,market,mode,grid,w,dates)[0]
    override=dict(src,lim=src['lim'].copy(),v7=src['v7'].copy())
    if market=='v7':override['v7'][i]=scale
    elif market=='crypto':override['lim'][i]=scale[:,None]
    else:override['lim'][i,:,3]=scale
    return replay(c,k,override)
def run():
    write_frozen(firsteffects/'failed_run.json',dict(protocol=digest(firsteffects/'protocol.json'),code=digest(Path(__file__).with_name('z8_jd05_effects.py')),error='禁用提前回补时替换字符串缺少空格，无法编译。重跑完整归因，不修改主体净值或判据。'))
    effects.mkdir(exist_ok=True)
    z=dict(np.load(runpath/'paths.npz'));ds=z['dates'].tolist();l=hstart
    idx={(q['cost'],q['key']):i for i,q in enumerate(data(runpath,'metrics')) if q['scenario']=='normal'}
    alts=primary[5:];jobs=[];monthly=[];trials={};windows={}
    for c,k in product(cost,alts):
        j=idx[c,j1];i=idx[c,k]
        np.testing.assert_array_equal(z['nav'][i,:l+1],z['nav'][j,:l+1])
        inc=np.diff(np.log(z['nav'][i]/z['nav'][j]))
        for month in sorted(set(t[:7]for t in ds[l:-1])):
            pos=[x for x,t in enumerate(ds[:-1])if x>=l and t[:7]==month]
            windows[month]=(min(pos),max(pos)+1)
            monthly.append(dict(cost=c,key=k,month=month,log=inc[pos].sum(),cash=(z['book'][i,pos,0]-z['book'][j,pos,0]).sum()))
    for k in alts:
        regimes=set()
        for c in cost:
            pos=sorted([r for r in monthly if r['key']==k and r['cost']==c and r['log']>1.e-10],key=lambda t:-t['log'])
            for n in (1,3):
                if len(pos)>=n:regimes.add(tuple(sorted(r['month']for r in pos[:n])))
        for q in sorted(regimes):
            t={}
            for m in q:
                a,b=windows[m];t[a]=j1;t[b]=k
            jobs.extend((c,k,q,t)for c in cost)
        for n in (1,3):trials[f'{k[:7]}-withdraw{n}@0.1.0']=k
        trials[k[:7]+'-matched@0.1.0']=k
    extra0=[primary[j]for j in (2,3,5,9)]
    trials.update({k[:7]+'-right@0.1.0':k for k in extra0})
    p=read_json(runpath/'protocol.json')
    p.update(strategy_id='Z8.JD05-attribution-r2',variants=trials,data_visibility=dict(previous=digest(firsteffects/'failed_run.json'),parent=verified(runpath),inputs=verified(inp),script=digest(Path(__file__))),
      scoring='事后归因，不能选优。HYPE入篮往后按共同决策月固定16段，按各成本正对数增量最高1与3月交叉撤销，逐日重放含后续库存，不足3月留空。同HYPE平均名义比较，等比例下调较高者的HYPE目标，均值反推三次取末，差距超过权益0.05点视为未匹配。其他分腿保持各自路径。另关闭底部提前恢复只保留右侧，逐项对照。')
    p['parameters']['withdrawals']=[dict(cost=c,key=k,months=list(m))for c,k,m,t in jobs]
    freeze(effects,p);boot(state());print('frozen',len(jobs),flush=True)
    nav=[];cal=[];detail=[];exposure=[];step=[];pairs=[]
    def save(c,k,tag,ref,y,d):
        i=idx[c,ref];other=z['nav'][i];start=l if k in alts else 0
        detail.append(dict(cost=c,key=k,tag=tag,ref=ref,relative=(y[-1]/y[start])/(other[-1]/other[start])-1,
            calmar=gate.engine.nav_stats(y[start:],ds[start:])['calmar']-gate.engine.nav_stats(other[start:],ds[start:])['calmar'],dd=max(1-d/np.maximum.accumulate(d))))
        nav.append(y);cal.append(d)
    for c,k,q,t in jobs:
        y=engine(c,k,schedule=t)
        save(c,k,'omit_'+'_'.join(q),j1,y.nav,y.calendar)
    for c in cost:
        for k in extra0:
            y,d,_,_=alt_controls(c,k)
            save(c,k,'right',k,y,d)
        for k in alts:
            a=arrays(c);avg=lambda v:abs(v[l:,3]).mean()/size
            g,f=[avg(z['hold'][idx[c,h]])for h in (k,j1)]
            key=k if g>f else j1;rate=min(g,f)/max(g,f)
            ix=allkeys.index(key);src=dict(a,lim=a['lim'].copy())
            for i in range(3):
                src['lim'][ix,l:,3]=rate*a['lim'][ix,l:,3]
                y,d,b,v=replay(c,key,src);got=avg(v)
                step.append(dict(cost=c,key=k,leg=key,iteration=i+1,ratio=rate,held=got,goal=min(g,f)))
                rate=min(1.,rate*min(g,f)/got)
            save(c,k,'matched',j1 if key==k else k,y,d)
            r=detail[-1]['relative']
            exposure.append(dict(cost=c,key=k,original=f,candidate=g,gap=got-min(g,f),ok=int(abs(got-min(g,f))<=.0005),relative=r if key==k else 1/(1+r)-1))
            print(c,k,flush=True)
    for c,k in product(cost,primary+new[-4:]):
        for key,ref in [(k,j1)]+([(paired[k],up)]if k in primary else []):
            i,j=[idx[c,h]for h in (key,ref)]
            for ph,a,b in spans:
                y,r=z['nav'][[i,j],a:b+1];diff=z['book'][i,a:b]-z['book'][j,a:b]
                coins0=(z['coinp'][i,a:b]-z['coinp'][j,a:b]).sum(0)
                np.testing.assert_allclose(diff[:,1].sum(),coins0.sum(),atol=1.e-6)
                pairs.append(dict(cost=c,key=k,ref=ref,phase=ph,relative=(y[-1]/y[0])/(r[-1]/r[0])-1,cash=diff[:,0].sum(),crypto=diff[:,1].sum(),v7=diff[:,2].sum(),third=diff[:,3].sum(),
                    **dict(zip(coins,coins0)),hype=abs(z['hold'][i,a:b,3]).mean()/size))
    rowsave(effects,'steps.csv',step);rowsave(effects,'exposure.csv',exposure)
    rowsave(effects,'monthly.csv',monthly);rowsave(effects,'pairs.csv',pairs);rowsave(effects,'counter.csv',detail)
    store(effects/'counter.npz',dates=ds,nav=np.stack(nav),cal=np.stack(cal))
    finish(effects,dict(count=len(nav),replays=len(jobs)+len(extra0)*2+len(step),forward=0));print(verified(effects))
if __name__=='__main__':run()
