"""JY34-37. Three-sleeve budget, daily decisions, no order authority."""
from .z8_jy_recombine_review import *
from . import z8_jy_recombine_guard as g33,z8_jy_recombine_verify as n33
import time,sys
from tools.market.jm8_v11 import write_frozen
def loc34(label):return R/('z8-jy34-'+label+'_20261227')
def pid(tag):return 'Z8.'+tag+'@0.1.0'
refs=['J01','JY31D','JY33L']
branches={'JY34':'','JY35':'W','JY36':'M','JY37':'F','JY37A':'WMF'}
trials={k+s:(v,pace) for k,v in branches.items() for s,pace in [('',.125),('s',.0625),('f',.1875)]}
tests=['single','stuck','half','half3','exOil']
base34=loc34('cycle');phase34=dict(np.load(study/'clock.npz'))
v34={k:pid(k)for k in trials}|{k:(j1 if k=='J01'else pid(k))for k in refs}
def ancestor(c,k,case='normal'):
    if k!='JY33L':return comp28(c,k,case)
    folder=D33 if case=='normal'else U33 if case in ('stuck','half')else F33
    return dict(np.load(folder/f'{c}-{case}-{k}.npz'))
def begin34(folder,label,extra):
    folder.mkdir(exist_ok=True)
    assert registration.configuration()['strategy']==j1 and not registration.configuration()['orders_enabled']
    p=read_json(P/'protocol.json') if label=='cycle' else read_json(base34/'protocol.json')
    p.update(strategy_id='Z8.JY34-'+label,strategy_version='0.1.0',variants=v34,controls={k:v34[k]for k in refs})
    if label=='cycle':
        ps=read_json(cat(E)/'JY28-33.binding.json')['seals']
        for f in [*packs,E]:assert verified(f)==ps[f.name]
        p['data_visibility']=dict(archives=ps,clock=digest(study/'clock.npz'),scripts={f.name:digest(f)for f in Path(__file__).parent.glob('z8_jy_recombine*.py')})
        p['parameters']=dict(family=trials,events=old.blocks,windows=spans,case=tests,parent='JY33L',native=[1206,1300],forward=0,
            intent='三仓共享一个冲击预算。权益先承担实仓、在途和换仓峰值，再给双核恢复，最后给第三仓。有趋势时保留许可内盈利仓。若承载改善仅来自降仓、转弱过早砍掉延续趋势或调拨增加积压则反证成立。',
            precheck='JY33L主成本原申报压力75/80/85%以上连续段数，无HYPE 37/31/32，有HYPE 13/8/4。第三仓有新增114/39段。合成21周期修复17/11段，扩张41/12段，转弱41/12段。旧币未退余额仅1/2段，不据此选界。压力线沿用80%，不寻优。全部额外主动减仓和恢复分步，硬限新增优先。',
            clock='纽约共同日收盘且当期UTC20已完成后。按历史WX02已完成日线的5/21、21/63、42/126三种相位，价格高于快线且快线不强为修复，均强为扩张，价弱线强为转弱，其余收缩。延迟用前期信号及已实现义务。延续345、WXC15首挂、余量及X109，小时不增信号，分钟只做模拟。V7沿用冻结上游日收益、持仓和保护时钟，第三仓次开代理，原生用已有94期独立起账成交模型。',
            soil='JY34从33L出发。按1.3倍既有极端向量、分档保证金和第三仓45%损失/15%保证金测算。以已持、待买和核心需求估算第三仓新增空间，不信用未卖出旧仓。按第三仓逐品种旧新净重合计算占用。若两核原始目标压力超过80%，对两核心按剩余承载比例限仓，与原仓龄约束逐腿取严。申报时先核V7旧新与第三仓，保留33L对加密新增上限。限额不保证消除存量缺口。',
            water='JY35在34上按上次目标未退出的数量、该日老仓超出现目标的部分和在途买入估算阻塞压力。取近5次峰值线性消退，动态扣减目标风险空间，已持峰值约束用原80%取严，避免重复扣账。',
            wood='JY36在34上，分核心按三个周期修复占比乘本次同向新增、未持有需求交集。先释放多余被动预留，保留2.5点缓冲，按缺口分步减第三仓新增，首次2.5点、后续5点。只归还统一池。无增量则按同速撤销额外限制。',
            fire='JY37在34上，当前仍有仓位的峰值浮盈乘该核心转弱周期占比形成缓冲，给回过半时保留完整权重，按回吐比例连续加权。两核共用压力上限。JY37A合并三个独立调节，水火缓冲取最大。预算折扣单日最多12.5点，首次半步，连续确认后全步，恢复同速，参数邻域6.25/18.75点。所有保留都不突破原目标。',
            audit='5主项、10邻档并入上一轮40条，双成本较低Calmar为选择值。逐期复合及固定执行分账。主项对J01、JY31D和JY33L分982/318期，原生94期，单移、加密减半、换仓阻塞、第三仓半量、去BNO重排。等名义按更高侧同比缩放双核并重算，误差0.10点，最多4次。13段正贡献扣账并逐段撤销本轮覆盖回到33L，逐年扣账。504期起每126期扩窗留一期隔离，六八块PBO、DSR、首尾126/252、双邻域。无独立前瞻不得晋升。')
        p['scoring']='维持原协议双成本主压年化较J01增加20点且回撤不深或回撤降5点且收益不降。另检验对33L收益回撤与压力是否同时改善，对31D披露机会成本。沿用z2-robustness@1.0.0全部门槛，无保险例外，PBO只对可重建本地族。'
    p['data_visibility'].update(code={f.name:digest(f)for f in Path(__file__).parent.glob('z8_jy_cyclefund*.py')})
    p['parameters']['current']=extra
    freeze(folder,p);print('frozen',folder,flush=True)
