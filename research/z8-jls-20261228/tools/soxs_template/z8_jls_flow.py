"""Joint K admission, preserving existing pressure ceiling, age curve and approval clock."""
from .z8_jls_sim import *
S0,S1=place('sim0'),place('sim1')
def plan2(line=0.,power=2.,radius=.50,age=12,sector='guarded',vote=True,flat=1.):
    return spec0(pool=flat,vote=vote,age=age)|dict(kmax=line,power=power,radius=radius,sector=sector)
more={
 'JLS20':plan2(),'JLS21':plan2(2.),'JLS22':plan2(1.75),'JLS23':plan2(2.25),
 'JLS24':plan2(2.,1.5),'JLS25':plan2(2.,2.5),
 'JLS26':plan2(2.,radius=.45),'JLS27':plan2(2.,radius=.55),
 'JLS28':plan2(2.,age=10),'JLS29':plan2(2.,age=14),
 'JLS30':plan2(2.,0.,flat=.55),'JLS31':plan2(2.,0.),
 'JLS32':plan2(0.,1.5),'JLS33':plan2(0.,2.5),
 'JLS34':plan2(1.5),'JLS35':plan2(2.5),
 'JLS36':plan2(2.,sector='unchanged'),'JLS37':plan2(2.,sector='firm'),
 # JLS38 macro preflight failed the signal ceiling (36). Never replayed.
 'JLS39':plan2(2.,vote=False)}
neighbors2={'JLS21':['JLS'+str(n)for n in range(22,30)],'JLS20':['JLS32','JLS33']}
def cfg2(a):return change(cfg(a),v=a.get('sector','guarded'))
def units2(a):
    if 'power' not in a:return units0(a)
    u=complexity(cfg2(a));n=u['signals']+int(a['pool']!=1 or a['power']>0)+int(a['kmax']>0)
    return dict(groups=u['groups'],signals=n,inside=int(u['groups']<=20 and n<=35))
seal2=d.locally(seal,units0=units2)
why2=dict(family=more,neighbors=neighbors2,primary='JLS21',
 result='首批分步跟随回撤失效。JLS20至39是事后第二个假设，保留上轮路径，JLS02为线性供给，JLS20只调供给，31只限行业敞口，21两者。全数沿用原判据与时间分界。',
 pool='不改变195、月排名与上限。原第三仓可用额度乘min(1,即时可用空间/radius)^power，power为0时只乘flat。以原上限50%作尺度。用同一个净空和原来步长，持仓未卖不释放。只迭代原额度公式，增计1项。',
 constraint='K=3×(负SOXS和正SOXL的合计名义，符号穿透)+SPY，取绝对值，相对账户。未做跨方向现金抵销。V7原按未平义务核算压力的同一审批，许可比例再和kmax/K取严。近似一阶敏感度，不是预测跌幅。硬上限仅在目标端，首步恢复6.25点随后12.5点。旧仓、未成交和第三仓压力完整记账。没有独立交易点或第二个恢复序列，新增一个信号。两类约束共同通过原闸，不以未来成交抵当前义务。',
 falsify='既有授权目标K在1.5至2.5两侧都有多个区间，前后段分别有15至33、8至19个超线区间。核心空间50%两侧前后26及10个高侧区间。仅有4段深跌，不能从中选例外阈值。若两段收益不一致、压缩牛市、超过20%次数不减或牺牲深跌，则保留原假设失败。')
def limit_gate(a,off):
    if not a.get('kmax',0):return emergency()
    def inject(src,token,rep):
        z=only(src,token,rep)
        if token.startswith('self.rec.append'):
            z=only(z,'    desire=1.-rawratio',"""    kappa=abs(-3*plan[0]+3*plan[1]+plan[2])
    hard_k=k_limit if not any(l<=i<h for l,h in mask_k)else 0.
    if hard_k and kappa>hard_k:
        rawratio=min(rawratio,hard_k/kappa)
        floor=min(floor,rawratio)
    desire=1.-rawratio""")
            z=only(z,'q+1.e-8>=entry or','q+1.e-8>=entry or (hard_k and kappa>hard_k and q*kappa<=hard_k+1.e-8) or')
        return z
    env=emergency.__globals__|dict(k_limit=a['kmax'],mask_k=off)
    return d.locally(emergency,only=inject,globals=lambda:env)()
def pool2():
    src=inspect.getsource(prep34)
    cap='        cap=min(B*ceiling[i],ceiling_room)'
    src=only(src,'    def native_bind():',f'    edit[{cap!r}]={cap!r}+"*gate.fraction(i,ceiling_room)"\n    def native_bind():')
    env=dict(prep34.__globals__);exec(compile(src,'<JLS idle>','exec'),env)
    return env['prep34']
def benefit():
    t=inspect.getsource(replay)
    t=only(t,'def fraction(self,i):','''def fraction(self,i,room=None):
            if room is not None and not any(l<=i<h for l,h in off):
                amount=a['pool']*min(1.,max(0.,room)/a['radius'])**a['power']
                records[-1][-1]=amount
                return amount''')
    t=only(t,'class Net(emergency()):','class Net(limit_gate(a,off)):')
    ns=dict(globals(),cfg=cfg2,adapt=pool2())
    exec(compile(t,'<JLS extension>','exec'),ns);return ns['replay']
newpath=benefit()
def run2(i):
    f=place('flow'+str(i))
    try:
        part0=dict(list(more.items())[i::2])
        assert all(units2(v)['inside']for v in more.values())
        seal2(f,'flow'+str(i),more,why2|dict(run=list(part0)),[stage0,D5,AU,S0,S1])
        boot();rows=[]
        for k,v in part0.items():
            for c in cost:
                x=newpath(c,v)
                if v['kmax']:
                    assert max(abs(x['goal'][:,4:]@np.array([-3.,3.,1.])))<=v['kmax']+1e-8
                rows.append(saveone(f,k,c,'normal',x))
        rowsave(f,'index.csv',rows);finish(f,dict(orders=False,forward=0));print(verified(f))
    except Exception as exc:fail(f,exc);raise
if __name__=='__main__':run2(int(sys.argv[1]))

