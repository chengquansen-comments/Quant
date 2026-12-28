"""JLC02–37. Single removals, combinations and independent neighborhood testing."""
from .z8_jlc_repair import *
from .z8_jlc_semi import methods
from .z8_jlc_crypto import coins7
def model(c='exact',v='exact',t='score'):return (c,v,t)
trials7={f'JLC{i:02d}':p for i,p in enumerate([
 model('event'),model('timer'),model('simple'),model('common'),model('now'),model('single'),
 model(v='no50'),model(v='step2'),model(v='step4'),model(v='wait'),
 model(v='floor'),model(v='floor50'),model(v='unified'),model(v='unified50'),model(v='unifiedFirst'),
 model(v='strict'),model(v='strict50'),model(v='joint'),model(v='guard'),model(v='calm'),model(v='calmDeep'),
 model(t='ceiling'),model(t='face'),
 model('simple','no50'),model('event','no50'),model('simple','unified'),model('simple','strict'),
 model('single','unified'),model('single','strict'),model('single','calm'),model('single','calmDeep'),
 model('event','unified','ceiling'),model('simple','strict','ceiling'),
 model('single','strict','ceiling'),model('single','strict','face'),model('single','unified','ceiling')],2)}
def size7(a):
    c,v,t=a
    group=9 if v in ('unified','unified50','unifiedFirst','strict','strict50','joint','guard','calm','calmDeep')else 10
    items7=17-int(v in ('no50','unified','unifiedFirst','strict','joint','guard','calm','calmDeep','floor50'))-int(v in ('floor','floor50','strict','strict50','guard','calmDeep'))*2-int(v=='wait')
    groups=[5 if c=='single'else 6,group,1,3]
    sig=[7 if c=='single'else 8,items7,2 if t=='score'else 1,5]
    return dict(groups=sum(groups),signals=sum(sig),inside=1,layers='|'.join(map(str,groups)),items='|'.join(map(str,sig)))
near7={'JLC03':['JLC04','JLC05'],'JLC14':['JLC15','JLC16','JLC17'],'JLC17':['JLC14','JLC18','JLC20'],'JLC19':['JLC20','JLC21'],'JLC30':['JLC29','JLC32','JLC35'],'JLC35':['JLC30','JLC36','JLC37']}
batch=[path7('series'+str(i))for i in range(4)]
def src7(k):return batch[list(trials7).index(k)%4]
plan7=dict(crypto=coins7,industry=methods,third=dict(score='原195月初正分乘双曲正切与1.5倍上限',ceiling='仍选月初最高正分，仅用已审上限，取消信号强度定量',face='同上，最多用预留额度'),counts={k:size7(v)for k,v in trials7.items()},
  counting='原20组32项。仅删实现记忆不减分母，去分币提前解锁只减参数。删独立暂停改为共同低档减一组一项。V7合并条件共用一个执行动作减少一组，仍按实际保留条件计数。仅深跌删弱区20线和阶梯，去50线和首次熊市等待各少一项。第三仓若统一按上限少一项。保留底部保护、BTC轮换、351投票、均龄与完整压力。',
  premise='原现金与风险预算已有上限，观察第三仓排名后的再加权是否重复。方向仓弱势和过热是否可以合用一档，同时保留弱区等待。稀疏事件保持原约束，无额外阈值，减少交易点不单独计收益。主压同窗，压力和缺口单列，固定原上游份额与信号时钟。',
  primary=['JLC14','JLC17','JLC30'],neighbors=near7,selection='按双成本共同收盘Calmar中较低者排名。选择两个经济路径不同且改变目标的代表，一条至少减一组，一条至多18组30项。纯实现与原版完全相同不算改进，保留单项及失败对照。代表做三基准等敞口重演、压力、原生、撤最大与前三；邻域按预设，否则证据不足。现金配平另列。累计历史506项，去重路径并行披露。13段、逐年、首尾126/252及504后每126期、隔离一期滚动。')
def wave(i):
    out=batch[i];subset=list(trials7)[i::4]
    try:
        seal7(out,'wave'+str(i),trials7,plan7|dict(batch=subset),[S7,C7,V7,D5,prev6.auditdir])
        boot();rows=[]
        for k in subset:
            for c in cost:
                z=play7(c,trials7[k]);rows.append(saveone(out,k,c,'normal',z))
        rowsave(out,'index.csv',rows);finish(out,dict(orders=False,forward=0));print(verified(out))
    except Exception as e:record_failure(out,e);raise
if __name__=='__main__':wave(int(sys.argv[1]))

