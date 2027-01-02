import fs from 'node:fs'
import path from 'node:path'
import assert from 'node:assert/strict'
import { build } from '../../web-frontend/node_modules/vite/dist/node/index.js'
import { chromium } from 'playwright-core'

const dir = path.resolve(process.argv[3])
const project = path.resolve('web-frontend')
if (process.argv[2] === 'build') {
  await build({
    root: project,
    configFile: path.join(project, 'vite.config.ts'),
    logLevel: 'error',
    build: {
      outDir: path.join(dir, 'dist'),
      rollupOptions: { input: path.join(project, 'tests/portfolio-loop.html') },
    },
  })
  assert.ok(fs.existsSync(path.join(dir, 'dist/tests/portfolio-loop.html')))
  // Tailwind normalizes @import before Vite's transform hook. Offline fixture
  // only: drop the font stylesheet after bundling. Keep network denial strict.
  const assets=path.join(dir, 'dist/assets')
  for (const name of fs.readdirSync(assets).filter(n=>n.endsWith('.css'))) {
    const output=path.join(assets,name)
    const css=fs.readFileSync(output,'utf8').replace(/@import\s+(?:url\()?["']https:\/\/fonts\.googleapis\.com\/[^"']+["']\)?;/g,'')
    assert.ok(!css.includes('fonts.googleapis.com'))
    fs.writeFileSync(output,css)
  }
} else if (process.argv[2] === 'test') {
  const url = fs.readFileSync(path.join(dir, 'url'), 'utf8').trim()
  assert.match(url, /^http:\/\/127\.0\.0\.1:\d+$/)
  const browsers = [process.env.PORTFOLIO_BROWSER,
    'C:/Program Files/Google/Chrome/Application/chrome.exe',
    'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
    '/usr/bin/chromium','/usr/bin/google-chrome']
  const executablePath = browsers.find(p => p && fs.existsSync(p))
  assert.ok(executablePath, 'set PORTFOLIO_BROWSER to a local Chromium executable')
  const b = await chromium.launch({executablePath, headless: true,
    args: ['--disable-background-networking', '--disable-sync']})
  try {
    const page = await b.newPage({viewport:{width:1360,height:880},locale:'zh-CN',serviceWorkers:'block'})
    page.setDefaultTimeout(9000)
    const errors = [], requests = []
    page.on('pageerror', e => errors.push(e.message))
    await page.route('**/*', r => {
      const u = new URL(r.request().url())
      if (u.origin !== url) { errors.push('non-loopback request: '+u.hostname); return r.abort() }
      if (u.pathname.startsWith('/api/')) {
        requests.push(u.pathname)
        if (!/^\/api\/v1\/portfolio-review\/(current|preview|funding|paper)$/.test(u.pathname)) {
          errors.push('unexpected API');return r.abort()
        }
      }
      return r.continue()
    })
    const button = name => page.getByRole('button', {name,exact:true})
    const byText = txt => page.getByText(txt,{exact:true})
    const row = page.locator('tbody tr').filter({hasText:'ETHUSDT'})
    await page.goto(url+'/tests/portfolio-loop.html')
    await row.waitFor()
    assert.equal(await page.locator('tbody tr').count(),4)
    assert.equal(await page.getByLabel('执行方式').inputValue(), 'manual')
    assert.equal(await page.locator('option[value=automatic]').evaluate(o =>
      o instanceof HTMLOptionElement && o.disabled && !o.selected), true)
    await page.getByLabel('资金来源').selectOption('dated')
    await page.locator('input[type=date]').fill('2026-12-26')
    await page.getByLabel('初始资金 U').fill('80000')
    await page.getByLabel('本次调仓比例').selectOption('50')
    await page.locator('summary').first().click()
    await page.getByLabel('ETHUSDT').fill('1')
    await page.locator('summary').first().click()
    await button('重新检阅').click()
    await byText('83,600.00 U').waitFor()
    const cells = await row.locator('td').allTextContents()
    assert.deepEqual(cells.slice(0,3),['5','1','0.1'])
    assert.deepEqual(cells.slice(4,8),['8.83','3.73','1.86','1.87'])
    assert.equal(await button('核对模拟批次').isDisabled(),true)
    await button('保存资金设置').click()
    await button('核对模拟批次').click()
    await page.screenshot({path:path.join(dir,'desktop.png'),fullPage:true})
    await button('确认模拟').click()
    await button('本批已模拟').waitFor()
    await page.reload()
    await byText('83,600.00 U').waitFor()
    await page.getByLabel('本次调仓比例').selectOption('50')
    await button('重新检阅').click()
    await button('本批已模拟').waitFor()
    assert.equal(requests.filter(x=>x.endsWith('/paper')).length,1)
    await page.setViewportSize({width:390,height:860})
    await byText('买入 1.86').first().waitFor()
    assert.equal(await page.evaluate(()=>document.body.scrollWidth<=innerWidth),true)
    await page.screenshot({path:path.join(dir,'mobile.png'),fullPage:true})
    await page.getByLabel('初始资金 U').fill('120000')
    assert.equal(await row.count(),0)
    await button('重新检阅').click()
    const message=await page.getByRole('alert').innerText()
    assert.match(message,/空仓起步回放/)
    assert.equal(await page.getByRole('button',{name:'确认模拟'}).count(),0)
    await page.setExtraHTTPHeaders({'X-Paper-Fixture':'isolated'})
    await page.setViewportSize({width:1450,height:920})
    await page.reload()
    await row.waitFor()
    assert.equal(await page.locator('tbody tr').count(),7)
    await page.getByLabel('资金来源').selectOption('dated')
    for (const [day,seed,expected] of [['2026-12-31','80000','80,195.24 U'],['2027-01-01','120000','120,097.62 U']]) {
      await page.locator('input[type=date]').fill(day)
      await page.getByLabel('初始资金 U').fill(seed)
      await button('重新检阅').click()
      await byText(expected).waitFor()
    }
    await button('保存资金设置').click()
    await button('核对模拟批次').click()
    await page.screenshot({path:path.join(dir,'independent.png'),fullPage:true})
    await button('确认模拟').click()
    await button('本批已模拟').waitFor()
    assert.equal(requests.filter(x=>x.endsWith('/paper')).length,2)
    assert.deepEqual(errors,[])
    console.log('PASS desktop mobile gross reserved partial persistence duplicate missing_path local_only')
  } finally {
    await b.close()
  }
} else throw Error('expected build or test')
