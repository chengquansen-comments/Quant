"""Ensure that the native path respects removal of the X109 first-entry limit."""
from .z8_jpl_extra import *
from unittest.mock import patch
U=folder('native')
def nativefix():
    keys=['JPL24','JPL62','JPL79','JPL87']
    seal(U,'native',{k:plans[k]for k in keys},dict(notes='审计发现旧原生重放器以X109家族名控制首开价，原生对照需按实际开关独立修正。保留首批原生为反证，正式仅用此目录。常态不受影响。',sources={k:verified(dir0(k))for k in keys}))
    boot();nt.prepare_native();r=[]
    initial=inspect.getsource
    for k in keys:
        for c in cost:
            def switch(fn):
                s=initial(fn)
                if fn is local.nt0.native:
                    return only(s,"limited=grid[k][0]=='X109'","limited=False")
                return s
            with patch.object(inspect,'getsource',switch):
                a=layer(c,plans[k],'native')
            y=read5(c,base,'native')
            name=f'{c}-{k}.npz';store(U/name,**a)
            r.append(dict(key=k,cost=c,file=name,relative=a['nav'][-1]/y['nav'][-1]-1))
            print(k,c,r[-1]['relative'],flush=True)
    rowsave(U,'results.csv',r);finish(U,dict(orders=False,forward=0));print(verified(U))
if __name__=='__main__':nativefix()

