"""Post-diagnosis safety control for an inseparable V7 target. No promotion from this follow-up."""
from .z8_jyp_lock_check import *
alt={'JYP09':'JYP05','JYP10':'JYP06'}
alts={k+p:choices[src+p] for k,src in alt.items()for p in ('','-B85','-B95')}
def exfolder(k):return dest(k.lower()+'-r1')
def postseal(f,tag,spec):
    z=roster|{k:pid(k)for k in alts}
    d.locally(seal5,roster=z)(f,tag,spec)
def emergency():
    s=textwrap.dedent(inspect.getsource(Valve.apply))
    s=only(s,'super().apply(i,','Integration.apply(self,i,')
    s=only(s,'if live and before>limit and abs(plan).sum()>1e-12 and floor<1:',"""entry=floor
    base=need(0.) if before>limit else before
    if live and before>limit and before>base+1e-9:
        floor=0.
        limit=max(limit,base+1e-10)""")
    s=only(s,'assert 0<=q<=1 and np.all(abs(plan*q)+1e-9>=np.minimum(keep,abs(plan)))','assert 0<=q<=1 and (q+1.e-8>=entry or (before>self.spec["line"] and need(q)<before-1.e-9))')
    s=only(s,'self.rec.append(np.r_[i,before,after,floor,','self.rec.append(np.r_[i,before,after,entry,')
    ns=dict(globals());exec(compile(s,'<JYP09 ceiling>','exec'),ns)
    return type('Hard',(Valve,),dict(apply=ns['apply']))
def run(k):
    out=exfolder(k);postseal(out,k+'-r1',dict(archive=verified(L),inspect=verified(dest('audit-r1')),test='2021-11-09半量决策超线后追加，两臂同规则。继承05/06原规则和恢复步长。压力超过既定90%且确有可减少的新增压力时，V7按仍可承受的最大同比例申请，允许连带减小部分留存目标，旧仓始终继续计入。若既有占用已超线只阻止进一步恶化。不以当日价格事后改信号。85/95敏感性；纳入局部族，不作为晋升依据。',models=alts))
    fn=d.locally(sim5,Valve=emergency());boot();idx=[]
    for s in ['half','stuck','normal','single','half3','exOil','native']:
        if s=='native':nt.prepare_native()
        for c in cost:
            for name in ([k,k+'-B85',k+'-B95'] if s in ['normal','stuck']else [k]):
                key=alt[k]+name[len(k):]
                a=fn(c,key,s);f=f'{s}-{c}-{name}.npz'
                store(out/f,**a)
                idx.append(dict(key=name,cost=c,case=s,file=f))
                print(f,round(a['nav'][-1]/size,2),max(a['decision'][:,2]),max(a['limits'][:,4]),flush=True)
    rowsave(out,'index.csv',idx);finish(out,dict(orders=False,forward=0,qualified=[],paths=len(idx)));print(verified(out))
if __name__=='__main__':run(sys.argv[1])

