// Stopping, end to end in real browser tabs: a robot in robot mode (simulated garage), a program that drives it from the Code
// page, the red stop bar on another page (Space), the release, then a class: a team drives the robot, the teacher stops all.
// Needs the local App Server.  node tools/ui/stop_e2e.mjs [http://localhost:PORT] [outdir]
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const url = process.argv[2] || 'http://localhost:3587';
const outDir = process.argv[3] || fs.mkdtempSync(path.join(os.tmpdir(), 'rp-stop-'));
const port = 9800 + Math.floor(Math.random() * 150);
const chrome = spawn('C:/Program Files/Google/Chrome/Application/chrome.exe', [
  '--disable-background-timer-throttling', '--disable-renderer-backgrounding', '--disable-backgrounding-occluded-windows', '--headless=new', '--disable-gpu', `--remote-debugging-port=${port}`, `--user-data-dir=${path.resolve(outDir, 'profile')}`,
  '--window-size=1280,900', '--no-first-run', '--disable-extensions',
  '--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream', '--autoplay-policy=no-user-gesture-required', 'about:blank'], { stdio: 'ignore' });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const errors = [];

const tabs = [];
async function tab(name) {
  let t;
  for (let i = 0; i < 100 && !t; i++) {
    try { t = await (await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, { method: 'PUT' })).json(); } catch (e) { await sleep(200); }
  }
  const ws = new WebSocket(t.webSocketDebuggerUrl);
  await new Promise((r) => ws.addEventListener('open', r));
  let id = 0; const pending = new Map();
  ws.addEventListener('message', (ev) => {
    const m = JSON.parse(ev.data);
    if (m.id && pending.has(m.id)) { const p = pending.get(m.id); pending.delete(m.id); m.error ? p.rej(new Error(m.error.message)) : p.res(m.result); return; }
    if (m.method === 'Runtime.exceptionThrown') errors.push(name + ': ' + (m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text));
  });
  const send = (method, params = {}) => new Promise((res, rej) => { const i = ++id; pending.set(i, { res, rej }); ws.send(JSON.stringify({ id: i, method, params })); });
  await send('Runtime.enable'); await send('Page.enable');
  // every tab behaves like a window of its own: three people at three computers
  await send('Emulation.setFocusEmulationEnabled', { enabled: true });
  try { await send('Network.enable'); await send('Network.setBypassServiceWorker', { bypass: true }); } catch (e) {}
  // remember every RTCPeerConnection the page makes, so the test can read its stats
  await send('Page.addScriptToEvaluateOnNewDocument', { source: `(function(){var O=window.RTCPeerConnection;window.__pcs=[];window.RTCPeerConnection=function(c){var p=new O(c);window.__pcs.push(p);return p};window.RTCPeerConnection.prototype=O.prototype;window.RTCPeerConnection.generateCertificate=O.generateCertificate;})();` });
  const ev = async (expr) => {
    const r = await send('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true });
    if (r.exceptionDetails) throw new Error(name + ': ' + (r.exceptionDetails.exception?.description || r.exceptionDetails.text));
    return r.result.value;
  };
  const until = async (expr, what, ms = 40000) => {
    const end = Date.now() + ms;
    while (Date.now() < end) { try { if (await ev(expr)) return; } catch (e) {} await sleep(250); }
    throw new Error(name + ': timed out waiting for ' + what);
  };
  const shot = async (file) => { const r = await send('Page.captureScreenshot', { format: 'png' }); fs.writeFileSync(path.join(outDir, file), Buffer.from(r.data, 'base64')); };
  const T = { send, ev, until, shot, go: async (u) => { await send('Page.navigate', { url: u }); await sleep(500); } };
  tabs.push(T);
  return T;
}

