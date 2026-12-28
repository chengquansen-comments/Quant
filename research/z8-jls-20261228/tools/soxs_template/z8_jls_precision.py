"""Positive cash precision, then conditional admission at the existing daily gate."""
from .z8_jls_check import *
from tools.market import jm8_v11 as writer
broken=checkpath('JLS33')
def fix0():
    if not (broken/'failed_run.json').exists():
        writer.write_frozen(broken/'failed_run.json',dict(reason='JLS33 stuck stress i=1247. Positive cash below 1e-10 equity was classified as zero. No extra core permission. See precision.py.',hash=digest(broken/'protocol.json'),files={f.name:digest(f)for f in broken.glob('*.npz')}))
def safe_prep():
    cap='        cap=min(B*ceiling[i],ceiling_room)'
    pr='        reserve+=passive'
    cash=pr+"""
        if ceiling_room>1.e-10 and 0.<reserve<=1.e-10:
            tiny=min(ceiling_room,1.e-9)-reserve
            passive+=tiny
            reserve+=tiny"""
    src=only(inspect.getsource(prep34),'    def native_bind():',f'    edit[{cap!r}]={cap!r}+"*gate.fraction(i,ceiling_room)"\n    edit[{pr!r}]={cash!r}\n    def native_bind():')
    env=dict(prep34.__globals__);exec(compile(src,'<JLS idle precision>','exec'),env)
    return env['prep34']
def rebuild():
    text0=inspect.getsource(limit_gate)
    text0=only(text0,"    if hard_k and kappa>hard_k:", """    if not allowed_k[(1206 if self.native else 0)+max(0,i-delay_k)]:hard_k=0.
    if hard_k and kappa>hard_k:""")
    text0=only(text0,'mask_k=off','mask_k=off,allowed_k=allowed_k,delay_k=delay_k')
    return compile(text0,'<conditional admission>','exec')
gatesource=rebuild()
def path3(c,a,s='normal',scale=None,off=()):
    tags=np.load(stage0/'regime.npz')['state']
    allowed=np.isin(tags,a['only'])if a.get('only')else np.ones(1300,bool)
    ns=dict(globals(),allowed_k=allowed,delay_k=int(s=='single'))
    exec(gatesource,ns)
    return d.locally(newpath,adapt=safe_prep(),limit_gate=ns['limit_gate'])(c,a,s,scale,off)
note3='若原空间大于1e-10但正预留小于等于1e-10权益，将未承诺的现金向上取整至min(空间,1e-9)，最多0.000075 U。不放大目标，不放宽原断言。JLS33重对常态及成功原情景。'
def newdir(k):return place('check-'+k.lower()+'-r1')if k=='JLS33'else checkpath(k)
def validate(k,params,locs,fnseal,match=True):
    go=d.locally(compute,newpath=path3,mix=params)
    see=d.locally(view,map0=locs,checkpath=newdir)
    src=inspect.getsource(check)
    src=only(src,'dict(tests=',"dict(precision=note3,tests=")
    src=only(src,'        for s in tests:',"""        if k=='JLS33':
            for c in cost:
                y=compute(c,k);b=view(c,k)
                for tag in ['book','nav','decision','goal']:np.testing.assert_array_equal(y[tag],b[tag])
        for s in tests:""")
    src=only(src,'x=compute(c,k,s);rows.append(saveone(f,k,c,s,x))',"""x=compute(c,k,s)
                old=broken/f'{s}-{c}-JLS33.npz'
                if k=='JLS33' and old.exists():
                    with np.load(old) as z:
                        for tag in ['book','nav','decision','goal']:np.testing.assert_array_equal(x[tag],z[tag])
                rows.append(saveone(f,k,c,s,x))""")
    ns=dict(globals(),seal2=fnseal,mix=params,view=see,compute=go,checkpath=newdir,map0=locs,fail=d.locally(fail,writer=writer))
    exec(compile(src,'<checks>','exec'),ns);ns['check'](k,match)
if __name__=='__main__':
    fix0();validate(sys.argv[1],mix,map0,seal2,len(sys.argv)==2)

