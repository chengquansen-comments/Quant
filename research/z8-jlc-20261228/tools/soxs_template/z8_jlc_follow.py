"""A separate frozen interaction experiment. Use simple principal-based sizing."""
from .z8_jlc_series import *
from . import z8_jlc_ledger as original7,z8_jlk_follow as merge5
from .z8_jlc_checks import E7
from .z8_jlc_semi import boot7,sv
from .z8_jlc_crypto import compact,targets,shrink
D7=path7('joint')
joint7={
 'JLC38':model(v='unified50',t='face'),'JLC39':model(v='unified',t='face'),
 'JLC40':model(v='strict',t='face'),'JLC41':model(v='merge',t='face'),
 'JLC42':model(v='strict50',t='face'),'JLC43':model(v='no50',t='face'),
 'JLC44':model(v='floor',t='face'),'JLC45':model(v='joint',t='face'),
 'JLC46':model('now','unified50','face'),'JLC47':model('event','unified50','face'),
 'JLC48':model('single','unified50','face'),'JLC49':model('now','merge','face')}
for k in ['JLC24','JLC38','JLC39','JLC41']:
    for suffix,mode in [('L','lower'),('H','higher')]:
        joint7[k+suffix]=(*(trials7|joint7)[k][:2],mode)
neighbors7=near7|{'JLC24':['JLC24L','JLC24H'],'JLC38':['JLC38L','JLC38H','JLC39','JLC42'],
    'JLC39':['JLC39L','JLC39H','JLC38','JLC40'],'JLC41':['JLC41L','JLC41H']}
all7=trials7|joint7
def units7(a):
    if a[1]!='merge':return size7(a)
    return dict(groups=18,signals=27,inside=1,layers='6|8|1|3',items='8|13|1|5')
def folder(k):return D7 if k in joint7 else src7(k)
def tcase(k):return path7('test-'+k.lower())
def rcase(k):return path7('withdraw-'+k.lower())
def view7(c,k,s='normal'):
    if k in ctrl:return ledger(c,k,s)
    f=folder(k) if s=='normal'else tcase(k)
    return dict(np.load(f/f'{s}-{c}-{k}.npz'))
def sized(c,a,s='normal',scale=None):
    if a[1]!='merge'and a[2]not in ('lower','higher'):return play7(c,a,s,scale)
    if a[1]=='merge':custom=merge5.leg5(c,'merge')
    else:custom=None
    if a[2] not in ('lower','higher'):return play7(c,a,s,scale,custom=custom)
    haircut=.75 if a[2]=='lower'else 1.25
    source=only(inspect.getsource(original7.play7),"elif mode=='face':v[j]=min(ceiling,cap)","elif mode in ('lower','higher'):v[j]=min(ceiling,cap*haircut)")
    ns=dict(vars(original7),haircut=haircut)
    exec(compile(source,'<simple amount>','exec'),ns)
    return ns['play7'](c,a,s,scale,custom=custom)
def solver7(c,k,s='normal',scale=None):
    if k in ctrl:return solver(c,k,s,scale)
    return sized(c,all7[k],s,scale)
def run_joint():
    detail=dict(hypothesis='看到JLC24较好后，检验第三仓只用正分排名和当期核准本金，与合并过热和弱势是否相互独立。保留月度排名、正分、第三仓退出义务与首2.5续5点节奏。以原1至1.5倍之间的半步作两侧扰动，0.75倍和1.25倍仅检验邻域。Merge直接复用上轮JLS59-Merge的半导体输入。',neighbors=neighbors7,review='检测JLC24、38、41三条固定代表。另保留首轮预先选中的JLC33、37。邻档不足不判通过。综合排名含全部试验，同经济路径去重。',counts={k:units7(a)for k,a in joint7.items()})
    seal7(D7,'joint',joint7,detail,[S7,C7,V7,P7,*batch,merge5.W])
    boot();rows=[]
    for k,a in joint7.items():
        for c in cost:
            x=sized(c,a);rows.append(saveone(D7,k,c,'normal',x))
    rowsave(D7,'index.csv',rows);finish(D7,dict(orders=False,forward=0));print(verified(D7))
if __name__=='__main__':
    try:run_joint()
    except Exception as e:record_failure(D7,e);raise

