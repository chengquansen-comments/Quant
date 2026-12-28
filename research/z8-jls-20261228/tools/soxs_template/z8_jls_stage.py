"""JLS40-53. Isolate the role of recovery states; do not extrapolate to other periods."""
from .z8_jls_precision import *
def cond(k=1.5,power=2.5,age=12,only=('ATTACK',),radius=.5,sector='guarded'):
    return plan2(k,power,radius,age,sector)|dict(only=only)
subset={
 'JLS40':cond(),'JLS41':cond(1.),'JLS42':cond(2.),
 'JLS43':cond(power=2.),'JLS44':cond(power=3.),
 'JLS45':cond(age=10),'JLS46':cond(age=14),
 'JLS47':cond(radius=.45),'JLS48':cond(radius=.55),
 'JLS49':cond(1.5,only=('NORMAL',)),'JLS50':cond(1.5,only=None),
 'JLS51':cond(1.5,sector='unchanged'),'JLS52':cond(1.5,sector='firm'),
 'JLS53':cond(0.,power=3.,only=None)}
near3=neigh|neighbors2|{'JLS40':['JLS'+str(n)for n in range(41,49)],'JLS33':['JLS20','JLS53']}
def units3(a):
    u=units2(a);u['signals']+=int(bool(a.get('only')))
    assert u['groups']<=20 and u['signals']<=35
    return u
seal3=d.locally(seal,units0=units3)
allparams=mix|subset
dirs=map0|{k:place('stage'+str(n%2))for n,k in enumerate(subset)}
look=d.locally(view,map0=dirs,checkpath=newdir)
why3=why2|dict(primary='JLS40',family=subset,neighbors=near3,precision=note3,source='见第二轮后再诊断。按V7原状态划分，统一K限制导致常规期主成本V7少约61460 U。故只在ATTACK普通反弹许可期间启用K限制，硬性约束即时生效，结束沿原步长恢复，DEEP不发起该约束。与仅NORMAL、无条件和不限制分开。只增计既有状态引用，不改许可，不增独立恢复状态。禁止加入日期或HYPE条件。原ATTACK前段6个区间121日，目标K超过1/1.5/2约13/17/16段，全在前段。后段无样本不能宣称稳定。缩量沿用JLS33，两种资金度量均检查。38在预检查36项超限，未跑。')
def run3part(i):
    f=place('stage'+str(i))
    try:
        part0=dict(list(subset.items())[i::2])
        seal3(f,'stage'+str(i),subset,why3|dict(run=list(part0)),[stage0,D5,AU,*set(map0.values())])
        boot();rows=[]
        for k,v in part0.items():
            for c in cost:
                x=path3(c,v)
                m=np.load(stage0/'regime.npz')['state']
                if v['kmax']:
                    sel=np.isin(m,v['only']) if v['only'] else np.ones(1300,bool)
                    assert max(abs(x['goal'][sel,4:]@np.array([-3.,3.,1.])))<=v['kmax']+1e-8
                rows.append(saveone(f,k,c,'normal',x))
        rowsave(f,'index.csv',rows);finish(f,dict(orders=False,forward=0));print(verified(f))
    except Exception as exc:d.locally(fail,writer=writer)(f,exc);raise
if __name__=='__main__':
    key=sys.argv[1]
    if key.isdigit():run3part(int(key))
    else:validate(key,allparams,dirs,seal3,len(sys.argv)==2)

