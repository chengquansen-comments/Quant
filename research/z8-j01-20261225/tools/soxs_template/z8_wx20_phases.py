"""WX20C. Relative vs absolute opportunities, native J01 activity and full-period clocks."""
from .z8_wx20_forecast import *
selection=['base','long','squeeze','effort','repair','birth','full']
def config():
    p=read_json(test/'protocol.json')
    p.update(strategy_id='Z8.WX20C-phases',data_visibility=dict(parent=verified(test),states=verified(rolesdir),capital=verified(ledger.out),script=digest(Path(__file__))),
        variants={'Z8.WX20C-'+key+'@1.0.0':key for key in selection+['phase','water','wood','fire','earth','metal']})
    p['parameters'].update(diagnostic='已知WX20B后冻结的二次诊断。三市场按预测的有效先上概率减先下概率排序；三者相同起点比较第一与末位、第一与当日等权、第一与短模型第一。另把第一拆成市场内相对择时与长期偏爱某市场两块。按21期不重叠、剔除整年、63期块、三个最大贡献非重叠段检验。机会为市场价格，不能作为真实策略回报。',
        phases='DWM为WX15/18的当时已确认日周月方向。观察日线翻正与翻负，分周月同向与分歧，各自与持续期间区分。按各自完成的周期估计方向，不用未完成周月线。估计双向触界概率、终值、到最高价前逆行幅度。无阈值拟合。用1.5与2.5倍反证。',
        account='J01双成本只读取观察当日已完成水木火土金及已有目标，按D/W/M分资产分层。按t当下第三仓上限大于旧库存作为有空间，目标超过旧库存为有计划。下5期净增、从t+1至t+22真实账本对数贡献与外部价格收益分列，无论计划是否成交。已兑现水为近窗口净退出且最近一期无未平，V7为名义代理。旧仓不预先释放，实际交易权限不变。')
    p['scoring']='优先看第一相对短模型第一能否同时提高有效上行、降低先跌、改善风险单位终值。若只来自偏爱某个市场或依赖单段，不作接力机制。回看分层不作因果推断，不推翻主检验。'
    return p
def describe(v):
    assert len(v)>0
    q=v.mean(0)
    return dict(**dict(zip(ynames[:12],q[:12])),edge=q[0]-q[1],median=np.median(v[:,5]),worst=np.quantile(v[:,9],.05))
def ranks(O,pr,rk,bt,details,remove):
    y=O['y1'][:,:3];p=pr['markets_exp'];ds=O['dates']
    idx=np.flatnonzero(np.isfinite(p[0,:,:,0]).all(1))
    score=p[:,:,:,0]-p[:,:,:,1]
    value=y[:,:,0]-y[:,:,1]
    for name in selection:
        m=list(models).index(name);a=score[m].argmax(1);b=score[m].argmin(1);base=score[1].argmax(1)
        for ph,l,r in spans:
            ii=idx[(idx>=l)&(idx+22<=r)]
            for apart,i in enumerate([ii,disjoint(ii,21)]):
                z=dict(model=name,phase=ph,apart=apart,n=len(i))
                v=value[i,a[i]];u=value[i].mean(1);w=value[i,base[i]]
                bias=np.bincount(a[i],minlength=3)/len(i)
                passive=bias@value[i].mean(0)-u.mean()
                rk.append(dict(**z,**describe(y[i,a[i]]),firstC=bias[0],firstS=bias[1],firstA=bias[2],
                     change=np.mean(a[i]!=base[i]),overBottom=(v-value[i,b[i]]).mean(),overEqual=(v-u).mean(),composition=passive,within=(v-u).mean()-passive,
                     overBase=(v-w).mean(),vsUp=(y[i,a[i],0]-y[i,base[i],0]).mean(),vsDown=(y[i,a[i],1]-y[i,base[i],1]).mean(),vsEnd=(y[i,a[i],5]-y[i,base[i],5]).mean()))
                if apart:
                    for tag,diff in [('equal',v-u),('base',v-w)]:
                        remove.append(dict(**z,control=tag,drop='top3',avg=np.sort(diff)[:-3].mean(),raw=diff.mean(),share=ratio(np.sort(diff.clip(min=0))[-3:].sum(),diff.clip(min=0).sum())))
                else:
                    for tag,diff in [('equal',v-u),('base',v-w)]:
                        lo,hi=intervals(i,diff,63)
                        bt.append(dict(**z,control=tag,lo=lo,hi=hi,avg=diff.mean()))
                        years=np.array([t[:4]for t in ds[i]])
                        for yr in np.unique(years):
                            if np.any(years!=yr):remove.append(dict(**z,control=tag,drop=yr,avg=diff[years!=yr].mean(),raw=diff.mean(),share=None))
                    if ph=='all':
                        for t in i:details.append(dict(i=t,day=ds[t],phase=phase_name(t),model=name,first=universe[a[t]],last=universe[b[t]],score=score[m,t,a[t]],firstNet=value[t,a[t]],baseNet=value[t,base[t]],equalNet=value[t].mean(),end=y[t,a[t],5]))
