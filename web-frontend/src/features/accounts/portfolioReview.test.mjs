import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import ts from 'typescript'
function moduleURL(name, imports = {}) {
  let source = readFileSync(new URL(name + '.ts', import.meta.url), 'utf8')
  for (const [id, url] of Object.entries(imports)) source = source.replaceAll("'" + id + "'", "'" + url + "'")
  const { outputText } = ts.transpileModule(source, {
    compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2023 },
  })
  return 'data:text/javascript;base64,' + Buffer.from(outputText).toString('base64')
}
const { normalizePolicy, samePolicy, checkReview } = await import(
  moduleURL('portfolioReview', { './positionBasis': moduleURL('positionBasis') })
)
const policy = {
  selection: { mode: 'dated', start_date: '2026-12-26', initial_usdt: '80000.000' },
  risk_percent: '70',
  reserved: { ETHUSDT: '1', SOXSUSDT: '-2', BTCUSDT: '' },
  execution_mode: 'manual',
}
const p = normalizePolicy(policy)
assert.equal(p.selection.initial_usdt, '80000')
assert.deepEqual(p.reserved, { ETHUSDT: '1', SOXSUSDT: '-2' })
assert.ok(samePolicy(p, policy))
assert.throws(() => normalizePolicy({ ...policy, execution_mode: 'automatic' }))
assert.throws(() => normalizePolicy({ ...policy, risk_percent: '105' }))
assert.throws(() => normalizePolicy({ ...policy, reserved: { ETHUSDT: 'invalid' } }))
const view = { strategy: 's', registration: 'r', day: '2026-12-31', revision: 2 }
const review = {
  ...view,
  policy: p,
  preview_id: 'h',
  receipt: 'd',
  portion_percent: '25',
  orders_enabled: false,
}
assert.equal(checkReview(view, policy, '25', review), review)
for (const edit of [
  { orders_enabled: true },
  { registration: 'other' },
  { strategy: 'other' },
  { revision: 3 },
  { day: '2027-01-04' },
  { portion_percent: '50' },
  { policy: { ...p, reserved: {} } },
]) {
  assert.throws(() => checkReview(view, policy, '25', { ...review, ...edit }))
}
console.log('Portfolio workbench request, revision, mode and stale preview checks passed')
