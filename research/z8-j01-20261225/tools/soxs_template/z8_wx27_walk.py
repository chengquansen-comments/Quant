"""WX27C / WX28B. Expanding refits and contributions beyond elapsed time and fixed-window controls."""
from .z8_wx27_events import *
def configW():
    p=read_json(raw27/'protocol.json')
    p.update(strategy_id='Z8.WX27C-WX28B-walk',data_visibility=dict(state=verified(raw27),up=verified(events27),down=verified(events28),script=digest(Path(__file__))),
     variants={'Z8.WX27C-WX28B-'+q+'@1.0.0':q for q in ['base','time','response','both','roll','max','signed','nodays']})
    p['parameters'].update(model='在已冻结结果标签上测试：上涨背景为63和5期均正；高位放量背景与前述一致；回落为两个五期均跌，包含等额方向不一致的样本。强基准为持仓、仓别、四周期动量及波动、离21高点、五行五期状态、MACD、21期波动力量、量比、前后两个固定五期推进和量价效率。时间组增加等额段耗时及变化，推进组增加当前等额推进和变化，联合组两者都有。主比较为联合组对时间组。全部成熟日期训练，测试按背景。按日等权并另测同一市场每H期只保留首个时点。额外观察各仓同一窗口的原模拟净贡献及上涨、下探。主统计为三市场联合。检验族按三种状态差和三项误差改善合并做Holm。分仓、双核心、其他控制事后不择优。')
    return p
def run():
    walk27.mkdir(exist_ok=True);freeze(walk27,configW());print('sealed',flush=True)
    O=dict(np.load(A25/'state.npz'));z=dict(np.load(raw27/'state.npz'));ds=O['dates']
    scores=[];tests=[];history=[];gates=[];folds=[];annual=[]
    for mode,q in settings()+[('roll',0),('stress',0)]:
        c='stress'if mode=='stress'else 'main';use='money'if mode in ['stress','roll']else mode
        if use=='sell':continue
        ids,t,h,d,Y,path,masks,groups,S,gap=get27(O,z,use,q)
        V=z[use];p=O['px'][:,ids];m=v26.indicators(p,0)
        basic=np.concatenate([features25(O,c,ids),gap[:,:,None],O[c+'5'][:,:,:5],m[:,:,[0,4,5]],V[:,:,[6,9,10]],(V[:,:,9]*np.exp(-V[:,:,6]))[:,:,None]],2)
        timings=np.stack([np.log(V[:,:,3]),V[:,:,5]],2);move=V[:,:,[0,2]]
        a=[basic,np.concatenate([basic,timings],2),np.concatenate([basic,move],2),np.concatenate([basic,timings,move],2)]
        sets=[]
        for tr,te in folds25(len(p),h,d):
            te=te[te<=1292]
            if not len(te):continue
            if mode=='roll':tr=tr[tr>=504+((te[0]-504)//126)*126-504]
            assert tr[-1]+h+d<te[0]
            folds.append(dict(mode=mode,q=q,begin=tr[0],last=tr[-1],mature=tr[-1]+h+d,test=te[0],end=te[-1]))
            sets.append((tr,te))
        assert np.array_equal(t,np.concatenate([b for a0,b in sets]))
        F=O[c+'power'];pnl=F[d+h:]-F[d:-h]
        target=np.concatenate([Y,(pnl[:,:,None]>0).astype(float)],2)
        pred=np.stack([np.concatenate([fit25(x,target,r,s)[0]for r,s in sets])for x in a])
        assert np.isfinite(pred).all()
        for key,(left,right,col)in comparisons.items():
            if key=='fire':valid=(S<=2)
            elif key=='stall':valid=masks['run']|masks['stall']|masks['broken']|masks['topRest']
            else:valid=masks['absorb']|masks['relay']|masks['other']
            for label,index in [('price',col),('pnl',4)]:
                obs=target[t,:,index];err=(pred[:,:,:,index]-obs)**2
                for scope,js in [('all',[0,1,2]),('core',[0,1]),('crypto',[0]),('v7',[1]),('third',[2])]:
                    if scope not in ('all','core')and (mode!='money'or q):continue
                    for ph in phases:
                        flag=valid[t]&np.isin(np.arange(3),js)&mask25(t,ph)[:,None]
                        for apart in [0,1]:
                            f=flag.copy()
                            if apart:
                                for j in js:f[:,j]&=np.isin(t,disjoint(t[f[:,j]],h))
                            days=f.any(1);ix=t[days]
                            if not len(ix):continue
                            e0=(err[:,days]*f[days]).sum(2)/f[days].sum(1)
                            v=e0.mean(1);gain=e0[1]-e0[3]
                            tag=dict(mode=mode,q=q,task=key,target=label,scope=scope,phase=ph,apart=apart)
                            scores.append(dict(**tag,n=len(ix),count=f.sum(),rate=mean(obs[f]),base=v[0],time=v[1],move=v[2],both=v[3],
                              vsTime=1-v[3]/v[1],vsBase=1-v[3]/v[0],timeOnly=1-v[1]/v[0],moveOnly=1-v[2]/v[0],
                              auc0=auc(obs[f],pred[1,:,:,index][f]),auc=auc(obs[f],pred[3,:,:,index][f])))
                            if ph=='all'and mode in ['money','stress']and not q and not apart:
                                tests.append(dict(**tag,**inference(ix,gain)))
                                yrs=np.array([s[:4]for s in ds[ix]])
                                for year in np.unique(yrs):
                                    select=yrs!=year
                                    if select.any():annual.append(dict(**tag,year=year,gain=gain[select].mean()/e0[1,select].mean()))
                                if scope=='all':
                                    for i,j in zip(*np.nonzero(f)):
                                        history.append(dict(mode=mode,task=key,target=label,market=names[j],i=t[i],day=ds[t[i]],outcome=obs[i,j],base=pred[0,i,j,index],time=pred[1,i,j,index],both=pred[3,i,j,index]))
        print(mode,q,flush=True)
    for mode in ['money','stress']:
        g=[q for q in tests if q['scope']=='all'and q['target']=='price'and q['mode']==mode]
        for s in [events27,events28]:
            for r in data(s,'contrast'):
                if all(r[k]==v for k,v in dict(phase='all',apart='0',scope='all',part='all',mode='money',q='0').items()):
                    g.append(dict(task=r['task'],p63=float(r['p63']),p126=float(r['p126']),target='state'))
        holm(g)
        for r in g:
            gates.append(dict(mode=mode,target=r['target'],task=r['task'],p63=r['p63'],p126=r['p126'],holm=r['adjusted'],pass_p=int(r['adjusted']<.05 and r['p126']<.05)))
    for r in tests:r.setdefault('adjusted',None)
    for k,v in [('scores',scores),('inference',tests),('predictions',history),('year',annual),('folds',folds),('gates',gates)]:rowsave(walk27,k+'.csv',v)
    finish(walk27,dict(n=len(history),forward=0));print(verified(walk27))
if __name__=='__main__':run()
