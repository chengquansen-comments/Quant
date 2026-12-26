"""Sequential SW03 experiment after observing SW02. Full trial registry retained."""
from study_r2 import *
import strategy_r2 as s,study_r2 as st
from measure import getdata
import study03 as prev
out=R/'z8-sw03-fix_20261226'
def variant(t):return 'Z8.SW03-'+t+'@0.1.1'
joint,water,wood,cash,oldpool=[variant(t) for t in ('nursery','recall','scout','cash','six')]
water=prev.water
neighbors=[variant(t) for t in ('release50','release150','budget3','budget7')]
design3={joint:(1,.05,1),water:(1,0,0),wood:(0,.05,1),oldpool:(1,.05,0)}
design3.update(dict(zip(neighbors,[(.5,.05,1),(1.5,.05,1),(1,.03,1),(1,.07,1)])))
keys=[base,joint,*list(design3)[1:],*[k for k in prev.keys[1:] if k not in design3]]
controls=[base,joint,cash,cash0,no]
@lru_cache(None)
def leaders(sub):
    ds,px,*_=prices(sub)
    sc=signal(ds,px,False)[1][:,:6,2]
    selected=[]
    for i,d in enumerate(ds):
        if not i or ds[i-1][:7]!=d[:7]:
            ok=np.flatnonzero(sc[i]>0)
            lead=int(ok[np.argmax(sc[i,ok])])if len(ok)else -1
        selected.append(lead)
    return selected

def priority_sleeve(policy):
    # Expose the previous target to the new proposal before the original shared pace limit.
    src=inspect.getsource(s.sleeve)
    before="('raw=goals(old,cap,B,series[i])','raw=policy.select(i,old,cap,B,series[i])')"
    assert src.count(before)==1
    src=src.replace(before,"('raw=goals(old,cap,B,series[i])','policy.last=last;raw=policy.select(i,old,cap,B,series[i])')")
    env=dict(vars(s))
    exec(src,env)
    return env['sleeve'](policy)

class Nursery(prev.Nursery):
    def active(self,i):return self.series[self.offset+i] in design3
    def custom(self,i):return design3.get(self.series[self.offset+i],prev.design3.get(self.series[self.offset+i]))
    def ceiling(self,i,cap):
        if self.custom(i) is None:return super().ceiling(i,cap)
        return cap
    def select(self,i,old,cap,B,feature):
        opt=self.custom(i)
        if not self.active(i):return super().select(i,old,cap,B,feature)
        release,limit,ext=opt
        raw=np.zeros(len(old));raw[:6]=du.guard.goals(old[:6],cap,B,feature)
        prev=np.asarray(old)
        # Core has the first claim on unused room. Existing 195 orders retain their priority.
        spare=cap-np.maximum(raw,prev).sum()-release*self.call[max(0,self.offset+i-self.lag)]
        row=marks(self.sub,ext)[self.offset+i]
        j=int(row[0])
        if limit>0 and j>=0 and j!=leaders(self.sub)[self.offset+i] and raw[j]<=1.e-10:
            scout=grow(old,min(limit,cap),row,5)[j]
            pace=.025 if self.last<=1.e-10 else .05
            gap=max(0.,pace-np.maximum(0.,raw-prev).sum())
            raw[j]=min(scout,max(0.,prev[j]+spare),prev[j]+gap)
            if raw[j]>prev[j]+1.e-10:
                assert np.maximum(0.,raw-prev).sum()<=pace+1.e-10
                assert np.maximum(raw,prev).sum()<=cap+1.e-10
        # Outstanding legacy inventory always counts. No simultaneous cross-name purchase.
        if np.any(prev>raw+1.e-10):raw=np.minimum(prev,raw)
        return raw.tolist()
    def idle(self,i,x):
        opt=self.custom(i)
        if opt is None:return super().idle(i,x)
        return max(0.,x-opt[0]*self.call[max(0,self.offset+i-self.lag)])

play=jm.locally(s.run,Policy=Nursery,sleeve=priority_sleeve,joint=joint,wood=wood,neighbors=neighbors,cash=cash)
def protocol():
    a=wx.read_json(prev.out/'protocol.json')
    a.update(strategy_id='Z8.SW03',strategy_version='0.1.1',controls=controls,variants={**a['variants'],**design3})
    a['parameters'].update(family=keys,primary=joint,neighbors=neighbors,
      stage='保留已见SW02和SW03原试验族。0.1.0曾在195过热关闭时允许同名试仓且共享步长。0.1.1只修正两项：按当月126期第一排除同名，195先占完整当日新增步长后才分给试验，原现金与无试验子项不变。退出仍按原比例保护，无新参数选择，独立前瞻0。',
      followup='SW03参数仅为被动预留释放系数、试验上限、天然气准入。冻结主值1、5%、开。保留195初始目标和原仓位上限，核心增量优先取未用空间；被动预留最多退回系数乘当日核心正增量。新增席只取当月21日正分第一且与195不同，用旧仓逐项与195目标取大后剩余并扣回核心所需。沿用SW02的1点、5/10次、半档全档及最多2.5点。旧仓有减持时不跨标的新增。旧仓继续占用。单机制、邻域和撤回同理。')
    a['data_visibility'].update(correction_parent=wx.verified(prev.out),correction_code=wx.digest(Path(__file__)))
    return a

