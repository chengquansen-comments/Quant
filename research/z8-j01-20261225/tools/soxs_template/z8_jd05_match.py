"""Ex-post comparison at matched realized crypto notional and control concentration."""
from .z8_jd05_effects_r2 import *
fair=root.with_name('z8-jd05-match_20261226')
def run():
    fair.mkdir(exist_ok=True)
    p=read_json(runpath/'protocol.json');tests=[primary[1],primary[2]]
    p.update(strategy_id='Z8.JD05-match',variants={f'Z8.JD05-static{i}@0.1.0':k for i,k in enumerate(tests)}|{'Z8.JH-rel-remove@0.1.0':new[-2],'Z8.JH-short-remove@0.1.0':new[-1]},
      scoring='事后归因。将J01加密目标分前后段各乘一个恒定数，匹配JD02、JD03实际平均加密名义，三次反推仅取最后，偏差超过权益0.1点不认作匹配。对另两条HYPE对照各撤销自身贡献最大的1和3个共同决策月。不参与选优。',
      data_visibility=dict(parent=verified(runpath),script=digest(Path(__file__))))
    freeze(fair,p);boot(state())
    z=dict(np.load(runpath/'paths.npz'));ds=z['dates'].tolist()
    ix={(r['cost'],r['key']):i for i,r in enumerate(data(runpath,'metrics')) if r['scenario']=='normal'}
    rows=[];history0=[];nav=[];cal=[];omitted=[];prefix=[]
    for c in cost:
        a=arrays(c);j=ix[c,j1]
        avg=lambda b:np.array([b[l:h,6].mean()/size for _,l,h in spans[1:]])
        for k in tests:
            i=ix[c,k];goal=avg(z['book'][i]);ratio=goal/avg(z['book'][j])
            assert max(ratio)<=1.
            temp=dict(a,lim=a['lim'].copy())
            for step in range(3):
                for n,(_,l,h)in enumerate(spans[1:]):temp['lim'][0,l:h]=ratio[n]
                y,d,b,_=replay(c,j1,temp);got=avg(b)
                history0.append(dict(cost=c,key=k,step=step+1,pre=ratio[0],post=ratio[1],pre_gap=got[0]-goal[0],post_gap=got[1]-goal[1]))
                ratio=np.minimum(1.,ratio*goal/got)
            nav.append(y);cal.append(d)
            for ph,l,h in spans:
                u=z['nav'][i];gap=(z['book'][i,l:h,6]-b[l:h,6]).mean()/size
                rows.append(dict(cost=c,key=k,phase=ph,gap=gap,ok=int(abs(gap)<=.001),relative=(u[h]/u[l])/(y[h]/y[l])-1,
                    calmar=gate.engine.nav_stats(u[l:h+1],ds[l:h+1])['calmar']-gate.engine.nav_stats(y[l:h+1],ds[l:h+1])['calmar']))
        for k in new[-2:]:
            i=ix[c,k];inc=np.diff(np.log(z['nav'][i]/z['nav'][j]))
            months=[]
            for m in sorted(set(t[:7]for t in ds[hstart:-1])):
                t=[q for q in range(hstart,len(ds)-1)if ds[q][:7]==m]
                if sum(inc[t])>1.e-10:months.append((sum(inc[t]),min(t),max(t)+1,m))
            for top in [1,3]:
                if len(months)<top:continue
                selected=sorted(sorted(months,reverse=True)[:top],key=lambda x:x[1]);sch={}
                for _,l,h,m in selected:sch[l]=j1;sch[h]=k
                y=engine(c,k,schedule=sch)
                omitted.append(dict(cost=c,key=k,n=top,months=','.join(t[-1]for t in selected),relative=y.nav[-1]/z['nav'][j,-1]-1))
                prefix.append(y.nav)
    for name,r in [('matches',rows),('steps',history0),('controls',omitted)]:rowsave(fair,name+'.csv',r)
    store(fair/'cases.npz',dates=ds,nav=np.stack(nav),cal=np.stack(cal),controls=np.stack(prefix))
    finish(fair,dict(count=len(prefix)+len(history0),forward=0));print(verified(fair))
if __name__=='__main__':run()
