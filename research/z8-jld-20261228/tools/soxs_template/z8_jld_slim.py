"""Post-diagnosis factor deletions. No market thresholds introduced."""
from .z8_jld_check import *
simple=here('simplify')
light={}
for key in main4:
    for suffix,options in [('Z',dict(bonus=False)),('P',dict(fixed=1.)),('G',dict(aging=False,vote=True)),('M',dict(aging=False,bonus=False))]:
        light[key+'-'+suffix]=proposals[key]|dict(aging=True,bonus=True,fixed=1.075)|options
light['JLS54-G0']=proposal4('open',vote=True)|dict(aging=False,bonus=True,fixed=1.075)
light['JLS54-Z0']=proposal4('open')|dict(aging=True,bonus=False,fixed=1.075)
def measure4(a):
    z=counts4(a|dict(vote=False)) if not a.get('aging',True) else counts4(a)
    if not a.get('aging',True):
        z['groups']+=int(a['vote'])-1;z['signals']+=int(a['vote'])-1
    assert z['groups']<=20 and z['signals']<=35
    return z
lock4=d.locally(seal4,counts4=measure4)
def slim(c,a,s='normal',scale=None):
    src=inspect.getsource(sim4)
    src=only(src,'        text=getter(fn)',"""        text=getter(fn)
        if fn is ages and not a['aging']:
            text=only(text,'cut=level*.125;','cut=np.zeros(2);')
        if not a['bonus'] and fn.__name__=='budget_bind' and 'if free and not zero:'in text:
            text=only(text,'if free and not zero:','if False:')""")
    env=dict(globals());exec(compile(src,'<deletion>','exec'),env)
    x=env['sim4'](c,a,s,a['fixed']if scale is None else scale)
    if not a['aging']:assert np.all(x['ages'][:,2:4]==0.)
    if not a['bonus']:assert np.max(x['allocation'][:,18:20])<=1.+1.e-9
    return x
def redo():
    try:
        lock4(simple,'deletions',light,dict(why='首批未能同时保收益和深度，追加结构消融，不继续搜索阈值。Z删除双核增强，P删除1.075初始放大，G去双核心连续仓龄折扣并保留原投票，M去仓龄与增强。G0、Z0先单独验证对应删减。持续记录模拟库存年龄供检查，去仓龄版不以它作决策。保守计数，仓龄只扣一组一项，固定增强去除不再降计。'),batchdirs+[auditdir,stage0])
        boot();q=[]
        for k,a in light.items():
            for c in cost:q.append(saveone(simple,k,c,'normal',slim(c,a)))
        rowsave(simple,'index.csv',q);finish(simple,dict(orders=False,forward=0));print(verified(simple))
    except Exception as e:record_failure(simple,e);raise
if __name__=='__main__':redo()

