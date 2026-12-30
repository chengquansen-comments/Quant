"""MS69L and MS69J. All saved account and execution fields, including historical positions."""
from .z8_msz_engine_r2 import *
interrupted=P
P=H/'02-parity-r2'
def record_one():
    code=inspect.getsource(record)
    assert code.count('assert len(tape)==2')==1
    scope=dict(record.__globals__)
    exec(compile(code.replace('assert len(tape)==2','assert len(tape)==1'),'<one settlement tape>','exec'),scope)
    return scope['record']

def gold(c,k,s):
    return archive(c,k.replace('69','63'),s)
def replay(c,k,s):
    def act(c,k,s):return late(c,k,s)
    use=m.d.locally(record_one(),late=act,family={k:k},sub=gold)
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
    lock(P,'MS69',[I,D,ref.P,seed.B],dict(second=digest(H/'02-parity-r1'/'failed_run.json'),proxyRepair='早段先完成原步进和压力审批，单赢家回收必须接已批目标，不能接更高的未批上限。修正顺序后逐值复核，门槛不变。',failure=digest(interrupted/'failed_run.json'),repair='第三仓单赢家接口返回目标及退款两项。只对完整结算的组合提取成交观察，提前终止的参照账不生成交易汇总。',scope='加密与半导体重建输入、双核步进、单赢家第三仓、压缩后的参考期和附加审批合并逐数组复现。覆盖两成本、七执行环境。'),names)
    with ProcessPoolExecutor(2)as pool:list(pool.map(worker,COST))
    done(P,paths=28)
if __name__=='__main__':
    try:run()
    except Exception as e:fail(P,e);raise
