const { chromium } = require('playwright')
const { readFileSync } = require('fs')
const { join } = require('path')

const [logoPath] = process.argv.slice(2)
const out = join(__dirname, '../../src/bot/banner_art')

;(async () => {
  const html = readFileSync(join(__dirname, 'base.html'), 'utf8')
    .replaceAll('<!--logo-->', readFileSync(logoPath, 'utf8'))
  const browser = await chromium.launch()
  const page = await browser.newPage({ viewport: { width: 1280, height: 800 } })
  await page.setContent(html)
  await page.screenshot({ path: join(out, 'plain.png') })
  await page.$eval('.globe', (globe) => { globe.hidden = false })
  await page.screenshot({ path: join(out, 'globe.png') })
  await browser.close()
})()
