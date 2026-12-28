"""Second wave after the independent switch checks: keep the top latch."""
from .z8_jlv_review import *
follow=path8('follow')
# The same risk triggers as the first wave. No threshold search.
cases8={
 'JLC60-R':spec('same','cool','ends'),
 'JLC60-R252':spec('same','cool','long'),
 'JLC60-R126':spec('same','cool','mid'),
 'JLC60-Rfast':spec('same','cool','fast'),
 'JLC60-G':spec('same','spread','ends'),
 'JLC60-G252':spec('same','spread','long'),
 'JLC60-H':spec('cap','cool','ends'),
 'JLC60-H351':spec('cap','cool','original'),
 'JLC60-H252':spec('cap','cool','long'),
 'JLC60-Hflat':spec('cap','cash','ends'),
 'JLC60-Hpivot':spec('fresh','cool','ends'),
 'JLC60-L':spec('breakonly','cool','ends'),
 'JLC60-L351':spec('breakonly','cool','original'),
 'JLC60-L252':spec('breakonly','cool','long'),
 'JLC60-V':spec('breakonly','spread','ends'),
 'JLC60-V252':spec('breakonly','spread','long'),
 'JLC60-K':spec('watch','cool','ends')}
all8=arms8|cases8
def source8(k):return follow if k in cases8 else origin(k)
def scope8(k):
    return count8(all8[k])
def recheck8(c,k,s='normal',scale=None):
    if k in refs:return last7.solver7(c,k,s,scale)
    return allocate(c,all8[k],s,scale)
def read8(c,k,s='normal'):
    if k in cases8 and s=='normal':return dict(np.load(follow/f'normal-{c}-{k}.npz'))
    return view8(c,k,s)
def floor8(k):
    return min(gate0.engine.nav_stats(read8(c,k)['nav'],d34)['calmar']for c in cost)
def picks8():
    eligible=[k for k in cases8 if scope8(k)['goal']]
    return list(dict.fromkeys([max(cases8,key=floor8),max(eligible,key=floor8)]))
near9=near8|{
 'JLC60-R':['JLC56-cool','JLC60-R252','JLC60-R126','JLC60-Rfast'],
 'JLC60-G':['JLC56-spread','JLC60-G252','JLC60-R'],
 'JLC60-H':['JLC60-H351','JLC60-H252','JLC60-Hflat','JLC60-Hpivot'],
 'JLC60-L':['JLC60-L351','JLC60-L252','JLC60-V','JLC60-R'],
 'JLC60-V':['JLC60-V252','JLC60-L','JLC60-G']}
detail9=dict(reason='看到原顶部锁定删除后深回撤恶化，旧锁定保留，分别隔离锁定与防守动作。两窗倾斜用63和252，不再根据收益更换门槛。考虑18组28项的进攻终止版与保留独立背离的对照。严禁追认为样本外。',tests='按较低Calmar选本轮最高和18组28项内最高，去重。实配、执行压力、原生与13段撤回，另对其中最高者相对正式JLR96撤回。邻域未预设则不足。',neighbors=near9,counts={k:scope8(k)for k in cases8})
def rerun(k):
    g=lambda fn:d.locally(fn,arms8=all8,origin=source8,view8=read8,solve8=recheck8)
    g(check)(k);g(withdraw)(k)
    if k==picks8()[0]:g(withdraw)(k,parent)
def series():
    lock8(follow,'retain',cases8,detail9,part8+[P8,sm,cy,support])
    boot();rows=[]
    for k,a in cases8.items():
        for c in cost:rows.append(saveone(follow,k,c,'normal',allocate(c,a)))
    rowsave(follow,'index.csv',rows);finish(follow,dict(orders=False,forward=0));print(verified(follow),picks8(),flush=True)
if __name__=='__main__':
    if sys.argv[1]=='run':
        try:series()
        except Exception as e:record_failure(follow,e);raise
    else:
        i=int(sys.argv[1]);picks=picks8()
        if i<len(picks):rerun(picks[i])

