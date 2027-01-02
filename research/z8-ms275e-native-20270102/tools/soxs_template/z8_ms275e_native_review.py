"""Use the native Step for authorized live inputs. Never reads keys or places orders."""
import numpy as np
from types import SimpleNamespace as NS
from . import z8_ms275e_handoff as h
from .z8_ms275e_pipe import Session
from .z8_jlr96_official import check
def calculate(row,prev,held,pend,ages,eq):
    old={} if prev is None else prev['memory']['extra']
    prior=prev['day'] if prev else ''
    state={k.capitalize():v for k,v in old.items() if k in ('trend','concede','discount','lock','sold','tilt','boost','used','returned','recalled')}
    state.update(Phase='basket',Day=prior)
    z=row['signal'];st=row['stock'];day=row['day']
    eff=np.asarray(z['eff'])
    def requests(data,prior_body,position,equity):
        base=np.asarray(row['request'][1:4]);raw=np.array(z['base'][1:])
        desired=base*np.divide(z['demand'][1:],raw,out=np.ones_like(raw),where=raw>1.e-10)
        before=np.array(prev['inputs']['signal']['base'][1:])>1.e-10 if prev else np.zeros(3,bool)
        out=port.basket(day,prior,base,desired,position[1:4],np.asarray(st['pnl'][1:4])/eq,
                         z['ok'],before,np.asarray(z['panel']),eff,z['centre'])
        w=np.array(row['request']);w[1:4]=out['Target']
        soft=w.copy();soft[1:4]=out['Wood']
        meta=dict(tilt=port.state['Tilt'],trend=port.state['Trend'],concede=port.state['Concede'],
                  wood=out['Wood'],pre=out['Pre'],returned=False,recalled=False)
        cache.req=w
        return w,soft,meta
    def third(key,wanted,existing,*args):
        return port.recall(wanted,existing,cache.req,held[:7],pend[:7])
    def release(key,free,need,*args):
        return port.release(free+.025,need)
    def approve(frame,previous,equity,inputs,prev_body,extra):
        def grant(r,trend,common,carry,current,pending,net,owed,original,deploy,reserve,granted,nominal,capital,stress,free):
            def permit(spec,votes,energy,baseline,space):
                profit=bool(np.any(common[4:]*current[4:]>0.) and sum(st['pnl'][4:])>0.)
                weak=0.;ret=np.array(st['returns'])
                if len(ret)==22:
                    scale=max(1.e-12,np.mean(ret[:-1,1]**2)**.5)
                    weak=np.clip(-ret[-5:,1].sum()/(scale*5**.5),0.,1.)
                sync=max((v*(1-i/5)for i,v in enumerate(reversed(st['down']))),default=0.)
                res=port.grant(votes,energy,baseline,space,profit,st['credit'],weak,sync,eq,
                     (common,carry,current,pending,net,owed,reserve,baseline,stress))
                check(abs(st['transfer_limit']-res['Limit'])<1.e-10,'释放审批不一致')
                extra.update(boost=port.state['Boost'],used=port.state['Used'])
                return np.array(res['Enhanced']),res['Feature']
            return h.shared(h.parent.grant,permit=permit)(r,trend,common,carry,current,pending,net,owed,original,deploy,reserve,granted,nominal,capital,stress,free)
        close=h.shared(h.joint.close,ID=h.reg.ID,kernel=NS(signals=h.parent.signals,grant=grant))
        result=close(frame,previous,eq)
        px=np.array(st['price'][1:4])/eq
        upper=np.array(result['core'][1:4])
        repair=np.zeros(3,bool)
        if prev:
            last=prev['inputs']['stock']
            repair=(eff[:,0]>0.)&(np.array(st['price'][1:4])>last['price'][1:4])&(np.array(last['qty'][1:4])>0.)
        final=port.protect(np.array(z['base'][1:])*1.075,upper,held[1:4],px,np.asarray(st['high'][1:4])/eq,
            np.asarray(st['pnl'][1:4])/eq,z['diag'],eff,repair,z['prior_fast'] if prev else np.zeros(3))
        check(np.all(final>=-1.e-12)and np.all(final<=upper+1.e-10),'保护越界')
        result['core'][1:4]=final.tolist()
        extra.update(discount=port.state['Discount'],lock=port.state['Lock'],sold=port.state['Sold'],regular=upper.tolist())
        return result
    cache=NS()
    held=np.asarray(held);pend=np.asarray(pend)
    shared=h.shared(h.allocate,requests=requests,approve=approve,transfer=NS(gap=h.transfer.gap,third=third),pace=NS(gap=h.pace.gap,release=release))
    with Session('review',state)as port:
        result=shared(row,prev,held,pend,ages,eq)
        check(port.count==5 and port.state['Phase']=='basket','缺少决策阶段')
        return result

def compare(result,ref):
    # Never put account data in the exception or logs.
    def equal(a,b):
        if isinstance(a,dict):return isinstance(b,dict)and a.keys()==b.keys()and all(equal(v,b[k])for k,v in a.items())
        if isinstance(a,(tuple,list)):return isinstance(b,(tuple,list))and len(a)==len(b)and all(equal(x,y)for x,y in zip(a,b))
        if isinstance(a,(float,np.floating)):return isinstance(b,(float,int)) and abs(a-b)<=1.e-10
        return a==b
    for k,v in result.items():check(equal(v,ref[k]),'原生与历史检阅不一致 '+k)
def verify():
    # The independent account journal verifies all local binding and continuity checks.
    current,_=h.receipts()
    check(current is not None,'缺少授权接管')
    prev=None;count=0
    for p in sorted(h.BOOK.glob('????-??-??.json')):
        ref=h.read_json(p)['body']
        frame=ref['frame']
        result=calculate(ref['inputs'],prev,frame['held'],frame['pending'],frame['inventory_age'],ref['equity'])
        compare(result,ref)
        prev=ref;count+=1
    check(prev==current,'核验期间收据变更')
    return count
if __name__=='__main__':print('MS275E native live parity',verify(),'orders disabled')
