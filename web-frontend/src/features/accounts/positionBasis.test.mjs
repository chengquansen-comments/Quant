import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import ts from 'typescript'
const source = readFileSync(new URL('./positionBasis.ts',import.meta.url),'utf8')
const { outputText } = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2023 } })
const { basisRequest, verifyPreview } = await import('data:text/javascript;base64,' + Buffer.from(outputText).toString('base64'))
const a=basisRequest('unified','2026-12-01','88888')
assert.deepEqual(a,{mode:'unified'})
const b=basisRequest('dated','2026-12-26','80000.000')
assert.deepEqual(b,{mode:'dated', start_date:'2026-12-26',initial_usdt:'80000'})
for (const v of ['0','0.0','1e10','1/2','NaN','-10','80,000']) assert.throws(()=>basisRequest('dated','2026-12-26',v))
assert.throws(()=>basisRequest('dated','','80000'))
const out={selection:b,orders_enabled:false,basis_id:'k',preview_id:'p',receipt:'r',effective_date:'2026-12-28',net_growth:'1.045',capital_usdt:'83600'}
assert.equal(verifyPreview(b,out).capital_usdt,'83600')
assert.throws(()=>verifyPreview(a,out))
assert.throws(()=>verifyPreview(b,{...out,orders_enabled:true}))
assert.throws(()=>verifyPreview(b,{...out,selection:{...b,initial_usdt:'90000'}}))
assert.throws(()=>verifyPreview(b,{...out,selection:{...b,start_date:'2026-12-27'}}))
assert.throws(()=>verifyPreview(b,{...out,net_growth:null}))
console.log('Position basis contract checks passed')