def blocks34(v):
    return np.array([v[:4].sum(),v[4:].sum()])
def extra34(before,target):
    return np.maximum(0.,abs(target)-np.where(target*before>0,abs(before),0.))
coeff34=.45+1.05*.15*.55+.01
def stress34(v):
    return guard.stress(abs(v),0.)
class Budget:
    def __init__(self,k,late,native,off):
        self.mod,self.pace=trials.get(k,('',.125))
        self.native=native;self.shift=int(late);self.offset=1206 if native else 0
        self.off=off;self.enabled=k!='JY33L'
        self.logs=[];self.limits=[];self.old={};self.series=[]
        self.last=None;self.prevgoal=None;self.last3=None;self.release=0.;self.hair=0.;self.sign=0;self.credit=0.
    def start(self,i,total,snap,common):
        assert i==len(self.logs)
        self.i=i;self.on=self.enabled and not any(l<=i<h for l,h in self.off)
        pos=snap[0]*snap[1]/total
        self.pos=pos;self.pending=snap[7]/total;self.common=common.copy()
        t=self.offset+max(0,i-self.shift)
        phases=np.array([[phase34[a+str(w)][t]for w in [5,21,42]]for a in ['crypto','semi']])
        inc=np.minimum(extra34(pos,common),extra34(self.last if self.last is not None else common,common))
        self.last=common.copy()
        need=blocks34(inc)@np.mean(phases==0,axis=1)
        cut=0.
        if self.prevgoal is not None:
            residual=np.minimum(extra34(self.prevgoal,pos),extra34(common,pos))
            cut=stress34(residual+self.pending) if (residual+self.pending).any() else 0.
        self.series.append(cut)
        water=max(x*(5-s)/5 for s,x in enumerate(self.series[:-6:-1]))
        high=np.maximum(snap[5],0.);back=np.minimum(high,np.maximum(0.,high-snap[4]))
        heldback=np.minimum(high,2*back)
        fire=blocks34(heldback)@np.mean(phases==2,axis=1)/total
        self.credit=max(water if 'W'in self.mod else 0.,fire if 'F'in self.mod else 0.) if self.on else 0.
        desired=need if self.on and 'M'in self.mod else 0.
        self.release+=np.clip(desired-self.release,-.05,.05 if self.release>1e-9 else .025)
        self.wood=self.release if self.on else 0.
        self.debit=0.;self.thirdcut=0.;self.owed=None
        self.log=[i,water,need,fire,self.credit,self.wood]
    def third(self,old,a,q,cap):
        if not self.on:return a
        v=np.asarray(old);x=np.asarray(a)
        peak=guard.stack(self.pos,self.common*(1-max(sum(abs(v)),cap)))+self.pending
        space=max(0.,(.8-stress34(peak))/coeff34-abs(v).sum())
        keep=np.where(x*v>0,np.sign(x)*np.minimum(abs(v),abs(x)),0.)
        inc=abs(x-keep).sum()
        if self.wood>1e-10:
            q['returning']=1;q['refund']=max(q['refund'],self.wood)
        if inc<=1.e-12:return a
        allowed=max(0.,min(space,inc-self.wood))
        self.thirdcut=inc-allowed
        return keep+(x-keep)*(allowed/inc)
    def account(self,universe,q,wanted,cl,eq):
        self.owed=sum((max(abs(q.get(s,0.)),abs(wanted[s])) if q.get(s,0.)*wanted[s]>=0 else abs(q.get(s,0.))+abs(wanted[s]))*cl[s] for s in universe)/eq
    def apply(self,i,raw,share,r,common,fv):
        assert self.owed is not None and self.owed+1e-9>=max(r['prior'],r['goal'])
        core=stress34(raw);occupied=self.owed*coeff34
        aim=1.-np.clip((.8-occupied-self.credit)/max(core,1e-12),0.,1.) if self.on and core>1e-10 else 0.
        s=int(np.sign(aim-self.hair))
        rate=self.pace*(1 if s==self.sign else .5)
        self.sign=s;self.hair+=np.clip(aim-self.hair,-rate,rate)
        if not self.on:self.hair=0.
        base=common.copy()
        if self.hair>1.e-12:
            common[:4]=np.sign(common[:4])*np.minimum(abs(common[:4]),abs(raw[:4])*(1-self.hair)/share)
            new=min(fv,1-self.hair)
            common[4:]*=new/max(fv,1.e-12);fv=new
        self.prevgoal=common*share
        self.logs.append(self.log+[self.thirdcut,self.owed,core,occupied,aim,self.hair,abs(base[:4]-common[:4]).sum()*share,abs(base[4:]-common[4:]).sum()*share,stress34(self.pos)+occupied,self.pending.sum()])
        return fv
    def remember(self,i,carry,row,common,eq):
        target=common[4:]*(1-row['reserve'])
        v=guard.stack(carry[4:]/eq,target)
        if self.on:v=np.maximum(v,guard.stack(self.pos[4:],target))
        self.old[i]=(v,self.owed if self.on else max(row['prior'],row['goal']))
    def limit(self,i,f0,held,add,eq):
        v,third=self.old[i]
        def check(z):
            w=guard.cleared(held,add,z,eq);w[4:]=v
            return guard.stress(w,third)
        before=check(f0);f=f0
        if before>.8+1e-10 and np.any(abs(add[:4])>1e-10)and f0>0:
            lo=0.;hi=f0
            if check(0.)<.8:
                for _ in range(16):
                    mid=(lo+hi)/2
                    if check(mid)<=.8:lo=mid
                    else:hi=mid
            f=lo
        assert 0<=f<=f0
        self.limits.append([i,f0,f,before,check(f),(f0-f)*sum(abs(add[:4]))*eq])
        return f
