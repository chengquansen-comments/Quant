"""WX46B. Match both core notionals via independent full replays, overall and by era."""
from .z8_wx45_action import *
import time
L46=dest('wx46-era')
def match_spec(split):
    p=read_json(B46/'protocol.json')
    p.update(strategy_id='Z8.WX46B-'+('era'if split else 'flat'),variants={f'Z8.WX46B-{k}-'+('era'if split else 'flat')+'@1.0.0':k for k in centres},
      data_visibility=dict(a=verified(A45),b=digest(B46/'protocol.json'),script=digest(Path(__file__))))
    p['parameters'].update(match='全窗恒定和在入篮日重设一次两个方案分别重跑。按对应干预路径两核心实际平均名义占权益比单独配平。常数首猜1−候选均值/基准均值，误差除基准均值修正，最多四次，两仓误差均不超过0.10个百分点且合计不超过0.10个百分点。仅用敞口不按收益选配。原目标为上限，无负折扣，偏差超限原样记录。两段仍用同一个从头跑到尾的库存与高水位。预知均值的归因对照，不能用作候选。')
    return p
def path46(c,k,s='normal'):
    return B46/f'{c}-{s}-{k}.npz'
def read46(c,k,s='normal'):return dict(np.load(path46(c,k,s)))
def run(split=False):
    folder=L46 if split else C46
    folder.mkdir(exist_ok=True);freeze(folder,match_spec(split));print('sealed',flush=True)
    d.boot(d.state())
    seg=spans[1:]if split else spans[:1]
    def avg(a):return np.array([a['book'][l:h,6:8].mean(0)/size for _,l,h in seg])
    code=inspect.getsource(replay45)
    assert code.count('goal[:]=flat')==1
    code=code.replace('goal[:]=flat','goal[:]=flat[int(i>=982) if len(flat)>1 else 0]')
    env=dict(globals());exec(compile(code,'<WX46 matched>','exec'),env)
    m=[];log=[];sources=[]
    for c,k in product(cost,centres):
        while not path46(c,k).exists():time.sleep(1)
        b=read46(c,'J');ref=read46(c,k);target=avg(ref);gross=avg(b)
        sources.append(dict(cost=c,key=k,sha=digest(path46(c,k))))
        frac=np.clip(1-target/gross,0,.95)
        for j in range(4):
            x=env['replay45'](c,'flat',flat=frac)
            diff=avg(x)-target
            ok=(abs(diff).max(1)<=.001)&(abs(diff.sum(1))<=.001)
            for n,(ph,l,h)in enumerate(seg):
                log.append(dict(cost=c,key=k,phase=ph,iteration=j+1,cutC=frac[n,0],cutV=frac[n,1],goalC=target[n,0],goalV=target[n,1],errC=diff[n,0],errV=diff[n,1],errSum=diff[n].sum(),ok=int(ok[n])))
            if ok.all()or j==3:break
            frac=np.clip(frac+diff/gross,0,.95)
        store(folder/f'{c}-{k}.npz',**x)
        a=metrics46(x,b,c,k,'era'if split else 'flat')
        for row,(ph,l,h)in zip(a,spans):
            pair=funds.core.stats(ref,x,l,h)
            row.update(vsFlat=pair['relative'],ddDiff=pair['dd']-row['dd'],nDiff=pair['n15']-row['n15'],captureRatio=pair['capture'],valid=int(ok.all()))
        m.extend(a);print(c,k,j+1,ok,flush=True)
    for name,v in [('metrics',m),('tuning',log),('sources',sources)]:rowsave(folder,name+'.csv',v)
    finish(folder,dict(paths=len(sources),orders=False,forward=0));print(verified(folder))
if __name__=='__main__':
    import sys
    run('--era'in sys.argv)
