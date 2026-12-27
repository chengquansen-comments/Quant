"""Pre-register SW04 before invoking the local J01 simulator."""
from model import *
import hashlib
def protocol():
    a=wx.read_json(prior.out/'protocol.json')
    assert wx.verified(prior.out)=='ee0d687bed20375609dc4ac591705b8ba003a53124234cbe93bccb408dffb0f6'
    for name,h in a['data_visibility']['source'].items():
        path=UP/name if (UP/name).is_file() else Path('tools/soxs_template')/name
        assert wx.digest(path)==h,name
    for p in (panel,gas,alt,five,jm.root,f.root,f.extra,du.inputs.out):
        assert wx.verify(p)==a['data_visibility']['parents'][p.name]
    for name,h in wx.read_json(du.inputs.out/'results.json')['results']['cache'].items():
        assert wx.digest(du.inputs.raw/name)==h
    reg=wx.registration.configuration()
    assert reg['strategy']==base and not reg['orders_enabled']
    a.update(strategy_id='Z8.SW04',strategy_version='0.1.0',controls=controls,variants={**a['variants'],**rules})
    a['data_visibility'].update(
        upstream='c0f97f14399ad8415db5c5f747d98954cc7f1518',prior_SW03=wx.digest(prior.out/'results.json'),
        sw04={n:wx.digest(HOME/n)for n in ['model.py','study.py','causes.py','bounds.py']},
        inputs={t.name:wx.digest(t)for t in sorted(UP.glob('*.py'))})
    a['parameters'].update(primary=joint,family=keys,neighbors=neighbors,
       stage='此前研究已见，无独立前瞻。保留原24个路径含失败项，与新族累计审核，不对旧路径追认合格。原协议其余旧规则只解释上游。无委托、无自动切换。',
       rationale='旧仓经常阻碍恢复。先归还闲置额并在数日内递减保留，给新来源设连续可见观察期、稳定空间和更小分步，检验能否减少旧仓阻塞且不牺牲复利。按原逐日无恶化与双成本复利判据，不放松。',
       support='原先21期月首异名32次，连续同名合并26段。短分连正4/5/6次且当日63正分别23/22/21段，2倍确认且63和126均正17/16/15段。按原J01五日被动预留均正、当日核心不加与5日确认，主压42/41日15/14个月。主成本有被动预留可退且核心上升452日209段。仅一次天然气入选，保留前瞻限制。',
       design04='元组是归还记忆n、异名连正确认k、剩余观察h、是否扩至气。保留195，先退后建空白对照，水木各自和联合，六项、当次、全退被动，以及n=3/7、k=4/6。C=两核各自原目标总绝对名义正差之和。归还额取过去n日C线性衰减后的最大值，不超过原被动预留，0不退、负数全退。原195月首选排除后21期月首第一重置连正数。63正且满k才试0.5点，2k且63和126正时上限2.5点，已有仓每次最多增1点。失格每次退1点，连弱两日或换名退出，硬上限优先。旧库存及195目标逐项取大，先扣拟归还与原有增持步长，试验不超过最近h日最小剩余，已有仓可留至当前上限。C正则不增试验。旧仓在减不跨标的新买。',
       timing04='沿用原旧时钟与日线执行。delay保持旧路径作参照，现金回灌当天预留与真正被使用的上一期351申请，首期0。形成新试验用当日可见申请，pending只延一次。新增lag1同样延迟目标但消除报价分类与波动再次移位；V7仍为原净序列，不推断实际迟单结果。',
       checks04='按原整账收益、三对照、逐次两核恢复，另列同日双核均有正需求、未达1基点与更大差距、旧仓锁定下界和库存差。后者只作解释。重算旧delay现金对照，不覆盖上游。测试现金、归还、原生、固定、逐组/逐年/前三撤回、资产替换与双滚动时序外推。同仓等敞口仅事后归因。')
    return a

def job(q):
    c,k,tag,mode,sch,subs,ref=q
    file=out/'parts'/(c+'_'+k.replace('@','_')+'_'+tag+'.npz')
    stamp=wx.digest(out/'protocol.json')
    if file.is_file():
        with np.load(file) as z:
            assert z['stamp'].item()==stamp
            return {k:z[k]for k in z.files if k!='stamp'}
    res=playback(c,k,tag,mode,sch,subs,ref)
    buf=io.BytesIO();np.savez_compressed(buf,stamp=stamp,**res)
    wx.atomic_write(file,buf.getvalue())
    return res

