"""MS157T. Fourth-round post-hoc deletion only. Ineligible for selection."""
from .z8_mtk_fit_r2 import *
staged=home/'04c-gear-only'
gkey='157T';single=Rule(attack='two',compact=True)
def run():
    if check(staged):return
    assert check(dirs[3])
    freeze(staged,'157T',[plan,*dirs],dict(posthoc=True,selection=False,versions=[diag(gkey),diag(gkey+'-risk')],model=asdict(single),purpose='第四轮附加消融。第三轮发现两档进攻后，单独去掉普通和保护后两种补空改动，只留首次1.2、连续1.4。事后指定不可替代原入选项，额外计入试验族。其余双成本原倍率与训练校准规则原样。'))
    try:
        rows=[]
        for c in costs:
            u=innerpass(staged,c,gkey,[single]*1300)
            base=sleeve(dirs[0],c,'129E')
            np.testing.assert_array_equal(u['timing'],base['timing'])
            for field in ['short','executed']:
                assert table(staged,c+'-'+gkey+'-'+field)==table(dirs[0],c+'-129E-'+field)
            x,t,m0=execute_book(c,gkey,single,u,minute=True)
            persist(staged,c,gkey,'raw',x,t,m0)
            y=full(c,'E')
            higher=vol(x)>=vol(y)
            best=(abs(vol(x)/vol(y)-1)if higher else abs(vol(y)/vol(x)-1),1.075,x,t,m0,y)
            s=1.075;gap=best[0];steps=[[s,gap]]
            for i in range(4):
                if best[0]<=.005:break
                slope=(1.+gap)/s
                if i:
                    p0,d0=steps[-2];slope=np.clip((gap-d0)/(s-p0),.15,2.)
                s=float(np.clip(s-gap/slope,.8,1.075))
                if min(abs(s-t0[0])for t0 in steps)<1.e-9:break
                if higher:
                    q,t0,m=execute_book(c,gkey,single,u,scale=s,minute=True)
                    b=y;gap=vol(q)/vol(y)-1.
                else:
                    with ProcessPoolExecutor(1)as pool:b=pool.submit(baseline,c,s).result()
                    q,t0,m=x,t,m0;gap=vol(b)/vol(x)-1.
                steps.append([s,gap])
                if abs(gap)<best[0]:best=(abs(gap),s,q,t0,m,b)
            err,scale,q,t0,m,b=best
            persist(staged,c,gkey,'risk',q,t0,m);storepath(staged,c+'-'+gkey+'-standard',b)
            rows.append(dict(key=gkey,cost=c,scale=scale if higher else 1.075,reference=1.075 if higher else scale,matched=int(err<=.005),gap=err,trials=steps,peak=max(downside(q,m)[1])))
        save(staged,'fit',rows)
        end(staged,'同一短仓订单逐笔对齐，仅外层档位改变。只作事后机制归因。',selected=lead())
    except Exception as err:failed(staged,err);raise
if __name__=='__main__':run()
