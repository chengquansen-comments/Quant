"""WX30: independent failure of support. WX32B: combine via stricter ceiling."""
from .z8_wx29_run import *
bottom29=out29('bottom')
extra=['L','B','U','BC','BS','Blo','Bhi','Ulo','Uhi','fixedB','fixedU']
def protoB():
    p=w.read_json(run29/'protocol.json')
    p.update(strategy_id='Z8.WX30-WX32B',variants={k:'Z8.'+('WX32B-'if 'U'in k else 'WX30-')+k+'@1.0.0'for k in extra},data_visibility=dict(source=w.verified(run29),script=w.digest(Path(__file__))))
    p['parameters'].update(extra=extra,why='追加检验，已知WX32恢复减速只有加密1轮V7两轮。独立验证守低的价值。已预查双五期跌且等额跌幅收窄后五期失守，加密70个起点、V7为56个，彼此有重叠。后验独立编号，不计为原样本外。',ruleB='B仅在已有两段共同5期均跌、两份等额均负且跌幅缩小后进入5个共同收盘观察，不提前减。观察期内首次收盘跌破观察起点及此前四日最低收盘时，按已允许目标减5点。信号有效期五期内仍在该低点以下才再减，累计上限20点。连续两收盘回到该低点上方或五期到期后每天恢复5点。一次只跟踪一个起点，回补中再次失守须重建观察。L只使用两个连续5期跌进入观察，其他规则相同。U为M和B分别算上限，按仓取严，不叠乘。BC、BS单仓；邻档0.5和1.5；固定三币仅替换信号。恢复只回当前允许目标。主要样本早期回撤另按原68、共同首个等额触发、504日起算。')
    return p
def signalB(args,key):
    a,v,p,base,gate,neg,bottom=args
    setup=(neg&np.roll(neg,5,axis=0))if key=='L'else bottom
    setup=setup&np.isfinite(v[:,:,0]);setup[:68]=False
    if key=='BC':setup[:,1]=False
    if key=='BS':setup[:,0]=False
    step=.05*(.5 if key.endswith('lo')else 1.5 if key.endswith('hi')else 1)
    out=np.zeros((*p.shape,3))
    for j in range(2):
        watch=-100;last=-100;cut=0;line=0.;floor=0.;held=0
        for i in range(len(p)):
            trigger=False
            if 1<=i-watch<=5 and p[i,j]<floor:
                line=floor;last=i;watch=-100;trigger=True;held=0
            if cut:held=held+1 if p[i,j]>=line else 0
            if trigger or (cut and i-last<5 and p[i,j]<line):cut=min(4,cut+1)
            elif held>=2 or i-last>=5:cut=max(0,cut-1)
            if setup[i,j]and i-watch>=5 and i-last>=5:watch=i;floor=p[i-4:i+1,j].min()
            out[i,j]=1-step*cut,trigger,0<=i-watch<5
    return out
def run():
    bottom29.mkdir(exist_ok=True);w.freeze(bottom29,protoB());print('sealed',flush=True)
    O,z,x=tape();a=material(O,z,x);b=material(O,z,x,True)
    dic={}
    for k in extra:
        arg=b if k.startswith('fixed')else a
        v=signalB(arg,k)
        for end in [504,982,1200]:np.testing.assert_array_equal(v[:end],signalB(tuple(t[:end]for t in arg),k))
        if 'U'in k:
            s=limits(arg,k.replace('U','M'));v[:,:,0]=np.minimum(s[:,:,0],v[:,:,0])
        dic[k]=v
    w.store(bottom29/'signals.npz',**dic)
    init()
    for c in w.cost:
        for k,v in dic.items():bank(c)[k]=dict(bank(c)['J'],lim=np.repeat(v[:,0,0,None],4,axis=1),v7=v[:,1,0])
        for k in extra:
            for s in cases if k in ('B','U')else ['normal']:
                a0=replay(c,k,s);w.store(bottom29/f'{c}-{s}-{k}.npz',**a0)
            print(c,k,flush=True)
    w.finish(bottom29,dict(forward=0));print(w.verified(bottom29))
if __name__=='__main__':run()