def study():
    out.mkdir(exist_ok=True)
    wx.freeze(out,protocol())
    print('SW04 frozen',wx.digest(out/'protocol.json'),flush=True)
    aux,y=getdata(prior.out)
    # Cross-check qualification at every date by prefix on representative cuts.
    ds=aux['dates'].tolist()
    for ext in (0,1):
        for end in (601,982,1249):
            m=signal(ds[:end],prices()[1][:end-len(ds)],ext)[0]
            np.testing.assert_allclose(qualify(m,leaders(())[:end]),observation((),ext)[:end],equal_nan=True)
    aux['watch']=observation((),1);aux['incumbent']=np.asarray(leaders(()))
    use=[(c,k,t)for c,k,t in y if (t=='normal' and k in prior.keys) or k in [base,no,prior.joint] or (k==cash0 and t!='delay')]
    data={q:y[q]for q in use}
    for c in costs:
        data[c,cash0,'delay_legacy']=y[c,cash0,'delay']
        data[c,cash3,'delay_legacy']=y[c,prior.cash,'delay']
    del y
    log=[dict(cost=c,key=k,scenario=t,source='SW03',schedule={},sub=[])for c,k,t in data]
    state=f.prepare()
    def tasks(ks,tags,mode='compound'):
        return [(c,k,t,mode,None,())for k in ks for c in costs for t in tags]
    def batch(jobs):
        fut=[]
        for c,k,t,m,sch,sub in jobs:
            if (c,k,t) in data:raise ValueError((k,t))
            link={cash:joint,cash0:base,cash3:prior.joint}.get(k)
            ref=data[c,link,t]['book'][:,:3] if link else None
            fut.append(pool.submit(job,(c,k,t,m,sch,sub,ref)))
        for (c,k,t,m,sch,sub),fn in zip(jobs,fut):
            data[c,k,t]=fn.result()
            log.append(dict(cost=c,key=k,scenario=t,source='SW04',schedule=sch or {},sub=sub))
            if len(log)%10==0:print(len(log),flush=True)
    with ProcessPoolExecutor(4,initializer=init,initargs=(state,)) as pool:
        batch(tasks(rules,['normal']))
        plans=robust.analyze(ds,data,keys,neighbors,groups,True)
        jobs=tasks([joint],shocks)+tasks([joint,base,no],['lag1'])+tasks([joint,blank,water,wood],['fixed'],'fixed')
        jobs+=tasks([cash],['normal'])+tasks([cash0,cash3],['delay'])
        for c in costs:
            for label,sch in plans.items():jobs.append((c,joint,label,'compound',sch,()))
            for i,(l,h) in enumerate(groups):jobs.append((c,joint,'omit'+str(i),'compound',{l:base,h:joint},()))
            for yr in sorted(set(t[:4]for t in ds[:-1])):
                m=[i for i,t in enumerate(ds[:-1]) if t[:4]==yr]
                jobs.append((c,joint,'year'+yr,'compound',{min(m):base,max(m)+1:joint},()))
            for i,a in enumerate([(0,),(1,),(2,),(3,),(0,1,2,3)]):
                jobs.append((c,joint,'replace'+str(i),'compound',None,a))
        for tc in costs:
            d=np.log(data[tc,joint,'normal']['nav']/data[tc,base,'normal']['nav'])
            diff=[d[h]-d[l]for l,h in groups];sch={}
            for j in sorted(sorted([i for i,x in enumerate(diff)if x>0],key=lambda i:-diff[i])[:3]):
                l,h=groups[j];sch[l]=base;sch[h]=joint
            for c in costs:jobs.append((c,joint,'remove3_'+tc,'compound',sch,()))
        batch(jobs)
        batch(tasks([cash],shocks)+tasks([cash],['fixed'],'fixed')+tasks([cash,cash0],['lag1']))
        batch(tasks([joint,oldpool,water,wood,blank],['native'],'native'))
        batch(tasks([cash],['native'],'native'))
    assert len(data)==len(log)
    arr=dict(aux)
    for i,row in enumerate(log):
        row['index']=i
        p=data[row['cost'],row['key'],row['scenario']]
        for name,v in p.items():
            if row['scenario'] in ('normal','fixed','native','lag1','delay_legacy',*shocks) or name in ('nav','cal','gross','legs'):arr[f'{i}_{name}']=v
    buf=io.BytesIO();np.savez_compressed(buf,**arr)
    wx.atomic_write(out/'paths.npz',buf.getvalue())
    write_frozen(out/'index.json',log)
    print('SW04 complete',len(data),flush=True)
if __name__=='__main__':
    try:study()
    except Exception as exc:
        if (out/'protocol.json').is_file() and not (out/'failed_run.json').exists():write_frozen(out/'failed_run.json',dict(protocol_sha256=wx.digest(out/'protocol.json'),error=str(exc)[:300]))
        raise

