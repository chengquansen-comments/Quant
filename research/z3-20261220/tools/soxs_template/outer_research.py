"""Cold-start research-direction bandit; inputs are stage-whitelisted observations."""
import copy
import math
import statistics

FAMILIES={
 'trend':('趋势与动量','已有均线/趋势风险覆盖；不等于所有趋势策略均已检验'),
 'mean_reversion':('均值回归与反转','已有站稳反击探索；本轮补独立QQQ代理反转'),
 'carry':('结构性carry','已有收益归因与费用诊断；本轮补对称再平衡'),
 'macro':('宏观与周期','已有宏观广度、预测与延迟研究；本轮不重复原配置'),
 'relative_value':('相对价值与统计套利','已有相对弱势风控；本轮只补相对强弱，不冒称配对套利'),
 'volatility':('波动与尾部结构','已有尾部覆盖；本轮补实现波动预算，隐波仍缺合格输入'),
 'fundamental':('基本面与产业周期','注册冻结输入中尚无公司级盈利/估值历史PIT'),
 'events':('事件与交易结构','本轮可做日线冲击修复；公告时点与逐笔深度尚未注册')}
PROBE_FAMILY={'carry_rebalance':'carry','mean_reversion':'mean_reversion','relative_strength':'relative_value',
              'volatility_budget':'volatility','gap_reversal':'events'}
LABELS={'carry_rebalance':'70%对称周度再平衡','mean_reversion':'QQQ代理均值回归','relative_strength':'QQQ/SPY相对强弱',
        'volatility_budget':'实现波动预算','gap_reversal':'日线冲击修复'}


def initial_state(prior_counts):
    return dict(completed_actions=[],observations=[],families={k:dict(value=0.,weight=0.,updates=0,
        prior_clusters=int(prior_counts.get(k,0)),pilot_done=False,validation_done=False,pilot_survived=False)
        for k in FAMILIES})


def actions():
    return [dict(id=stage+':'+probe,family=family,probe=probe,stage=stage,resource_credit=1.)
        for stage in ('pilot','validation') for probe,family in PROBE_FAMILY.items()]


def select_action(state,registered):
    available=[a for a in registered if a['id'] not in state['completed_actions'] and
        (a['stage']=='pilot' or state['families'][a['family']]['pilot_done'] and state['families'][a['family']]['pilot_survived'])]
    pilots=[a for a in available if a['stage']=='pilot']
    if pilots:
        chosen=min(pilots,key=lambda a:(state['families'][a['family']]['prior_clusters'],a['id']))
        return chosen,dict(rule='COVERAGE_FIRST_UNTRIED_HYPOTHESES',eligible=[a['id'] for a in pilots])
    scores={}
    for a in available:
        f=state['families'][a['family']]
        scores[a['id']]=f['value']+math.sqrt(2*math.log(1+len(state['completed_actions']))/f['weight'])
    if not scores:return None,dict(rule='NO_SURVIVING_PILOT_FOR_VALIDATION',scores={})
    chosen=min(available,key=lambda a:(-scores[a['id']],a['id']))
    return chosen,dict(rule='WEIGHTED_UCB_COLD_START_HEURISTIC',scores=scores)


def metric_view(metric):
    # Never expose later account failure, full-period PnL, or post-validation observations.
    if metric.get('cagr') is None:
        return dict(survived=False,cagr=None,calmar=None,max_drawdown=None)
    return dict(survived=True,**{k:metric.get(k) for k in ('cagr','calmar','max_drawdown')})


def reward(observation,credit=1.):
    if not observation.get('valid',False):return dict(economic=None,information=0.,resource=-.02*credit,total=None)
    candidates=observation['candidate'];references=observation['reference']
    if len(candidates)!=6 or len(references)!=6:raise ValueError('OUTER_REWARD_REQUIRES_SIX_COSTS')
    if not all(x['survived'] for x in references):raise ValueError('OUTER_REFERENCE_WINDOW_FAILED')
    survived=all(x['survived'] for x in candidates) and observation.get('execution_stress_survived',True)
    if not survived:economic=-1.
    else:
        values=[]
        for c,r in zip(candidates,references):
            if not math.isfinite(c['cagr']) or not math.isfinite(r['cagr']) or min(c['cagr'],r['cagr'])<=-1:
                raise ValueError('INVALID_OUTER_GROWTH')
            growth=math.tanh(math.log1p(c['cagr'])-math.log1p(r['cagr']))
            risk=0. if c['calmar'] is None or r['calmar'] is None else math.tanh((c['calmar']-r['calmar'])/(1+abs(r['calmar'])))
            values.append(.7*growth+.3*risk)
        economic=statistics.median(values)
    return dict(economic=economic,information=1.,resource=-.02*credit,total=economic-.02*credit,
        stage_survived=survived,meaning='RESEARCH_ALLOCATION_UTILITY_NOT_INVESTMENT_RETURN')


def update(state,action,observation):
    if action['id'] in state['completed_actions']:raise ValueError('DUPLICATE_RESEARCH_ACTION_REWARD')
    result=copy.deepcopy(state);r=reward(observation,action['resource_credit']);f=result['families'][action['family']]
    if r['total'] is not None:
        w=.25 if action['stage']=='pilot' else 1.
        f['value']+=(r['total']-f['value'])*w/(f['weight']+w);f['weight']+=w;f['updates']+=1
    if action['stage']=='pilot':
        f['pilot_done']=True;f['pilot_survived']=bool(r.get('stage_survived',False))
    else:f['validation_done']=True
    result['completed_actions'].append(action['id'])
    result['observations'].append(dict(action_id=action['id'],reward=r))
    return result,r