def job(q):
    c,k,tag,mode,sch,subs,ref=q
    file=out/'parts'/(c+'_'+k.replace('@','_')+'_'+tag+'.npz')
    stamp=wx.digest(Path(__file__))
    if file.is_file():
        with np.load(file) as z:
            assert z['engine'].item()==stamp
            return {k:z[k]for k in z.files if k!='engine'}
    z=play(c,k,tag if tag in shocks else 'normal',sch,subs,mode,ref)
    buf=io.BytesIO();np.savez_compressed(buf,engine=stamp,**z)
    wx.atomic_write(file,buf.getvalue())
    return z

def execute3():
    out.mkdir(exist_ok=True)
    wx.freeze(out,protocol())
    print('SW03 frozen',wx.digest(out/'protocol.json'),flush=True)
    aux,y=getdata(prev.out)
    prior=[(c,k,t) for c,k,t in y if k in (base,no,cash0) or (t=='normal' and k in prev.keys)]
    data={q:y[q] for q in prior}
    del y
    log=[dict(cost=c,key=k,scenario=t,source='prior',schedule={},sub=[])for c,k,t in prior]
    ds=aux['dates'].tolist();state=f.prepare()
    def tasks(ks,tags,mode='compound'):
        return [(c,k,t,mode,None,())for k in ks for c in costs for t in tags]
    def batch(jobs):
        fut=[]
        for c,k,t,m,sch,sub in jobs:
            ref=data[c,joint,t]['book'][:,:3] if k==cash else None
            fut.append(pool.submit(job,(c,k,t,m,sch,sub,ref)))
        for (c,k,t,m,sch,sub),fn in zip(jobs,fut):
            data[c,k,t]=fn.result()
            log.append(dict(cost=c,key=k,scenario=t,source='SW03',schedule=sch or {},sub=sub))
            if len(log)%10==0:print(len(log),flush=True)
    with ProcessPoolExecutor(4,initializer=init,initargs=(state,)) as pool:
        batch(tasks([k for k in design3 if k!=water],['normal']))
        plans=robust.analyze(ds,data,keys,neighbors,groups,True)
        tasks2=tasks([joint],shocks)+tasks([joint],['fixed'],'fixed')+tasks([cash],['normal'])
        for c in costs:
            for label,sch in plans.items():tasks2.append((c,joint,label,'compound',sch,()))
            for i,(l,h) in enumerate(groups):tasks2.append((c,joint,'omit'+str(i),'compound',{l:base,h:joint},()))
            for yr in sorted(set(t[:4]for t in ds[:-1])):
                m=[i for i,t in enumerate(ds[:-1]) if t[:4]==yr]
                tasks2.append((c,joint,'year'+yr,'compound',{min(m):base,max(m)+1:joint},()))
            for i,a in enumerate([(0,),(1,),(2,),(3,),(0,1,2,3)]):
                tasks2.append((c,joint,'replace'+str(i),'compound',None,a))
        for tc in costs:
            d=np.log(data[tc,joint,'normal']['nav']/data[tc,base,'normal']['nav'])
            diff=[d[h]-d[l]for l,h in groups];sch={}
            for j in sorted(sorted([i for i,x in enumerate(diff)if x>0],key=lambda i:-diff[i])[:3]):
                l,h=groups[j];sch[l]=base;sch[h]=joint
            for c in costs:tasks2.append((c,joint,'remove3_'+tc,'compound',sch,()))
        batch(tasks2)
        batch(tasks([cash],shocks)+tasks([cash],['fixed'],'fixed'))
        batch(tasks([joint,oldpool],['native'],'native'))
        batch(tasks([cash],['native'],'native'))
    assert len(data)==len(log)
    arr=dict(aux)
    for i,row in enumerate(log):
        row['index']=i
        p=data[row['cost'],row['key'],row['scenario']]
        for name,v in p.items():
            if row['scenario'] in ('normal','fixed','native',*shocks) or name in ('nav','cal','gross','legs'):arr[f'{i}_{name}']=v
    buf=io.BytesIO();np.savez_compressed(buf,**arr)
    wx.atomic_write(out/'paths.npz',buf.getvalue())
    write_frozen(out/'index.json',log)
    print('SW03 complete',len(data),flush=True)
if __name__=='__main__':
    try:execute3()
    except Exception as exc:
        if (out/'protocol.json').is_file() and not (out/'failed_run.json').exists():write_frozen(out/'failed_run.json',dict(protocol_sha256=wx.digest(out/'protocol.json'),error=str(exc)[:300]))
        raise

