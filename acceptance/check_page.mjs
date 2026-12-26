// Checks web/index.html in a real browser: T09 (operate, reset, rerun), T10 (odd input), T11 (says it is
// synthetic). Needs Google Chrome and `npm install puppeteer-core`:  node acceptance/check_page.mjs
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import puppeteer from 'puppeteer-core';

const page_ = pathToFileURL(path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../web/index.html')).href;
const browser = await puppeteer.launch({ executablePath: process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: 'new' });
const page = await browser.newPage();
const errors = [], outside = [];
page.on('pageerror', (e) => errors.push(e.message));
page.on('request', (r) => { if (!/^(file|data|blob):/.test(r.url())) outside.push(r.url()); });
await page.emulateMediaFeatures([{ name: 'prefers-reduced-motion', value: 'reduce' }]);   // jump to the end of a run
const open = (q = '') => page.goto(page_ + q);
const state = () => page.evaluate(() => ({ head: document.getElementById('headline').textContent, status: document.getElementById('status').textContent,
  table: document.getElementById('groups').innerText, run: document.getElementById('run').textContent, warn: document.getElementById('status').classList.contains('warn') }));
const set = (id, v) => page.$eval('#' + id, (e, x) => { e.value = x; e.dispatchEvent(new Event('input', { bubbles: true })); }, v).then(() => page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)))));
const click = (id) => page.$eval('#' + id, (e) => e.click());
let failed = 0;
const check = (id, what, ok, saw = '') => { failed += !ok; console.log(`${ok ? 'pass' : 'FAIL'}  ${id}  ${what}${ok ? '' : '   ' + JSON.stringify(saw)}`); };

await open();
const start = await state();
await click('run'); const one = await state();
check('T09', 'a run shows the final move, the share liquidated and that the market stopped', /15\.6%/.test(one.table) && /19\.0%/.test(one.table) && /停了下来/.test(one.status), one);
await set('shock', 12); await click('next'); const other = await state();
check('T09', 'changing the shock and the market changes the result', other.table !== one.table, other);
await click('reset'); const reset = await state();
check('T09', 'reset leaves nothing of the last result', JSON.stringify(reset) === JSON.stringify(start), reset);
await click('run'); check('T09', 'running again gives the first result again', JSON.stringify(await state()) === JSON.stringify(one));
await click('reset'); await set('shock', 0); await click('run'); const zero = await state();
check('T03', 'zero shock: nothing happens', /什么都没有发生/.test(zero.head) && !/[1-9]\d*\.\d%/.test(zero.table.replace(/每轮平 \d+%/g, '')), zero);
await set('shock', 999); check('T10', 'a shock beyond the slider is held at its limit of 20%', (await page.$eval('#shockOut', (e) => e.textContent)) === '−20.0%');
await set('shock', ''); check('T10', 'an empty shock falls back to a valid value', /^−?\d+(\.\d)?%$/.test(await page.$eval('#shockOut', (e) => e.textContent)));
await open('?rounds=10'); await click('run'); const cut = await state();
check('T10', 'too few rounds: the page warns that this is not a final result', cut.warn && /不是最终结果/.test(cut.status), cut);
await open(); check('T11', 'the page says the data are synthetic', /程序合成/.test(await page.$eval('footer', (e) => e.innerText)));
await open('?lang=en'); check('T11', 'and so does the English page', /synthetic/.test(await page.$eval('footer', (e) => e.innerText)));
check('T11', 'the page loads nothing from outside', outside.length === 0, outside);
check('T09', 'no script errors', errors.length === 0, errors);
await browser.close();
process.exit(failed ? 1 : 0);
