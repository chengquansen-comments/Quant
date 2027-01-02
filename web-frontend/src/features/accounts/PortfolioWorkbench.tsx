import { useEffect, useRef, useState } from 'react'
import { ArrowRight, RefreshCw, ShieldCheck } from 'lucide-react'
import { apiFetch } from '../../shared/services/http'
import { Card } from '../../shared/ui/Card'
import { formatMoney, formatPercent } from '../../shared/lib/format'
import { PositionBasisCard } from './PositionBasisCard'
import {
  checkReview,
  normalizePolicy,
  samePolicy,
  type FundingPolicy,
  type FundingView,
  type Review,
} from './portfolioReview'

const root = '/api/v1/portfolio-review'
const number = (s: string) => formatMoney(Number(s))
const percent = (s: number | null) => (s === null ? '待核' : formatPercent(s))
const date = (v: number) => new Date(v).toLocaleString('zh-CN', { timeZone: 'Asia/Shanghai', hour12: false })
const input =
  'mt-1.5 block w-full rounded-lg border border-white/10 bg-slate-950 px-3 py-2 text-sm text-slate-100'
const neutral = 'rounded-lg border border-white/15 px-3 py-2 text-sm hover:bg-white/5 disabled:opacity-40'
const action =
  'rounded-lg bg-teal-300 px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-teal-200 disabled:opacity-35'
const initial: FundingPolicy = {
  selection: { mode: 'unified' },
  risk_percent: '80',
  reserved: {},
  execution_mode: 'manual',
}

async function send<T>(url: string, method: string, body: unknown, signal: AbortSignal) {
  return apiFetch<T>(root + url, { method, body: JSON.stringify(body), signal })
}

