/* rp-lab.js (New Dawn, 2026-12-26): the screens around programs. Used by the Code, Course, Team and Patrol pages.
     RP.codeEditor(host, opts)  the same program as blocks and as text, side by side
     RP.labScreen(host, opts)   the robot (simulator, or a real one over the cockpit's link), Run, STOP, what it printed, its pictures
   Server calls stay with the pages; this file only draws, runs and stops. Text goes in with textContent, never as HTML. */
(function () {
  'use strict';
  var RP = window.RP;
  function h(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function btn(cls, text, fn) { var b = h('button', cls, text); b.type = 'button'; b.onclick = fn; return b; }
  function inField(t) { return !!(t && t.closest && t.closest('input,textarea,select,[contenteditable="true"]')); }
  function seg(label, items, now, pick) {
    var s = h('div', 'rpn-seg'); s.setAttribute('role', 'group'); s.setAttribute('aria-label', label);
    items.forEach(function (it) {
      var b = btn('', it[1], function () { set(it[0]); pick(it[0]); }); b.dataset.v = it[0]; s.appendChild(b);
    });
    function set(v) { s.querySelectorAll('button').forEach(function (b) { b.setAttribute('aria-pressed', String(b.dataset.v === v)); }); }
    set(now); s.set = set; return s;
  }

  var MEANING = [
    ['forward(50)', 'drive 50 cm ahead'], ['back(20)', 'drive 20 cm back'], ['left(90)', 'turn left, in degrees'], ['right(90)', 'turn right'],
    ['stop()', 'stand still'], ['wait(1)', 'wait one second'], ['set_speed(1)', '1 slow, 2 medium, 3 fast (simulator only)'], ['distance()', 'centimetres to the next thing ahead'],
    ['look(30)', 'turn the camera right; minus is left'], ['snapshot()', 'take a picture'], ['lights(True)', 'lights on, False is off'], ['beep()', 'the horn'],
    ['say("Hello")', 'speak'], ['print(1 + 2)', 'write something down'], ['for i in range(4):', 'repeat four times'], ['while distance() > 40:', 'repeat as long as it is true'],
    ['if distance() < 40:', 'only when it is true; else: for the other case'], ['size = 40', 'remember a value'], ['def corner():', 'make a word of your own']
  ];

  /* opts: {code, view: 'blocks'|'text'|'both', onCode(text)} -> {code(), setCode(t), line(n, bad), lock(on), check()} */
  RP.codeEditor = function (host, opts) {
    opts = opts || {};
    host.innerHTML = '';
    var view = opts.view || (window.innerWidth < 720 ? 'blocks' : 'both'), quiet = false, locked = false;
    var bar = h('div', 'rpn-run'), duo = h('div', 'rpn-duo'), bl = h('div'), ed = h('div', 'rpn-edit'), nums = h('pre', 'rpn-nums'), ta = h('textarea', 'rpn-text'), say = h('p', 'rpn-msg');
    nums.setAttribute('aria-hidden', 'true'); say.setAttribute('role', 'status');
    ta.setAttribute('aria-label', 'The program as Python text'); ta.spellcheck = false; ta.autocomplete = 'off'; ta.setAttribute('autocapitalize', 'off'); ta.setAttribute('wrap', 'off'); ta.maxLength = 8000;
    ed.appendChild(nums); ed.appendChild(ta); duo.appendChild(bl); duo.appendChild(ed);
    var views = seg('How to show the program', [['blocks', 'Blocks'], ['text', 'Python'], ['both', 'Both']], view, function (v) { view = v; show(); });
    bar.appendChild(views); host.appendChild(bar); host.appendChild(duo); host.appendChild(say);
    var more = h('details', 'rpn-more'), sum = h('summary', '', 'All words the robot knows'), ul = h('ul', 'rpn-words');
    MEANING.forEach(function (m) { var li = h('li'); li.appendChild(h('code', '', m[0])); li.appendChild(document.createTextNode(' ' + m[1])); ul.appendChild(li); });
    more.appendChild(sum); more.appendChild(ul); host.appendChild(more);
    var blocks = RP.blockEditor(bl, { onChange: function (t) { quiet = true; ta.value = t; quiet = false; number(); note(RP.readProgram(t)); if (opts.onCode) opts.onCode(t); } });
    function show() { bl.hidden = view === 'text'; ed.hidden = view === 'blocks'; duo.classList.toggle('both', view === 'both'); number(); }
    function number(now, bad) {
      var n = ta.value.split('\n').length; nums.textContent = '';
      for (var i = 1; i <= n; i++) { var s = h('span', i === bad ? 'bad' : i === now ? 'now' : '', String(i)); nums.appendChild(s); }
      ta.style.height = 'auto'; if (!ed.hidden) ta.style.height = Math.max(280, ta.scrollHeight) + 'px';
    }
    function note(r) { say.className = 'rpn-msg' + (r.ok ? '' : ' bad'); say.textContent = r.ok ? '' : (r.line ? 'Line ' + r.line + ': ' : '') + r.text; number(0, r.ok ? 0 : r.line); return r; }
    ta.addEventListener('input', function () { if (quiet) return; note(blocks.setText(ta.value)); if (opts.onCode) opts.onCode(ta.value); });
    ta.addEventListener('keydown', function (e) {  // Tab stays the browser's own key: nobody gets stuck in the text
      var a = ta.selectionStart, b = ta.selectionEnd, line = ta.value.slice(ta.value.lastIndexOf('\n', a - 1) + 1, a);
      if (e.key === 'Enter' && !e.ctrlKey && !e.metaKey) { e.preventDefault(); ta.setRangeText('\n' + /^ */.exec(line)[0] + (/:\s*$/.test(line) ? '    ' : ''), a, b, 'end'); ta.dispatchEvent(new Event('input')); }
      else if (e.key === 'Backspace' && a === b && line && !line.trim() && line.length % 4 === 0) { e.preventDefault(); ta.setRangeText('', a - 4, a, 'end'); ta.dispatchEvent(new Event('input')); }
    });
    var api = {
      code: function () { return ta.value; },
      setCode: function (t) { ta.value = String(t || ''); note(blocks.setText(ta.value)); },
      line: function (n, bad) { blocks.setLine(bad ? 0 : n); number(bad ? 0 : n, bad ? n : 0); if (bad && n) { views.set(view = 'both'); show(); number(0, n); } },
      lock: function (on) { locked = !!on; ta.readOnly = locked; blocks.lock(locked); },
      check: function () { return note(RP.readProgram(ta.value)); }
    };
    show(); api.setCode(opts.code || '');
    return api;
  };

  /* opts: {arena: 'floor'|{maze}, color, live: null | {connect(step) -> Promise(link), calib, name, needEyes, limit_s},
            course: bool, onFinish(json log, ms, how), onStart(), onRun(on), onSnap(n), prepare() -> {ok, text}}
     -> {run(code), stop(), hand(on), running(), reset(arena), pictures(), connected(), dispose()} */
  RP.labScreen = function (host, opts) {
    opts = opts || {};
    host.innerHTML = '';
    var live = opts.live || null, runner = null, dead = false, pics = [], keys = {}, pad = {}, busy = false, by = '', startedAt = 0;
    var box = h('div', live ? 'rpn-video' : 'rpn-world'), top = h('div', 'rpn-run'), row = h('div', 'rpn-run'), msg = h('p', 'rpn-msg'), out = h('pre', 'rpn-out'), gal = h('div', 'rpn-snaps'), clock = null;
    var world = null, view = null, sim = null, link = null, bot = null, video = null, cover = null, timer = 0;
    msg.setAttribute('role', 'status'); out.setAttribute('aria-label', 'What the program printed'); out.tabIndex = 0;
    function tell(text, kind) { msg.textContent = text || ''; msg.className = 'rpn-msg' + (kind ? ' ' + kind : ''); }
    function print(text) { out.textContent += (out.textContent ? '\n' : '') + text; if (out.textContent.length > 20000) out.textContent = out.textContent.slice(-15000); out.scrollTop = 1e6; }
    host.appendChild(box);
    if (opts.course) { clock = h('p', 'rpn-clock', '0.00 s'); clock.setAttribute('aria-hidden', 'true'); host.appendChild(clock); }
    if (live) host.appendChild(top); host.appendChild(row); host.appendChild(msg); if (!live) host.appendChild(top); if (opts.output !== false) host.appendChild(out); host.appendChild(gal);

    function keep(src, label) {
      if (!src) return;
      var f = h('figure'), i = h('img'), c = h('figcaption'), p = { src: src }; i.src = src; i.alt = label || 'Picture ' + (pics.length + 1) + ' from the robot\'s camera'; pics.push(p);
      if (pics.length > 24) { pics.shift(); if (gal.firstChild) gal.removeChild(gal.firstChild); }
      var a = h('a', '', 'Save'); a.href = src; a.download = 'robot-' + RP.stamp() + '-' + pics.length + '.jpg'; c.appendChild(a);
      c.appendChild(btn('ui-btn ghost sm', 'Delete', function () { pics.splice(pics.indexOf(p), 1); f.remove(); })); f.appendChild(i); f.appendChild(c); gal.appendChild(f);
      if (opts.onSnap) opts.onSnap(pics.length);
    }
    /* ---- the simulator */
    if (!live) {
      world = new RP.VWorld(typeof opts.arena === 'object' && opts.arena ? opts.arena : RP.ARENAS[opts.arena || 'floor']);
      view = RP.worldView(box, world, { color: opts.color });
      box.setAttribute('role', 'group'); box.setAttribute('aria-label', 'The practice floor with the robot');
      sim = RP.simTarget(world, {
        onTick: function () {
          view.draw();
          if (clock) clock.textContent = RP.time(world.ms()) + (world.s[6] ? ' · ' + world.s[6] + (world.s[6] === 1 ? ' bump' : ' bumps') : '');
          if (opts.course && busy && world.steps >= 5390) finish(false);
        },
        onSay: function (t) { print('says: ' + t); }, onSnapshot: function () { keep(view.shot()); },
        onBump: function () { if (busy) tell(opts.course ? 'Bump: two seconds added.' : 'Bump.', 'bad'); }
      });
      sim.start(); sim.manual = drive;
      top.appendChild(seg('Camera', [['above', 'From above'], ['behind', 'Behind it'], ['eye', 'Its camera']], 'above', function (v) { view.view(v); }));
      if (!opts.course) {
        top.appendChild(seg('Simulator speed', [['1', 'Real speed'], ['4', '4 × faster']], '1', function (v) { sim.fast = +v; }));
        top.appendChild(btn('ui-btn ghost', 'Back to start', function () { api.stop(); sim.reset(); tell(''); }));
      }
      var pads = h('div', 'rpn-pad'); pads.hidden = !opts.course;
      [['up', '↑', 'Forward'], ['left', '←', 'Turn left'], ['down', '↓', 'Back'], ['right', '→', 'Turn right']].forEach(function (p) {
        var b = h('button', '', p[1]); b.type = 'button'; b.dataset.go = p[0]; b.setAttribute('aria-label', p[2]);
        b.onpointerdown = function (e) { e.preventDefault(); pad[p[0]] = 1; try { b.setPointerCapture(e.pointerId); } catch (x) { /* synthetic */ } };
        b.onpointerup = b.onpointercancel = b.onlostpointercapture = function () { pad[p[0]] = 0; };
        b.onkeydown = function (e) { if (e.key === ' ' || e.key === 'Enter') { e.preventDefault(); pad[p[0]] = 1; } }; b.onkeyup = b.onblur = function () { pad[p[0]] = 0; };
        pads.appendChild(b);
      });
      pads.classList.add('rpn-under'); host.insertBefore(pads, box.nextSibling);
    } else {
      video = h('video'); video.muted = true; video.autoplay = true; video.playsInline = true; video.setAttribute('playsinline', ''); box.appendChild(video);
      cover = h('p', '', 'Not connected yet.'); box.appendChild(cover);
      top.appendChild(btn('ui-btn', 'Connect to ' + (live.name || 'the robot'), connect)); top.firstChild.dataset.act = 'connect';
    }
    function drive() {
      if (opts.course && by !== 'hand') return [0, 0];
      var f = (keys.ArrowUp || keys.w || pad.up ? 1 : 0) - (keys.ArrowDown || keys.s || pad.down ? 1 : 0), t = (keys.ArrowLeft || keys.a || pad.left ? 1 : 0) - (keys.ArrowRight || keys.d || pad.right ? 1 : 0);
      return [t * (f ? 0.6 : 0.75), f * 0.9];
    }
    function connect() {
      if (link || busy) return Promise.resolve(!!link);
      cover.hidden = false; cover.textContent = 'Connecting...'; tell('');
      return Promise.resolve(live.connect(function (t) { if (!dead && typeof t === 'string') cover.textContent = t; })).then(function (l) {
        if (dead) { l.close({}); return false; }
        link = l; video.srcObject = l.stream; l.ontrack = function () { video.srcObject = l.stream; }; var p = video.play(); if (p) p.catch(function () {});
        bot = RP.robotTarget(l, { calib: live.calib || null, needEyes: !!live.needEyes, onSnapshot: function () { var c = document.createElement('canvas'); if (!video.videoWidth) return; c.width = video.videoWidth; c.height = video.videoHeight; c.getContext('2d').drawImage(video, 0, 0); keep(c.toDataURL('image/jpeg', 0.85)); },
          onEnd: function (why) { link = null; bot = null; if (runner) runner.stop('gone'); cover.hidden = false; cover.textContent = 'Not connected.'; tell(why, 'bad'); marks(); } });
        bot.hello(); cover.hidden = true; tell('Connected. Keep a hand near the robot\'s switch.', 'good'); marks(); if (opts.onConnect) opts.onConnect(true);
        return true;
      }, function (e) { cover.textContent = 'Not connected.'; tell(e && e.message || String(e), 'bad'); return false; });
    }
    /* ---- run and stop */
    var goB = null, stopB = btn('ui-btn rpn-red', live ? 'STOP (Space)' : 'Stop', function () { api.stop('stop'); });
    if (opts.askCode) { goB = btn('ui-btn primary', 'Run', ask); row.appendChild(goB); }
    if (opts.course) { var handB = btn('ui-btn' + (opts.askCode ? '' : ' primary'), 'Start, I drive', function () { api.hand(); }); row.appendChild(handB); }
    row.appendChild(stopB);
    function ask() { Promise.resolve(opts.askCode()).then(function (t) { api.run(String(t)); }); }
    function marks() {
      if (goB) goB.disabled = busy || (live && !link); if (opts.course) handB.disabled = busy; stopB.disabled = live ? !link : !busy;
      if (live) { var c = top.querySelector('[data-act=connect]'); if (c) c.hidden = !!link; }
      box.classList.toggle('busy', busy);
    }
    function set(on) { busy = on; marks(); if (opts.onRun) opts.onRun(on); }
    function finish(ok) {
      var how = by; if (runner) runner.stop('goal'); by = ''; set(false); sim.idle = true;
      if (!ok) { tell('Three minutes are over. Try again.', 'bad'); return; }
      var ms = world.ms(); tell('Finished in ' + RP.time(ms) + (world.s[6] ? ', with ' + world.s[6] + (world.s[6] === 1 ? ' bump.' : ' bumps.') : ', without a bump.'), 'good');
      if (opts.onFinish) opts.onFinish(JSON.stringify(world.log), ms, how);
    }
    function ready() {  // the course asks the server for a start ticket first
      if (!opts.onStart) return Promise.resolve(true);
      tell('Get ready...'); return Promise.resolve(opts.onStart()).then(function (ok) { return ok !== false; }, function () { return false; });
    }
    function begin(how) {
      sim.reset(); if (opts.course) { sim.idle = false; sim.fast = 1; sim.onGoal = function () { setTimeout(function () { finish(true); }, 0); }; }
      by = how; pads.hidden = how === 'code' || !opts.course; startedAt = Date.now();
    }
    var api = {
      run: function (code) {
        if (busy || dead) return false;
        var r = RP.readProgram(code || ''); if (!r.ok) { tell((r.line ? 'Line ' + r.line + ': ' : '') + r.text, 'bad'); if (opts.onLine) opts.onLine(r.line, true); return false; }
        if (live && !link) { tell('Connect to the robot first.', 'bad'); return false; }
        out.textContent = ''; tell('Running.');
        set(true);
        var cb = { print: print, line: function (n) { if (opts.onLine) opts.onLine(n, false); },
          done: function () { runner = null; if (opts.course && by) { by = ''; sim.idle = true; set(false); tell('The program ended before the finish.', 'bad'); } else { set(false); tell('Done.', 'good'); } if (opts.onLine) opts.onLine(0, false); if (opts.onEnd) opts.onEnd(true, ''); },
          error: function (t, n) { runner = null; by = ''; if (sim) sim.idle = true; set(false); tell((n ? 'Line ' + n + ': ' : '') + t, 'bad'); if (opts.onLine) opts.onLine(n, true); if (opts.onEnd) opts.onEnd(false, t); },
          stopped: function (why) { runner = null; if (why !== 'goal') { by = ''; if (sim) sim.idle = true; set(false); tell('Stopped.'); if (opts.onEnd) opts.onEnd(false, 'Stopped.'); } if (opts.onLine) opts.onLine(0, false); } };
        if (live) { bot.rearm(); link.send({ t: 'seat' }); runner = RP.runProgram(code, bot, cb, { limit_s: live.limit_s || 180 }); return true; }
        ready().then(function (ok) {
          if (dead || !busy) return; if (!ok) { set(false); tell('No connection to the server. Try again.', 'bad'); return; }
          if (opts.course) begin('code'); tell('Running.'); runner = RP.runProgram(code, sim, cb, { limit_s: 300 });
        });
        return true;
      },
      hand: function () {
        if (busy || dead) return;
        set(true); ready().then(function (ok) { if (dead || !busy) return; if (!ok) { set(false); tell('No connection to the server. Try again.', 'bad'); return; } begin('hand'); tell('Go! Arrow keys, WASD or the buttons in the picture.'); });
      },
      stop: function (why) {
        if (live && link) { link.send({ t: 'stop' }); }
        if (runner) { var r = runner; runner = null; r.stop(why || 'stop'); }
        else if (busy) { by = ''; if (sim) { sim.halt(); sim.idle = true; } set(false); tell('Stopped.'); }
      },
      running: function () { return busy; }, connected: function () { return !!link; }, connect: connect,
      reset: function (a) { api.stop(); if (sim) sim.reset(a); if (view) view.draw(); tell(''); },
      pictures: function () { return pics.length; }, tell: tell, print: print,
      disconnect: function () { api.stop(); if (link) { var l = link; link = null; bot = null; l.onclose = null; l.close({}); video.srcObject = null; cover.hidden = false; cover.textContent = 'Not connected.'; marks(); } },
      hold: function (ms, x, y) { if (!bot || busy) return Promise.reject(new Error('Connect to the robot first.')); set(true); bot.rearm(); link.send({ t: 'seat' }); return bot.hold(ms, x, y).then(function () { set(false); }, function (e) { set(false); tell(e.message, 'bad'); throw e; }); },
      dispose: function () { if (dead) return; api.disconnect(); dead = true; document.removeEventListener('keydown', down, true); document.removeEventListener('keyup', up, true); window.removeEventListener('blur', blur); clearInterval(timer); if (sim) sim.dispose(); if (view) view.dispose(); }
    };
    function down(e) {
      if (!host.isConnected) { api.dispose(); return; }
      if (e.key === 'Escape' && busy) { e.preventDefault(); api.stop('stop'); return; }
      if (e.key === 'Enter' && (e.ctrlKey || e.metaKey) && opts.askCode) { e.preventDefault(); ask(); return; }
      if (inField(e.target)) return;
      if (e.key === ' ' && live && link) { e.preventDefault(); e.stopPropagation(); api.stop('stop'); return; }
      var k = e.key.length === 1 ? e.key.toLowerCase() : e.key;
      if (by === 'hand' && /^(Arrow(Up|Down|Left|Right)|[wasd])$/.test(k)) { e.preventDefault(); keys[k] = 1; }
    }
    function up(e) { keys[e.key.length === 1 ? e.key.toLowerCase() : e.key] = 0; }
    function blur() { keys = {}; pad = {}; if (live && busy) api.stop('blur'); }
    document.addEventListener('keydown', down, true); document.addEventListener('keyup', up, true); window.addEventListener('blur', blur);
    marks();
    return api;
  };

  /* "Drive it here" of a build sheet or a team: plain data in, so Python hands no functions over */
  RP.liveConnect = function (o) { return function (step) { return RP.connectLive({ robotId: o.robotId || null, pass: o.pass || null, pilot: o.pilot || null, ice: o.ice, audio: false, talk: false, onStep: step }); }; };

  /* a photo from the visitor's file, made smaller and rewritten, so place and time in it are gone before it leaves this browser */
  // a row of tabs wider than the phone: bring the chosen one into view, without moving the page
  RP.reveal = function (el) {
    setTimeout(function () {
      for (var p = el.parentElement; p && p !== document.body; p = p.parentElement) if (p.scrollWidth > p.clientWidth + 2 && /auto|scroll/.test(getComputedStyle(p).overflowX)) {
        p.scrollLeft += el.getBoundingClientRect().left - p.getBoundingClientRect().left - (p.clientWidth - el.offsetWidth) / 2; return;
      }
    }, 80);
  };
  RP.pickPhoto = function (done) {
    var i = document.createElement('input'); i.type = 'file'; i.accept = 'image/*'; i.style.display = 'none'; document.body.appendChild(i);
    i.onchange = function () {
      var f = i.files[0]; i.remove(); if (!f) return;
      var u = URL.createObjectURL(f), im = new Image();
      im.onload = function () { var k = Math.min(1, 1200 / Math.max(im.naturalWidth, im.naturalHeight)), c = document.createElement('canvas'), q = 0.82, s; c.width = Math.round(im.naturalWidth * k); c.height = Math.round(im.naturalHeight * k); c.getContext('2d').drawImage(im, 0, 0, c.width, c.height); URL.revokeObjectURL(u); do { s = c.toDataURL('image/jpeg', q); q -= 0.12; } while (s.length > 500000 && q > 0.3); done(s, ''); };
      im.onerror = function () { URL.revokeObjectURL(u); done('', 'That file isn\'t a picture this browser can open.'); };
      im.src = u;
    };
    i.click();
  };
})();
