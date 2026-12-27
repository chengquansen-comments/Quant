"""Additional specificity and equal notional controls after initial results."""
from .z8_jy_integration_stress import *
X=root('specific')
focus2=['JY15','JY15R']
def special(c,k,mult=1.,mask=None,kind='C'):
    # Scale both core targets before the usual eligibility, reserve and stress checks.
    src=inspect.getsource(play)
    src=src.replace('w=w.copy();u=u.copy()','w=w.copy()*mult;u=u.copy()*mult')
    src=src.replace('not rule or not on[i]',"not rule or (not on[i] and remove!='C')")
    env=dict(globals(),mult=mult)
    exec(compile(src,'<intent>','exec'),env)
    return env['play'](c,k,off=mask or (),remove=kind)
def run():
    stage(X,'specific',dict(parent=verified(F),extra='追加反证，按原J01赢家布油各日撤第三仓相对195所有变动，保留C和V。按WXC15独立成交让价日及在下一收盘相对J01对数贡献最大三个正日，双成本较低排序，只撤当次报价。匹配总名义，JY15与15R分别对J01、原第三仓单项，缩小平均名义更高一侧的原核心信号与收益，复算第三仓与成交。纯敞口归因，不择收益。容限0.10个百分点，最多四次。',variants={k+'-'+s:'Z8.'+k+'-'+s+'@0.1.0'for k in focus2 for s in ['BNO','catch3','matched']}))
    boot();ds=d.du.dates;out=[];index=[];log=[]
    score=np.minimum.reduce([np.where(readp(c,'C')['trigger'].sum(1)>0,np.diff(np.log(readp(c,'C')['nav']/readp(c,'J01')['nav'])),0.)for c in cost])
    top=np.argsort(-score)[:3];assert score[top].min()>0
    for c,k in product(cost,focus2):
        orig=readp(c,'J01');x=readp(c,k);t=grid[k][0]
        for lab,mask,kind in [('catch3',[(int(i),int(i)+1)for i in top],'C'),('BNO',[(i,i+1)for i,r in enumerate(orig['asset'])if r=='BNO'],'T')]:
            z=special(c,k,mask=mask,kind=kind)
            f=f'{c}-{k}-{lab}.npz';store(X/f,**z)
            index.append(dict(cost=c,key=k,case=lab,file=f,excluded=len(mask),dates=','.join(ds[i]for i,h in mask)if lab=='catch3'else 'BNO'))
            print(f,flush=True)
        mean=lambda a:a['book'][:,8].mean()/size
        for ref in ['J01',t]:
            b=readp(c,ref);left=mean(x)>mean(b);scaled=k if left else ref
            high=x if left else b;target=min(mean(x),mean(b));den=high['book'][:,6:8].sum(1).mean()/size
            q=1-(mean(high)-target)/den
            for it in range(4):
                q=float(min(1.,q));z=special(c,scaled,mult=q);e=mean(z)-target
                log.append(dict(cost=c,key=k,ref=ref,it=it,scaled=scaled,mult=q,gap=e))
                if abs(e)<=.001:break
                if it<3:q-=e/den
            a,b0=(z,b)if left else (x,z)
            f=f'{c}-{k}-match-{ref}.npz';store(X/f,nav=z['nav'],book=z['book'],cal=z['cal'])
            out.append(dict(cost=c,key=k,ref=ref,scaled=scaled,mult=q,gap=e,ok=int(abs(e)<=.001),gross=mean(a),base=mean(b0),relative=a['nav'][-1]/b0['nav'][-1]-1))
            print(f,q,e,flush=True)
    for f,v in [('matches',out),('index',index),('diagnostics',log)]:rowsave(X,f+'.csv',v)
    finish(X,dict(orders=False,forward=0));print(verified(X))
if __name__=='__main__':run()
