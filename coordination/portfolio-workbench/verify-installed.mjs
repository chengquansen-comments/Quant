// Verify a fresh installed simulator via its real loopback HTTP service.
import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import {spawn} from 'node:child_process'
import {once} from 'node:events'
import {createInterface} from 'node:readline'
import {chromium} from '../../scripts/portfolio_loop/node_modules/playwright-core/index.mjs'

const target = path.resolve(process.argv[2])
const out = path.resolve(process.argv[3])
const app = path.join(target,'app')
assert.equal(JSON.parse(fs.readFileSync(path.join(target,'verified.json'))).orders_enabled,false)
const qa = fs.mkdtempSync(path.join(target,'web-acceptance-'))
for(const name of ['web','tools','runbooks','portfolio-paper.exe']){
  fs.cpSync(path.join(app,name),path.join(qa,name),{recursive:true,errorOnExist:true,force:false})
}
fs.mkdirSync(out,{recursive:true})
const env = {SystemRoot:process.env.SystemRoot, WINDIR:process.env.WINDIR,
  PATH:[path.join(target,'dependencies/python/Scripts'),path.join(process.env.SystemRoot,'System32'),process.env.SystemRoot].join(';'),
  OPENBLAS_NUM_THREADS:'1', PYTHONNOUSERSITE:'1', PYTHONDONTWRITEBYTECODE:'1', TEMP:qa, TMP:qa}
async function launch(){
  const child=spawn(path.join(qa,'portfolio-paper.exe'),[],{cwd:qa,env,windowsHide:true})
  const exit=once(child,'exit')
  const lines=createInterface({input:child.stdout})
  const guard=setTimeout(()=>child.stdin.end(),60000)
  child.stderr.resume()
  for await (const line of lines){
    if(line.startsWith('PAPER http://127.0.0.1:')){
      const url=line.slice(6)
      assert.match(url,/^http:\/\/127\.0\.0\.1:\d+$/)
      return {url,stop:async()=>{clearTimeout(guard);child.stdin.end();assert.equal((await exit)[0],0)}}
    }
  }
  clearTimeout(guard)
  throw Error('server did not start')
}
const executablePath=[process.env.PORTFOLIO_BROWSER,'C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'].find(p=>p&&fs.existsSync(p))
const browser=await chromium.launch({headless:true,executablePath,args:['--disable-background-networking','--disable-sync']})
let service
try{
  service=await launch()
  const page=await browser.newPage({viewport:{width:1410,height:1020},locale:'zh-CN',serviceWorkers:'block'})
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  await page.route('**/*',r=>{
    if(new URL(r.request().url()).origin!==service.url){errors.push('external request');return r.abort()}
    return r.continue()
  })
  const button=name=>page.getByRole('button',{name,exact:true})
  await page.goto(service.url)
  await page.locator('tbody tr').first().waitFor()
  assert.equal(await page.locator('tbody tr').count(),7)
  assert.equal(await page.getByLabel('执行方式').inputValue(),'manual')
  await button('保存资金设置').click()
  await button('核对模拟批次').click()
  await page.screenshot({path:path.join(out,'paper.png'),fullPage:true})
  await button('确认模拟').click()
  await button('本批已模拟').waitFor()
  const orders=async()=>{
    const obj=await (await page.request.get(service.url+'/sandbox/orders')).json()
    assert.ok(obj.simulation&&!obj.orders_enabled)
    return obj.orders
  }
  const end=Date.now()+25000
  let before=await orders()
  while(before?.[0]?.status!=='PARTIAL'&&Date.now()<end){
    await new Promise(resolve=>setTimeout(resolve,200))
    before=await orders()
  }
  assert.equal(before.length,4)
  assert.equal(before[0].notional,'20')
  await service.stop()
  service=null
  service=await launch()
  await page.goto(service.url)
  await button('本批已模拟').waitFor()
  assert.deepEqual(await orders(),before)
  const expired=await (await page.request.post(service.url+'/sandbox/expiry',{data:{}})).json()
  assert.equal(expired.expired,4)
  const after=await orders()
  assert.equal(after.length,4)
  assert.ok(after.every(x=>x.status==='EXPIRED'&&x.open==='0'))
  assert.equal(after[0].notional,'20')
  assert.deepEqual(errors,[])
  fs.writeFileSync(path.join(out,'browser.json'),JSON.stringify({synthetic:true,before,after,expired},null,2)+'\n')
  console.log('PASS installed UI, manual paper, restart, expiry')
}finally{
  try{if(service)await service.stop()}finally{await browser.close()}
}