# Reuse frozen ledger hooks. Only the new Lab callbacks below modify requests.
def only(src,old,new):
    assert src.count(old)==1,(old,src.count(old))
    return src.replace(old,new)
def prep34(gate):
    src=inspect.getsource(ages)
    src=only(src,'        before=common.copy()','        gate.start(i,total,inv.data[i],common)\n        before=common.copy()')
    src=only(src,'        inv.rebalance(i,','        fv=gate.apply(i,target,share,r,common,fv)\n        inv.rebalance(i,')
    env=dict(globals(),gate=gate)
    exec(compile(src,'<JY34-held>','exec'),env)
    def plan():
        a=only(wat.source(),'            return a\n    anchor','            return gate.third(old,a,q,cap)\n    anchor')
        return only(a,'row=step.last=call.last','row=step.last=call.last;gate.remember(i,carry,row,common,eq)')
    edit={'        deploy=sum(abs(wanted[s])*cl[s] for s in universe)':'        gate.account(universe,q,wanted,cl,eq)\n        deploy=sum(abs(wanted[s])*cl[s] for s in universe)'}
    def native_bind():return d.locally(j.diag.clone(j.localguard.bind,edit),gate=gate)
    fn=inspect.getsource(build)
    fn=only(fn,'return j.diag.clone(f,edits|','return j.diag.clone(f,edits|edit|')
    fn=only(fn,'env.update(fixg=fixg,price28=price)','env.update(fixg=fixg,price28=lambda *args:d.locally(price(*args),gate=gate))')
    sim=d.locally(guarded() if gate.native else special(),limit33=gate.limit)
    env.update(wat=SimpleNamespace(source=plan),edit=edit,native_bind=native_bind,sim28=lambda kind:sim)
    if gate.native:
        gen=inspect.getsource(local.path_native)
        gen=only(gen,"mk=inspect.getsource(build).split","mk=src34.split")
        gen=only(gen,"    code=inspect.getsource(nt0.native)","    js=js.replace('g=j.localguard.bind','g=native_bind()')\n    code=inspect.getsource(nt0.native)")
        env.update(src34=fn,nt0=local.nt0,nt=local.nt)
        exec(compile(gen,'<JY34-native>','exec'),env)
        return env['path_native']
    exec(compile(fn,'<JY34-book>','exec'),env)
    return env['build']
