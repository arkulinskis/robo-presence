"""The program language of the Code page (theme/assets/rp-code.js), in node: reading, printing back, running, friendly errors, limits.
   python tools/testing/test_code.py"""
import pathlib
import subprocess

P = pathlib.Path(__file__).resolve().parents[2] / "theme" / "assets"
JS = r"""
const fs = require('fs'), assert = require('assert'); global.window = { RP: {} }; global.RP = window.RP;
eval(fs.readFileSync(process.argv[1] + '/rp-world.js', 'utf8')); eval(fs.readFileSync(process.argv[1] + '/rp-code.js', 'utf8'));
const L = RP.lang;
function run(code, ans) { const out = [], ops = []; const it = L.run(L.parse(code), { print: s => out.push(s) }); let r = it.next();
  while (!r.done) { ops.push(r.value.op + (r.value.args.length ? ' ' + r.value.args.join(',') : '')); r = it.next(ans ? ans(r.value, ops.length) : null); if (ops.length > 2000) throw new Error('endless'); } return { out, ops }; }
function err(code, part) { let e = null; try { run(code); } catch (x) { e = x; } assert(e && e.text && e.text.toLowerCase().includes(part), code + ' -> ' + (e && (e.text || e.stack))); return e; }
assert.deepStrictEqual(run('for i in range(4):\n    forward(40)\n    right(90)\nstop()').ops, ['forward 40','right 90','forward 40','right 90','forward 40','right 90','forward 40','right 90','stop']);
assert.deepStrictEqual(run('x = 3\nx += 2 * 2\nprint("x is", x, x > 5 and not False, 7 // 2, -7 % 3, 2 ** 3)').out, ['x is 7 True 3 2 8']);
assert.deepStrictEqual(run('def sq(n):\n    return n * n\ndef go(a, b):\n    forward(a)\n    if a > b:\n        return\n    back(b)\ngo(sq(3), 4)\ngo(1, 2)').ops, ['forward 9','forward 1','back 2']);
assert.deepStrictEqual(run('n = 0\nwhile True:\n    n += 1\n    if n == 2:\n        continue\n    elif n > 4:\n        break\n    else:\n        print(n)').out, ['1','3','4']);
let d = 100; assert.deepStrictEqual(run('while distance() > 40:\n    forward(20)\nstop()', c => c.op === 'distance' ? d : (d -= 20, null)).ops.filter(o => o === 'forward 20').length, 3);
assert(err('forwards(5)', 'forward').line === 1); err('forward()', 'number'); err('left(-5)', 'above zero'); err('for i in 4:\n    stop()', 'range'); err('if 1 = 2:\n    stop()', '==');
err('while True:\n    x = 1', 'too long'); err('forward', 'brackets'); err('print(y)', 'no value'); err('if True:\nstop()', 'indented'); err('  stop()\nstop()', 'indent'); err('import os', 'import');
err('def f():\n    f()\nf()', 'itself'); err('x = 1 / 0', 'zero'); err('print("a" + 1)', 'str()'); err('say("hi)', 'quote'); err('stop() stop()', 'too many'); err('window.alert(1)', 'no meaning'); err('constructor()', 'know'); err('print(__proto__)', 'no value');
err('break', 'loop'); err('look(200)', '80'); err('else:\n    stop()', 'if'); err('forward(2000)', 'at most');
const src = '# Hello\nsize = 40  # cm\nfor i in range(4):\n    forward(size)\n    # corner\n    right(90)\n\nif distance() < 40 and size > 2:\n    beep()\nelif size == 1:\n    pass\nelse:\n    say("free, or not")\ndef go(a, b):\n    return a + b\n';
assert.strictEqual(L.print(L.parse(src)), src, 'text -> tree -> text is the same'); assert.strictEqual(L.print(L.parse('if True:\n  stop()')), 'if True:\n    stop()\n');
// the simulator is exact
global.performance = { now: () => 0 };
function drive(code) { const w = new RP.VWorld(RP.ARENAS.empty); let tick; const si = global.setInterval; let t = 0; global.performance = { now: () => t }; global.setInterval = f => { tick = f; return 1; }; global.clearInterval = () => {};
  const T = RP.simTarget(w).start(); global.setInterval = si; const ops = []; const it = L.run(L.parse(code), { print() {} });
  return (async () => { let r = it.next(); while (!r.done) { let done = false, v; T.act(r.value.op, r.value.args).then(x => { done = true; v = x; }); let n = 0; while (!done) { t += 33.4; tick(); await null; await null; if (++n > 20000) throw new Error('hangs at ' + r.value.op); } r = it.next(v); } return w; })(); }
(async () => {
  let w = await drive('forward(50)\nleft(90)\nforward(50)\nright(90)\nback(20)');
  assert(Math.abs(w.s[0] - 1.3) < 0.006 && Math.abs(w.s[1] - 1.2) < 0.006 && Math.abs(w.s[2]) < 0.005, JSON.stringify(w.s));
  w = await drive('for i in range(4):\n    forward(60)\n    left(90)'); assert(Math.hypot(w.s[0] - 1.0, w.s[1] - 0.7) < 0.01, JSON.stringify(w.s));
  w = await drive('forward(300)\nwait(1)'); assert(w.s[6] === 1 && w.s[0] < 2.91, 'a wall stops it');
  w = await drive('while distance() > 30:\n    forward(5)'); assert(w.s[6] === 0);
  // the recorded steering drives the same way again
  const again = new RP.VWorld(RP.ARENAS.empty); w = await drive('forward(80)\nleft(120)\nforward(30)'); w.log.forEach(p => { for (let i = 0; i < p[0]; i++) { again.input(p[1] / 20, p[2] / 20); again.tick(); } }); assert.deepStrictEqual(again.s, w.s);
  // the robot target: slowest gear, stops at obstacles and on anyone's STOP
  const sent = []; const link = { send: m => sent.push(m), onmessage: null }; let now = 0, beat = null; global.performance = { now: () => now }; global.setInterval = f => { beat = f; return 1; }; global.clearInterval = () => { beat = null; };
  const R = RP.robotTarget(link, { calib: { cm_s: 10, deg_s: 90 } }); link.onmessage({ t: 'manifest', controls: [{ id: 'drive', type: 'drive' }], sensors: [{ id: 'sonar', type: 'distance' }] });
  async function go(op, n, during) { let ok = null; R.act(op, [n]).then(() => ok = true, e => ok = e.message); let k = 0; while (beat) { now += 50; beat(); if (during) during(++k); } await null; await null; return ok; }
  assert.strictEqual(await go('forward', 20), true); let push = sent.filter(m => m.t === 'drive' && m.y > 0); assert(push.length >= 38 && push.length <= 42 && push.every(m => m.y === 0.35)); assert(sent[sent.length - 1].y === 0);
  assert.strictEqual(await go('right', 90), true); assert(sent.some(m => m.x === 0.35));
  assert(/ahead/.test(await go('forward', 100, k => { if (k === 5) link.onmessage({ t: 'tel', sensors: { sonar: 18 } }); }))); assert(sent[sent.length - 1].y === 0);
  link.onmessage({ t: 'tel', sensors: { sonar: 180 } }); assert(/pressed/.test(await go('forward', 100, k => { if (k === 5) link.onmessage({ t: 'log', level: 'stop', text: 'Emergency stop pressed by Ana.' }); })));
  assert(sent.map(m => m.s).filter(Number.isFinite).every((s, i, a) => !i || s > a[i - 1]), 'numbers only go up');
  console.log('CODE OK');
})().catch(e => { console.error(e); process.exit(1); });
"""
r = subprocess.run(["node", "-e", JS, str(P)], capture_output=True, text=True, encoding="utf-8")
print((r.stdout + r.stderr[-1800:]).strip())
raise SystemExit(r.returncode)
