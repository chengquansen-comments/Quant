"""Capital permission and risk permission on a single frozen daily book."""
from .z8_jls_audit import *
from . import z8_jls_audit as prior33
from tools.market import jm8_v11 as writer
from tools.data_center.storage import atomic_write,canonical
b33='JLS33'
controls4=[base,anchor,parent,b33]
def here(t):return R/('z8-jld-'+t+'_20261228')
def proposal4(mode='cash',cr='two',vote=False,power=2.5,speed=1.,lower=.50,depth='enhance',side='CV',protect=False,age=12):
    return plan2(0.,power,age=age,vote=vote)|dict(mode=mode,cr=cr,speed=speed,lower=lower,depth=depth,side=side,protect=protect)
def model4(a):return change(cfg2(a),cr=a['cr'])
def counts4(a):
    u=complexity(model4(a));m=a['mode']
    n=int(m!='open')
    sig=u['signals']+1+n+2*int(m in ('trend','add'))+int(m=='risk')+int(a['protect'])
    g=u['groups']+n
    assert g<=20 and sig<=35,(a,g,sig)
    return dict(groups=g,signals=sig,inside=1)
main4=['JLS54','JLS55','JLS56']
def design4():
    a,b,c=main4
    q={a:proposal4(),b:proposal4('trend'),c:proposal4('risk')}
    q.update({'JLS54-E':proposal4('open'),'JLS54-R':proposal4('open',vote=True),
              'JLS54-C':proposal4(side='C'),'JLS54-V':proposal4(side='V'),
              'JLS55-A':proposal4('add'),'JLS55-C':proposal4('trend',side='C'),'JLS55-V':proposal4('trend',side='V'),
              'JLS56-D':proposal4('risk',protect=True),'JLS56-H':proposal4('risk',depth='all'),
              'JLS56-O':proposal4('risk',depth='cashonly')})
    for k in main4:
        q[k+'-P2']=q[k]|dict(power=2.)
        q[k+'-P3']=q[k]|dict(power=3.)
        q[k+'-S']=q[k]|dict(cr='short',vote=True)
        if k!='JLS55':q[k+'-U']=q[k]|dict(cr='union',vote=True)
        q[k+'-B']=q[k]|dict(cr='nobtc',vote=True)
    for k in ['JLS54','JLS55']:
        for h in (10,14)if k=='JLS54'else(.5,1.5):
            q[k+'-N'+str(int(h if k=='JLS54' else h*10))]=q[k]|(dict(age=h)if k=='JLS54'else dict(speed=h))
    for h in (.4,.6):q['JLS56-L'+str(int(h*100))]=q['JLS56']|dict(lower=h)
    for name in ['short','union','nobtc','pin','weak']:
        q['JLS54-X'+name]=proposal4('open',name,vote=True)
    return q
proposals=design4()
near4={k:[k+'-P2',k+'-P3',*[k+'-'+m for m in vals]]for k,vals in zip(main4,[['N10','N14'],['N5','N15'],['L40','L60']])}
def inputs4():
    out=[]
    for c in cost:
        x=look(c,b33);u=x['goal'];cap=0.;room=x['trace'][:,16];r=x['book'][:,4]/size
        a=[]
        for z in room:
            cap=min(.5,z,cap+(.025 if cap<=1.e-10 else .05));a.append(cap)
        idle=np.maximum(a-r,0.);new=(abs(u)>1e-8)&(abs(np.vstack((np.zeros(7),u[:-1])))<=1e-8)
        for ph,l,h in spans:
            for tag,w in [('cash',idle>1e-9),('newC',(idle>1e-9)&new[:,:4].any(1)),('newV',(idle>1e-9)&new[:,4:].any(1))]+[(str(k),x['decision'][:,1]>k)for k in [.4,.5,.6,.7,.8]]:
                out.append(dict(cost=c,phase=ph,signal=tag,cash=idle[l:h].mean(),**count(w[l:h])))
    return out
