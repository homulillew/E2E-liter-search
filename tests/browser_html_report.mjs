// Dependency-free Chrome DevTools checks. Start an isolated headless Chrome with
// --remote-debugging-port=0 --user-data-dir=<profile>, then pass that profile dir.
// The browser remains open for inspection; its owner closes it after the checks.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const [profile, report = 'docs/examples/interactive-report.html', output = profile] = process.argv.slice(2);
if (!profile) throw new Error('Usage: node tests/browser_html_report.mjs <chrome-profile> [report.html] [screenshots-dir]');
fs.mkdirSync(output, {recursive: true});
const port = fs.readFileSync(path.join(profile, 'DevToolsActivePort'), 'utf8').split('\n')[0].trim();
const tabs = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
const socket = new WebSocket(tabs.find(tab => tab.type === 'page').webSocketDebuggerUrl);
await new Promise(resolve => socket.addEventListener('open', resolve, {once: true}));
let sequence = 0;
const pending = new Map();
const errors = [];
const remoteRequests = [];
socket.addEventListener('message', event => {
  const data = JSON.parse(event.data);
  if (data.id) {
    const request = pending.get(data.id);
    pending.delete(data.id);
    data.error ? request.reject(data.error) : request.resolve(data.result);
  } else if (data.method === 'Runtime.exceptionThrown') errors.push(data.params.exceptionDetails);
  else if (data.method === 'Network.requestWillBeSent' && /^https?:/.test(data.params.request.url)) remoteRequests.push(data.params.request.url);
});
const call = (method, params = {}) => new Promise((resolve, reject) => {
  const id = ++sequence; pending.set(id, {resolve, reject});
  socket.send(JSON.stringify({id, method, params}));
});
const evaluate = async expression => {
  const response = await call('Runtime.evaluate', {expression, returnByValue: true, awaitPromise: true});
  if (response.exceptionDetails) throw new Error(JSON.stringify(response.exceptionDetails));
  return response.result.value;
};
const settle = () => new Promise(resolve => setTimeout(resolve, 180));
const screenshot = async name => fs.writeFileSync(path.join(output, name), Buffer.from((await call('Page.captureScreenshot', {format: 'png'})).data, 'base64'));
try {
  await call('Page.enable'); await call('Runtime.enable'); await call('Network.enable');
  await call('Emulation.setDeviceMetricsOverride', {width: 1440, height: 1100, deviceScaleFactor: 1, mobile: false});
  await call('Page.navigate', {url: pathToFileURL(path.resolve(report)).href});
  await settle();
  await evaluate('localStorage.clear(); location.reload()');
  await settle();
  assert.deepEqual(await evaluate('[...document.querySelectorAll("section.guide-section")].map(x=>x.id)'), ['evolution','paths','basics','review','order','lookup']);
  assert.deepEqual(await evaluate('[...document.querySelectorAll(".sidebar-nav a")].map(x=>x.hash)'), ['#evolution','#paths','#basics','#review','#order','#lookup']);
  assert.equal(await evaluate('document.querySelectorAll(".report-section").length'), 5);
  assert.equal(await evaluate('document.querySelectorAll("#pathsBox .paper-card").length'), 9);
  assert.equal(await evaluate('document.querySelectorAll(".paper-card .paper-note").length'), 13);
  assert.equal(await evaluate('document.getElementById("references")'), null, 'no duplicate appendix of large bibliography cards');
  assert.deepEqual(await evaluate('[...document.querySelectorAll(".reading-step:first-child .paper-chip")].map(x=>x.textContent)'), ['InstructGPT','DPO']);
  assert.equal(await evaluate('document.documentElement.scrollWidth <= innerWidth'), true, 'desktop horizontal overflow');
  await screenshot('desktop-overview.png');
  const progress = await evaluate(`(() => {
    const first = document.querySelector('.read-toggle'); first.click();
    const key = first.dataset.paperKey;
    return {total: document.getElementById('progress-bar').max, value: document.getElementById('progress-bar').value,
      shared: [...document.querySelectorAll('.read-toggle')].filter(x => x.dataset.paperKey === key).every(x => x.checked)};
  })()`);
  assert.deepEqual(progress, {total: 9, value: 1, shared: true});
  await call('Page.reload'); await settle();
  assert.equal(await evaluate('document.getElementById("progress-bar").value'), 1, 'reading state survives reload');
  await evaluate('document.getElementById("collapse-all").click()'); await settle();
  assert.equal(await evaluate('document.querySelectorAll("details.section-disclosure[open]").length'), 0);
  await evaluate(`document.getElementById('search').value='DPO'; document.getElementById('search').dispatchEvent(new Event('input'))`);
  assert.equal(await evaluate('[...document.querySelectorAll(".report-section")].filter(x=>!x.hidden).every(x=>x.querySelector("details").open)'), true);
  await evaluate('document.getElementById("clear-search").click()'); await settle();
  assert.equal(await evaluate('document.querySelectorAll("details.section-disclosure[open]").length'), 0, 'search restores prior disclosure state');
  await evaluate(`document.getElementById('search').value='zzzz_no_results'; document.getElementById('search').dispatchEvent(new Event('input'))`);
  assert.equal(await evaluate('document.getElementById("empty-state").hidden'), false);
  await evaluate(`document.getElementById('search').value='先用演进脉络建立全貌'; document.getElementById('search').dispatchEvent(new Event('input'))`);
  assert.equal(await evaluate('document.getElementById("empty-state").hidden'), true, 'overview is searchable');
  assert.equal(await evaluate('document.getElementById("search-status").textContent.includes("概览匹配")'), true);
  await evaluate(`document.getElementById('search').value='重新考察偏好目标'; document.getElementById('search').dispatchEvent(new Event('input'))`);
  assert.equal(await evaluate('document.getElementById("evolution").hidden'), false, 'timeline is searchable');
  await evaluate(`document.getElementById('search').value='回看数据'; document.getElementById('search').dispatchEvent(new Event('input'))`);
  assert.equal(await evaluate('document.getElementById("order").hidden'), false, 'reading sequence is searchable');
  await evaluate(`document.getElementById('search').value='偏好学习'; document.getElementById('search').dispatchEvent(new Event('input'))`);
  assert.equal(await evaluate('[...document.querySelectorAll("#path-preference .paper-card")].filter(x=>!x.hidden).length'), 2, 'path title shows all papers in its group');
  await evaluate(`document.getElementById('search').value='ＤＰＯ'; document.getElementById('search').dispatchEvent(new Event('input'))`);
  assert.equal(await evaluate('[...document.querySelectorAll("#path-preference .paper-card")].filter(x=>!x.hidden).length'), 1, 'normalized paper query selects individual cards');
  await evaluate(`document.getElementById('search').value='zzzz_no_results'; document.getElementById('search').dispatchEvent(new Event('input'))`);
  await evaluate(`document.querySelector('.prose a[href^="#paper-"]').click()`); await settle();
  assert.equal(await evaluate('document.getElementById("search").value'), '', 'citation reveals filtered bibliography');
  await evaluate('document.getElementById("unread-only").click()');
  assert.equal(await evaluate('[...document.querySelectorAll(".paper-card.is-read")].every(x=>x.hidden)'), true);
  assert.equal(await evaluate('!document.getElementById("evolution").hidden && !document.getElementById("order").hidden'), true, 'unread filter retains knowledge context');
  await evaluate('window.dispatchEvent(new Event("beforeprint"))');
  assert.equal(await evaluate('[...document.querySelectorAll("details.section-disclosure")].every(x=>x.open)'), true);
  await call('Emulation.setEmulatedMedia', {media: 'print'});
  assert.equal(await evaluate('[...document.querySelectorAll(".report-section,.paper-card")].every(x=>getComputedStyle(x).display!=="none")'), true, 'print includes filtered material');
  await call('Emulation.setEmulatedMedia', {media: ''});
  await evaluate('window.dispatchEvent(new Event("afterprint")); document.getElementById("unread-only").click(); document.getElementById("expand-all").click(); document.getElementById("paths").scrollIntoView()');
  await settle(); await screenshot('desktop-route.png');
  await evaluate('document.getElementById("order").scrollIntoView()'); await settle(); await screenshot('desktop-order.png');
  await evaluate(`(() => { Object.defineProperty(navigator, 'clipboard', {value:undefined, configurable:true}); document.querySelector('.copy-links').click(); })()`);
  await settle();
  assert.notEqual(await evaluate('document.getElementById("copy-status").textContent'), '', 'copy has accessible success or selection feedback');
  await call('Emulation.setDeviceMetricsOverride', {width: 390, height: 844, deviceScaleFactor: 1, mobile: true});
  await evaluate('window.scrollTo(0,0)'); await settle();
  assert.equal(await evaluate('document.documentElement.scrollWidth <= innerWidth'), true, 'mobile horizontal overflow');
  await screenshot('mobile-overview.png');
  await evaluate('document.getElementById("menu-toggle").click()'); await settle();
  assert.equal(await evaluate('document.getElementById("menu-toggle").getAttribute("aria-expanded")'), 'true');
  assert.equal(await evaluate('document.getElementById("sidebar").inert'), false);
  await screenshot('mobile-menu.png');
  await call('Input.dispatchKeyEvent', {type: 'keyDown', key: 'Escape', code: 'Escape'});
  assert.equal(await evaluate('document.getElementById("menu-toggle").getAttribute("aria-expanded")'), 'false');
  await evaluate('document.getElementById("paths").scrollIntoView()'); await settle();
  await screenshot('mobile-route.png');
  // Browser privacy modes may deny localStorage. The report must stay usable.
  const script = await call('Page.addScriptToEvaluateOnNewDocument', {source: `Object.defineProperty(window, 'localStorage', {get(){throw new DOMException('blocked', 'SecurityError')}})`});
  await call('Page.reload'); await settle();
  await evaluate('document.querySelector(".read-toggle").click()');
  assert.equal(await evaluate('document.getElementById("progress-bar").value'), 1);
  await call('Page.removeScriptToEvaluateOnNewDocument', {identifier: script.identifier});
  assert.deepEqual(errors, [], 'no uncaught browser errors');
  assert.deepEqual(remoteRequests, [], 'page opens without remote dependencies');
  console.log('PASS: desktop/mobile, search, empty state, shared/persisted reading, folding, anchors, print, drawer, blocked storage, offline assets.');
  console.log(`Screenshots: ${path.resolve(output)}`);
} finally { socket.close(); }
