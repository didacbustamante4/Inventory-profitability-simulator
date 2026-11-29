import assert from 'node:assert/strict'
import { mkdir, writeFile } from 'node:fs/promises'
import { chromium } from 'playwright'

const url=process.env.PRESENTATION_URL||'http://127.0.0.1:5186/'
const browser=await chromium.launch({executablePath:process.env.PRESENTATION_CHROMIUM||undefined,args:process.env.PRESENTATION_SOFTWARE_GPU?['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']:[]})
const page=await browser.newPage({viewport:{width:1920,height:1080}})
const errors=[]
page.on('pageerror',error=>errors.push(error.message))
page.on('console',message=>{if(message.type()==='error')errors.push(message.text())})
const names=['opening','principles','architecture','design-decision','execution','promotion','results','limitations','lessons']
const folder='screenshots/revision'
await mkdir(folder,{recursive:true})
const waitScene=n=>page.locator(`main[data-scene="${n}"]:not([data-transitioning])`).waitFor({timeout:65000})
const shot=name=>page.screenshot({timeout:60000,path:`${folder}/${name}.png`})
try {
  await page.goto(url,{waitUntil:'domcontentloaded',timeout:90000})
  await waitScene(1)
  await page.evaluate(()=>document.fonts.ready)
  await page.locator('.network-host[data-ready=true] canvas').waitFor({timeout:90000})
  await page.keyboard.press('p')
  await page.locator('.deck.paused').waitFor()
  await page.locator('canvas').evaluate(canvas=>canvas.dataset.persistence='true')
  assert.equal(await page.locator('.panel-shell[aria-hidden=false]').count(),0)
  await page.waitForTimeout(500)
  await shot('01-opening')
  await page.keyboard.press('Space')
  for(let n=2;n<=names.length;n++){
    if(n>2) await page.keyboard.press('ArrowRight')
    await waitScene(n)
    assert.equal(await page.locator('canvas').getAttribute('data-persistence'),'true')
    assert.equal(await page.evaluate(()=>window.scrollY),0)
    if(n===3){
      await page.getByRole('button',{name:/Simulation & Business Logic/}).click()
      await page.getByText(/extensions\/promotion.py/).waitFor()
    }
    if(n===5){
      await page.getByRole('button',{name:'Run simulation',exact:true}).click()
      await page.waitForFunction(()=>Number(document.querySelector('.execution-table').dataset.phase)>=3)
      assert.match(await page.locator('.run-led').getAttribute('transform'),/matrix/)
      await shot('05a-execution-active')
      await page.getByText('Workflow replay complete',{exact:true}).waitFor()
      assert.equal(await page.locator('.execution-row.complete').count(),8)
    }
    if(n===7){
      await page.getByText('€2,834.20',{exact:true}).waitFor()
      await page.getByText('+€67.74',{exact:true}).waitFor()
      await page.locator('.analysis-bar').first().evaluate(rect=>rect.dataset.identity='shared')
      await page.getByRole('button',{name:'Cost & fulfilment'}).click()
      await page.getByText('€20.20',{exact:true}).waitFor()
      await page.getByText('13 lost sales',{exact:true}).waitFor()
      assert.equal(await page.locator('.analysis-bar').first().getAttribute('data-identity'),'shared')
      await page.waitForFunction(()=>Number(document.querySelector('.analysis-bar').getAttribute('width'))===108)
      await shot('07a-cost-and-fulfilment')
      await page.getByRole('button',{name:'Promotion impact'}).click()
      await page.waitForFunction(()=>Number(document.querySelector('.analysis-bar').getAttribute('width'))>420)
    }
    await shot(`${String(n).padStart(2,'0')}-${names[n-1]}`)
    if(n===5){
      await page.getByRole('button',{name:'Replay simulation'}).click()
      await page.getByRole('button',{name:'Reset',exact:true}).click()
      assert.equal(await page.locator('.execution-row.queued').count(),8)
    }
  }
  assert.equal(await page.getByRole('button',{name:'Next scene'}).isDisabled(),true)
  for(let n=8;n>=1;n--){await page.keyboard.press('ArrowLeft');await waitScene(n)}
  await page.keyboard.press('f')
  await page.waitForFunction(()=>!!document.fullscreenElement)
  await page.keyboard.press('f')
  await page.waitForFunction(()=>!document.fullscreenElement)
  assert.deepEqual(errors,[])
  await writeFile(`${folder}/qa.json`,JSON.stringify({viewport:'1920 × 1080',browser:browser.version(),scenes:names,verified:['Opening cover only','Forward and backward navigation','Persistent WebGL canvas','Eight-stage workflow and LED','Operating result and waterfall views','Lessons as final scene','Fullscreen'],errors},null,2)+'\n')
  console.log('Nine scenes, both analytical states and the workflow captured. Chromium checks passed.')
} catch(error) {
  console.error({errors,url:page.url()})
  await shot('qa-failure').catch(()=>{})
  throw error
} finally {await browser.close()}