def measure(O,pr,phases,acts,water,days):
    y=O['y1'][:,:3];ds=O['dates'];p=pr['markets_exp']
    idx=np.flatnonzero(np.isfinite(p[0,:,:,0]).all(1))
    for c in cost:
        Z,a,b=inputs(c);z=dict(np.load(rolesdir/(c+'.npz')));z.update(Z)
        target=a['trace'];space=target[:,0]>target[:,2]+1.e-9;plan=target[:,3]>target[:,2]+1.e-9
        for j,asset in enumerate(universe[:3]):
            def account(i):
                net=z['net'][i+5,j]-z['net'][i,j]
                g=z['power'][i+22,j]-z['power'][i+1,j]
                return dict(n=len(i),non=len(disjoint(i,21)),more=(net>1.e-5).mean(),logGain=g.mean(),profitable=(g>1.e-10).mean(),**describe(y[i,j]))
            for ph,l,r in spans:
                ix=idx[(idx>=l)&(idx+22<=r)]
                side=dict(cost=c,phase=ph,asset=asset)
                if c=='main':
                    for k in ks:
                        D,W,M=[market(z,j,tf,k)for tf in 'DWM']
                        state=np.array([''.join('U'if u>0 else 'D'if u<0 else 'N'for u in row)for row in zip(D,W,M)])
                        reversal=D!=np.roll(D,1)
                        for key in np.unique(state[ix]):
                            keep=state[ix]==key
                            for kind,mask in [('all',keep),('turn',keep&reversal[ix]),('hold',keep&~reversal[ix])]:
                                i=ix[mask]
                                if len(i):phases.append(dict(asset=asset,phase=ph,k=k,state=key,event=kind,**account(i)))
                for tf in 'DWM':
                    for u,key in enumerate(['water','wood','fire','earth','metal']):
                        flag=z[tf][ix,j,u]
                        for bit in [0,1]:
                            i=ix[flag==bit]
                            if len(i):acts.append(dict(**side,clock=tf,role=key,on=bit,**account(i)))
                if j==2:
                    for name in ['base','repair','full']:
                        m=list(models).index(name)
                        top=(p[m,ix,:,0]-p[m,ix,:,1]).argmax(1)==2
                        for gate,ok in [('room',space),('plan',plan),('cashCrypto',z['D'][:,0,0]>0)]:
                            for bit in [0,1]:
                                for place in [0,1]:
                                    i=ix[(ok[ix]==bit)&(top==place)]
                                    if len(i):water.append(dict(**side,gate=gate,allow=bit,first=place,model=name,**account(i)))
            if c=='main':
                for t in idx:
                    d=dict(i=t,day=ds[t],phase=phase_name(t),asset=asset,cycle=''.join('U'if market(z,j,tf)[t]>0 else 'D'if market(z,j,tf)[t]<0 else 'N'for tf in 'DWM'),
                        roles=''.join(str(v)for v in z['D'][t,j]),room=int(space[t]),plan=int(plan[t]),logGain=z['power'][t+22,j]-z['power'][t+1,j],more=int(z['net'][t+5,j]-z['net'][t,j]>1.e-5))
                    for name in selection:
                        m=list(models).index(name)
                        d[name]=p[m,t,j,0]-p[m,t,j,1]
                    days.append(d)
def run():
    cases20.mkdir(exist_ok=True);freeze(cases20,config());print('sealed',flush=True)
    O=dict(np.load(source/'features.npz'));pr=dict(np.load(test/'predicted.npz'))
    out={k:[] for k in ['ranking','blocks','picks','exclude','states','elements','liquidity','days']}
    ranks(O,pr,*list(out.values())[:4]);measure(O,pr,*list(out.values())[4:])
    for k,v in out.items():rowsave(cases20,k+'.csv',v)
    finish(cases20,dict(records={k:len(v)for k,v in out.items()},forward=0));print(verified(cases20))
if __name__=='__main__':run()