rules4=dict(
 aim='固定JLS33的第三仓供给。水的归还是否须独立于火的再放大。土用统一压力，金约束过度叠加，木只用原许可变化。释放资金不等于新交易许可。若牺牲趋势、增加深回撤天数、前后段方向不稳或靠少数事件则否决。',
 policy='JLS54以同一当前空间重建未缩量的第三仓上限，仍按2.5和5点速度，不借旧账本。高于真实预留的差额留为现金，限制两核心目标；不二次扣已占用本金。JLS55从首次出现缺口起，只给有新许可的核心恢复其比例，首次2.5点，续步5点，先前授权失效撤销。加密按逐币目标由零转正，V7按方向从观望转入NORMAL、ATTACK或DEEP。A用同向净目标增加简化触发。C/V仅对指定核心开放现金。54的C/V只约束指定核心。JLS56按旧仓与申请并集、在途和第三仓承诺的组合冲击决定，低于50%放行，上升到80%撤去全部额外放大，按两个核心各自1.075及增强倍率折算，和仓龄取严。H为最高25%总目标收缩，O只限差额，D保留DEEP。额外风险状态调整首6.25点续12.5点，差额释放首2.5点续5点，稀疏许可连续有效才续步。所有硬上限照常。',
 count='原20/33。主版本删351投票保留原增强平分，腾出一组给独立资金许可。一组一个作用对象，影子空间再计一项，趋势分币与行业两项，组合压力一项，DEEP引用一项。S删背离暂停，U三类弱势归并暂停，B删BTC轮换，均换回投票。X为状态机替换单项对照，pin去扩张、weak去放量。E只删除投票。R逐项重建JLS33。上游共同部分不改变计数口径。',
 criteria='结构20组和信号35项内，持仓名义和实际预留本金双档均在10%至12%。全窗年化和原DEEP净贡献分别与四基线比较，日历最大回撤不增，超过20%水下段及至少20%天数均严格减少。全期和分段分开。风险、现金占款、复合净值分账。双成本较低Calmar选模，完整既往349条与本轮合并，历史非前瞻。按原z2标准不设保险豁免。',
 timing='以已完成纽约收盘与UTC20加密日线较晚者决策，沿冻结08报价、第三仓次开，盘中分钟仅核成交，不设小时信号。固定75000 U，主压10/30基点和原费用。复合净值指数。原生94期另起账。分982/318，均为历史，禁止委托和晋升。',
 test='完整家族，主项54至56各做额外延迟、旧仓阻塞、核心减仓半量、第三仓半量、剔除布油、原生、四基准实际平均总名义高侧缩核心重演（至多4次修正，0.10点偏差），另按分段配平现金。13段、逐年、首尾126/252、隔离一期504后126滚动、八六块PBO与修正DSR；最佳和前三实际撤回到33，保持旧义务与跨期状态。',neighbors=near4)
traces=[auditdir,reportdir,stage0,T2,ZV,D5,*set(dirs.values()),newdir(b33)]
def seal4(f,tag,models,extra,links):
    official.identity();f.mkdir(exist_ok=True)
    p=read_json(auditdir/'protocol.json')
    for loc in [engine.L,engine.X,SV/'inside',JM/'02-targets']:
        assert verify(loc)==p['data_visibility']['sources'][str(loc.relative_to(R))]
    p.update(strategy_id='Z8.JLD-'+tag,strategy_version='0.1.0',variants={k:version(k)for k in [*controls4,*models]},baseline=version(b33),
        controls={k:version(k)for k in controls4},parameters=dict(models=models,events=old.blocks,windows=spans,details=extra,rules=rules4,prior=principles['robustness'],counts={k:counts4(v)for k,v in models.items()}),
        scoring='双成本较低Calmar，先检验生存、收益、回撤次数及时间、深跌贡献和占用。')
    p['data_visibility'].update(links4={a.name:verified(a)for a in sorted(set(links))},scripts4={a.name:digest(a)for a in Path(__file__).parent.glob('z8_jld*.py')})
    freeze(f,p);print('sealed',f.name,flush=True)
def record_failure(f,e):
    if (f/'protocol.json').exists() and not (f/'results.json').exists():
        writer.write_frozen(f/'failed_run.json',dict(error=type(e).__name__,reason=str(e)[:500],protocol=digest(f/'protocol.json')))
