"""WX46D. Falsification: withdraw only the live replay's two discretionary multipliers."""
from .z8_wx45_audit import *
from .z8_wx18_sleeves_r2 import panel
H46=dest('wx46-boost')
variants46=['boost','buffer']
def specH():
    p=read_json(D46/'protocol.json')
    p.update(strategy_id='Z8.WX46D-boost',variants={f'Z8.WX46D-{k}-{f}@1.0.0':[k,f]for k,f in product(variants46,['normal','flat','era'])},data_visibility=dict(source={f.name:verified(f)for f in [D46,panel]},script=digest(Path(__file__))))
    p['parameters'].update(extra='见到大量趋势损失后，追加结构反证，只撤原J01两核心的可选增强，不侵蚀原基础目标。按原J01单项或合并压力及增强同时存在，前后加密159/51日、33/7段，V7为154/61日、37/13段。boost沿用固定压力，buffer随63期水位收紧。直接读取每次回放当期动态cratio和vratio。折扣上界为1减倍率倒数，保留基础放大。新增增强超过许可部分先禁，既有首步2.5点，连续第二次起5点。恢复两次确认后5点，原倍率撤销即不压基础仓。双成本及延迟、半量、阻塞，重算本轮合族与两种配平，已知历史不择优。')
    return p
def run46d(c,k,s='normal',flat=None):
    code=inspect.getsource(replay45)
    def change(a,b):
        nonlocal code
        assert code.count(a)==1,a
        code=code.replace(a,b)
    change('src=inspect.getsource(active.replay)',"""src=inspect.getsource(active.replay)
    src=src.replace('def step(self,i,total,carry,reserve,common):','def step(self,i,total,carry,reserve,common,row):')
    src=src.replace('r=control38.step(i,total,carry,reserve,common)','r=control38.step(i,total,carry,reserve,common,row)')""")
    change('common,nav):','common,nav,row):')
    change('common,control.nav)','common,control.nav,row)')
    change('if flat is not None:goal[:]=flat',"""ratio=np.array([row['cratio'],row['vratio']])
        seen[i]=ratio
        limit=np.maximum(0.,1-1/ratio)
        if flat is not None:goal[:]=flat[int(i>=982) if len(flat)>1 else 0]
        else:goal=np.minimum(goal,limit)""")
    change("step=first if down[j]<1 else .10","step=.025 if down[j]<1 else .05")
    change('lock[j]-.10','lock[j]-.05')
    change('        effective=raw*(1-lock)',"""        if flat is None:lock[:]=np.minimum(lock,limit)
        effective=raw*(1-lock)""")
    seen=np.zeros((1300,2));env=dict(globals(),seen=seen)
    exec(compile(code,'<WX46D addon>','exec'),env)
    x=env['replay45'](c,'metal'if k=='boost'else 'earth',s,flat)
    x['mult']=seen
    if flat is None:assert np.min(seen*(1-x['trace45'][:,6:8]))>=1-1.e-8
    return x
def run():
    H46.mkdir(exist_ok=True);freeze(H46,specH());print('sealed',flush=True)
    d.boot(d.state());stats=[];pairs=[];test=[];ret={};names0=keys45+variants46
    for c in cost:
        dates=np.load(base22/(c+'.npz'))['dates'].tolist()
        paths={k:read46(c,k)['nav']for k in keys45}
        for s in ['normal','delay','half','stuck']:
            b=read46(c,'J',s)
            for k in variants46:
                x=run46d(c,k,s);stats+=metrics46(x,b,c,k,s);store(H46/f'{c}-{s}-{k}.npz',**x)
                print(c,s,k,flush=True)
                if s!='normal':continue
                paths[k]=x['nav']
                for name,seg in [('flat',spans[:1]),('era',spans[1:])]:
                    def avg(z):return np.array([z['book'][l:h,6:8].mean(0)/size for _,l,h in seg])
                    target=avg(x);gross=avg(b);frac=np.clip(1-target/gross,0,.95)
                    for j in range(4):
                        y=run46d(c,k,flat=frac)
                        diff=avg(y)-target;ok=(abs(diff).max(1)<=.001)&(abs(diff.sum(1))<=.001)
                        if ok.all() or j==3:break
                        frac=np.clip(frac+diff/gross,0,.95)
                    store(H46/f'{c}-{name}-{k}.npz',**y)
                    stats+=metrics46(y,b,c,k,name)
                    for n,(ph,l,h)in enumerate(seg):
                        pairs.append(dict(cost=c,key=k,phase=ph,case=name,ok=int(ok[n]),cutC=frac[n,0],cutV=frac[n,1],errC=diff[n,0],errV=diff[n,1],vsFlat=funds.core.stats(x,y,l,h)['relative']))
        ret[c]=np.column_stack([np.diff(paths[k])/paths[k][:-1]for k in names0])
        for i,k in enumerate(names0):
            p=paths[k];b=paths['J'];w={}
            for h,t in product([126,252],[False,True]):
                z=rb.windows(dates,p,b,h,t);w[str(h)+('T'if t else 'H')]=z['wins']/z['count']
            g=funds.core.groups(dict(nav=p),dict(nav=b))
            test.append(dict(cost=c,key=k,**w,**rb.dsr(ret[c],i,len(names0)),**rb.concentration(g),ex3=np.expm1(sum(g.values())-sum(sorted([max(v,0)for v in g.values()])[-3:]))))
    for name,rows in [('metrics',stats),('matched',pairs),('check',test),('pbo',[dict(n=n,pbo=rb.audit.pbo(ret,n,names0)['pbo'])for n in [6,8]])]:rowsave(H46,name+'.csv',rows)
    finish(H46,dict(orders=False,qualified=[],forward=0));print(verified(H46))
if __name__=='__main__':run()