export function PortfolioWorkbench() {
  const [view, setView] = useState<FundingView | null>(null)
  const [policy, setPolicy] = useState<FundingPolicy>(initial)
  const [portion, setPortion] = useState('100')
  const [review, setReview] = useState<Review | null>(null)
  const [symbols, setSymbols] = useState<string[]>([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [confirmation, setConfirmation] = useState(false)
  const task = useRef<AbortController | null>(null)
  const key = useRef('')
  function clear() {
    task.current?.abort()
    setReview(null)
    setConfirmation(false)
    setBusy(false)
    setError('')
    setNotice('')
    key.current = ''
  }
  function change(p: FundingPolicy) {
    clear()
    setPolicy(p)
  }
  async function run(what: 'reload' | 'preview' | 'save' | 'paper') {
    task.current?.abort()
    const c = new AbortController()
    task.current = c
    setBusy(true)
    setError('')
    setNotice('')
    try {
      let v = view
      let settings = policy
      if (what === 'reload') {
        setReview(null)
        setView(null)
        setSymbols([])
        setConfirmation(false)
        v = await apiFetch<FundingView>(root + '/current', { signal: c.signal })
        if (c.signal.aborted) return
        if (v.orders_enabled !== false) throw new Error('只读权限无法核实')
        settings = v.policy
        setView(v)
        setPolicy(settings)
        setSymbols(Object.keys(settings.reserved))
        if (v.needs_switch && !v.carry_available) return
      }
      if (!v) throw new Error('请先同步账户和资金版本')
      const selected = normalizePolicy(settings)
      const request = { policy: selected, portion_percent: portion, revision: v.revision }
      if (what === 'save' || what === 'paper') {
        if (!review) throw new Error('请先重新检阅')
        checkReview(v, selected, portion, review)
        const bound = { ...request, preview_id: review.preview_id }
        if (what === 'paper') {
          key.current ||= crypto.randomUUID()
          const reply = await send<{ status: string; duplicate: boolean; review: Review }>(
            '/paper',
            'POST',
            { ...bound, request_id: key.current },
            c.signal,
          )
          if (c.signal.aborted) return
          if (reply.status !== 'SIMULATED' || reply.review.preview_id !== review.preview_id)
            throw new Error('批次回执不一致')
          setNotice(
            reply.duplicate
              ? '已核对原模拟批次，没有重复登记。'
              : '已记录模拟批次。未提交交易所，实仓和在途均未改变。',
          )
          setView({ ...v, last_paper: reply.review })
          setConfirmation(false)
          return
        }
        const saved = await send<{ revision: number; orders_enabled: boolean }>(
          '/funding',
          'PUT',
          bound,
          c.signal,
        )
        if (c.signal.aborted) return
        if (saved.orders_enabled || saved.revision !== v.revision + 1)
          throw new Error('请核实已保存的资金版本')
        v = { ...v, policy: selected, revision: saved.revision, needs_switch: false, last_paper: undefined }
        setView(v)
        setPolicy(selected)
        setNotice('资金设置已保存，已按新版本重新检阅。')
      }
      setReview(null)
      setConfirmation(false)
      key.current = ''
      const q = await send<Review>('/preview', 'POST', { ...request, revision: v.revision }, c.signal)
      if (c.signal.aborted) return
      setReview(checkReview(v, selected, portion, q))
      setSymbols([...new Set([...q.lines.map((l) => l.symbol), ...Object.keys(selected.reserved)])])
    } catch (e) {
      if (c.signal.aborted) return
      setReview(null)
      setConfirmation(false)
      setError(e instanceof Error ? e.message : '操作失败，请刷新检阅')
    } finally {
      if (!c.signal.aborted) setBusy(false)
    }
  }
  useEffect(() => {
    const id = setTimeout(() => void run('reload'), 0)
    return () => {
      clearTimeout(id)
      task.current?.abort()
    }
    // Reload only on initial entry. Editing settings cannot silently replace a draft.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])
  useEffect(() => {
    if (!review) return
    const id = setTimeout(
      () => {
        task.current?.abort()
        setBusy(false)
        setReview(null)
        setConfirmation(false)
        setError('快照已过期，请刷新检阅')
      },
      Math.max(0, review.as_of_ms + 900000 - Date.now()),
    )
    return () => clearTimeout(id)
  }, [review])

  const s = policy.selection
  const saved = Boolean(
    review && view && view.revision > 0 && !view.needs_switch && samePolicy(view.policy, review.policy),
  )
  const changed = review?.lines.filter((l) => Number(l.allowed) !== 0) ?? []
  const already = view?.last_paper?.preview_id === review?.preview_id
  return (
    <div className="space-y-3">
      <Card className="p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold text-slate-100">
              组合调仓{' '}
              <span className="ml-2 rounded bg-teal-300/10 px-2 py-1 text-xs text-teal-300">人工模拟</span>
            </h2>
            <p className="mt-2 text-xs text-slate-400">
              {view
                ? view.strategy + ' · 信号日 ' + view.day + ' · 资金版本 ' + view.revision
                : '按唯一正式策略读取账户和在途'}
            </p>
          </div>
          <button className={neutral} onClick={() => void run('reload')} disabled={busy}>
            <RefreshCw className="mr-2 inline" size={14} />
            刷新已存设置
          </button>
        </div>
        {view?.needs_switch && (
          <div className="mt-4 rounded-lg bg-amber-400/10 p-3 text-sm text-amber-200">
            {view.previous_strategy} <ArrowRight className="inline" size={15} /> {view.strategy} ·
            上期计算资金 {view.previous_capital && number(view.previous_capital)} U（{view.previous_day}）
            <p>
              {view.carry_available
                ? '默认承接切换日计算资金，核实后保存。也可重设日期和本金。'
                : '缺少同日交接金额，承接暂停。请核对旧策略收盘或明确重设起点。'}
            </p>
          </div>
        )}
        <fieldset disabled={busy} className="mt-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
          <label className="col-span-2 text-xs text-slate-400 lg:col-span-1">
            资金来源
            <select
              className={input}
              value={s.mode}
              onChange={(e) =>
                change({
                  ...policy,
                  selection:
                    e.target.value === 'dated'
                      ? { mode: 'dated', start_date: '', initial_usdt: '' }
                      : { mode: 'unified' },
                })
              }
            >
              <option value="unified">实际账户权益</option>
              <option value="dated">指定日空仓入市</option>
            </select>
          </label>
          {s.mode === 'dated' && (
            <>
              <label className="text-xs text-slate-400">
                入市日期（纽约）
                <input
                  className={input}
                  type="date"
                  max={view?.day}
                  value={s.start_date}
                  onChange={(e) => change({ ...policy, selection: { ...s, start_date: e.target.value } })}
                />
              </label>
              <label className="text-xs text-slate-400">
                初始资金 U
                <input
                  className={input}
                  inputMode="decimal"
                  value={s.initial_usdt}
                  onChange={(e) =>
                    change({ ...policy, selection: { ...s, initial_usdt: e.target.value.trim() } })
                  }
                />
              </label>
            </>
          )}
          <label className="text-xs text-slate-400">
            最大压力 / 实际权益（%）
            <input
              className={input}
              inputMode="decimal"
              value={policy.risk_percent}
              onChange={(e) => change({ ...policy, risk_percent: e.target.value })}
            />
          </label>
          <label className="text-xs text-slate-400">
            本次调仓比例
            <select
              className={input}
              value={portion}
              onChange={(e) => {
                clear()
                setPortion(e.target.value)
              }}
            >
              {['25', '50', '75', '100'].map((n) => (
                <option key={n} value={n}>
                  {n}%
                </option>
              ))}
            </select>
          </label>
          <label className="text-xs text-slate-400">
            执行方式
            <select className={input} defaultValue="manual">
              <option value="manual">人工确认 · 仅模拟</option>
              <option value="automatic" disabled>
                自动执行 · 未开放
              </option>
            </select>
          </label>
        </fieldset>
        <details className="mt-4 rounded-lg border border-white/10 p-3">
          <summary className="cursor-pointer text-sm text-slate-300">
            保留非策略仓位 · {Object.values(policy.reserved).filter((x) => Number(x) !== 0).length} 项
          </summary>
          <p className="my-2 text-xs text-slate-400">
            默认纳入全部实仓。保留数量多仓为正、空仓为负，不参与减仓，仍占用风险。清空即取消保留。
          </p>
          <div className="grid grid-cols-2 gap-2 lg:grid-cols-4">
            {symbols.map((t) => (
              <label key={t} className="text-xs text-slate-400">
                {t}
                <input
                  className={input}
                  disabled={busy}
                  inputMode="text"
                  placeholder="0"
                  value={policy.reserved[t] ?? ''}
                  onChange={(e) =>
                    change({ ...policy, reserved: { ...policy.reserved, [t]: e.target.value.trim() } })
                  }
                />
              </label>
            ))}
          </div>
        </details>
        <div className="mt-4 flex flex-wrap items-center gap-3">
          <button className={action} disabled={busy || !view} onClick={() => void run('preview')}>
            {busy ? '核对中…' : '重新检阅'}
          </button>
          <button className={neutral} disabled={busy || !review || saved} onClick={() => void run('save')}>
            保存资金设置
          </button>
          <span className="text-xs text-slate-400">
            {s.mode === 'dated' ? '独立复利，外部调拨不改变计算资金。' : '按最新核实权益计算。'}
            调仓比例只作用于本次差额。
          </span>
        </div>
        {error && (
          <p role="alert" className="mt-3 text-sm text-amber-300">
            {error}
          </p>
        )}
        {notice && (
          <p role="status" className="mt-3 text-sm text-teal-300">
            {notice}
          </p>
        )}
        {review && (
          <>
            <dl className="mt-5 grid grid-cols-2 gap-4 border-t border-white/10 pt-4 tabular-nums lg:grid-cols-4">
              {[
                ['计算资金', number(review.capital_usdt) + ' U'],
                ['账户权益', number(review.actual_equity) + ' U'],
                ['可用保证金', number(review.available_usdt) + ' U'],
                ['含保留仓的名义 / 权益', formatPercent(Number(review.gross_to_equity))],
              ].map(([label, value]) => (
                <div key={label}>
                  <dt className="text-xs text-slate-400">{label}</dt>
                  <dd className="mt-1 font-semibold text-slate-100">{value}</dd>
                </div>
              ))}
            </dl>
            <p className="mt-3 text-xs text-slate-400">
              快照 {date(review.as_of_ms)} · {review.effective && '实际起算 ' + review.effective + ' · '}压力{' '}
              {percent(review.risk_before)} → {percent(review.risk_after)} · 生效上限{' '}
              {percent(review.risk_max)}
            </p>
            {review.warnings.map((w) => (
              <p key={w} className="mt-2 text-xs text-amber-300">
                {w}
              </p>
            ))}
            <div className="mt-4 divide-y divide-white/10 border-t border-white/10 tabular-nums md:hidden">
              {review.lines.map((l) => (
                <section key={l.symbol} className="space-y-2 py-3">
                  <div className="flex items-center justify-between text-sm font-semibold">
                    <span>
                      {l.symbol} · {formatPercent(Number(l.weight))}
                    </span>
                    <span
                      className={
                        Number(l.allowed) > 0
                          ? 'text-teal-300'
                          : Number(l.allowed) < 0
                            ? 'text-rose-300'
                            : 'text-slate-400'
                      }
                    >
                      {Number(l.allowed) === 0
                        ? '本次不调'
                        : (l.side === 'BUY' ? '买入 ' : '卖出 ') + l.allowed.replace(/^-/, '')}
                    </span>
                  </div>
                  <p className="text-sm">
                    实仓 {l.account_held} → 目标 {l.account_goal}
                  </p>
                  <p className="text-xs text-slate-400">
                    保留 {l.reserved} · 在途 {l.pending} · 净差 {l.delta} · 剩余 {l.remainder}
                  </p>
                  {l.notional && (
                    <p className="text-xs text-slate-300">
                      参考价 {l.limit} · 预计 {number(l.notional)} U
                    </p>
                  )}
                  {l.reason && <p className="text-xs text-amber-300">{l.reason}</p>}
                </section>
              ))}
            </div>
            <div className="mt-4 hidden overflow-auto md:block">
              <table className="w-full whitespace-nowrap text-right text-sm tabular-nums">
                <thead className="text-xs text-slate-400">
                  <tr>
                    {[
                      '合约',
                      '实仓',
                      '保留',
                      '在途',
                      '权重',
                      '账户目标',
                      '完整差额',
                      '本次允许',
                      '剩余差额',
                      '参考限价',
                      '预计金额 U',
                    ].map((col) => (
                      <th key={col} scope="col" className="py-3 pl-4 first:pl-0 first:text-left">
                        {col}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {review.lines.map((l) => (
                    <tr key={l.symbol} className="border-t border-white/5 text-slate-200">
                      <th scope="row" className="py-3 text-left">
                        {l.symbol}
                        {l.reason && <p className="text-xs font-normal text-amber-300">{l.reason}</p>}
                      </th>
                      <td className="pl-4">{l.account_held}</td>
                      <td className="pl-4">{l.reserved}</td>
                      <td className="pl-4">{l.pending}</td>
                      <td className="pl-4">{formatPercent(Number(l.weight))}</td>
                      <td className="pl-4">{l.account_goal}</td>
                      <td className="pl-4">{l.delta}</td>
                      <td
                        className={
                          'pl-4 font-semibold ' +
                          (Number(l.allowed) > 0
                            ? 'text-teal-300'
                            : Number(l.allowed) < 0
                              ? 'text-rose-300'
                              : 'text-slate-400')
                        }
                      >
                        {l.allowed}
                      </td>
                      <td className="pl-4">{l.remainder}</td>
                      <td className="pl-4">{l.limit ?? '—'}</td>
                      <td className="pl-4">{l.notional ? number(l.notional) : '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
              <p className="text-xs text-slate-400">
                正数买入，负数卖出。剩余差额按本批全成估算。{!saved && '模拟前先保存设置。'}
              </p>
              <button
                className={neutral}
                disabled={busy || !saved || already || !changed.length}
                onClick={() => setConfirmation(true)}
              >
                <ShieldCheck size={15} className="mr-1 inline" />
                {already ? '本批已模拟' : '核对模拟批次'}
              </button>
            </div>
            {confirmation && (
              <div className="mt-4 rounded-lg border border-teal-300/20 bg-teal-300/5 p-4">
                <h3 className="font-semibold">确认本批模拟 · {review.portion_percent}%</h3>
                <p className="mt-1 text-sm text-slate-400">仅登记模拟批次，不会向交易所提交订单。</p>
                {changed.map((l) => (
                  <p key={l.symbol} className="my-2 text-sm tabular-nums">
                    {l.symbol} · {l.side === 'BUY' ? '买入' : '卖出'}
                    {l.reduce_only ? '减仓' : '开仓'} {Math.abs(Number(l.allowed))} × {l.limit} ·{' '}
                    {l.notional && number(l.notional)} U
                  </p>
                ))}
                <div className="flex gap-3">
                  <button className={neutral} disabled={busy} onClick={() => setConfirmation(false)}>
                    返回
                  </button>
                  <button className={action} disabled={busy} onClick={() => void run('paper')}>
                    确认模拟
                  </button>
                </div>
              </div>
            )}
          </>
        )}
      </Card>
      <details>
        <summary className="cursor-pointer text-sm text-slate-400">仅对照 · 按当前权重等比例试算</summary>
        <div className="mt-2">
          <PositionBasisCard />
        </div>
      </details>
    </div>
  )
}
