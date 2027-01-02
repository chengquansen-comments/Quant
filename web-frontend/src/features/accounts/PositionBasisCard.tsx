import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Calculator } from 'lucide-react'
import { Card } from '../../shared/ui/Card'
import { apiFetch } from '../../shared/services/http'
import { formatMoney, formatPercent } from '../../shared/lib/format'
import { basisRequest, verifyPreview, type BasisPreview, type BasisRequest } from './positionBasis'

const inputClass = 'mt-1.5 block w-full rounded-lg border border-white/10 bg-slate-950 px-3 py-2 text-sm text-slate-100'
const money = (value: string) => formatMoney(Number(value)) + ' U'

export function PositionBasisCard() {
  const [mode, setMode] = useState<BasisRequest['mode']>('unified')
  const [date, setDate] = useState('')
  const [seed, setSeed] = useState('')
  const [data, setData] = useState<BasisPreview | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const request = useRef<AbortController | null>(null)
  useEffect(() => () => request.current?.abort(), [])
  useEffect(() => {
    if (!data) return
    const timer = window.setTimeout(() => {
      setData(null)
      setError('快照已过期，请在同步后重新试算')
    }, Math.max(0, data.as_of_ms + 900_000 - Date.now()))
    return () => window.clearTimeout(timer)
  }, [data])

  function reset() {
    request.current?.abort()
    setData(null)
    setError('')
    setBusy(false)
  }
  async function run(e: FormEvent) {
    e.preventDefault()
    reset()
    const ctrl = new AbortController()
    request.current = ctrl
    setBusy(true)
    try {
      const params = basisRequest(mode, date, seed)
      const result = await apiFetch<BasisPreview>('/api/v1/account-holdings/position-basis', {
        method: 'POST', signal: ctrl.signal, body: JSON.stringify(params),
      })
      if (!ctrl.signal.aborted) setData(verifyPreview(params, result))
    } catch (cause) {
      if (!ctrl.signal.aborted) setError(cause instanceof Error ? cause.message : '资金试算失败')
    } finally {
      if (!ctrl.signal.aborted) setBusy(false)
    }
  }

  return <Card className="p-5">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <h2 className="flex items-center gap-2 text-base font-semibold text-slate-100">
        <Calculator size={18} className="text-teal-300" />币安合约仓位试算
      </h2>
      <span className="text-xs text-slate-400">只读 · 不改变实盘设置</span>
    </div>
    <form onSubmit={run} className="mt-4 flex flex-wrap items-end gap-3">
      <label className="min-w-48 flex-1 text-xs text-slate-400">目标资金基准
        <select className={inputClass} value={mode} onChange={e => { reset(); setMode(e.target.value === 'dated' ? 'dated' : 'unified') }}>
          <option value="unified">统一账户实际权益</option>
          <option value="dated">指定日期和初始资金</option>
        </select>
      </label>
      {mode === 'dated' && <>
        <label className="min-w-40 flex-1 text-xs text-slate-400">入市日期（纽约）
          <input type="date" required className={inputClass} value={date} onChange={e => { reset(); setDate(e.target.value) }} />
        </label>
        <label className="min-w-40 flex-1 text-xs text-slate-400">初始资金（USDT）
          <input inputMode="decimal" required placeholder="例如 80000" className={inputClass} value={seed}
            onChange={e => { reset(); setSeed(e.target.value.trim()) }} />
        </label>
      </>}
      <button disabled={busy} className="rounded-lg bg-teal-300 px-4 py-2 text-sm font-semibold text-slate-950 disabled:opacity-60">
        {busy ? '正在核对…' : '试算目标'}
      </button>
    </form>
    <p className="mt-3 text-xs leading-5 text-slate-400">
      {mode === 'dated' ? '从首个有效共同收盘起按策略净收益复利，忽略外部调拨。' : '按最新已核对的统一账户实际权益折算，调拨会影响目标金额。'}
      合约杠杆不重复放大目标。实盘仍须单独核对资金与保证金。
    </p>
    {error && <p role="alert" className="mt-3 text-sm text-amber-300">{error}</p>}
    {data && <div aria-live="polite" className="mt-4 border-t border-white/10 pt-4">
      <div className="flex flex-wrap justify-between gap-2 text-xs text-slate-400">
        <span>{data.strategy} · 信号日 {data.day}</span>
        <span>账户快照 {new Date(data.as_of_ms).toLocaleString('zh-CN', { timeZone: 'Asia/Shanghai', hour12: false })} 北京时间</span>
      </div>
      {data.selection.mode === 'dated' && <p className="mt-2 text-sm text-slate-300">
        指定 {data.selection.start_date} · 实际起算 {data.effective_date} · 初始 {money(data.selection.initial_usdt)} · 净值倍数 {data.net_growth}
      </p>}
      <dl className="mt-4 grid grid-cols-2 gap-4 tabular-nums md:grid-cols-4">
        {([['计算本金', money(data.capital_usdt)], ['实际权益', money(data.actual_equity)],
          ['可用余额', money(data.available_usdt)], ['目标总名义 / 实际权益', formatPercent(Number(data.gross_to_equity))]]).map(([label, value]) =>
          <div key={label}><dt className="text-xs text-slate-400">{label}</dt><dd className="mt-1 font-semibold text-slate-100">{value}</dd></div>)}
      </dl>
      <div className="mt-3 overflow-x-auto">
        <table className="w-full whitespace-nowrap text-right text-sm tabular-nums">
          <thead className="text-xs text-slate-400"><tr>
            {['标的', '实仓', '在途', '目标权重', '目标金额', '取整后持仓', '净差额'].map(col =>
              <th key={col} scope="col" className="py-3 pl-4 first:pl-0 first:text-left">{col}</th>)}
          </tr></thead>
          <tbody>{data.legs.map(row => <tr key={row.symbol} className="border-t border-white/5 text-slate-200">
            <th scope="row" className="py-3 text-left">{row.symbol}</th>
            <td className="pl-4">{row.held}</td><td className="pl-4">{row.pending}</td>
            <td className="pl-4">{formatPercent(Number(row.weight))}</td>
            <td className="pl-4">{money(row.target_usdt)}</td><td className="pl-4">{row.after}</td>
            <td className="pl-4 font-medium text-teal-300">{row.delta}</td>
          </tr>)}</tbody>
        </table>
      </div>
      <p className="mt-2 text-xs text-slate-400">目标总名义 {money(data.gross_target_usdt)} · 净差额正数为买入，负数为卖出 · 仅按当期权重试算，未获交易授权</p>
    </div>}
  </Card>
}
