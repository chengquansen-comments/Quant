"""JLR41 onwards. Review all outstanding obligations before admitting incremental orders."""
from .z8_jlr_joint import *
from .z8_jyp_lock_extra_r1 import emergency
ZV=outp('bear')
M1=outp('paired');M2=outp('paired-alt')
def proposal(v='guarded',t='run',c='two',a=12,q=False,add=False,hair='admit',hard=True):
    return (*row(c,v,t,q,add,a,hair),hard)
thirdset={
'JLR41':proposal(),'JLR42':proposal(t='park',add=True),'JLR43':proposal(t='park',q=True),
'JLR44':proposal(t='park',hair='both'),'JLR45':proposal(t='sweep'),
'JLR46':proposal('firm'),'JLR47':proposal('unchanged'),'JLR48':proposal('defend'),
'JLR49':proposal('retake'),'JLR50':proposal(hard=False),
'JLR51':proposal('macro','park'),'JLR52':proposal('macro','park',add=True),
'JLR53':proposal(t='boost',add=True),'JLR54':proposal(t='boost',q=True),
'JLR55':proposal(t='boost',hair='both'),'JLR56':proposal(t='run',c='nobtc',hair='both'),
'JLR57':proposal(a=10),'JLR58':proposal(a=14),
'JLR59':proposal(t='park',add=True,a=10),'JLR60':proposal(t='park',add=True,a=14),
'JLR61':proposal(t='full',q=True,add=True,hair='both'),
'JLR62':proposal(t='push',q=True,add=True,hair='both'),
'JLR63':proposal(t='push',c='nobtc'),'JLR64':proposal('unchanged','park',add=True)}
def complexity(p):
    if len(p)<9:return units(p)
    q=list(p[:8])
    q[1]='base'if p[1]=='macro'else 'fresh'
    if p[2]=='boost':q[2]='park'
    u=units(q);s=list(map(int,u['items'].split('|')));s[1]+=1
    return u|dict(signals=sum(s),items='|'.join(map(str,s)),inside=int(u['groups']<=20 and sum(s)<=35))
@lru_cache(None)
def newv(c,k):return d.locally(industry.__wrapped__,V=ZV)(c,k)
def build3():
    # Restore the active floor rule only for its explicit ablation.
    src=inspect.getsource(shared)
    src=only(src,"    env=dict(globals(),industry=fresh,crypto=resized)",'''    txt=txt.replace('limit,rule=p','limit,rule,hard=p')
    txt=txt.replace("class Risk(Valve):","class Risk(emergency() if hard else Valve):")
    txt=txt.replace("else 'park' if th in ('park','run')","else 'parkBoost' if th=='boost' else 'park' if th in ('park','run')")
    env=dict(globals(),industry=newv,crypto=resized)''')
    ns=dict(globals());exec(compile(src,'<gate>','exec'),ns)
    return ns['shared']()
route3=build3()
def run3(ix):
    f=[M1,M2][ix]
    freeze0(f,'shared-'+str(ix),thirdset,dict(why='第二轮统一申请没有为旧仓留存计足安全余量。继承JYP10的共同压力限额，确有新增风险时容许同步缩小V7，所有未完成旧仓继续计入，保留恢复步长。半导体恢复熊市等待和原现金逻辑。主要对照41、42，邻域57至60及46、47、64，50撤销追加保护。boost只调整原月度强度限在既有1.5倍下，park与boost皆留存被动预留。',models={k:complexity(p)for k,p in thirdset.items()},counter='五项前置删减的非达标路径保留。全程同一标准；上轮已见、非独立。'),[FIRST,SECOND,G1,G2,ZV])
    boot();ix0=[]
    for k,v in list(thirdset.items())[ix::2]:
        for c in cost:
            x=route3(c,v);name=f'{c}-{k}.npz';store(f/name,**x)
            ix0.append(dict(cost=c,key=k,file=name))
            print(k,c,round((x['nav'][-1]/size)**(365.25/1891)-1,4),round(max(1-x['cal']/np.maximum.accumulate(x['cal'])),5),sum(x['limits'][:,4]>=1.),flush=True)
    rowsave(f,'index.csv',ix0);finish(f,dict(orders=False));print(verified(f))
if __name__=='__main__':run3(int(sys.argv[1]))

