"""Private in-memory bridge to QuantSaaS. No exchange API, no on-disk IPC, no fallback."""
from pathlib import Path
import json,base64,subprocess,os
import numpy as np
ROOT=Path(__file__).resolve().parents[2]
EXE=ROOT/'bin'/('saas-ms275e.exe' if os.name=='nt' else 'saas-ms275e')
def tojson(v):
    if isinstance(v,np.ndarray):return v.tolist()
    if isinstance(v,np.generic):return v.item()
    raise TypeError(type(v).__name__)

class Session:
    def __init__(self,mode,init):
        self.mode=mode;self.count=0;self.matches=0
        self.p=subprocess.Popen([str(EXE),mode],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,cwd=ROOT,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        self.exchange(init)
    def exchange(self,payload):
        wire=json.dumps(payload,default=tojson,separators=(',',':'),allow_nan=False).encode()+b'\n'
        self.p.stdin.write(wire);self.p.stdin.flush()
        row=self.p.stdout.readline()
        if not row:raise RuntimeError(self.p.stderr.read().decode('utf8','replace')[-800:])
        return json.loads(row)
    def __enter__(self):return self
    def restart_prefix(self,cost):
        # PrefixDone fires in Gate.start, after the first basket callback at index 982.
        if self.mode!='backtest' or self.count!=982*5+1:raise ValueError(f'两币前缀次数不符 {self.count}')
        self.p.stdin.close()
        self.p.wait(timeout=10);self.p.stdout.close();self.p.stderr.close()
        self.__init__('backtest',dict(Cost=cost))
    def __exit__(self,*exc):
        self.p.stdin.close()
        if self.p.wait(timeout=20) and not exc[0]:raise RuntimeError('原生检阅进程失败')
        self.p.stdout.close();self.p.stderr.close()
    def step(self,phase,**kwargs):
        event=dict(Phase=phase,Day=self.day,Previous=self.previous,**kwargs)
        r=self.exchange(dict(Event=event) if self.mode=='backtest' else event)
        self.state=r['State'];self.count+=1
        return r['Decision']
    def basket(self,day,previous,base,demand,held,profit,valid,prior,panel,eff,centre):
        self.day=day;self.previous=previous
        return self.step('basket',Market=dict(Base=base,Demand=demand,Hold=held,Profit=profit,Valid=valid,
             Prior=prior,Panel=panel[:,[0,5,10,11]],Efficiency=eff,Centre=centre))
    def recall(self,goal,old,plan,held,pending):
        v=self.step('recall',Recall=dict(Goal=goal,Old=old,Plan=plan,Hold=held,Pending=pending))
        return np.asarray(v['Third']),np.asarray(v['Detail'])
    def release(self,passive,gap):
        return self.step('release',Release=dict(Passive=passive,Gap=gap))['Back']
    def grant(self,votes,energy,baseline,space,profitable,flow,weak,sync,equity,args):
        from .z3_short_lots import TABLE,g
        common,carry,pos,pend,net,owed,reserve,_,_=args
        ladder=[np.asarray(z).T for z in TABLE]
        return self.step('grant',Grant=dict(Votes=votes,Energy=energy,Baseline=baseline,Space=space,
            Reserve=reserve,Owed=owed,Equity=equity,Common=common,Carry=carry,Hold=pos,Pending=pend,Net=net,
            Profit=profitable,Credit=list(flow),Weak=weak,Sync=sync,Shock=g.SEVERE,Tiers=ladder))
    def protect(self,base,want,held,price,peak,pnl,diag,eff,repair,last):
        return np.array(self.step('protect',Protect=dict(Base=base,Want=want,Hold=held,Price=price,Peak=peak,Pnl=pnl,
            Variance=diag,Efficiency=eff,Repair=repair,LastFast=last))['Target'])
    def match(self,begin,leg,buy,price,lot,remain,participation,bars):
        data=np.ascontiguousarray(bars[:,[1,2,4,5]],dtype='<f8')
        v=self.exchange(dict(Quote=dict(Begin=begin,Leg=leg,Buy=buy,Price=price,Lot=lot,Remaining=remain,
            Participation=participation,Bars=base64.b64encode(data.tobytes()).decode())))['Executions']
        self.matches+=1
        return [(r['Minute']-begin-2,abs(r['Qty']))for r in v]
