// Records the one-minute walkthrough of this page, with captions and an .srt file.
// Needs Google Chrome, ffmpeg and `npm install puppeteer-core`. Usage: node web/record.mjs [out_dir]
// Numbers in the captions are read from the page while recording.
import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { fileURLToPath, pathToFileURL } from 'node:url';
import puppeteer from 'puppeteer-core';

const NAME = 'microworld_demo_1min';
const here = path.dirname(fileURLToPath(import.meta.url));
const out = path.resolve(process.argv[2] || here), W = 1280, H = 720, BAR = 90, FPS = 25;
const CHROME = process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const srt = (t) => new Date(Math.round(t * 1000)).toISOString().slice(11, 23).replace('.', ',');

const browser = await puppeteer.launch({ executablePath: CHROME, headless: 'new', defaultViewport: { width: W, height: H + BAR }, args: ['--hide-scrollbars', '--lang=zh-CN'] });
const page = await browser.newPage();
page.on('pageerror', (e) => { console.error('pageerror', e.message); process.exitCode = 1; });
await page.goto(pathToFileURL(path.join(here, 'index.html')).href);
await page.evaluate((h) => {
  document.body.style.paddingBottom = h + 'px';
  const bar = Object.assign(document.createElement('div'), { id: '__cap' });
  bar.style.cssText = `position:fixed;left:0;right:0;bottom:0;height:${h}px;z-index:99999;background:#15171c;color:#fff;font:500 25px/1.4 "PingFang SC",sans-serif;display:flex;align-items:center;justify-content:center;text-align:center;padding:0 60px;box-sizing:border-box`;
  const dot = Object.assign(document.createElement('div'), { id: '__dot' });
  dot.style.cssText = 'position:fixed;width:26px;height:26px;margin:-13px 0 0 -13px;border-radius:50%;background:rgba(230,80,40,.45);border:2px solid #e65028;box-sizing:border-box;z-index:99998;left:640px;top:400px;transition:left .45s,top .45s,transform .15s;pointer-events:none';
  document.body.append(bar, dot);
}, BAR);

// keep the newest screencast frame and write it to ffmpeg at a constant rate
const mp4 = path.join(out, NAME + '.mp4');
const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-i', '-', '-vf', `scale=${W}:${H + BAR}`, '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '23', '-movflags', '+faststart', mp4]);
const cdp = await page.createCDPSession(); let last = null;
cdp.on('Page.screencastFrame', (f) => { last = Buffer.from(f.data, 'base64'); cdp.send('Page.screencastFrameAck', { sessionId: f.sessionId }).catch(() => {}); });
await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 88, maxWidth: W, maxHeight: H + BAR });
await sleep(400);
const t0 = Date.now(), cues = []; let frames = 0;
const tick = setInterval(() => { const due = Math.floor((Date.now() - t0) / 1000 * FPS); while (last && frames < due) { ff.stdin.write(last); frames++; } }, 20);
const now = () => (Date.now() - t0) / 1000;

const say = async (text, ms) => {
  if (cues.length) cues.at(-1).end = now();
  cues.push({ start: now(), text });
  await page.evaluate((t) => { document.getElementById('__cap').textContent = t; }, text); await sleep(ms);
};
const point = async (find) => { // move the marker to an element, then return its handle
  const el = await page.evaluateHandle(find); await el.evaluate((e) => e.scrollIntoView({ block: 'nearest', behavior: 'smooth' })); await sleep(350);
  await el.evaluate((e) => { const b = e.getBoundingClientRect(), d = document.getElementById('__dot'); d.style.left = b.x + b.width / 2 + 'px'; d.style.top = b.y + b.height / 2 + 'px'; });
  await sleep(550); return el;
};
const press = async (find, ms = 700) => { const el = await point(find); await el.evaluate((e) => { const d = document.getElementById('__dot'); d.style.transform = 'scale(.6)'; setTimeout(() => { d.style.transform = ''; }, 180); e.click(); }); await sleep(ms); };
const slide = async (id, to) => { // drag a range input so the change is visible
  await point(`document.getElementById('${id}')`); const a = await page.$eval('#' + id, (e) => +e.value), step = await page.$eval('#' + id, (e) => +e.step), n = Math.round(Math.abs(to - a) / step);
  for (let i = 1; i <= n; i++) { await page.$eval('#' + id, (e, v) => { e.value = v; e.dispatchEvent(new Event('input', { bubbles: true })); e.dispatchEvent(new Event('change', { bubbles: true })); }, a + (to - a) * i / n); await sleep(500 / n); }
};
const text = (sel) => page.$eval(sel, (e) => e.textContent.trim());

const done = () => page.waitForFunction(() => /停了下来|上限/.test(document.getElementById('status').textContent), { timeout: 30000 });
const run = async () => { await press(`document.getElementById('run')`, 200); await done(); };
const row = (n) => page.$eval(`#groups tr:nth-child(${n})`, (e) => [...e.children].slice(1).map((c) => c.textContent.trim()));
await say('价格下跌会触发强平，强平的卖单又把价格压得更低。历史重放看不到这一步。', 3800);
await say('给合成市场一个 −8% 的冲击，点运行。', 200);
await run();
await say(await text('#headline'), 4200);
await point(`document.querySelector('#groups')`);
const [r1, r2, r3] = [await row(1), await row(2), await row(3)];
await say(`同一批账户，三种规则：不强平 ${r1[0]}；强平但价格不反应 ${r2[0]}；强平并压低价格 ${r3[0]}。`, 5000);
await say('关掉「强平卖单会压低价格」，再跑一次。', 200);
await press(`document.getElementById('react')`, 400); await run();
await say(await text('#headline'), 3600);
await press(`document.getElementById('react')`, 300);
await say('打开它，把市场深度加倍。', 200);
await slide('depth', 4); await run();
await say(`深度加倍以后，价格变化是 ${(await row(3))[0]}。`, 2700);
await slide('depth', 2);
await say('深度调回来，把杠杆上限设成 5 倍。', 200);
await press(`document.querySelector('#caps input[value="5"]')`, 400); await run();
await say(`价格变化 ${(await row(3))[0]}，被强平的持仓 ${(await row(3))[1]}。`, 3000);
await say('数据是程序合成的，参数没有用真实市场校准。这里展示的是模型内的机制，不是预测。', 3600);

cues.at(-1).end = now(); clearInterval(tick); await cdp.send('Page.stopScreencast'); ff.stdin.end();
await new Promise((r) => ff.on('close', r)); await browser.close();
fs.writeFileSync(mp4.replace('.mp4', '.srt'), cues.map((c, i) => `${i + 1}\n${srt(c.start)} --> ${srt(c.end)}\n${c.text}\n`).join('\n'));
console.log(mp4, now().toFixed(1) + 's');