def run34(c,k,s='normal',off=(),scale=None):
    gate=Budget(k,s=='single',s=='native',off)
    sim=prep34(gate)
    if s=='native':
        a,t,flags=sim(c,'JY31D')
        x=dict(nav=a['nav'],cal=a['calendar'],raw=a['raw'])
    else:
        x=sim(c,'JY31D','normal' if s=='exOil'else s,scale=scale,without=s=='exOil')
        if s=='exOil':assert 'BNO'not in x['assets']
    x['policy']=np.array(gate.logs);x['limits']=np.array(gate.limits)
    ret=np.diff(x['nav'])/x['nav'][:-1]
    y=x['raw'].sum(1)if s=='native'else x['book'][:,1:4].sum(1)
    np.testing.assert_allclose(ret,y/size,atol=1e-10)
    assert len(ret)==len(gate.logs)
    return x
def run():
    begin34(base34,'cycle','逐期重建JY33L并比对。正常、邻域和原生，基准仍为J01。')
    boot();rows=[]
    for c,k in product(cost,['JY33L',*branches,*[k for k in trials if k not in branches]]):
        t0=time.time();a=run34(c,k)
        if k=='JY33L':
            ref=ancestor(c,k)
            for z in ['nav','book','cal','limits']:np.testing.assert_allclose(a[z],ref[z],atol=1e-7,rtol=1e-9)
        name=f'{c}-{k}.npz';store(base34/name,**a)
        rows.append(dict(key=k,cost=c,file=name))
        print(c,k,round(time.time()-t0,1),round(a['nav'][-1]/size,3),flush=True)
    nt.prepare_native()
    for c,k in product(cost,['JY33L',*branches]):
        a=run34(c,k,'native')
        if k=='JY33L':np.testing.assert_allclose(a['nav'],np.load(F33/f'{c}-{k}-native.npz')['nav'],rtol=1e-9)
        name=f'native-{c}-{k}.npz';store(base34/name,**a)
        rows.append(dict(key=k,cost=c,file=name));print(name,flush=True)
    rowsave(base34,'index.csv',rows);finish(base34,dict(paths=len(rows),orders=False,qualified=[],forward=0));print(verified(base34))
if __name__=='__main__':run()

