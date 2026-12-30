"""MS69L and MS69J. All saved account and execution fields, including historical positions."""
from .z8_msz_engine import *
def gold(c,k,s):
    return archive(c,k.replace('69','63'),s)
def replay(c,k,s):
    def act(c,k,s):return late(c,k,s)
    use=m.d.locally(record,late=act,family={k:k},sub=gold)
    x,extra=use(c,k,s)
    if s=='normal':
        y,extra['early']=early(c,k)
        v=eng.join(x,y)
        same(v,master(c,k.replace('69','63')),k+c+'-full')
        h.store(P/f'{c}-{k}.npz',**v)
    got=x|extra;ref0=gold(c,k,s)
    if 'arrival'not in ref0:got.pop('arrival',None)
    same(got,ref0,k+c+s)
    return dict(key=k,cost=c,case=s,n=len(x['nav'])-1,arrays=len(got),arrival=int('arrival'in got),error=0,shadow=0 if s=='native'else LAUNCH-CUT)
def worker(c):
    rows=[]
    for k in ('69L','69J'):
        for s in scenes:
            rows.append(replay(c,k,s));print(c,k,s,time.strftime('%H:%M:%S'),flush=True)
    tab(P/f'{c}.csv',rows)
def run():
    valid(I)
    lock(P,'MS69',[I,D,ref.P,seed.B],dict(scope='加密与半导体重建输入、双核步进、单赢家第三仓、压缩后的参考期和附加审批合并逐数组复现。覆盖两成本、七执行环境。'),names)
    with ProcessPoolExecutor(2)as pool:list(pool.map(worker,COST))
    done(P,paths=28)
if __name__=='__main__':
    try:run()
    except Exception as e:fail(P,e);raise
