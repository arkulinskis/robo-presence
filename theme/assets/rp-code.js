/* rp-code.js (New Dawn, 2026-12-26): programs for robots.
     RP.lang           a small Python: numbers, text, variables, if / while / for ... in range / def, and the robot's words.
                       It is READ, never handed to the browser as code: no eval, no import, nothing of the page is reachable.
     RP.runProgram     runs a program in a worker of its own (a second lock: the worker loses its network functions first), with a limit
                       on thinking time, and sends each robot word to a target
     RP.simTarget      the simulator: exact, through RP.VWorld, so a run can be handed in to the weekly course
     RP.robotTarget    a real robot over the cockpit's own link: slowest gear, stops at obstacles, stops when anyone presses STOP
     RP.blockEditor    the same program as blocks. The text is what is saved; blocks are only another view of it. */
(function () {
  'use strict';
  var RP = window.RP;

  /* ================================================================ the language (also copied into the worker, so it must stand alone) */
  function LANG() {
    function bare(o) { return Object.assign(Object.create(null), o); }  // no "constructor" and friends inside
    var WORDS = bare({ forward: [1, 1], back: [1, 1], left: [1, 1], right: [1, 1], stop: [0, 0], wait: [1, 1], look: [1, 1], lights: [1, 1], beep: [0, 0],
                  say: [1, 1], snapshot: [0, 0], distance: [0, 0], set_speed: [1, 1] });
    var FUNCS = bare({ print: [0, 9], abs: [1, 1], min: [1, 9], max: [1, 9], round: [1, 2], int: [1, 1], str: [1, 1] });
    var KEY = ['if', 'elif', 'else', 'while', 'for', 'in', 'def', 'return', 'break', 'continue', 'pass', 'and', 'or', 'not', 'True', 'False', 'None'];
    function Oops(text, line) { this.text = text; this.line = line || 0; }
    function near(name) {
      var best = null, all = Object.keys(WORDS).concat(Object.keys(FUNCS)), low = name.toLowerCase();
      var same = bare({ go: 'forward', backward: 'back', backwards: 'back', turn_left: 'left', turn_right: 'right', sleep: 'wait', photo: 'snapshot', speed: 'set_speed', move: 'forward' });
      if (same[low]) return same[low];
      all.forEach(function (w) { if (w === low || (low.length > 2 && (w.indexOf(low) === 0 || low.indexOf(w) === 0 || (w.length === low.length && w.split('').filter(function (c, i) { return c !== low[i]; }).length === 1)))) best = best || w; });
      return best;
    }
    function tokens(src, line) {
      var out = [], i = 0, m;
      while (i < src.length) {
        var c = src[i];
        if (c === ' ') { i++; continue; }
        if (c === '#') break;
        if ((m = /^(\d+\.?\d*|\.\d+)/.exec(src.slice(i)))) { out.push({ t: 'num', v: parseFloat(m[1]), a: i, b: i + m[1].length }); i += m[1].length; continue; }
        if ((m = /^[A-Za-z_]\w*/.exec(src.slice(i)))) { out.push({ t: KEY.indexOf(m[0]) >= 0 ? 'key' : 'name', v: m[0], a: i, b: i + m[0].length }); i += m[0].length; continue; }
        if (c === '"' || c === "'") {
          var e = src.indexOf(c, i + 1);
          if (e < 0) throw new Oops('This text has no closing quote.', line);
          out.push({ t: 'str', v: src.slice(i + 1, e), a: i, b: e + 1 }); i = e + 1; continue;
        }
        var two = src.slice(i, i + 2);
        if (['==', '!=', '<=', '>=', '//', '**', '+=', '-=', '*='].indexOf(two) >= 0) { out.push({ t: 'op', v: two, a: i, b: i + 2 }); i += 2; continue; }
        if ('+-*/%<>=(),:'.indexOf(c) >= 0) { out.push({ t: 'op', v: c, a: i, b: i + 1 }); i++; continue; }
        throw new Oops('“' + c + '” has no meaning here.', line);
      }
      return out;
    }
    /* ---- expressions */
    function Ex(tok, src, line) { this.k = tok; this.i = 0; this.src = src; this.line = line; }
    Ex.prototype.is = function (v) { var t = this.k[this.i]; return !!t && t.t !== 'str' && t.v === v; };
    Ex.prototype.eat = function (v) { if (this.is(v)) { this.i++; return true; } return false; };
    Ex.prototype.want = function (v) { if (!this.eat(v)) throw new Oops(v === ':' ? 'This line needs a colon ( : ) at the end.' : 'A “' + v + '” is missing.', this.line); };
    Ex.prototype.or = function () { var a = this.and(); while (this.eat('or')) a = { e: 'or', a: a, b: this.and() }; return a; };
    Ex.prototype.and = function () { var a = this.not(); while (this.eat('and')) a = { e: 'and', a: a, b: this.not() }; return a; };
    Ex.prototype.not = function () { return this.eat('not') ? { e: 'not', a: this.not() } : this.cmp(); };
    Ex.prototype.cmp = function () {
      var a = this.sum(), t = this.k[this.i];
      if (t && t.t === 'op' && ['==', '!=', '<', '>', '<=', '>='].indexOf(t.v) >= 0) { this.i++; return { e: 'cmp', o: t.v, a: a, b: this.sum() }; }
      if (t && t.t === 'op' && t.v === '=') throw new Oops('To compare, write == with two equal signs.', this.line);
      return a;
    };
    Ex.prototype.sum = function () { var a = this.mul(); while (this.is('+') || this.is('-')) { var o = this.k[this.i++].v; a = { e: 'bin', o: o, a: a, b: this.mul() }; } return a; };
    Ex.prototype.mul = function () { var a = this.neg(); while (this.is('*') || this.is('/') || this.is('%') || this.is('//')) { var o = this.k[this.i++].v; a = { e: 'bin', o: o, a: a, b: this.neg() }; } return a; };
    Ex.prototype.neg = function () { if (this.eat('-')) return { e: 'neg', a: this.neg() }; if (this.eat('+')) return this.neg(); return this.pow(); };
    Ex.prototype.pow = function () { var a = this.atom(); return this.eat('**') ? { e: 'bin', o: '**', a: a, b: this.neg() } : a; };
    Ex.prototype.atom = function () {
      var t = this.k[this.i++], line = this.line;
      if (!t) throw new Oops('Something is missing at the end of this line.', line);
      if (t.t === 'num' || t.t === 'str') return { e: 'val', v: t.v };
      if (t.t === 'key' && (t.v === 'True' || t.v === 'False')) return { e: 'val', v: t.v === 'True' };
      if (t.t === 'key' && t.v === 'None') return { e: 'val', v: null };
      if (t.t === 'op' && t.v === '(') { var x = this.or(); this.want(')'); return x; }
      if (t.t === 'name') {
        if (!this.is('(')) return { e: 'name', v: t.v };
        this.i++;
        var args = [], srcs = [];
        while (!this.is(')')) {
          var s = this.k[this.i];
          if (!s) throw new Oops('The bracket after ' + t.v + ' isn\'t closed.', line);
          args.push(this.or());
          srcs.push(this.src.slice(s.a, this.k[this.i - 1].b));
          if (!this.eat(',') && !this.is(')')) throw new Oops('Put a comma between the values of ' + t.v + '.', line);
        }
        this.i++;
        return { e: 'call', v: t.v, args: args, srcs: srcs };
      }
      throw new Oops('“' + t.v + '” can\'t stand here.', line);
    };
    Ex.prototype.end = function () { if (this.i < this.k.length) throw new Oops('“' + this.k[this.i].v + '” is one thing too many on this line.', this.line); };
    function expr(src, line) { var x = new Ex(tokens(src, line), src, line), a = x.or(); x.end(); return a; }
    /* ---- lines and blocks. Every statement keeps the text of its values, so blocks <-> text loses nothing. */
    function parse(text) {
      var lines = [];
      String(text).replace(/\r/g, '').replace(/\t/g, '    ').split('\n').forEach(function (raw, i) {
        var s = raw.trim();
        lines.push({ n: i + 1, ind: raw.length - raw.replace(/^ +/, '').length, s: s, blank: !s || s[0] === '#' });
      });
      if (lines.length > 400) throw new Oops('This program is too long: 400 lines at most.', 401);
      var at = 0;
      function note(s) { var q = null, i; for (i = 0; i < s.length; i++) { if (q) { if (s[i] === q) q = null; } else if (s[i] === '"' || s[i] === "'") q = s[i]; else if (s[i] === '#') return [s.slice(0, i).trim(), s.slice(i)]; } return [s, '']; }
      function body(ind, line) {
        while (at < lines.length && !lines[at].s) at++;
        var i = at; while (i < lines.length && lines[i].blank) i++;
        if (i >= lines.length || lines[i].ind <= ind) throw new Oops('The lines that belong to this one must be indented by 4 spaces.', line);
        return block(lines[i].ind);
      }
      function head(st, L, word) {  // "word ... :" with something after the colon is an error in plain words
        var x = new Ex(tokens(st, L.n), st, L.n); x.i = word ? 1 : 0; return x;
      }
      function span(x, from) { return from < x.i ? x.src.slice(x.k[from].a, x.k[x.i - 1].b) : ''; }
      function block(ind) {
        var out = [];
        while (at < lines.length) {
          var L = lines[at];
          if (L.blank) {
            var j = at; while (j < lines.length && lines[j].blank) j++;
            if (j < lines.length && lines[j].ind < ind) { if (!L.s || L.ind < ind) break; }
            at++;
            if (L.s) out.push({ k: 'note', src: L.s, line: L.n }); else if (out.length) out.push({ k: 'gap', line: L.n });
            continue;
          }
          if (L.ind < ind) break;
          if (L.ind > ind) throw new Oops('This line is indented too far.', L.n);
          at++;
          var pair = note(L.s), st = pair[0], first = /^[A-Za-z_]\w*/.exec(st), w = first ? first[0] : '', node = null, x, a;
          if (w === 'if' || w === 'while') {
            x = head(st, L, 1); a = x.or(); node = { k: w, src: span(x, 1), test: a, line: L.n }; x.want(':'); x.end();
            node.body = body(ind, L.n);
            if (w === 'if') {
              node.more = []; node.other = null;
              for (;;) {
                var p = at; while (p < lines.length && lines[p].blank) p++;
                if (p >= lines.length || lines[p].ind !== ind) break;
                var M = lines[p], ms = note(M.s)[0], mw = (/^[A-Za-z_]\w*/.exec(ms) || [''])[0];
                if (mw === 'elif' && !node.other) { at = p + 1; x = head(ms, M, 1); a = x.or(); var br = { src: span(x, 1), test: a, line: M.n }; x.want(':'); x.end(); br.body = body(ind, M.n); node.more.push(br); }
                else if (mw === 'else' && !node.other) { at = p + 1; x = head(ms, M, 1); x.want(':'); x.end(); node.other = body(ind, M.n); }
                else break;
              }
            }
          } else if (w === 'for') {
            x = head(st, L, 1);
            var v = x.k[x.i++];
            if (!v || v.t !== 'name') throw new Oops('Write it like this: for i in range(4):', L.n);
            x.want('in'); a = x.atom();
            if (a.e !== 'call' || a.v !== 'range' || !a.args.length || a.args.length > 3) throw new Oops('Write it like this: for i in range(4):', L.n);
            x.want(':'); x.end();
            node = { k: 'for', name: v.v, args: a.args, srcs: a.srcs, line: L.n }; node.body = body(ind, L.n);
          } else if (w === 'def') {
            x = head(st, L, 1);
            var f = x.k[x.i++];
            if (!f || f.t !== 'name') throw new Oops('Write it like this: def square(size):', L.n);
            if (WORDS[f.v] || FUNCS[f.v]) throw new Oops(f.v + ' is already a word of the robot. Choose another name.', L.n);
            x.want('('); var ps = [];
            while (!x.is(')')) { var q = x.k[x.i++]; if (!q || q.t !== 'name') throw new Oops('Write it like this: def square(size):', L.n); ps.push(q.v); if (!x.eat(',') && !x.is(')')) throw new Oops('A bracket isn\'t closed.', L.n); }
            x.want(')'); x.want(':'); x.end();
            node = { k: 'def', name: f.v, params: ps, line: L.n }; node.body = body(ind, L.n);
          } else if (w === 'elif' || w === 'else') throw new Oops(w + ' needs an if before it, at the same indent.', L.n);
          else if (w === 'break' || w === 'continue' || w === 'pass') { x = head(st, L, 1); x.end(); node = { k: w, line: L.n }; }
          else if (w === 'return') { a = st.slice(6).trim(); node = { k: 'return', src: a, val: a ? expr(a, L.n) : null, line: L.n }; }
          else if (w === 'import' || w === 'from') throw new Oops('Programs here can\'t import anything. The robot\'s words are listed beside the program.', L.n);
          else {
            x = head(st, L, 0);
            var as = x.k[1];
            if (x.k[0] && x.k[0].t === 'name' && as && as.t === 'op' && ['=', '+=', '-=', '*='].indexOf(as.v) >= 0) {
              if (WORDS[w] || FUNCS[w]) throw new Oops(w + ' is a word of the robot. Choose another name.', L.n);
              if (!x.k[2]) throw new Oops('What should ' + w + ' be?', L.n);
              var vs = st.slice(x.k[2].a); node = { k: 'set', name: w, op: as.v, src: vs, val: expr(vs, L.n), line: L.n };
            } else {
              a = x.or(); x.end();
              node = a.e === 'call' ? { k: 'call', name: a.v, srcs: a.srcs, val: a, line: L.n } : { k: 'expr', src: st, val: a, line: L.n };
              if (a.e === 'name' && (WORDS[a.v] || FUNCS[a.v])) throw new Oops('Add brackets: ' + a.v + '()', L.n);
            }
          }
          if (pair[1]) node.tail = pair[1];
          out.push(node);
        }
        while (out.length && out[out.length - 1].k === 'gap') out.pop();
        return out;
      }
      while (at < lines.length && !lines[at].s) at++;
      var tree = block(0);
      if (at < lines.length) throw new Oops('This line is indented too far.', lines[at].n);
      names(tree);
      return tree;
    }
    /* unknown words and wrong numbers of values, found before anything moves */
    function names(tree) {
      var defs = bare();
      (function walk(b) { b.forEach(function (s) { if (s.k === 'def') defs[s.name] = s.params.length; [s.body, s.other].concat((s.more || []).map(function (m) { return m.body; })).forEach(function (x) { if (x) walk(x); }); }); })(tree);
      function ex(a, line) {
        if (!a) return;
        if (a.e === 'call') {
          var n = a.args.length, r = WORDS[a.v] || FUNCS[a.v];
          if (defs[a.v] != null) { if (n !== defs[a.v]) throw new Oops(a.v + ' takes ' + defs[a.v] + ' value' + (defs[a.v] === 1 ? '' : 's') + ', not ' + n + '.', line); }
          else if (!r) { var g = near(a.v); throw new Oops('The robot doesn\'t know “' + a.v + '”.' + (g ? ' Do you mean ' + g + '?' : ''), line); }
          else if (n < r[0]) throw new Oops(a.v + ' needs a number in the brackets, like ' + a.v + '(' + ({ forward: 50, back: 20, wait: 1, look: 30, set_speed: 1, lights: 'True', say: '"Hello"' }[a.v] || 90) + ').', line);
          else if (n > r[1]) throw new Oops(a.v + ' takes ' + (r[1] || 'no') + ' value' + (r[1] === 1 ? '' : 's') + '.', line);
          a.args.forEach(function (x) { ex(x, line); });
        }
        ex(a.a, line); ex(a.b, line);
      }
      (function walk(b, loop, fn) {
        b.forEach(function (s) {
          if ((s.k === 'break' || s.k === 'continue') && !loop) throw new Oops(s.k + ' only works inside a loop.', s.line);
          if (s.k === 'return' && !fn) throw new Oops('return only works inside def.', s.line);
          ex(s.test, s.line); ex(s.val, s.line); (s.k === 'for' ? s.args : []).forEach(function (a) { ex(a, s.line); });
          if (s.body) walk(s.body, s.k === 'def' ? false : loop || s.k === 'for' || s.k === 'while', fn || s.k === 'def');
          (s.more || []).forEach(function (m) { ex(m.test, m.line); walk(m.body, loop, fn); });
          if (s.other) walk(s.other, loop, fn);
        });
      })(tree, false, false);
    }
    /* tree -> text */
    function print(tree) {
      var out = [];
      function body(b, pad) { if (!b.some(function (s) { return s.k !== 'gap' && s.k !== 'note'; })) { b.filter(function (s) { return s.k === 'note'; }).forEach(function (s) { out.push(pad + s.src); }); out.push(pad + 'pass'); } else walk(b, pad); }
      function walk(b, pad) {
        b.forEach(function (s) {
          var t = s.tail ? '  ' + s.tail : '', deep = pad + '    ';
          if (s.k === 'gap') out.push('');
          else if (s.k === 'note' || s.k === 'expr') out.push(pad + s.src + (s.k === 'expr' ? t : ''));
          else if (s.k === 'call') out.push(pad + s.name + '(' + s.srcs.join(', ') + ')' + t);
          else if (s.k === 'set') out.push(pad + s.name + ' ' + s.op + ' ' + s.src + t);
          else if (s.k === 'return') out.push(pad + ('return ' + s.src).trim() + t);
          else if (s.k === 'for') { out.push(pad + 'for ' + s.name + ' in range(' + s.srcs.join(', ') + '):' + t); body(s.body, deep); }
          else if (s.k === 'def') { out.push(pad + 'def ' + s.name + '(' + s.params.join(', ') + '):' + t); body(s.body, deep); }
          else if (s.k === 'while') { out.push(pad + 'while ' + s.src + ':' + t); body(s.body, deep); }
          else if (s.k === 'if') {
            out.push(pad + 'if ' + s.src + ':' + t); body(s.body, deep);
            (s.more || []).forEach(function (m) { out.push(pad + 'elif ' + m.src + ':'); body(m.body, deep); });
            if (s.other) { out.push(pad + 'else:'); body(s.other, deep); }
          } else out.push(pad + s.k + t);
        });
      }
      walk(tree, '');
      return out.join('\n') + '\n';
    }
    /* ---- running: a generator that hands out {op, args, line} and gets the answer back */
    function* run(tree, io) {
      var defs = bare(), budget = 0, depth = 0, globals = Object.create(null);
      var BREAK = {}, NEXT = {};
      function Back(v) { this.v = v; }
      function bad(t, line) { throw new Oops(t, line); }
      function show(v) { return v === true ? 'True' : v === false ? 'False' : v == null ? 'None' : typeof v === 'number' ? String(Math.round(v * 1e6) / 1e6) : String(v); }
      function num(v, what, line) { if (v === true) return 1; if (v === false) return 0; if (typeof v !== 'number') bad(what + ' needs a number, not ' + (v == null ? 'nothing' : '"' + show(v) + '"') + '.', line); return v; }
      function* ev(a, env, line) {
        if (++budget > 400000) bad('The program thinks for too long without moving. Is there a loop that never ends? Put a move or wait() inside it.', line);
        switch (a.e) {
          case 'val': return a.v;
          case 'name':
            if (a.v in env) return env[a.v];
            if (a.v in globals) return globals[a.v];
            return bad((WORDS[a.v] ? 'Add brackets: ' + a.v + '()' : '“' + a.v + '” has no value yet. Set it first, like ' + a.v + ' = 10.'), line);
          case 'or': { var o = yield* ev(a.a, env, line); return o ? o : yield* ev(a.b, env, line); }
          case 'and': { var n = yield* ev(a.a, env, line); return n ? yield* ev(a.b, env, line) : n; }
          case 'not': return !(yield* ev(a.a, env, line));
          case 'neg': return -num(yield* ev(a.a, env, line), 'Minus', line);
          case 'cmp': {
            var l = yield* ev(a.a, env, line), r = yield* ev(a.b, env, line);
            if (a.o === '==') return l === r; if (a.o === '!=') return l !== r;
            if (l == null || r == null) bad('There is nothing to compare: one side has no value (a sensor may be missing).', line);
            if (typeof l === 'string' !== (typeof r === 'string')) bad('A text and a number can\'t be compared.', line);
            return a.o === '<' ? l < r : a.o === '>' ? l > r : a.o === '<=' ? l <= r : l >= r;
          }
          case 'bin': {
            var x = yield* ev(a.a, env, line), y = yield* ev(a.b, env, line), v;
            if (a.o === '+' && typeof x === 'string' && typeof y === 'string') { if (x.length + y.length > 2000) bad('That text gets too long.', line); return x + y; }
            if (a.o === '+' && (typeof x === 'string' || typeof y === 'string')) bad('Text and numbers don\'t add up. Use str() around the number.', line);
            x = num(x, a.o, line); y = num(y, a.o, line);
            if ((a.o === '/' || a.o === '//' || a.o === '%') && y === 0) bad('Dividing by zero doesn\'t work.', line);
            v = a.o === '+' ? x + y : a.o === '-' ? x - y : a.o === '*' ? x * y : a.o === '/' ? x / y : a.o === '//' ? Math.floor(x / y) : a.o === '%' ? ((x % y) + y) % y : Math.pow(x, y);
            if (!isFinite(v)) bad('That number is too big.', line);
            return v;
          }
          case 'call': {
            var args = [];
            for (var i = 0; i < a.args.length; i++) args.push(yield* ev(a.args[i], env, line));
            if (defs[a.v]) {
              if (++depth > 40) bad(a.v + ' calls itself too many times.', line);
              var d = defs[a.v], inner = Object.create(null);
              d.params.forEach(function (p, k) { inner[p] = args[k]; });
              var res = null;
              try { yield* exec(d.body, inner); } catch (e) { if (e instanceof Back) res = e.v; else throw e; }
              depth--; return res;
            }
            if (a.v === 'print') { io.print(args.map(show).join(' ')); return null; }
            if (a.v === 'str') return show(args[0]);
            if (a.v === 'abs') return Math.abs(num(args[0], 'abs', line));
            if (a.v === 'int') { var q = typeof args[0] === 'string' ? parseFloat(args[0]) : num(args[0], 'int', line); if (!isFinite(q)) bad('int can\'t read that as a number.', line); return Math.trunc(q); }
            if (a.v === 'round') { var p = Math.pow(10, args[1] || 0); return Math.round(num(args[0], 'round', line) * p) / p; }
            if (a.v === 'min' || a.v === 'max') return Math[a.v].apply(null, args.map(function (z) { return num(z, a.v, line); }));
            if (a.v === 'say') args[0] = show(args[0]).slice(0, 200);
            else if (a.v === 'lights') args[0] = !!args[0];
            else if (args.length) args[0] = num(args[0], a.v, line);
            var lim = { forward: 1000, back: 300, left: 3600, right: 3600, wait: 60 }[a.v];
            if (lim && args[0] < 0) bad(a.v + ' needs a number above zero. For the other way there is ' + ({ forward: 'back', back: 'forward', left: 'right', right: 'left' }[a.v] || 'nothing') + '.', line);
            if (lim && args[0] > lim) bad(a.v + ' takes ' + lim + ' at most.', line);
            if (a.v === 'look' && Math.abs(args[0]) > 80) bad('The head turns 80 degrees to each side at most.', line);
            if (a.v === 'set_speed' && [1, 2, 3].indexOf(args[0]) < 0) bad('Speeds are 1, 2 and 3.', line);
            budget = 0;
            return yield { op: a.v, args: args, line: line };
          }
        }
      }
      function* exec(b, env) {
        for (var i = 0; i < b.length; i++) {
          var s = b[i], v;
          if (++budget > 400000) bad('The program thinks for too long without moving. Is there a loop that never ends? Put a move or wait() inside it.', s.line);
          if (s.k === 'call' || s.k === 'expr') yield* ev(s.val, env, s.line);
          else if (s.k === 'set') {
            v = yield* ev(s.val, env, s.line);
            var home = s.name in env ? env : (env !== globals && s.op !== '=' && s.name in globals) ? globals : env;
            if (s.op !== '=') {
              if (!(s.name in home)) bad('“' + s.name + '” has no value yet. Set it first, like ' + s.name + ' = 0.', s.line);
              var was = home[s.name];
              v = yield* ev({ e: 'bin', o: s.op[0], a: { e: 'val', v: was }, b: { e: 'val', v: v } }, env, s.line);
            }
            home[s.name] = v;
          } else if (s.k === 'if') {
            if (yield* ev(s.test, env, s.line)) yield* exec(s.body, env);
            else {
              var hit = false;
              for (var m = 0; m < s.more.length && !hit; m++) if (yield* ev(s.more[m].test, env, s.more[m].line)) { hit = true; yield* exec(s.more[m].body, env); }
              if (!hit && s.other) yield* exec(s.other, env);
            }
          } else if (s.k === 'while') {
            while (yield* ev(s.test, env, s.line)) { try { yield* exec(s.body, env); } catch (e) { if (e === BREAK) break; if (e !== NEXT) throw e; } }
          } else if (s.k === 'for') {
            var r = [];
            for (var q = 0; q < s.args.length; q++) r.push(Math.trunc(num(yield* ev(s.args[q], env, s.line), 'range', s.line)));
            var from = r.length > 1 ? r[0] : 0, to = r.length > 1 ? r[1] : r[0], by = r.length > 2 ? r[2] : 1;
            if (!by) bad('range can\'t count in steps of zero.', s.line);
            for (var n = from; by > 0 ? n < to : n > to; n += by) { env[s.name] = n; if (++budget > 400000) bad('That loop is too long.', s.line); try { yield* exec(s.body, env); } catch (e2) { if (e2 === BREAK) break; if (e2 !== NEXT) throw e2; } }
          } else if (s.k === 'def') defs[s.name] = s;
          else if (s.k === 'break') throw BREAK;
          else if (s.k === 'continue') throw NEXT;
          else if (s.k === 'return') throw new Back(s.val ? yield* ev(s.val, env, s.line) : null);
        }
      }
      yield* exec(tree, globals);
    }
    return { parse: parse, print: print, run: run, expr: expr, WORDS: WORDS, FUNCS: FUNCS, Oops: Oops };
  }
  RP.lang = LANG();
  /* text -> {ok, tree} or {ok: false, line, text}. Never throws. */
  RP.readProgram = function (text) {
    try { return { ok: true, tree: RP.lang.parse(text) }; }
    catch (e) { return { ok: false, line: e.line || 0, text: e.text || 'This program can\'t be read.' }; }
  };

  /* ================================================================ the worker */
  function WORKER(LANG) {
    ['fetch', 'XMLHttpRequest', 'WebSocket', 'EventSource', 'importScripts', 'indexedDB', 'caches', 'BroadcastChannel', 'Worker', 'SharedWorker', 'WebTransport', 'navigator'].forEach(function (k) {
      try { Object.defineProperty(self, k, { value: undefined, configurable: false, writable: false }); } catch (e) { /* a name this browser doesn't have */ }
    });
    var L = LANG(), post = self.postMessage.bind(self), it = null, lines = 0;
    function go(v) {
      var r;
      try { r = it.next(v); } catch (e) { post({ t: 'error', line: e.line || 0, text: e.text || 'The program stopped: ' + (e.message || e) }); return; }
      if (r.done) post({ t: 'done' }); else post({ t: 'cmd', op: r.value.op, args: r.value.args, line: r.value.line });
    }
    self.onmessage = function (m) {
      var d = m.data;
      if (d.t === 'run') {
        try {
          it = L.run(L.parse(d.code), { print: function (s) { if (++lines > 500) throw new L.Oops('That\'s more than 500 printed lines. The program was stopped.', 0); post({ t: 'print', text: String(s).slice(0, 500) }); } });
        } catch (e) { post({ t: 'error', line: e.line || 0, text: e.text || String(e) }); return; }
        go();
      } else if (d.t === 'answer') go(d.v);
    };
  }
  /* cb: {print(text), line(n), done(), error(text, line)}. target: {act(op, args) -> Promise of a value, halt(why)}.
     Returns {stop(why), running()}. opts.limit_s: the whole run (300 s). */
  RP.runProgram = function (code, target, cb, opts) {
    opts = opts || {}; cb = cb || {};
    var w = null, url = null, over = false, think = 0, whole = 0;
    function end() { if (over) return false; over = true; clearTimeout(think); clearTimeout(whole); if (w) w.terminate(); if (url) URL.revokeObjectURL(url); return true; }
    function fail(text, line) { if (end()) { target.halt('error'); if (cb.error) cb.error(text, line || 0); } }
    function arm() { clearTimeout(think); think = setTimeout(function () { fail('The program thinks for too long without moving. It was stopped.', 0); }, 4000); }
    try {
      url = URL.createObjectURL(new Blob(['"use strict";(' + WORKER.toString() + ')(' + LANG.toString() + ')'], { type: 'text/javascript' }));
      w = new Worker(url);
    } catch (e) { setTimeout(function () { fail('This browser can\'t run programs safely. Try a newer Chrome, Edge, Firefox or Safari.'); }, 0); return { stop: end, running: function () { return !over; } }; }
    w.onerror = function () { fail('The program couldn\'t start in this browser.'); };
    w.onmessage = function (m) {
      if (over) return;
      var d = m.data;
      if (d.t === 'print') { if (cb.print) cb.print(d.text); return; }
      if (d.t === 'error') { fail(d.text, d.line); return; }
      if (d.t === 'done') { if (end()) { target.halt('done'); if (cb.done) cb.done(); } return; }
      clearTimeout(think);
      if (cb.line) cb.line(d.line);
      Promise.resolve().then(function () { return target.act(d.op, d.args); }).then(function (v) {
        if (over) return; arm(); w.postMessage({ t: 'answer', v: v === undefined ? null : v });
      }, function (e) { fail(e && e.message || String(e), d.line); });
    };
    arm(); w.postMessage({ t: 'run', code: String(code) });
    whole = setTimeout(function () { fail('Five minutes are over: the program was stopped.', 0); }, (opts.limit_s || 300) * 1000);
    return { stop: function (why) { if (end()) { target.halt(why || 'stop'); if (cb.stopped) cb.stopped(why); } }, running: function () { return !over; } };
  };

  /* ================================================================ the simulator as a target */
  /* opts: {fast (times real speed), onTick(world, bumped), onSay(text), onSnapshot() -> data URL or null, onBump()} */
  RP.simTarget = function (world, opts) {
    opts = opts || {};
    var W = RP.World, job = null, acc = 0, last = 0, timer = 0, gear = 0.65, dead = false;
    var self = { world: world, fast: opts.fast || 1, manual: null };
    function plan(op, n) {
      if (op === 'forward' || op === 'back') {
        var want = n / 100, gone = 0, px = world.s[0], py = world.s[1], sign = op === 'back' ? -1 : 1, left = Math.ceil((want / (W.VMAX * gear) * 2.5 + 1.5) / W.DT);
        return function () {
          gone += Math.hypot(world.s[0] - px, world.s[1] - py); px = world.s[0]; py = world.s[1];
          var rem = want - gone;
          if (rem <= 0.0004 || --left <= 0) { world.input(0, 0); return Math.abs(world.s[3]) < 0.001; }
          world.input(0, sign * Math.max(0.05, Math.min(gear, Math.sqrt(1.5 * rem) / W.VMAX)));
        };
      }
      if (op === 'left' || op === 'right') {
        var sg = op === 'left' ? 1 : -1, goal = world.s[2] + sg * n * Math.PI / 180;
        return function () {
          var rem = (goal - world.s[2]) * sg;
          if (rem <= 0.0019) { world.input(0, 0); return Math.abs(world.s[4]) < 0.001; }
          world.input(sg * Math.max(0.05, Math.min(gear, Math.sqrt(12 * rem) / W.WMAX)), 0);
        };
      }
      var ticks = Math.max(1, Math.round((op === 'wait' ? n : op === 'beep' ? 0.35 : 0.05) / W.DT));
      return function () { world.input(0, 0); return op === 'look' ? Math.abs(world.pan - world.panTo) < 0.5 : --ticks <= 0; };
    }
    function tick() {
      var now = performance.now(), dt = Math.min(0.25, (now - last) / 1000); last = now;
      acc += dt * self.fast;
      var bumped = false;
      while (acc >= W.DT) {
        acc -= W.DT;
        if (job) { if (job.step()) { var j = job; job = null; world.input(0, 0); j.ok(j.value ? j.value() : null); break; } }
        else if (self.manual) { var m = self.manual(); world.input(m[0], m[1]); }
        else world.input(0, 0);
        if (self.idle && !job && !world.turn && !world.fwd && Math.abs(world.s[3]) + Math.abs(world.s[4]) < 1e-9) { acc = 0; break; }
        if (world.tick()) bumped = true;
        if (world.goalAt && self.onGoal) { var g = self.onGoal; self.onGoal = null; g(); }
      }
      if (opts.onTick) opts.onTick(world, bumped);
      if (bumped && opts.onBump) opts.onBump();
    }
    self.idle = true;
    self.act = function (op, args) {
      if (dead) return Promise.reject(new Error('Stopped.'));
      if (op === 'distance') return Promise.resolve(world.distance());
      if (op === 'set_speed') { gear = [0.35, 0.65, 1][args[0] - 1]; return Promise.resolve(null); }
      if (op === 'lights') { world.lights = args[0]; return Promise.resolve(null); }
      if (op === 'look') world.panTo = -args[0];   // look(30) = to the right, like the cockpit
      if (op === 'beep' && RP.beep) RP.beep(660, 160, 0.05);
      if (op === 'say' && opts.onSay) opts.onSay(args[0]);
      if (op === 'snapshot' && opts.onSnapshot) opts.onSnapshot();
      if (op === 'stop') { world.input(0, 0); }
      return new Promise(function (ok) { job = { step: plan(op, args[0] || 0), ok: ok }; });
    };
    self.halt = function () { job = null; world.input(0, 0); gear = 0.65; };
    self.start = function () { if (!timer && !dead) { last = performance.now(); acc = 0; timer = setInterval(tick, 33); } return self; };
    self.reset = function (a) { job = null; world.reset(a); if (opts.onTick) opts.onTick(world, false); };
    self.dispose = function () { dead = true; clearInterval(timer); timer = 0; job = null; };
    return self;
  };

  /* ================================================================ a real robot as a target */
  /* link: RP.connectLive's or RP.simulator's. opts: {calib: {cm_s, deg_s} or null, onSnapshot(), onTel(reading), onSay, onEnd(why)}
     Slowest gear only. Wheels without counters: distances are times. */
  RP.ROBOT_GUESS = { cm_s: 12, deg_s: 60 };
  RP.robotTarget = function (link, opts) {
    opts = opts || {};
    var GEAR = 0.35, MIN_CM = 25, seq = Date.now() % 1e9, man = null, tel = {}, telAt = 0, driver = null, me = null, stopped = null, timer = 0;
    var cal = opts.calib || RP.ROBOT_GUESS, wake = null;
    var self = { calibrated: !!opts.calib, distance: null };
    function send(m, quick) { link.send(m, quick); }
    function part(test) { return man ? (man.controls || []).concat(man.sensors || []).filter(test)[0] : null; }
    var old = link.onmessage;
    link.onmessage = function (m) {
      if (old) old(m);
      if (m.t === 'manifest') man = m;
      if (m.t === 'state') { if (m.you) me = m.you; driver = m.seat ? m.seat.driver : null; }
      if (m.t === 'tel') { tel = m.sensors || {}; telAt = performance.now(); var d = part(function (p) { return p.type === 'distance'; }); self.distance = d && typeof tel[d.id] === 'number' ? tel[d.id] : null; if (opts.onTel) opts.onTel(self.distance); }
      if (m.t === 'log' && m.level === 'stop') { stopped = m.text || 'The robot was stopped.'; if (wake) wake(); }
    };
    link.onclose = function () { stopped = 'The connection dropped. The robot stops by itself.'; if (wake) wake(); if (opts.onEnd) opts.onEnd(stopped); };
    function zero() { for (var i = 0; i < 3; i++) send({ t: 'drive', x: 0, y: 0, s: ++seq }, i < 2); }
    function hold(ms, x, y) {  // send the same push 20 times a second, and look at the reasons to stop before each one
      return new Promise(function (ok, no) {
        var t0 = performance.now();
        function done(e) { clearInterval(timer); timer = 0; wake = null; if (x || y) zero(); if (e) no(new Error(e)); else ok(null); }
        function beat() {
          if (stopped) return done(stopped);
          if ((x || y) && me && driver && driver !== me) return done('Someone else took the driver\'s seat.');
          if (y > 0 && self.distance != null && self.distance < MIN_CM) return done('Something is ' + Math.round(self.distance) + ' cm ahead. The program was stopped.');
          if (y > 0 && opts.needEyes && (self.distance == null || performance.now() - telAt > 1500)) return done('The distance sensor went quiet. The program was stopped.');
          if (performance.now() - t0 >= ms) return done();
          if (x || y) send({ t: 'drive', x: x, y: y, s: ++seq }, true);
        }
        wake = beat; timer = setInterval(beat, 50); beat();
      });
    }
    self.hold = hold;
    self.hello = function () { send({ t: 'hello' }); };
    self.manifest = function () { return man; };
    self.act = function (op, args) {
      if (stopped) return Promise.reject(new Error(stopped));
      var n = args[0] || 0, p;
      if (op === 'forward') return hold(n / cal.cm_s * 1000, 0, GEAR);
      if (op === 'back') return hold(Math.min(n, 100) / cal.cm_s * 1000, 0, -GEAR);
      if (op === 'left') return hold(n / cal.deg_s * 1000, -GEAR, 0);
      if (op === 'right') return hold(n / cal.deg_s * 1000, GEAR, 0);
      if (op === 'wait') return hold(n * 1000, 0, 0);
      if (op === 'stop') { zero(); return hold(200, 0, 0); }
      if (op === 'distance') return hold(260, 0, 0).then(function () { return self.distance; });
      if (op === 'set_speed') return Promise.resolve(null);  // a real robot keeps to the slowest gear
      if (op === 'look') { p = part(function (q) { return q.type === 'servo' && (q.axis === 'x' || /pan|yaw|neck/.test(q.id)); }); if (p) send({ t: 'set', id: p.id, v: n, s: ++seq }); return hold(700, 0, 0); }
      if (op === 'lights') { p = part(function (q) { return q.type === 'toggle'; }); if (p) send({ t: 'set', id: p.id, v: !!args[0], s: ++seq }); return hold(100, 0, 0); }
      if (op === 'beep') { p = part(function (q) { return q.type === 'button'; }); if (p) { send({ t: 'press', id: p.id, down: true }); return hold(300, 0, 0).then(function () { send({ t: 'press', id: p.id, down: false }); }); } return Promise.resolve(null); }
      if (op === 'say') { p = part(function (q) { return q.type === 'say'; }); if (p) send({ t: 'say', id: p.id, text: String(args[0]) }); return hold(800, 0, 0); }
      if (op === 'snapshot') return hold(500, 0, 0).then(function () { if (opts.onSnapshot) opts.onSnapshot(); });
      return Promise.resolve(null);
    };
    self.halt = function (why) { clearInterval(timer); timer = 0; wake = null; if (why === 'done') zero(); else { send({ t: 'stop' }); zero(); } };
    self.rearm = function () { stopped = null; };
    return self;
  };

  /* ================================================================ the block view */
  var BLOCKS = [
    { id: 'forward', group: 'Move', text: 'Go forward', unit: 'cm', make: 'forward(50)' },
    { id: 'back', group: 'Move', text: 'Go back', unit: 'cm', make: 'back(20)' },
    { id: 'left', group: 'Move', text: 'Turn left', unit: '°', make: 'left(90)' },
    { id: 'right', group: 'Move', text: 'Turn right', unit: '°', make: 'right(90)' },
    { id: 'wait', group: 'Move', text: 'Wait', unit: 's', make: 'wait(1)' },
    { id: 'stop', group: 'Move', text: 'Stop', make: 'stop()' },
    { id: 'set_speed', group: 'Move', text: 'Set speed to', unit: '(1 to 3)', make: 'set_speed(1)' },
    { id: 'look', group: 'Show', text: 'Look to', unit: '° (minus is left)', make: 'look(30)' },
    { id: 'snapshot', group: 'Show', text: 'Take a picture', make: 'snapshot()' },
    { id: 'lights', group: 'Show', text: 'Lights', unit: 'True or False', make: 'lights(True)' },
    { id: 'beep', group: 'Show', text: 'Beep', make: 'beep()' },
    { id: 'say', group: 'Show', text: 'Say', make: 'say("Hello")' },
    { id: 'print', group: 'Show', text: 'Write down', make: 'print(distance())' },
    { id: 'for', group: 'Decide', text: 'Repeat', make: 'for i in range(4):\n    forward(40)' },
    { id: 'while', group: 'Decide', text: 'While', make: 'while distance() > 40:\n    forward(10)' },
    { id: 'if', group: 'Decide', text: 'If', make: 'if distance() < 40:\n    right(90)' },
    { id: 'ifelse', group: 'Decide', text: 'If, else', make: 'if distance() > 40:\n    forward(20)\nelse:\n    right(90)' },
    { id: 'set', group: 'Decide', text: 'Set a value', make: 'size = 40' }
  ];
  function h(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  /* RP.blockEditor(host, {onChange(text)}) -> {setText(text), setLine(n), flush()} */
  RP.blockEditor = function (host, opts) {
    var tree = [], sel = null, focus = null;
    host.innerHTML = '';
    host.classList.add('rpn-blocks');
    var list = h('ol', 'rpn-blk-list'), pal = h('div', 'rpn-pal'), hint = h('p', 'rpn-blk-hint', 'A new block lands under the one you touched last, or inside it when it holds others.');
    ['Move', 'Show', 'Decide'].forEach(function (g) {
      var box = h('div', 'rpn-pal-row'); box.setAttribute('role', 'group'); box.setAttribute('aria-label', g); box.appendChild(h('span', 'rpn-pal-name', g));
      BLOCKS.filter(function (b) { return b.group === g; }).forEach(function (b) {
        var x = h('button', 'rpn-pal-b', b.text); x.type = 'button'; x.setAttribute('aria-label', 'Add block: ' + b.text); x.onclick = function () { add(b); }; box.appendChild(x);
      });
      pal.appendChild(box);
    });
    host.appendChild(pal); host.appendChild(hint); host.appendChild(list);
    function spots(b, out, parent) {  // every place a statement can stand, in reading order
      b.forEach(function (s, i) { out.push({ list: b, i: i, s: s, parent: parent }); kids(s).forEach(function (k) { spots(k, out, s); }); });
      return out;
    }
    function kids(s) { return [s.body].concat((s.more || []).map(function (m) { return m.body; }), [s.other]).filter(Boolean); }
    function where(s) { return spots(tree, [], null).filter(function (p) { return p.s === s; })[0]; }
    function emit() { var t = RP.lang.print(tree); if (opts.onChange) opts.onChange(t); return t; }
    function add(b) {
      var fresh = RP.lang.parse(b.make)[0], at = sel && where(sel);
      if (!at) tree.push(fresh); else if (at.s.body) at.s.body.push(fresh); else at.list.splice(at.i + 1, 0, fresh);
      if (at && at.s.body) at.s.body = at.s.body.filter(function (s) { return s.k !== 'pass'; });
      sel = fresh; focus = 'first'; emit(); draw();
    }
    function move(s, d) {
      var at = where(s), b = at.list, j = at.i + d;
      b.splice(at.i, 1);
      while (b[d < 0 ? j : j - 1] && ['gap'].indexOf(b[d < 0 ? j : j - 1].k) >= 0) j += d;
      var next = d < 0 ? b[j] : b[at.i];
      if (next && next.body) { var ks = kids(next), k = d < 0 ? ks[ks.length - 1] : ks[0]; if (d < 0) k.push(s); else k.unshift(s); }
      else if ((d < 0 && at.i > 0) || (d > 0 && at.i < b.length)) b.splice(Math.max(0, j), 0, s);
      else if (at.parent) {  // out of the box it was in (or into the next part of an if)
        var ks2 = kids(at.parent), n = ks2.indexOf(b) + d;
        if (ks2[n]) { if (d < 0) ks2[n].push(s); else ks2[n].unshift(s); }
        else { var up = where(at.parent); up.list.splice(up.i + (d > 0 ? 1 : 0), 0, s); }
      } else b.splice(at.i, 0, s);
      sel = s; focus = d < 0 ? 'up' : 'down'; emit(); draw();
    }
    function drop(s) { var at = where(s), n = at.list[at.i + 1] || at.list[at.i - 1] || at.parent; at.list.splice(at.i, 1); sel = n || null; focus = 'del'; emit(); draw(); }
    function field(s, value, label, wide, set) {
      var i = h('input', 'rpn-blk-in' + (wide ? ' wide' : '')); i.value = value; i.setAttribute('aria-label', label); i.autocomplete = 'off'; i.spellcheck = false; i.size = Math.max(3, Math.min(wide ? 24 : 7, value.length + 1));
      i.oninput = function () {
        i.size = Math.max(3, Math.min(wide ? 24 : 7, i.value.length + 1));
        var bad = null; try { RP.lang.expr(i.value.trim(), 0); } catch (e) { bad = e.text; }
        i.classList.toggle('bad', !!bad); i.title = bad || ''; if (bad) i.setAttribute('aria-invalid', 'true'); else i.removeAttribute('aria-invalid');
        if (!bad) { set(i.value.trim()); emit(); }
      };
      return i;
    }
    function block(s) {
      if (s.k === 'gap') return null;
      var li = h('li', 'rpn-blk rpn-k-' + (s.body ? 'box' : s.k === 'call' ? ({ forward: 'move', back: 'move', left: 'move', right: 'move', stop: 'move', wait: 'move', set_speed: 'move' }[s.name] || 'show') : 'other'));
      li.__s = s; s.__li = li; if (s === sel) li.classList.add('sel');
      var row = h('div', 'rpn-blk-row'), info = BLOCKS.filter(function (b) { return b.id === (s.k === 'call' ? s.name : s.k); })[0], name = info ? info.text : s.k === 'call' ? s.name : s.k === 'def' ? 'New word' : s.k === 'note' ? 'Note' : s.k === 'return' ? 'Give back' : s.k === 'expr' ? 'Value' : { 'break': 'Leave the loop', 'continue': 'Next round', pass: 'Do nothing' }[s.k];
      row.appendChild(h('span', 'rpn-blk-name', name));
      if (s.k === 'call') { s.srcs.forEach(function (v, i) { row.appendChild(field(s, v, name + (info && info.unit ? ', ' + info.unit : ''), /say|print/.test(s.name), function (x) { s.srcs[i] = x; })); }); if (info && info.unit) row.appendChild(h('span', 'rpn-blk-unit', info.unit)); }
      else if (s.k === 'for') { row.appendChild(field(s, s.srcs.join(', '), 'How many times', false, function (x) { s.srcs = x.split(',').map(function (y) { return y.trim(); }); })); row.appendChild(h('span', 'rpn-blk-unit', 'times (' + s.name + ' counts)')); }
      else if (s.k === 'if' || s.k === 'while') row.appendChild(field(s, s.src, name + ', the condition', true, function (x) { s.src = x; }));
      else if (s.k === 'set') { row.appendChild(h('span', 'rpn-blk-unit', s.name + ' ' + s.op)); row.appendChild(field(s, s.src, s.name + ' becomes', true, function (x) { s.src = x; })); }
      else if (s.k === 'def') row.appendChild(h('span', 'rpn-blk-unit', s.name + '(' + s.params.join(', ') + ')'));
      else if (s.k === 'note' || s.k === 'expr') row.appendChild(h('span', 'rpn-blk-unit', s.src.replace(/^#\s*/, '')));
      else if (s.k === 'return' && s.src) row.appendChild(field(s, s.src, 'Value to give back', true, function (x) { s.src = x; }));
      var tools = h('span', 'rpn-blk-tools');
      [['up', '↑', 'Move up', function () { move(s, -1); }], ['down', '↓', 'Move down', function () { move(s, 1); }], ['del', '×', 'Remove', function () { drop(s); }]].forEach(function (t) {
        var b = h('button', 'rpn-blk-t', t[1]); b.type = 'button'; b.dataset.t = t[0]; b.setAttribute('aria-label', t[2] + ': ' + name); b.title = t[2]; b.onclick = function (e) { e.stopPropagation(); t[3](); }; tools.appendChild(b);
      });
      row.appendChild(tools); li.appendChild(row);
      function inner(b, label) { if (label) li.appendChild(h('div', 'rpn-blk-else', label)); var o = h('ol', 'rpn-blk-in-list'); b.forEach(function (x) { var c = block(x); if (c) o.appendChild(c); }); if (!o.children.length) o.appendChild(h('li', 'rpn-blk-none', 'Nothing in here yet')); li.appendChild(o); }
      if (s.body) inner(s.body);
      (s.more || []).forEach(function (m) { inner(m.body, 'else if ' + m.src); });
      if (s.other) inner(s.other, 'else');
      return li;
    }
    list.addEventListener('focusin', pick); list.addEventListener('click', pick);
    function pick(e) { var li = e.target.closest('.rpn-blk'); if (!li || li.__s === sel) return; sel = li.__s; list.querySelectorAll('.rpn-blk.sel').forEach(function (x) { x.classList.remove('sel'); }); li.classList.add('sel'); }
    function draw() {
      list.innerHTML = '';
      tree.forEach(function (s) { var b = block(s); if (b) list.appendChild(b); });
      if (!list.children.length) list.appendChild(h('li', 'rpn-blk-none', 'Empty. Choose a block above.'));
      if (focus && sel && sel.__li) { var t = focus === 'first' ? sel.__li.querySelector('input,button') : sel.__li.querySelector('[data-t=' + focus + ']'); if (t) t.focus(); }
      focus = null;
    }
    return {
      setText: function (text) { var r = RP.readProgram(text); host.classList.toggle('off', !r.ok); if (r.ok) { tree = r.tree; sel = null; draw(); } return r; },
      setLine: function (n) { list.querySelectorAll('.rpn-blk.now').forEach(function (x) { x.classList.remove('now'); }); if (n) spots(tree, [], null).forEach(function (p) { if (p.s.line === n && p.s.__li) p.s.__li.classList.add('now'); }); },
      lock: function (on) { host.classList.toggle('busy', !!on); host.querySelectorAll('button,input').forEach(function (b) { b.disabled = !!on; }); }
    };
  };
})();
