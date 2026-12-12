"""RR-2C direct allocation, frozen candidate family and factor ablations."""
import numpy as np
import pandas as pd
from scipy.optimize import minimize

from tools.market.all_weather_rr2b import COLLAPSE, SLEEVES, euler
from tools.market.all_weather_stage1r import csv


ROUTES = ('J-ANCHOR', 'J-RETURN', 'J-RISK', 'J-MV', 'J-TREND', 'J-TAIL',
          'J-SHARPE', 'J-BL', 'J-MV2', 'J-MV4')
PRIOR = np.array([.04, .015, .01, .01, .01])
CAPS = np.array([.65, .65, .65, .30, .30])
RISK_AVERSION = 3.
ANCHOR_PENALTY = .20
TURNOVER_PENALTY = .012
L1_EPS = .0001


def expected_returns(sleeve_returns, t, covariance, anchor, trend):
    # Negative daily excess means are valid. Weak evidence uses structural priors.
    history = sleeve_returns[max(1, t - 755):t + 1]
    realized = np.full(5, np.nan)
    shrunk = PRIOR.copy()
    if len(history) == 756 and np.isfinite(history).all():
        realized = 252 * (np.log1p(history[:, :-1]) - np.log1p(history[:, -1:])).mean(axis=0)
        shrunk = .75 * PRIOR + .25 * np.clip(realized, -.12, .12)

    # Covariance of excess legs uses BIL as the numeraire in both dimensions.
    excess_cov = covariance[:-1, :-1] - covariance[:-1, -1:] - covariance[-1:, :-1] + covariance[-1, -1]
    equilibrium = RISK_AVERSION * excess_cov @ anchor[:-1]
    tau_cov = .05 * excess_cov
    omega = np.diag(3. * np.diag(tau_cov))
    posterior = equilibrium + tau_cov @ np.linalg.solve(tau_cov + omega, shrunk - equilibrium)
    return dict(observed=realized, shrunk=shrunk, trend=shrunk + .015 * np.sign(trend),
                equilibrium=equilibrium, posterior=posterior)


