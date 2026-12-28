"""Second-stage joint risk assessment. No double haircut or phantom sale proceeds."""
from .z8_jlr_states import states2,T2
from .z8_jlr_combined import *
D3=outp('recovery')
G1=outp('joint');G2=outp('funds')
# each tuple extends first-round spec with an admission mode
def row(cr='two',se='fresh',th='run',vt=False,ch=False,h=12,rule='admit'):
    return (*spec(cr,se,th,vt,ch,h),rule)
second={
'JLR13':row(),'JLR14':row(se='gas'),'JLR15':row(se='focus'),
'JLR16':row(se='deep'),'JLR17':row(th='sweep'),'JLR18':row(th='park',ch=True),
'JLR19':row(th='park',vt=True),'JLR20':row(th='park',rule='both'),
'JLR21':row('nobtc',th='run',rule='both'),'JLR22':row('short',th='run',rule='both'),
'JLR23':row('union',th='run',rule='both'),'JLR24':row('nobtc',th='push'),
'JLR25':row('weak'),'JLR26':row('pin'),
'JLR27':row(se='base',th='park'),'JLR28':row(se='plain',th='park'),
'JLR29':row(th='run',rule='both'),'JLR30':row(th='push',rule='both'),
'JLR31':row(th='push',vt=True,ch=True,rule='both'),
'JLR32':row(th='full',vt=True,ch=True,rule='both'),
'JLR33':row(se='base',th='full',vt=True,ch=True,rule='both'),
'JLR34':row(se='trim',th='full',vt=True,ch=True,rule='both'),
'JLR35':row(se='quick'),'JLR36':row(se='patient'),
'JLR37':row(h=10),'JLR38':row(h=14),
'JLR39':row(th='park',ch=True,h=10),'JLR40':row(th='park',ch=True,h=14)}
partitions=[dict(list(second.items())[i::2])for i in [0,1]]
def units(p):
    if len(p)==7:return cost_count(p)
    cr,se,th,vt,chase,h,cap,rule=p
    g,sig=states2[cr]
    vs,vc=(13,22)if se=='trim'else (11+int(se=='plain'),19+2*int(se=='plain'))if se in ('base','plain')else (10,16)
    ts,tc={'park':(1,2),'sweep':(2,3),'run':(2,4),'push':(3,5),'full':(12,24)}[th]
    r=(2 if rule=='admit'else 3)+int(vt)+int(chase)
    n=(4 if rule=='admit'else 5)+int(vt)+2*int(chase)
    a=[g,vs,ts,r];b=[sig,vc,tc,n]
    return dict(groups=sum(a),signals=sum(b),layers='|'.join(map(str,a)),items='|'.join(map(str,b)),inside=int(sum(a)<=20 and sum(b)<=35))
@lru_cache(None)
def fresh(c,k):
    if k=='trim':return sector(c,k)
    return d.locally(industry.__wrapped__,V=D3)(c,k)
@lru_cache(None)
def resized(c,k):return np.load(T2/f'{c}-{k}.npz')['w']
def shared():
    txt=inspect.getsource(route)
    txt=only(txt,'cr,se,th,vt,ch,h,limit=p','cr,se,th,vt,ch,h,limit,rule=p')
    txt=only(txt,'        def third(self,old,tgt,q,cap):',"""        def apply(self,i,raw,share,r,common,fv):
            if rule=='both':return super().apply(i,raw,share,r,common,fv)
            enabled=self.on
            try:
                self.on=False
                return super().apply(i,raw,share,r,common,fv)
            finally:self.on=enabled
        def third(self,old,tgt,q,cap):""")
    txt=only(txt,"else 'park' if th=='park'","else 'park' if th in ('park','run')")
    txt=only(txt,"if th=='push':","if th in ('push','run'):")
    env=dict(globals(),industry=fresh,crypto=resized)
    exec(compile(txt,'<single-admission>','exec'),env)
    return env['route']
joint=shared()
def run(ix):
    out=[G1,G2][ix]
    freeze0(out,'joint-'+str(ix),second,dict(hypothesis='JLR01改动仅26期却失去约2.65万U加密现金。新版区分降到低额和完全暂停，保留原突破与持有。行业复用原反弹斜率与深跌优先权，仅在长线下分步重启。run按盈利留存和2.5点上限推进，保留未用预留；sweep只退闲置；push二者同开；park均停。admit保留仓龄和全组合压力下的逐笔许可，不再以拟申请代替持仓另剪一次加密目标。原80%申报与90%新增硬限始终开。both同开。',purpose='JLR13为主，14和15作进攻对照，18单独恢复追价，19投票，20旧预算，29至34放宽计数区分瓶颈。按预设上下界全列，若没有双保版，以主压中较差的年化保留比例排序，要求两档回撤都不增。',counts={k:units(v)for k,v in second.items()},neighbors=['JLR35','JLR36','JLR37','JLR38'],seen='首轮已见。等价表达不当作新的经济验证。'),[V,C,F,VE,D3,T2,FIRST,SECOND])
    boot();idx=[]
    for k,p in partitions[ix].items():
        for c in cost:
            x=joint(c,p);f=f'{c}-{k}.npz';store(out/f,**x)
            print(k,c,round((x['nav'][-1]/size)**(365.25/1891)-1,4),round(max(1-x['cal']/np.maximum.accumulate(x['cal'])),4),sum(x['limits'][:,4]>=1.),flush=True)
            idx.append(dict(key=k,cost=c,file=f))
    rowsave(out,'index.csv',idx);finish(out,dict(orders=False,forward=0));print(verified(out))
if __name__=='__main__':run(int(sys.argv[1]))

