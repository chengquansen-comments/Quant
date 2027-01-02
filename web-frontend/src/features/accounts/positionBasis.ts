export type BasisRequest =
  | { mode: 'unified' }
  | { mode: 'dated'; start_date: string; initial_usdt: string }

export type BasisPreview = {
  selection: BasisRequest
  effective_date?: string
  day: string
  strategy: string
  receipt: string
  basis_id: string
  preview_id: string
  as_of_ms: number
  actual_equity: string
  available_usdt: string
  capital_usdt: string
  net_growth?: string
  gross_target_usdt: string
  gross_to_equity: string
  orders_enabled: false
  legs: Array<{
    symbol: string
    weight: string
    mark: string
    held: string
    pending: string
    target_usdt: string
    target_quantity: string
    delta: string
    after: string
  }>
}

export function basisRequest(mode: BasisRequest['mode'], date: string, seed: string): BasisRequest {
  if (mode === 'unified') return { mode }
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date) || !/^(0|[1-9]\d{0,17})(\.\d{1,24})?$/.test(seed) || !/[1-9]/.test(seed)) {
    throw new Error('请填写入市日期和大于零的初始资金')
  }
  const canonical = seed.includes('.') ? seed.replace(/0+$/, '').replace(/\.$/, '') : seed
  return { mode, start_date: date, initial_usdt: canonical }
}

export function verifyPreview(input: BasisRequest, out: BasisPreview) {
  const selected = out.selection
  if (out.orders_enabled !== false || !out.basis_id || !out.preview_id || !out.receipt || input.mode !== selected.mode ||
      (input.mode === 'dated' && (selected.mode !== 'dated' || selected.start_date !== input.start_date ||
        selected.initial_usdt !== input.initial_usdt || !out.effective_date || !out.net_growth))) {
    throw new Error('返回结果与当前资金基准不一致，请重新试算')
  }
  return out
}
