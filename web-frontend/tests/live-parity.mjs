import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import ts from 'typescript'

function moduleURL(name, imports={}) {
  let source=readFileSync(new URL('../src/features/accounts/'+name+'.ts',import.meta.url),'utf8')
  for(const [id,url] of Object.entries(imports))source=source.replaceAll("'"+id+"'","'"+url+"'")
  const {outputText}=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2023}})
  return 'data:text/javascript;base64,'+Buffer.from(outputText).toString('base64')
}
const {checkReview,normalizePolicy}=await import(moduleURL('portfolioReview',{'./positionBasis':moduleURL('positionBasis')}))
const {cmd,result:r}=JSON.parse(readFileSync(process.argv[2],'utf8'))
const p=normalizePolicy(cmd.policy)
const view={revision:cmd.revision,strategy:r.strategy,registration:r.registration,day:r.day}
const got=checkReview(view,p,cmd.portion_percent,r)
assert.equal(got.lines.length,7)
assert.equal(got.orders_enabled,false)
assert.equal(got.lines.find(x=>x.symbol==='ETHUSDT').reserved,'1')
assert.equal(new Set(got.lines.map(x=>x.symbol)).size,7)
for(const x of got.lines){
 const full=Number(x.target_usdt)/Number(x.mark)-(Number(x.account_held)-Number(x.reserved))-Number(x.pending)
 assert.ok(Math.abs(full-Number(x.delta))<Number(x.step)+1e-12)
 assert.ok(Math.abs(Number(x.delta)-Number(x.allowed)-Number(x.remainder))<1e-9)
 if(Number(x.allowed)){
  assert.ok(Math.abs(Math.abs(Number(x.allowed))*Number(x.limit)-Number(x.notional))<1e-8)
  assert.equal(x.side,Number(x.allowed)>0?'BUY':'SELL')
 }
}
for(const patch of [{revision:99},{day:'other'},{registration:'old'},{orders_enabled:true},{receipt:''},{portion_percent:'100'}]){
 assert.throws(()=>checkReview(view,p,cmd.portion_percent,{...r,...patch}))
}
process.stdout.write('OK')
