"""Third diagnostic wave: one severe-signal latch, no separate weak carry."""
from .z8_jlv_follow import *
from . import z8_jlv_review as phase1
from .z8_jlv_coin import unified as normal8
ends8=[path8('compact0'),path8('compact1')]
final8={'JLC60-'+k+suffix:spec(cr,v,b)for k,cr in [('P','pulse'),('Q','both'),('X','divonly')] for suffix,v,b in [
    ('','cool','ends'),('252','cool','long'),('B','spread','ends'),('B252','spread','long'),('351','cool','original')]}
whole8=all8|final8
def shape8(k):
    if k not in final8:return count8(all8[k])
    c,v,b=final8[k];z=count8(spec('cap',v,b))
    if c in ('divonly','pulse'):
        z['signals']-=1;z['items']='6|'+z['items'].split('|',1)[1]
    z['goal']=int(z['groups']<=18 and z['signals']<=28)
    return z
def generate(data,mode,remove=()):
    if mode not in ('divonly','pulse','both'):return normal8(data,mode,remove)
    def merged(x):
        warning=(mode in ('pulse','both')and x['break']) or (mode=='both'and x['weak'])
        return x|dict(div=x['div']or warning,weak=False,**{'break':False})
    changed={t:(row if any(l<=t<r for l,r in remove)else row|dict(legs=[merged(j) for j in row['legs']]))for t,row in data.items()}
    return normal8(changed,'same')
@lru_cache(None)
def extra_weight(c,cr):
    return asset7.targets(c,generate(minimal_panel(),cr))
def with_inputs(c,a,s='normal',scale=None,off=(),coin_override=None,leg_override=None):
    if coin_override is None:coin_override=extra_weight(c,a[0])
    return allocate(c,a,s,scale,off,coin_override,leg_override)
def archive8(k):return ends8[list(final8).index(k)%2]if k in final8 else source8(k)
def readall(c,k,s='normal'):
    if k in final8 and s=='normal':return dict(np.load(archive8(k)/f'normal-{c}-{k}.npz'))
    return read8(c,k,s)
def playall(c,k,s='normal',scale=None):
    if k in final8:return with_inputs(c,final8[k],s,scale)
    return recheck8(c,k,s,scale)
neighbors10=near9|{'JLC60-'+k+suffix:['JLC60-'+k+v for v in ('','252','B','B252','351')if v!=suffix]for k in ('P','Q','X')for suffix in ('','252','B','B252','351')}
note10=dict(why='前两轮显示保留顶部锁定很重要。针对相对弱势和放量降档的独立性，最后一次用母版原背离时钟替代第二个弱势状态。固定期限和价格恢复，BTC轮换与硬保护不变。新版本不改变开仓门槛，不增加新信号。沿用原有分步恢复及压力许可。仅有HYPE前样本支持背离和放量，所有结果保持观察。',
  modes='P仅在进攻时按背离或放量触发原暂停，Q进攻时把相对弱势也纳入暂停，X只保留背离。取消单独的0.25倍弱势档。19组与18组对照中顶部门槛、仓龄和风险上限相同。B为原TOP保留SPY而弱势分步切到SPY，cool是统一半仓或现金但保留原TOP锁定。无后缀为63和252，252为单长窗，351为原投票。',
  select='按两档较低Calmar，在目标18组28项以内复核总分最高者，另复核不放宽JLR96两档最大回撤且两档年化均不低的最优项，若无则不补。首位相对两基准分别撤回。原R保留为非取消弱势对照。未设邻域的版本一律不追认。',counts={k:shape8(k)for k in final8},near=neighbors10)
def runextra(i):
    out=ends8[i]
    try:
        seq=list(final8)[i::2]
        lock8(out,'compact'+str(i),final8,note10|dict(keys=seq),[sm,cy,P8,follow,support])
        boot();q=[]
        for k in seq:
            for c in cost:q.append(saveone(out,k,c,'normal',playall(c,k)))
        for cr in sorted({final8[k][0]for k in seq}):
            for c in cost:store(out/f'pre-{c}-{cr}.npz',w=extra_weight(c,cr))
        rowsave(out,'index.csv',q);finish(out,dict(orders=False,forward=0));print(verified(out))
    except Exception as e:record_failure(out,e);raise
def choices10():
    def stats(k,c):
        v=readall(c,k);nav=v['nav'];dd=max(1.-v['cal']/np.maximum.accumulate(v['cal']))
        return gate0.engine.nav_stats(nav,d34)['calmar'],nav[-1],dd
    base=[stats(parent,c)for c in cost]
    z={k:[stats(k,c)for c in cost]for k in final8 if shape8(k)['goal']}
    eligible=[k for k,v in z.items()if all(i[1]>=j[1] and i[2]<=j[2]+1e-10 for i,j in zip(v,base))]
    best=lambda pool:max(pool,key=lambda k:min(x[0]for x in z[k]))
    return list(dict.fromkeys([best(z)]+([best(eligible)]if eligible else [])))
def validate10(k):
    def prep(fn):
        return d.locally(fn,cm=SimpleNamespace(unified=generate),arms8=whole8,view8=readall,origin=archive8,solve8=playall,
                         allocate=with_inputs,count8=lambda a:shape8(k))
    prep(check)(k);prep(withdraw)(k);prep(withdraw)(k,parent)
if __name__=='__main__':
    which=sys.argv[1]
    if which.isdigit():runextra(int(which))
    elif which=='control':rerun('JLC60-R')
    else:
        picked=choices10();n=int(which[1:]);print(picked,flush=True)
        if n<len(picked):validate10(picked[n])