def sim4(c,a,s='normal',scale=None,off=()):
    p=model4(a);states=np.load(stage0/'regime.npz')['state'];offset=1206 if s=='native'else 0
    mode=a['mode'];trace=[];books=[]
    def live(i):return not any(l<=i<h for l,h in off)
    class Net(emergency()):
        ref=0.;last=0.;prev=0.
        def fraction(self,i,room):
            self.ref=min(.5,room,self.ref+(.025 if self.ref<=1e-10 else .05))
            self.room=room
            return min(1.,max(0.,room)/a['radius'])**a['power']
        def allocate(self,i,raw,share,r,common,fv):
            gap=max(0.,self.ref+share-1.)
            if not i:
                self.allowed=np.zeros(5,bool);self.grant=np.zeros(2);self.prevdir=np.zeros(5,bool)
                self.past=np.zeros(5);self.haircut=np.zeros(2);self.direction=np.zeros(2)
            t=offset+max(0,i-int(s=='single'))
            phase=states[t]
            underlying=self.common
            nominal=np.r_[np.maximum(underlying[:4],0.),max(0.,-3*underlying[4]+3*underlying[5]+underlying[6])]
            known=nominal>1e-9
            known[-1]=known[-1] and phase in ('NORMAL','ATTACK','DEEP')
            fresh=known&(~self.prevdir if mode!='add'else (nominal>self.past+1.e-9))
            self.allowed=(self.allowed|fresh)&known if gap>1.e-10 and live(i)else np.zeros(5,bool)
            self.past=nominal.copy();self.prevdir=known
            flags=np.array([self.allowed[:4].any(),self.allowed[4]])
            stress=guard.stress(np.maximum(guard.stack(self.pos,raw),guard.stack(self.carry5,raw))+self.pending,self.owed)
            h=float(np.clip((stress-a['lower'])/(.80-a['lower']),0.,1.))
            released=np.zeros(2);desired=np.zeros(2);mask=np.array(['C'in a['side'],'V'in a['side']])
            if mode in ('trend','add'):released=gap*(flags&mask)
            if mode=='risk':
                released[:]=gap*(1.-h)
                extra=np.maximum(1.,np.array([r['cratio'],r['vratio']])*(1.075 if scale is None else scale))
                desired=h*({'cashonly':np.zeros(2),'enhance':1.-1./extra,'all':np.full(2,.25)}[a['depth']])
                if phase=='DEEP' and a['protect']:
                    desired[1]=0.;released[1]=gap
            self.grant=np.minimum(released,self.grant+a['speed']*np.where(self.grant>1.e-10,.05,.025))
            cash=np.maximum(0.,gap-self.grant)
            if mode=='cash':cash*=mask
            change=np.sign(desired-self.haircut)
            pace=np.where(change==self.direction,.125,.0625)
            self.haircut+=np.clip(desired-self.haircut,-pace,pace)
            self.direction=change
            if not live(i)or mode=='open':
                cash[:]=0.;self.haircut[:]=0.;self.grant[:]=0.
            trim=np.maximum(cash/share,self.haircut)
            assert np.all(trim>=-1.e-10) and np.all(trim<=1+1.e-10)
            vbefore=common[4:].copy()*share
            if trim[0]>0:
                common[:4]=np.sign(common[:4])*np.minimum(abs(common[:4]),abs(raw[:4])*(1-trim[0])/share)
            if trim[1]>1-fv:
                f=1-trim[1];common[4:]*=f/fv;fv=f
            trace.append(np.r_[i,self.room,self.ref,1-share,gap,flags,cash,stress,self.haircut,trim,abs(raw[:4]).sum(),abs(raw[4:]).sum(),self.owed,int(live(i)),r['cratio'],r['vratio']])
            return fv,vbefore
        def apply(self,i,raw,share,r,common,fv):
            proxy=self.carry5.copy()
            if i and not self.native:self.carry5[4:]=self.net
            fv,request=self.allocate(i,raw,share,r,common,fv)
            permitted=super().apply(i,raw,share,r,common,fv)
            self.net=raw[4:]-(request-self.rec[-1][13:16])
            original=np.maximum(guard.stack(proxy[4:],self.prevgoal[4:]),guard.stack(self.pos[4:],self.prevgoal[4:]))
            books.append(np.r_[proxy[4:],guard.stress(np.r_[self.rec[-1][6:10],original],self.owed),self.net])
            return permitted
        def remember(self,i,carry,row,common,eq):
            shadow=carry.copy()
            if not self.native:shadow[4:]=self.carry5[4:]*eq
            return super().remember(i,shadow,row,common,eq)
    getter=inspect.getsource
    def observe(fn):
        text=getter(fn)
        if off and fn.__name__=='budget_bind' and "if p['vote']:"in text:
            text=only(text,"if p['vote']:",f"if p['vote'] or any(l<=i<h for l,h in {off!r}):")
        return text
    sk=choices|{'JYP06':choices['JYP06']|dict(line=p[6])}
    with patch.object(inspect,'getsource',observe):
        y=d.locally(route3,layer=d.locally(layer,prep34=safe_prep(),choices=sk),emergency=lambda:Net)(c,p,s,scale)
    y['conservative']=np.array(books);y['allocation']=np.array(trace)
    if s!='native':
        np.testing.assert_allclose(y['decision'][1:,19:22],y['conservative'][:-1,4:7],atol=1.e-9)
        assert np.all(abs(y['conservative'][:,4:])+1.e-9>=abs(y['goal'][:,4:]))
        np.testing.assert_allclose(y['book'][:,4]/size,y['allocation'][:,3],atol=1.e-9)
        assert np.all(y['allocation'][:,3]+1.e-9>=y['prior'])
        assert np.all(y['allocation'][:,3]+y['allocation'][:,7:9].max(1)<1)
    return y
def same4(y,c):
    for n in ['nav','cal','decision','goal','book','limits','conservative']:
        np.testing.assert_allclose(y[n],look(c,b33)[n],atol=1e-7,rtol=1e-10)
def part4(i):return here('batch'+str(i))
def run4(i):
    f=part4(i)
    try:
        keys=list(proposals)[i::3]
        seal4(f,'batch'+str(i),proposals,dict(keys=keys,coverage=inputs4(),study='JLS54-56@0.1.0'),traces)
        boot();rows=[]
        for k in keys:
            for c in cost:
                z=sim4(c,proposals[k])
                if k=='JLS54-R':same4(z,c)
                rows.append(saveone(f,k,c,'normal',z))
        rowsave(f,'index.csv',rows);finish(f,dict(orders=False,forward=0));print(verified(f))
    except Exception as e:record_failure(f,e);raise
if __name__=='__main__':run4(int(sys.argv[1]))