let failed = [];
const check = (ok, text) => { console.log((ok ? 'ok   ' : 'BAD  ') + text); if (!ok) failed.push(text); };
try {
  const A = await tab('robot');
  await A.go(url + '/#landing');
  await A.until('window.UI_READY', 'the app');
  const email = 'stop' + Date.now() + '@example.com', pw = 'Rp-' + Math.random().toString(36).slice(2) + '-Kq7';
  await A.ev(`(async () => {
    const $$ = (s) => Array.from(document.querySelectorAll(s)), sleep = (ms) => new Promise(r => setTimeout(r, ms));
    const type = (i, v) => { i.focus(); i.value = v; i.dispatchEvent(new Event('input', {bubbles: true})); i.dispatchEvent(new Event('change', {bubbles: true})); };
    location.hash = '#auth/signup';
    for (let n = 0; n < 100 && $$('.au-card input').length < 3; n++) await sleep(150);
    await sleep(400);
    const inputs = $$('.au-card input[type=text], .au-card input[type=email], .au-card input[type=password]');
    type(inputs[0], 'Stop Tester'); type(inputs[1], ${JSON.stringify(email)}); type(inputs[2], ${JSON.stringify(pw)});
    const tick = document.querySelector('.au-card input[type=checkbox]'); if (tick && !tick.checked) tick.click();
    $$('.au-card .anvil-role-btn-block button').find(b => /Create account/.test(b.textContent)).click();
    return true; })()`);
  await A.until(`location.hash.indexOf('#garage') === 0 && window.UI_READY`, 'signed up');
  const robot = await A.ev(`UI.api('create_robot', 'Stoppy', 'browser', 'orange')`);
  const rid = robot.id || (robot.robot && robot.robot.id);
  check(!!rid, 'robot created');
  await A.ev(`(window.UI_READY = false, location.hash = '#bot/' + encodeURIComponent(${JSON.stringify(rid)}), true)`);
  await A.until(`window.UI_READY && Array.from(document.querySelectorAll('button')).some(b => /^\\s*Start/.test(b.textContent) && b.offsetParent)`, 'robot mode page');
  await A.ev(`Array.from(document.querySelectorAll('button')).find(b => /^\\s*Start/.test(b.textContent) && b.offsetParent).click(), true`);
  try { await A.until(`/Pilots can connect|Waiting for pilots/i.test(document.body.innerText)`, 'robot online', 30000); }
  catch (e) { console.log((await A.ev('document.body.innerText')).slice(0, 1500)); throw e; }
  await sleep(2500);
  const click = (t, re) => t.ev(`(() => { const b = Array.from(document.querySelectorAll('button, a')).find(b => ${re}.test(b.textContent.trim()) && b.offsetParent && !b.disabled); if (!b) throw new Error('no button ${String(re).replace(/[`'\\]/g, '')}'); b.click(); return true; })()`);
  const speed = () => A.ev(`(async () => { const s = await UI.apiQuiet('robots_live'); return JSON.stringify(s.robots.map(r => [r.live, r.moving, r.held])); })()`);
  const code = (t) => t.ev(`(() => { const a = document.querySelector('.rpn-text'); a.value = 'for i in range(20):\\n    left(300)\\n    wait(1)\\n'; a.dispatchEvent(new Event('input')); return true; })()`);

  // ---- a program on the robot, stopped from another page
  const B = await tab('program');
  await B.go(url + '/#code/' + encodeURIComponent(rid));
  await B.until(`window.UI_READY && document.querySelector('.rpn-video')`, 'code page of the robot');
  await code(B);
  await click(B, /^Connect to/);
  await B.until(`/Connected/.test(document.querySelector('.rpn-lab-see .rpn-msg').textContent)`, 'connected', 60000);
  await click(B, /^Run$/);
  await sleep(1500);
  check(/Running/.test(await B.ev(`document.querySelector('.rpn-lab-see .rpn-msg').textContent`)), 'the program runs on the robot');
  await B.shot('program.png');
  const C = await tab('other page');
  await C.go(url + '/#guide');
  await C.until(`window.UI_READY && !document.querySelector('.rpn-stopbar').hidden`, 'the stop bar on the guide page', 30000);
  await C.until(`/is moving/.test(document.querySelector('.rpn-stopbar p').textContent)`, 'the bar says it moves', 15000);
  await C.shot('stopbar.png');
  check(/Running/.test(await B.ev(`document.querySelector('.rpn-lab-see .rpn-msg').textContent`)), 'still running before the stop');
  const t0 = Date.now();
  await C.ev(`(document.activeElement && document.activeElement.blur(), document.body.dispatchEvent(new KeyboardEvent('keydown', { key: ' ', bubbles: true, cancelable: true })), true)`);
  await A.until(`/Stopped from the website/.test(document.body.innerText)`, 'the robot stopped its wheels', 20000);
  console.log('     Space on another page: the robot had its wheels off after ' + (Date.now() - t0) + ' ms');
  await B.until(`!/Running/.test(document.querySelector('.rpn-lab-see .rpn-msg').textContent)`, 'the program stopped', 20000);
  console.log('     Space on another page stopped the program after ' + (Date.now() - t0) + ' ms: ' + await B.ev(`document.querySelector('.rpn-lab-see .rpn-msg').textContent`));
  check(Date.now() - t0 < 6000, 'stopped within six seconds');
  await C.until(`/stopped/.test(document.querySelector('.rpn-stopbar p').textContent)`, 'the bar says stopped');
  await C.shot('held.png');
  await C.ev(`(window.UI_READY = false, location.hash = '#drive/' + encodeURIComponent(${JSON.stringify(rid)}), true)`);
  await C.until(`window.UI_READY && /Release the stop/.test(document.body.innerText)`, 'the cockpit offers the release');
  await C.shot('release.png');
  await C.ev(`(location.hash = '#garage', true)`);
  await C.until(`!document.querySelector('.rpn-stopbar').hidden && document.querySelector('.rpn-sb-free').offsetParent`, 'release button');
  await C.ev(`document.querySelector('.rpn-sb-free').click(), true`);
  await C.until(`document.querySelector('.rpn-stopbar').hidden`, 'the bar is gone after the release', 15000);
  check(true, 'released');

  // ---- a class: a team without an account drives it, the teacher stops everything
  const made = await C.ev(`(async () => { const k = (await UI.api('class_create', 'E2E')).klass; const t = await UI.api('team_join', k.code, 'Red Nuts'); const k2 = await UI.api('class_get', k.id); await UI.api('team_assign', k.id, k2.klass.teams[0].id, ${JSON.stringify(rid)}); return { id: k.id, token: t.token }; })()`);
  await C.ev(`(window.UI_READY = false, location.hash = '#class/' + encodeURIComponent(${JSON.stringify(made.id)}), true)`);
  await C.until(`window.UI_READY && /Red Nuts/.test(document.body.innerText)`, 'class page');
  await B.ev(`(UI.store.set('rp_team', ${JSON.stringify(made.token)}), window.UI_READY = false, location.hash = '#team', true)`);
  await B.until(`window.UI_READY && Array.from(document.querySelectorAll('button')).some(b => /Use the real robot/.test(b.textContent) && b.offsetParent)`, 'team page');
  await click(B, /^Use the real robot/);
  await B.until(`document.querySelector('.rpn-video')`, 'team video');
  await code(B);
  await click(B, /^Connect to/);
  await B.until(`/Connected/.test(document.querySelector('.rpn-lab-see .rpn-msg').textContent)`, 'team connected', 60000);
  await click(B, /^Run$/);
  await C.until(`/Driving now/.test(document.body.innerText)`, 'the fleet shows it drives', 20000);
  await C.shot('fleet.png');
  const t1 = Date.now();
  await click(C, /^Stop all robots/);
  await B.until(`!document.querySelector('[role=alert].rpn-say').hidden || !/Running/.test(document.querySelector('.rpn-lab-see .rpn-msg').textContent)`, 'team stopped', 20000);
  console.log('     Stop all reached the team after ' + (Date.now() - t1) + ' ms');
  await B.until(`!document.querySelector('[role=alert].rpn-say').hidden`, 'the team page says why', 15000);
  await B.shot('teamstop.png'); await C.shot('stopall.png');
  await click(C, /^End this class/);
  await C.until(`Array.from(document.querySelectorAll('button')).some(b => /End class/.test(b.textContent))`, 'question');
  await C.ev(`Array.from(document.querySelectorAll('button')).find(b => /End class/.test(b.textContent)).click(), true`);
  await B.until(`/class has ended/i.test(document.body.innerText)`, 'the team page is closed', 20000);
  check(true, 'ending the class closes the team page');
} catch (e) {
  failed.push(String(e.message || e)); console.log('BAD  ' + (e.message || e));
  for (const [i, t] of tabs.entries()) { try { await t.shot('failed-' + i + '.png'); console.log('     tab ' + i + ': ' + (await t.ev('document.body ? document.body.innerText.replace(/\\s+/g, " ").slice(0, 700) : ""'))); } catch (x) {} }
}
if (errors.length) { failed.push('page errors'); console.log(errors.join('\n')); }
console.log(failed.length ? 'STOP TEST FAILED' : 'STOP TEST OK');
chrome.kill();
await sleep(500);
try { fs.rmSync(path.resolve(outDir, 'profile'), { recursive: true, force: true, maxRetries: 5, retryDelay: 300 }); } catch (e) {}
process.exit(failed.length ? 1 : 0);