def solve(route, anchor_pre, guarded, row, forecasts, excess_returns, previous):
    # x denotes pre-guard risky capital. A linear transform applies today's DBC
    # protection, then allocates the funded residual to BIL.
    scales = np.ones(5)
    scales[-1] = .5 if guarded else 1.
    transform = np.vstack((np.diag(scales), -scales))
    cash = np.array([0., 0., 0., 0., 0., 1.])
    parent = cash + transform @ anchor_pre
    np.testing.assert_allclose(parent, row['target'], rtol=0., atol=1e-10)
    cov = row['cov']
    variance_a = parent @ cov @ parent
    equity_limit = max(.55, euler(parent, cov)[0])
    mu = forecasts['shrunk']
    if route == 'J-TREND':
        mu = forecasts['trend']
    if route == 'J-BL':
        mu = forecasts['posterior']
    aversion = {'J-MV2': 2., 'J-MV4': 4.}.get(route, RISK_AVERSION)
    use_return = route not in ('J-RISK', 'J-ANCHOR')

    def loss(x):
        w = cash + transform @ x
        active = w - parent
        change = w - previous
        smooth = np.sqrt(change * change + L1_EPS**2)
        obj = .5 * ANCHOR_PENALTY * (active @ active) + TURNOVER_PENALTY * (smooth - L1_EPS).sum()
        grad = ANCHOR_PENALTY * active + TURNOVER_PENALTY * change / smooth
        premium = mu @ w[:-1]
        marginal = cov @ w
        if route == 'J-SHARPE':
            sigma = np.sqrt(w @ marginal)
            ratio = np.sqrt(variance_a) / sigma
            obj -= ratio * premium
            grad[:-1] -= ratio * mu
            grad += ratio * premium * marginal / sigma**2
        else:
            if use_return:
                obj -= premium
                grad[:-1] -= mu
            if route == 'J-TAIL':
                downside = np.minimum(excess_returns @ w[:-1], 0.)
                obj += aversion * 252. * np.mean(downside**2)
                grad[:-1] += 2.*aversion*252.*(downside @ excess_returns)/len(downside)
            elif route not in ('J-ANCHOR', 'J-RETURN'):
                obj += .5 * aversion * (w @ marginal)
                grad += aversion * marginal
        return obj, transform.T @ grad

    def limits(x):
        w = cash + transform @ x
        contribution = w * (cov @ w)
        variance_ratio = contribution.sum() / variance_a
        equity_room = equity_limit * contribution[:-1].sum() - contribution[0]
        return np.array([1.-x.sum(), .65-x[1:3].sum(), 1.-variance_ratio,
                         variance_ratio-.90**2, equity_room/variance_a])

    def limit_grad(x):
        w = cash + transform @ x
        marg = cov @ w
        dc = (np.diag(marg) + w[:, None] * cov) @ transform / variance_a
        var_grad = dc.sum(axis=0)
        return np.stack((-np.ones(5), np.array([0.,-1.,-1.,0.,0.]), -var_grad,
                         var_grad, equity_limit*dc[:-1].sum(axis=0)-dc[0]))

    opt = minimize(loss, anchor_pre, method='SLSQP', jac=True,
                   bounds=list(zip(np.zeros(5),CAPS,strict=True)),
                   constraints=[{'type':'ineq','fun':limits,'jac':limit_grad}],
                   options={'ftol':1e-11,'maxiter':90})
    weights = np.maximum(opt.x, 0.)
    weights /= max(1., weights.sum())
    feasible = (opt.success and np.isfinite(weights).all() and limits(weights).min() >= -1.e-9
                and (weights <= CAPS+1e-10).all() and loss(weights)[0] <= loss(anchor_pre)[0]+1e-11)
    if not feasible:
        weights = anchor_pre.copy()
    final = cash + transform @ weights
    assert limits(weights).min()>=-1.e-9 and final.min()>=-1.e-10
    assert euler(final,cov)[0] <= equity_limit + 2e-9
    audit = dict(solver_success=bool(opt.success), accepted=bool(feasible),
                 solver_code=opt.status, iterations=opt.nit, utility_gain=loss(anchor_pre)[0]-loss(weights)[0],
                 sigma_A=np.sqrt(variance_a), sigma_final=np.sqrt(final@cov@final),
                 sigma_ratio=np.sqrt((final@cov@final)/variance_a), equity_risk_cap=equity_limit,
                 final_equity_euler=euler(final,cov)[0], pre_commodity=weights[4],
                 unguarded_cash=1.-weights.sum(), capital_change_from_A=np.abs(final-parent).sum()/2.,
                 target_change=np.abs(final-previous).sum()/2.,
                 expected_excess_final=mu@final[:-1],expected_excess_parent=mu@parent[:-1])
    return weights,final,audit


def build(m, parent, guard, features, out):
    """Build six-risky-ETF monthly books for the existing next-open engine."""
    books = {route:{} for route in ROUTES}
    previous = {}
    allocations, signals = [], []
    sleeve_returns = np.c_[m.returns, m.cash_returns] @ COLLAPSE
    for t in sorted(parent):
        original = parent[t]
        anchor_pre = np.r_[original[0]+original[5],original[1:5]]
        row = features[t]
        anchor = row['target']
        pred = expected_returns(sleeve_returns,t,row['cov'],anchor,row['trend'])
        history = sleeve_returns[t-209:t+1]
        assert len(history)==210 and np.isfinite(history).all()
        excess_returns = history[:,:-1]-history[:,-1:]
        for i, sleeve in enumerate(SLEEVES[:-1]):
            signals.append(dict(date=m.dates[t],sleeve=sleeve,prior=PRIOR[i],known_sessions=t,
                                **{key:value[i] for key,value in pred.items()}))
        for route in ROUTES:
            pre,w,info = solve(route,anchor_pre,guard[t],row,pred,excess_returns,previous.get(route,anchor))
            books[route][t] = np.r_[pre[0]/2.,pre[1:],pre[0]/2.]
            previous[route] = w
            allocations.append(dict(date=m.dates[t],route=route,version=f'rr2c-{route.lower()}@1.0.0',
                       dbc_guard=bool(guard[t]),can_execute=t+1<len(m.dates), **info,
                       **{f'w_{k}':value for k,value in zip(SLEEVES,w,strict=True)}))
    csv(out/'joint_forecasts.csv',pd.DataFrame(signals))
    csv(out/'joint_monthly_solution.csv',pd.DataFrame(allocations))
    return books
