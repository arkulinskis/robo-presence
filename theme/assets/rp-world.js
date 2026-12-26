/* rp-world.js (New Dawn, 2026-12-26): the small, exact robot world of the Code and Course pages.
     RP.World.step     one thirtieth of a second of driving. The SAME sums as server_code/Course.py step(): the server drives
                       every course run again, so change both together (tools/testing/test_world.py compares them).
     RP.VWorld         one robot in one arena: input, distance sensor, bumps, the steering it recorded
     RP.ARENAS         the practice floors
     RP.worldMap       a flat drawing of the world, for browsers without WebGL and for the printed floor plan
   Metres; x to the right, y up on the plan; heading 0 looks along x and grows to the left. turn +1 = left. */
(function () {
  'use strict';
  var RP = window.RP;
  var DT = 1 / 30, VMAX = 0.35, WMAX = 2.2, ACC = 1.0, WACC = 9.0, RADIUS = 0.1;
  function r6(v) { return Math.floor(v * 1e6 + 0.5) / 1e6; }
  function toward(v, target, step) { return v < target ? Math.min(target, v + step) : Math.max(target, v - step); }

  /* s = [x, y, heading, speed, turning speed, touching, bumps] */
  function step(s, turn, fwd, walls) {
    s[3] = toward(s[3], fwd * VMAX, ACC * DT);
    s[4] = toward(s[4], turn * WMAX, WACC * DT);
    s[2] = r6(s[2] + s[4] * DT);
    var x = s[0] + Math.cos(s[2]) * s[3] * DT, y = s[1] + Math.sin(s[2]) * s[3] * DT, hit = false;
    for (var k = 0; k < 2; k++) {
      for (var i = 0; i < walls.length; i++) {
        var w = walls[i];
        var px = Math.min(Math.max(x, w[0]), w[2]), py = Math.min(Math.max(y, w[1]), w[3]);
        var dx = x - px, dy = y - py, d2 = dx * dx + dy * dy;
        if (d2 < RADIUS * RADIUS) {
          var d = Math.sqrt(d2);
          if (d < 1e-6) { x = s[0]; y = s[1]; } else { x = px + dx / d * RADIUS; y = py + dy / d * RADIUS; }
          hit = true;
        }
      }
    }
    s[0] = r6(x); s[1] = r6(y);
    if (hit) {
      if (s[5] <= 0 && Math.abs(s[3]) > 0.05) s[6] += 1;
      s[5] = 15;
      s[3] = s[3] * 0.8;
    } else s[5] -= 1;
    return s;
  }
  /* metres to the nearest wall from (x, y) along `a`; walls run along an axis, x1 <= x2 and y1 <= y2 */
  function ray(x, y, a, walls) {
    var c = Math.cos(a), n = Math.sin(a), best = 9;
    walls.forEach(function (w) {
      var t, p;
      if (w[0] === w[2]) { if (Math.abs(c) < 1e-9) return; t = (w[0] - x) / c; p = y + n * t; if (t > 0 && p >= w[1] && p <= w[3]) best = Math.min(best, t); }
      else { if (Math.abs(n) < 1e-9) return; t = (w[1] - y) / n; p = x + c * t; if (t > 0 && p >= w[0] && p <= w[2]) best = Math.min(best, t); }
    });
    return best;
  }
  RP.World = { step: step, ray: ray, DT: DT, VMAX: VMAX, WMAX: WMAX, ACC: ACC, WACC: WACC, RADIUS: RADIUS };

  function boxWalls(b) { return [[b[0], b[1], b[2], b[1]], [b[0], b[3], b[2], b[3]], [b[0], b[1], b[0], b[3]], [b[2], b[1], b[2], b[3]]]; }
  function room(w, h) { return [[0, 0, w, 0], [w, 0, w, h], [0, h, w, h], [0, 0, 0, h]]; }
  /* arena: {w, h, walls, start: [x, y, heading], goal: [x, y, r] or none, boxes: [[x1, y1, x2, y2, height]], marks} */
  function arena(w, h, start, boxes) {
    var walls = room(w, h);
    (boxes || []).forEach(function (b) { walls = walls.concat(boxWalls(b)); });
    return { w: w, h: h, walls: walls, start: start, boxes: boxes || [] };
  }
  RP.ARENAS = {
    floor: arena(3.0, 2.4, [0.6, 0.6, 0], [[1.95, 1.5, 2.35, 1.9, 0.3], [0.45, 1.75, 0.8, 1.95, 0.2]]),
    empty: arena(3.0, 2.4, [1.0, 0.7, 0], []),
    bench: arena(1.9, 0.95, [0.95, 0.42, 0], [])
  };

  function VWorld(a) { this.reset(a); }
  VWorld.prototype.reset = function (a) {
    if (a) this.a = a;
    var p = this.a.start;
    this.s = [p[0], p[1], p[2], 0, 0, 0, 0];
    this.pan = 0; this.panTo = 0; this.lights = false; this.steps = 0; this.trail = [[p[0], p[1]]]; this.log = []; this.goalAt = 0;
    this.turn = 0; this.fwd = 0;
    return this;
  };
  /* -1..1, kept in twentieths so the recorded steering is exact */
  VWorld.prototype.input = function (turn, fwd) {
    this.turn = Math.round(Math.max(-1, Math.min(1, turn)) * 20); this.fwd = Math.round(Math.max(-1, Math.min(1, fwd)) * 20);
  };
  VWorld.prototype.tick = function () {
    var last = this.log[this.log.length - 1], t = this.turn, f = this.fwd, bumps = this.s[6];
    if (last && last[1] === t && last[2] === f) last[0]++; else this.log.push([1, t, f]);
    step(this.s, t / 20, f / 20, this.a.walls);
    this.steps++;
    this.pan += Math.max(-6, Math.min(6, this.panTo - this.pan));
    if (this.steps % 5 === 0) { this.trail.push([this.s[0], this.s[1]]); if (this.trail.length > 1500) this.trail.shift(); }
    var g = this.a.goal;
    if (g && !this.goalAt && (this.s[0] - g[0]) * (this.s[0] - g[0]) + (this.s[1] - g[1]) * (this.s[1] - g[1]) < g[2] * g[2]) this.goalAt = this.steps;
    return this.s[6] > bumps;
  };
  VWorld.prototype.distance = function () {
    var s = this.s, a = this.a.walls, d = Math.min(ray(s[0], s[1], s[2] - 0.15, a), ray(s[0], s[1], s[2], a), ray(s[0], s[1], s[2] + 0.15, a));
    return Math.round(Math.max(2, Math.min(200, (d - RADIUS) * 100)));
  };
  VWorld.prototype.ms = function () { return Math.round((this.goalAt || this.steps) * DT * 1000) + this.s[6] * 2000; };
  RP.VWorld = VWorld;
  RP.time = function (ms) { var s = ms / 1000, m = Math.floor(s / 60), r = (s - m * 60).toFixed(2); return m ? m + ':' + (r.length < 5 ? '0' + r : r) : r + ' s'; };

  /* ---------------------------------------------------------------- flat drawing */
  RP.worldMap = function (canvas, world, opts) {
    opts = opts || {};
    var g = canvas.getContext('2d'), a = world.a, W = canvas.width, H = canvas.height, pad = opts.pad == null ? 14 : opts.pad;
    var k = Math.min((W - 2 * pad) / a.w, (H - 2 * pad) / a.h), ox = (W - a.w * k) / 2, oy = (H + a.h * k) / 2;
    var X = function (x) { return ox + x * k; }, Y = function (y) { return oy - y * k; };
    var css = getComputedStyle(canvas), ink = css.color || '#222', acc = css.getPropertyValue('--c-brand').trim() || '#c4521a';
    g.clearRect(0, 0, W, H);
    g.strokeStyle = ink; g.globalAlpha = 0.18; g.lineWidth = 1;
    for (var x = 0.6; x < a.w - 0.01; x += 0.6) { g.beginPath(); g.moveTo(X(x), Y(0)); g.lineTo(X(x), Y(a.h)); g.stroke(); }
    for (var y = 0.6; y < a.h - 0.01; y += 0.6) { g.beginPath(); g.moveTo(X(0), Y(y)); g.lineTo(X(a.w), Y(y)); g.stroke(); }
    g.globalAlpha = 1;
    if (a.goal) { g.fillStyle = acc; g.globalAlpha = 0.35; g.beginPath(); g.arc(X(a.goal[0]), Y(a.goal[1]), a.goal[2] * k, 0, 7); g.fill(); g.globalAlpha = 1; }
    g.lineCap = 'round'; g.lineWidth = Math.max(3, k * 0.025);
    a.walls.forEach(function (w) { g.beginPath(); g.moveTo(X(w[0]), Y(w[1])); g.lineTo(X(w[2]), Y(w[3])); g.stroke(); });
    g.strokeStyle = acc; g.lineWidth = 2; g.beginPath();
    world.trail.forEach(function (p, i) { if (i) g.lineTo(X(p[0]), Y(p[1])); else g.moveTo(X(p[0]), Y(p[1])); });
    g.stroke();
    if (opts.robot !== false) {
      var s = world.s;
      g.save(); g.translate(X(s[0]), Y(s[1])); g.rotate(-s[2]);
      g.fillStyle = acc; g.fillRect(-0.09 * k, -0.065 * k, 0.18 * k, 0.13 * k);
      g.fillStyle = ink; g.fillRect(-0.05 * k, -0.095 * k, 0.1 * k, 0.03 * k); g.fillRect(-0.05 * k, 0.065 * k, 0.1 * k, 0.03 * k);
      g.beginPath(); g.arc(0.06 * k, 0, 0.025 * k, 0, 7); g.fill(); g.restore();
    }
  };
  /* the printable plan: an SVG with sizes in metres */
  RP.floorPlan = function (m, title) {
    var k = 200, p = 46, W = m.w * k + 2 * p, H = m.h * k + 2 * p + 26, X = function (x) { return p + x * k; }, Y = function (y) { return p + (m.h - y) * k; }, o = [];
    o.push('<svg class="rpn-plan" viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="Floor plan, ' + m.w.toFixed(1) + ' by ' + m.h.toFixed(1) + ' metres">');
    for (var x = 0; x <= m.w + 0.01; x += 0.6) o.push('<line x1="' + X(x) + '" y1="' + Y(0) + '" x2="' + X(x) + '" y2="' + Y(m.h) + '" class="g"/><text x="' + X(x) + '" y="' + (Y(0) + 20) + '" text-anchor="middle">' + x.toFixed(1) + '</text>');
    for (var y = 0; y <= m.h + 0.01; y += 0.6) o.push('<line x1="' + X(0) + '" y1="' + Y(y) + '" x2="' + X(m.w) + '" y2="' + Y(y) + '" class="g"/><text x="' + (X(0) - 9) + '" y="' + (Y(y) + 5) + '" text-anchor="end">' + y.toFixed(1) + '</text>');
    m.walls.forEach(function (w) { o.push('<line x1="' + X(w[0]) + '" y1="' + Y(w[1]) + '" x2="' + X(w[2]) + '" y2="' + Y(w[3]) + '" class="w"/>'); });
    o.push('<circle cx="' + X(m.goal[0]) + '" cy="' + Y(m.goal[1]) + '" r="' + m.goal[2] * k + '" class="f"/><text class="b" x="' + X(m.goal[0]) + '" y="' + (Y(m.goal[1]) + 6) + '" text-anchor="middle">Finish</text>');
    o.push('<text class="b" x="' + X(m.start[0]) + '" y="' + (Y(m.start[1]) + 6) + '" text-anchor="middle">Start ' + (m.start[2] ? '↑' : '→') + '</text>');
    o.push('<text x="' + p + '" y="' + (H - 4) + '">' + String(title || '').replace(/[<&]/g, '') + ' · all sizes in metres, squares of 60 cm, walls 10 cm high or tape</text></svg>');
    return o.join('');
  };
})();
