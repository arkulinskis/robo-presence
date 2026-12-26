/* rp-nd.js (New Dawn, 2026-12-26): the 3D of Add a Robot, on nd-stage.js.
     RP.bench(host)            the landing's workbench: drag parts onto the reference robot, press Drive, look through its camera
     RP.worldView(host, w)     the practice floor and the weekly course (RP.VWorld) for the Code and Course pages
     RP.robotView(host, o)     the robot page: the owner's real parts on the same model
     RP.drawing(kind)          the fault finder's small drawings (SVG)
   One metre is ten units. The robot looks along +x; the plan's y points away from the viewer (three.js -z). */
(function () {
  'use strict';
  var RP = window.RP, U = 10;
  var h = function (tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };

  /* ================================================================ small builders */
  function kit(T) {
    var cache = {};
    var K = {
      mat: function (color, o) { var k = color + JSON.stringify(o || {}); return cache[k] || (cache[k] = new T.MeshStandardMaterial(Object.assign({ color: color, roughness: 0.62, metalness: 0.05 }, o || {}))); },
      add: function (g, geo, m, x, y, z, rx, ry, rz) { var o = new T.Mesh(geo, m); o.position.set(x || 0, y || 0, z || 0); if (rx || ry || rz) o.rotation.set(rx || 0, ry || 0, rz || 0); o.castShadow = o.receiveShadow = true; g.add(o); return o; },
      box: function (g, w, hh, d, m, x, y, z, rx, ry, rz) { return K.add(g, new T.BoxGeometry(w, hh, d), m, x, y, z, rx, ry, rz); },
      cyl: function (g, r, len, m, x, y, z, rx, ry, rz, r2, seg) { return K.add(g, new T.CylinderGeometry(r2 == null ? r : r2, r, len, seg || 28), m, x, y, z, rx, ry, rz); },
      plate: function (g, w, d, t, cut, m, y, holes) {  // a cut sheet with angled corners, lying flat
        var s = new T.Shape(), a = w / 2, b = d / 2;
        s.moveTo(-a + cut, -b); s.lineTo(a - cut, -b); s.lineTo(a, -b + cut); s.lineTo(a, b - cut); s.lineTo(a - cut, b); s.lineTo(-a + cut, b); s.lineTo(-a, b - cut); s.lineTo(-a, -b + cut); s.closePath();
        (holes || []).forEach(function (q) { var p = new T.Path(); if (q[3]) { var hw = q[2] / 2, r = q[3] / 2; p.moveTo(q[0] - hw, q[1] - r); p.lineTo(q[0] + hw, q[1] - r); p.absarc(q[0] + hw, q[1], r, -Math.PI / 2, Math.PI / 2, false); p.lineTo(q[0] - hw, q[1] + r); p.absarc(q[0] - hw, q[1], r, Math.PI / 2, Math.PI * 1.5, false); } else p.absarc(q[0], q[1], q[2], 0, Math.PI * 2, true); s.holes.push(p); });
        return K.add(g, new T.ExtrudeGeometry(s, { depth: t, bevelEnabled: true, bevelThickness: 0.012, bevelSize: 0.012, bevelSegments: 2, curveSegments: 14 }), m, 0, y, 0, -Math.PI / 2);
      },
      wire: function (g, pts, color, r) { return K.add(g, new T.TubeGeometry(new T.CatmullRomCurve3(pts.map(function (p) { return new T.Vector3(p[0], p[1], p[2]); })), 26, r || 0.018, 7), K.mat(color, { roughness: 0.5 })); },
      paint: function (w, hh, draw, repeat) {
        var c = document.createElement('canvas'); c.width = w; c.height = hh; draw(c.getContext('2d'), w, hh);
        var t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; t.anisotropy = 4; if (repeat) { t.wrapS = t.wrapT = T.RepeatWrapping; t.repeat.set(repeat[0], repeat[1]); } return t;
      }
    };
    return K;
  }
  function lights(T, scene, R, o) {
    o = o || {};
    R.shadowMap.enabled = true; R.shadowMap.type = T.PCFSoftShadowMap; R.toneMapping = T.ACESFilmicToneMapping; R.toneMappingExposure = o.exposure || 1.12;
    scene.add(new T.HemisphereLight(0xfff4df, 0x5b5340, o.sky || 1.5));
    var sun = new T.DirectionalLight(0xfff0d2, o.sun || 3.1); sun.position.set.apply(sun.position, o.from || [-6, 13, 8]); sun.castShadow = true;
    sun.shadow.mapSize.set(o.small ? 1024 : 2048, o.small ? 1024 : 2048); var s = o.span || 13;
    Object.assign(sun.shadow.camera, { left: -s, right: s, top: s, bottom: -s, near: 1, far: 45 }); sun.shadow.bias = -0.0006; sun.shadow.normalBias = 0.02; sun.shadow.radius = 4;
    scene.add(sun); if (o.at) { sun.target.position.set.apply(sun.target.position, o.at); scene.add(sun.target); }
    var fill = new T.DirectionalLight(0xbfd2e6, 0.7); fill.position.set(8, 6, -6); scene.add(fill);
  }

  /* ================================================================ the reference robot */
  /* o: {color, wheels, head (pan and tilt), camera, sonar, arm, horn, light, driver, board: 'pi'|'pi_arduino'|'browser', speaker, extra: n}.
     Everything but the frame can be missing: each part is a group of its own in r.parts. */
  function buildRobot(T, K, o) {
    var root = new T.Group(), col = K.mat(o.color || '#e2611e', { roughness: 0.42 }), dark = K.mat('#22241e', { roughness: 0.75 }), steel = K.mat('#b7bcbd', { roughness: 0.32, metalness: 0.85 }), brass = K.mat('#c9a24a', { roughness: 0.35, metalness: 0.8 }), black = K.mat('#15160f', { roughness: 0.5 });
    var parts = {}, r = { root: root, parts: parts, spin: [0, 0], wheels: [], paint: col };
    function part(name) { var g = new T.Group(); g.userData.part = name; parts[name] = g; root.add(g); return g; }
    // the frame: two cut plates on brass standoffs
    var f = part('frame');
    K.plate(f, 1.9, 1.02, 0.05, 0.16, col, 0.42, [[0.62, 0.3, 0.22, 0.07], [0.62, -0.3, 0.22, 0.07], [-0.1, 0, 0.5, 0.09]]);
    K.plate(f, 1.35, 0.94, 0.05, 0.14, col, 0.98, [[0.42, 0.3, 0.16, 0.06], [0.42, -0.3, 0.16, 0.06]]).position.x = -0.12;
    [[-0.62, 0.36], [-0.62, -0.36], [0.4, 0.36], [0.4, -0.36]].forEach(function (p) { K.cyl(f, 0.035, 0.52, brass, p[0], 0.73, p[1], 0, 0, 0, null, 6); K.cyl(f, 0.06, 0.03, steel, p[0], 1.05, p[1], 0, 0, 0, null, 6); });
    // AA cells in their holder, between the plates
    K.box(f, 0.62, 0.05, 0.86, black, -0.3, 0.5, 0);
    for (var i = 0; i < 6; i++) { var cell = K.cyl(f, 0.068, 0.5, K.mat(i % 2 ? '#3c5b36' : '#466a3f', { roughness: 0.35 }), -0.3, 0.6, -0.36 + i * 0.144, 0, 0, Math.PI / 2); cell.scale.y = 1; K.cyl(f, 0.03, 0.03, steel, i % 2 ? -0.035 : -0.565, 0.6, -0.36 + i * 0.144, 0, 0, Math.PI / 2); }
    // motor driver board
    var drv = part('driver'); K.box(drv, 0.3, 0.03, 0.36, K.mat('#7c1f2b', { roughness: 0.45 }), 0.32, 0.53, 0); K.box(drv, 0.12, 0.05, 0.12, black, 0.32, 0.56, 0); K.box(drv, 0.05, 0.06, 0.34, K.mat('#cfc8b2'), 0.2, 0.56, 0);
    K.wire(drv, [[0.22, 0.58, 0.12], [0.1, 0.72, 0.42], [0.06, 0.5, 0.5]], '#c23b22'); K.wire(drv, [[0.22, 0.58, -0.12], [0.1, 0.72, -0.42], [0.06, 0.5, -0.5]], '#2d5fa0');
    // the switch: the real emergency stop
    var sw = part('switch'); K.box(sw, 0.3, 0.16, 0.32, K.mat('#e9b42c', { roughness: 0.5 }), -0.62, 1.12, 0.2); r.rocker = K.box(sw, 0.16, 0.07, 0.2, K.mat('#c8261a', { roughness: 0.35 }), -0.62, 1.21, 0.2, 0, 0, 0.14);
    K.wire(sw, [[-0.75, 1.1, 0.2], [-0.86, 0.95, 0.24], [-0.7, 0.66, 0.2]], '#c23b22', 0.022);
    // the computer
    var b = part('board');
    if (o.board === 'browser') {
      K.box(b, 0.09, 1.02, 0.54, black, -0.28, 1.56, -0.05, 0, 0, 0.16); K.box(b, 0.02, 0.92, 0.48, K.mat('#5c86a8', { roughness: 0.2, emissive: '#1c3448' }), -0.225, 1.57, -0.05, 0, 0, 0.16); K.box(b, 0.3, 0.1, 0.62, dark, -0.24, 1.08, -0.05);
    } else {
      K.box(b, 0.85, 0.035, 0.56, K.mat('#2f7a46', { roughness: 0.5 }), -0.1, 1.08, -0.14); K.box(b, 0.17, 0.05, 0.17, K.mat('#8d9294', { metalness: 0.7, roughness: 0.35 }), -0.02, 1.12, -0.12);
      K.box(b, 0.62, 0.09, 0.07, black, -0.16, 1.14, -0.37); for (var q = 0; q < 14; q++) K.box(b, 0.012, 0.06, 0.012, brass, -0.44 + q * 0.043, 1.2, -0.37);
      [-0.33, -0.12, 0.05].forEach(function (z, n) { K.box(b, 0.22, n ? 0.17 : 0.14, n ? 0.15 : 0.17, steel, -0.5, 1.18, z); });
      K.wire(b, [[-0.1, 1.2, -0.37], [0.1, 1.42, -0.3], [0.34, 1.1, -0.2], [0.32, 0.6, -0.1]], '#d9a520'); K.wire(b, [[-0.02, 1.2, -0.37], [0.2, 1.36, -0.34], [0.42, 1.0, -0.26], [0.34, 0.6, -0.14]], '#3b7f4d');
    }
    // wheels with their motors, and a ball caster
    var w = part('wheels');
    [1, -1].forEach(function (side) {
      K.box(w, 0.62, 0.22, 0.18, K.mat('#e5c22f', { roughness: 0.5 }), 0.2, 0.32, side * 0.4); K.cyl(w, 0.1, 0.24, steel, -0.17, 0.32, side * 0.4, 0, 0, Math.PI / 2);
      var g = new T.Group(); g.position.set(0.32, 0.34, side * 0.62); w.add(g);
      var tyre = K.add(g, new T.TorusGeometry(0.27, 0.085, 14, 40), K.mat('#1c1d18', { roughness: 0.92 })); tyre.scale.z = 1.25;
      K.cyl(g, 0.235, 0.1, col, 0, 0, 0, Math.PI / 2); K.cyl(g, 0.07, 0.16, steel, 0, 0, 0, Math.PI / 2, 0, 0, null, 18);
      for (var n = 0; n < 5; n++) { var a = n / 5 * Math.PI * 2; K.cyl(g, 0.055, 0.115, dark, Math.cos(a) * 0.15, Math.sin(a) * 0.15, 0, Math.PI / 2, 0, 0, null, 14); }
      for (n = 0; n < 22; n++) { a = n / 22 * Math.PI * 2; K.box(g, 0.035, 0.035, 0.18, K.mat('#0f100c', { roughness: 0.95 }), Math.cos(a) * 0.35, Math.sin(a) * 0.35, 0, 0, 0, a); }
      r.wheels.push(g);
    });
    K.cyl(w, 0.1, 0.18, dark, -0.68, 0.33, 0); K.add(w, new T.SphereGeometry(0.11, 22, 16), steel, -0.68, 0.12, 0);
    // camera head: a mast, two servos, one round lens
    var hd = part('head'), blue = K.mat('#2f63a8', { roughness: 0.4 });
    K.box(hd, 0.34, 0.24, 0.26, blue, 0.36, 1.17, 0); K.cyl(hd, 0.07, 0.07, K.mat('#efe9d8'), 0.42, 1.31, 0);
    r.pan = new T.Group(); r.pan.position.set(0.42, 1.34, 0); hd.add(r.pan); K.box(r.pan, 0.3, 0.04, 0.34, dark, 0, 0.02, 0); K.box(r.pan, 0.05, 0.36, 0.05, dark, 0, 0.18, 0.17); K.box(r.pan, 0.05, 0.36, 0.05, dark, 0, 0.18, -0.17); K.box(r.pan, 0.2, 0.2, 0.12, blue, -0.06, 0.24, -0.25);
    r.tilt = new T.Group(); r.tilt.position.set(0, 0.32, 0); r.pan.add(r.tilt);
    K.box(r.tilt, 0.1, 0.36, 0.36, K.mat('#efe9d8', { roughness: 0.5 }), 0.03, 0.03, 0); K.cyl(r.tilt, 0.13, 0.12, dark, 0.13, 0.03, 0, 0, 0, Math.PI / 2, null, 32); K.cyl(r.tilt, 0.095, 0.03, steel, 0.2, 0.03, 0, 0, 0, Math.PI / 2); K.add(r.tilt, new T.SphereGeometry(0.075, 24, 16, 0, Math.PI * 2, 0, Math.PI / 2), K.mat('#0c1a26', { roughness: 0.08, metalness: 0.3 }), 0.205, 0.03, 0, 0, 0, -Math.PI / 2);
    r.led = K.add(r.tilt, new T.SphereGeometry(0.018, 10, 8), K.mat('#d8321f', { emissive: '#ff2a12', emissiveIntensity: 1.4 }), 0.085, 0.16, 0.13);
    r.eye = new T.Object3D(); r.eye.position.set(0.24, 0.03, 0); r.tilt.add(r.eye);
    // distance sensor on the front edge
    var so = part('sonar'); K.box(so, 0.03, 0.24, 0.5, K.mat('#2a62a8', { roughness: 0.45 }), 0.95, 0.62, 0); [0.14, -0.14].forEach(function (z) { K.cyl(so, 0.09, 0.13, steel, 1.02, 0.63, z, 0, 0, Math.PI / 2); K.cyl(so, 0.07, 0.01, K.mat('#4b4f50', { roughness: 0.9 }), 1.09, 0.63, z, 0, 0, Math.PI / 2); });
    // an arm with a gripper
    var ar = part('arm'); K.box(ar, 0.24, 0.18, 0.22, blue, 0.72, 0.58, 0.36); r.arm = new T.Group(); r.arm.position.set(0.76, 0.66, 0.36); ar.add(r.arm);
    K.box(r.arm, 0.62, 0.07, 0.12, col, 0.26, 0.13, 0, 0, 0, 0.45); K.cyl(r.arm, 0.06, 0.18, steel, 0.52, 0.26, 0, Math.PI / 2); K.box(r.arm, 0.46, 0.06, 0.11, col, 0.72, 0.18, 0, 0, 0, -0.36);
    r.claw = [1, -1].map(function (s) { var c = new T.Group(); c.position.set(0.92, 0.1, s * 0.05); r.arm.add(c); K.box(c, 0.2, 0.05, 0.035, steel, 0.1, 0, s * 0.05, 0, -s * 0.35); K.box(c, 0.14, 0.05, 0.035, steel, 0.25, 0, s * 0.06, 0, s * 0.35); return c; });
    // a brass horn with a rubber bulb
    var ho = part('horn'), pts = []; for (i = 0; i <= 12; i++) { var t = i / 12; pts.push(new T.Vector2(0.03 + 0.13 * Math.pow(t, 3), t * 0.42)); }
    K.add(ho, new T.LatheGeometry(pts, 28), K.mat('#d3a53f', { roughness: 0.25, metalness: 0.85, side: T.DoubleSide }), 0.02, 1.2, 0.4, 0, 0, -Math.PI / 2); K.add(ho, new T.SphereGeometry(0.1, 20, 14), black, -0.05, 1.2, 0.4); K.box(ho, 0.05, 0.16, 0.05, steel, 0.08, 1.1, 0.4);
    // head light
    var li = part('light'); K.cyl(li, 0.1, 0.12, dark, 0.86, 0.84, -0.32, 0, 0, Math.PI / 2); r.lamp = K.cyl(li, 0.08, 0.02, K.mat('#f6efd2', { emissive: '#ffe29a', emissiveIntensity: 0.15 }), 0.93, 0.84, -0.32, 0, 0, Math.PI / 2); K.box(li, 0.05, 0.32, 0.05, dark, 0.8, 0.64, -0.32);
    var sp = part('speaker'); K.box(sp, 0.12, 0.28, 0.28, dark, -0.62, 1.18, -0.3); K.cyl(sp, 0.1, 0.02, K.mat('#5c5f55', { roughness: 0.9 }), -0.69, 1.18, -0.3, 0, 0, Math.PI / 2);
    var na = part('nano'); K.box(na, 0.36, 0.04, 0.16, K.mat('#1f6f8b', { roughness: 0.5 }), 0.62, 0.53, 0.05); K.box(na, 0.08, 0.05, 0.08, steel, 0.76, 0.56, 0.05);
    r.show = function (set) { Object.keys(parts).forEach(function (k) { if (['frame', 'switch', 'driver', 'board'].indexOf(k) < 0) parts[k].visible = !!set[k]; }); };
    r.show(o);
    r.turn = function (l, rr) { r.wheels[0].rotation.z -= rr; r.wheels[1].rotation.z -= l; };  // [0] is the right-hand side (+z)
    r.look = function (pan, tilt) { r.pan.rotation.y = -(pan || 0) * Math.PI / 180; r.tilt.rotation.z = (tilt || 0) * Math.PI / 180; };
    return r;
  }

  /* the robot's own camera, drawn into a picture that hangs in the corner of the main camera */
  function eyeCam(T, ctx, robot) {
    var W = 384, H = 288, rt = new T.WebGLRenderTarget(W, H, { samples: 4 }); rt.texture.colorSpace = T.SRGBColorSpace;
    var cam = new T.PerspectiveCamera(58, W / H, 0.05, 80), m = new T.Mesh(new T.PlaneGeometry(1, 1), new T.MeshBasicMaterial({ map: rt.texture, toneMapped: false, depthTest: false, depthWrite: false }));
    var frame = new T.Mesh(new T.PlaneGeometry(1, 1), new T.MeshBasicMaterial({ color: '#15160f', toneMapped: false, depthTest: false, depthWrite: false }));
    m.renderOrder = 1001; frame.renderOrder = 1000; m.material.transparent = frame.material.transparent = true; ctx.scene.add(ctx.camera); ctx.camera.add(frame); ctx.camera.add(m);
    var E = { on: true, camera: cam, box: null };
    E.place = function (w, hh, o) {  // size and corner in pixels
      o = o || {}; var pw = o.w || Math.max(118, Math.min(236, w * 0.27)), ph = pw * H / W, pad = o.pad == null ? 12 : o.pad, z = 0.5, vh = 2 * z * Math.tan(ctx.camera.fov * Math.PI / 360), k = vh / hh;
      var x = o.left ? pad + pw / 2 : w - pad - pw / 2, y = pad + ph / 2 + (o.top || 0);
      m.position.set((x - w / 2) * k, (hh / 2 - y) * k, -z); m.scale.set(pw * k, ph * k, 1); frame.position.copy(m.position); frame.scale.set((pw + 6) * k, (ph + 6) * k, 1); E.box = { w: pw, h: ph };
    };
    E.aim = function () { robot.root.updateMatrixWorld(true); var p = new T.Vector3(), d = new T.Vector3(1, 0, 0), q = new T.Quaternion(); robot.eye.getWorldPosition(p); robot.eye.getWorldQuaternion(q); d.applyQuaternion(q); cam.position.copy(p); cam.up.set(0, 1, 0); cam.lookAt(p.clone().add(d)); };
    E.draw = function () {
      m.visible = frame.visible = E.on; if (!E.on) return; m.visible = frame.visible = false; robot.parts.head.visible = false; E.aim();
      ctx.scene.background = E.sky || (E.sky = new T.Color('#a99a70')); ctx.renderer.setRenderTarget(rt); ctx.renderer.render(ctx.scene, cam); ctx.scene.background = null; ctx.renderer.setRenderTarget(null); robot.parts.head.visible = E.head !== false; m.visible = frame.visible = true;
    };
    E.shot = function () {  // what it sees now, as a JPEG
      var was = E.on; E.on = true; E.draw(); E.on = was; var px = new Uint8Array(W * H * 4); ctx.renderer.readRenderTargetPixels(rt, 0, 0, W, H, px);
      var c = document.createElement('canvas'); c.width = W; c.height = H; var g = c.getContext('2d'), im = g.createImageData(W, H);
      for (var y = 0; y < H; y++) im.data.set(px.subarray((H - 1 - y) * W * 4, (H - y) * W * 4), y * W * 4);
      g.putImageData(im, 0, 0); return c.toDataURL('image/jpeg', 0.85);
    };
    E.dispose = function () { rt.dispose(); };
    return E;
  }
  function wood(K, base, w, hh, rep) {
    return K.paint(w || 1024, hh || 512, function (g, W, H) {
      g.fillStyle = base; g.fillRect(0, 0, W, H); var r = 7, rnd = function () { r = (r * 16807) % 2147483647; return r / 2147483647; };
      for (var p = 0; p < 4; p++) { g.fillStyle = 'rgba(' + (p % 2 ? '60,34,12' : '255,226,178') + ',' + (0.05 + rnd() * 0.07) + ')'; g.fillRect(0, p * H / 4, W, H / 4); }
      for (var i = 0; i < 260; i++) { var y = rnd() * H; g.strokeStyle = 'rgba(' + (rnd() > 0.4 ? '72,42,16' : '240,205,150') + ',' + (0.04 + rnd() * 0.13) + ')'; g.lineWidth = 0.6 + rnd() * 2; g.beginPath(); g.moveTo(0, y); for (var x = 0; x <= W; x += 64) g.lineTo(x, y + Math.sin(x / 170 + i) * 4 * rnd()); g.stroke(); }
      g.fillStyle = 'rgba(40,22,8,.55)'; for (p = 1; p < 4; p++) g.fillRect(0, p * H / 4 - 1.5, W, 3);
      for (i = 0; i < 16; i++) { g.strokeStyle = 'rgba(50,28,10,.22)'; g.lineWidth = 1 + rnd() * 1.4; g.beginPath(); var sx = rnd() * W, sy = rnd() * H; g.moveTo(sx, sy); g.lineTo(sx + rnd() * 80 - 40, sy + rnd() * 18 - 9); g.stroke(); }
    }, rep);
  }

  /* ================================================================ the landing's workbench */
  var ITEMS = [
    { id: 'wheels', name: 'Wheels', say: 'Two motors with wheels, and a ball that rolls behind.', at: [-6.3, 2.9], turn: 0.5 },
    { id: 'head', name: 'Camera head', say: 'One camera on two small servos: it looks left, right, up and down.', at: [-3.2, 3.35], turn: -0.5 },
    { id: 'sonar', name: 'Distance sensor', say: 'It measures how far the next thing is, and stops the robot in time.', at: [3.3, 3.3], turn: -0.7 },
    { id: 'arm', name: 'Arm', say: 'One servo lifts, one closes the fingers.', at: [5.0, 2.8], turn: 0.4 },
    { id: 'horn', name: 'Horn', say: 'Press it from the other side of the world.', at: [7.0, 3.2], turn: -0.5 }
  ];
  /* host holds .rpn-still (the still picture and the text). opts: {color} -> {stop()} */
  RP.bench = function (host, opts) {
    opts = opts || {};
    var stageEl = host.querySelector('.rpn-stage'), bar = host.querySelector('.rpn-bar'), word = host.querySelector('.rpn-word'), drivePad = host.querySelector('.rpn-pad'), eyeTag = host.querySelector('.rpn-eye');
    var on = { wheels: false, head: false, sonar: false, arm: false, horn: false }, chips = {}, driving = false, world = new RP.VWorld(RP.ARENAS.bench), S = null, stage = null, dead = false, keys = {}, acc = 0, last = 0, timer = 0, honk = 0;
    world.a = Object.assign({}, world.a, { walls: world.a.walls.concat([[0.12, 0.74, 0.44, 0.74], [0.44, 0.74, 0.44, 0.95], [1.5, 0.76, 1.62, 0.76], [1.62, 0.76, 1.62, 0.95], [1.5, 0.76, 1.5, 0.95], [0.12, 0.74, 0.12, 0.95]]) });
    function tell(t) { if (word) word.textContent = t; }
    ITEMS.forEach(function (it) {
      var b = h('button', 'rpn-chip', it.name); b.type = 'button'; b.setAttribute('aria-pressed', 'false'); b.onclick = function () { fit(it.id, !on[it.id]); }; bar.appendChild(b); chips[it.id] = b;
    });
    var go = h('button', 'ui-btn primary rpn-go', 'Drive'); go.type = 'button'; go.onclick = function () { drive(!driving); }; bar.appendChild(go);
    function item(id) { return ITEMS.filter(function (x) { return x.id === id; })[0]; }
    function fit(id, yes, quiet) {
      if (on[id] === yes) return; on[id] = yes; chips[id].setAttribute('aria-pressed', yes ? 'true' : 'false');
      if (!yes && id === 'wheels' && driving) drive(false);
      if (yes && !quiet) { tell(item(id).say); if (RP.beep) RP.beep(id === 'horn' ? 520 : 240, 60, 0.03); } else if (!yes) tell(item(id).name + ' back on the bench.');
      if (S) S.fit(id, yes);
      eyeTag.hidden = !(on.head && S); paint();
    }
    function drive(yes) {
      if (yes && !on.wheels) { fit('wheels', true, true); tell('Wheels on. Steer with the arrow keys, W A S D or the buttons.'); }
      else if (yes) tell(on.head ? 'Steer with the arrow keys, W A S D or the buttons. The small picture is its own camera.' : 'Steer with the arrow keys, W A S D or the buttons. Add the camera head to see what it sees.');
      else tell('Stopped. Take parts off, put others on, drive again.');
      driving = yes; keys = {}; world.input(0, 0); go.textContent = yes ? 'Stop' : 'Drive'; go.classList.toggle('rpn-stop', yes); drivePad.hidden = !yes; host.classList.toggle('driving', yes);
      clearInterval(timer); timer = 0; if (yes) { last = performance.now(); acc = 0; timer = setInterval(tick, 33); if (yes && document.activeElement === document.body) go.focus({ preventScroll: true }); } else world.s[3] = world.s[4] = 0;
      paint();
    }
    function paint() { if (stage) stage.redraw(); }
    function tick() {
      if (!host.isConnected) { stop(); return; }
      var now = performance.now(); acc += Math.min(0.2, (now - last) / 1000); last = now;
      while (acc >= RP.World.DT) {
        acc -= RP.World.DT; var f = (keys.up ? 1 : 0) - (keys.down ? 1 : 0), t = (keys.left ? 1 : 0) - (keys.right ? 1 : 0);
        if (on.sonar && f > 0 && world.distance() < 7) { f = 0; if (!S || !S.near) tell('The distance sensor stopped it: ' + world.distance() + ' cm. Turn away.'); if (S) S.near = true; } else if (S) S.near = false;
        world.input(t * 0.8, f * 0.8); world.tick();
      }
      if (S) S.moved(world); paint();
    }
    var KEYS = { ArrowUp: 'up', ArrowDown: 'down', ArrowLeft: 'left', ArrowRight: 'right', w: 'up', s: 'down', a: 'left', d: 'right', W: 'up', S: 'down', A: 'left', D: 'right' };
    function typing(e) { return e.target && e.target.closest && e.target.closest('input,textarea,select,[contenteditable]'); }
    function down(e) {
      if (!driving || e.ctrlKey || e.metaKey || e.altKey || typing(e)) return;
      if (e.key === 'Escape') { drive(false); return; }
      if (KEYS[e.key]) { keys[KEYS[e.key]] = true; e.preventDefault(); }
      if ((e.key === 'h' || e.key === 'H') && on.horn) { if (RP.beep) RP.beep(392, 260, 0.05); }
    }
    function up(e) { if (KEYS[e.key]) keys[KEYS[e.key]] = false; }
    function blur() { keys = {}; }
    document.addEventListener('keydown', down); document.addEventListener('keyup', up); window.addEventListener('blur', blur);
    drivePad.querySelectorAll('button').forEach(function (b) {
      var k = b.dataset.go, off = function () { keys[k] = false; };
      b.addEventListener('pointerdown', function (e) { keys[k] = true; try { b.setPointerCapture(e.pointerId); } catch (x) { /* a synthetic event */ } }); b.addEventListener('pointerup', off); b.addEventListener('pointercancel', off); b.addEventListener('lostpointercapture', off); b.addEventListener('contextmenu', function (e) { e.preventDefault(); });
      b.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { keys[k] = true; e.preventDefault(); } }); b.addEventListener('keyup', off); b.addEventListener('blur', off);
    });
    stage = window.ND && ND.stage(stageEl, { fov: 34, camera: [0, 7.4, 13.6], look: [0, 0.75, -0.2], build: function (ctx) {
      var T = ctx.THREE, K = kit(T), sc = ctx.scene, R = ctx.renderer, robot, moving = {}, home = {}, t0 = 0;
      lights(T, sc, R, { small: ctx.small, from: [-7, 14, 9] });
      var bench = new T.Group(); sc.add(bench);
      K.box(bench, 21, 0.7, 11.4, new T.MeshStandardMaterial({ map: wood(K, '#a9743f'), roughness: 0.72 }), 0, -0.35, 0); K.box(bench, 21, 0.9, 0.3, K.mat('#7a4f28', { roughness: 0.8 }), 0, -0.5, 5.75);
      // cutting mat
      var mat = new T.Mesh(new T.PlaneGeometry(10.4, 6.2), new T.MeshStandardMaterial({ roughness: 0.88, map: K.paint(1040, 620, function (g, W, H) { g.fillStyle = '#4c5a34'; g.fillRect(0, 0, W, H); g.strokeStyle = 'rgba(240,232,200,.35)'; g.lineWidth = 1; for (var x = 20; x < W; x += 50) { g.beginPath(); g.moveTo(x, 20); g.lineTo(x, H - 20); g.stroke(); } for (var y = 10; y < H; y += 50) { g.beginPath(); g.moveTo(20, y); g.lineTo(W - 20, y); g.stroke(); } g.strokeStyle = 'rgba(240,232,200,.8)'; g.lineWidth = 3; g.strokeRect(20, 10, W - 40, H - 20); g.fillStyle = 'rgba(240,232,200,.8)'; g.font = '600 15px monospace'; for (x = 1; x < 20; x++) g.fillText(x * 5, x * 50 + 12, H - 14); }) }));
      mat.rotation.x = -Math.PI / 2; mat.position.set(0, 0.012, -0.3); mat.receiveShadow = true; sc.add(mat);
      // the wall: pegboard with tools
      var wall = new T.Mesh(new T.PlaneGeometry(30, 12), new T.MeshStandardMaterial({ roughness: 0.95, map: K.paint(1200, 480, function (g, W, H) { g.fillStyle = '#c3b68f'; g.fillRect(0, 0, W, H); g.fillStyle = 'rgba(60,48,26,.5)'; for (var x = 12; x < W; x += 24) for (var y = 12; y < H; y += 24) { g.beginPath(); g.arc(x, y, 2.6, 0, 7); g.fill(); } }) })); wall.position.set(0, 4.6, -6.1); wall.receiveShadow = true; sc.add(wall);
      var steel = K.mat('#aeb4b5', { metalness: 0.8, roughness: 0.32 }), red = K.mat('#b93a22', { roughness: 0.45 }), dark = K.mat('#2a2b24', { roughness: 0.7 }), tools = new T.Group(); tools.position.set(0, 3.6, -5.95); sc.add(tools);
      function spanner(x, s) { K.box(tools, 0.24 * s, 2 * s, 0.08, steel, x, 0, 0); [1, -1].forEach(function (e) { var ring = K.add(tools, new T.TorusGeometry(0.24 * s, 0.1 * s, 8, 20, Math.PI * 1.5), steel, x, e * 1.1 * s, 0); ring.rotation.z = e > 0 ? -Math.PI / 4 : Math.PI * 0.75; }); }
      spanner(-6.9, 1); spanner(-6, 0.85); spanner(-5.25, 0.7);
      [[-3.9, '#d9631e'], [-3.3, '#e9b42c'], [-2.75, '#3f6f9c']].forEach(function (p) { K.cyl(tools, 0.16, 0.9, K.mat(p[1], { roughness: 0.4 }), p[0], 0.6, 0.1, 0, 0, 0, 0.12); K.cyl(tools, 0.05, 1.2, steel, p[0], -0.4, 0.1); });
      var ham = new T.Group(); ham.position.set(5.6, 0.1, 0.1); ham.rotation.z = 0.12; tools.add(ham); K.cyl(ham, 0.1, 2.3, K.mat('#b57a3e'), 0, -0.2, 0); K.box(ham, 1.0, 0.34, 0.34, steel, 0, 0.9, 0);
      K.cyl(tools, 0.75, 0.16, K.mat('#23241d'), 7.6, 0.2, 0.05, Math.PI / 2); K.cyl(tools, 0.42, 0.18, K.mat('#c3b68f'), 7.6, 0.2, 0.06, Math.PI / 2);
      // toolbox and mug: real obstacles for the drive
      var tb = new T.Group(); tb.position.set((0.28 - 0.95) * U, 0, -(0.86 - 0.475) * U); sc.add(tb); K.box(tb, 3.1, 1.15, 1.7, red, 0, 0.58, 0); K.box(tb, 3.16, 0.12, 1.76, K.mat('#8f2a17'), 0, 1.2, 0); K.box(tb, 1.4, 0.12, 0.16, steel, 0, 1.6, 0); [-0.65, 0.65].forEach(function (x) { K.box(tb, 0.12, 0.4, 0.14, steel, x, 1.4, 0); K.box(tb, 0.3, 0.3, 0.08, steel, x * 1.4, 0.95, 0.87); });
      var mug = new T.Group(); mug.position.set((1.56 - 0.95) * U, 0, -(0.83 - 0.475) * U); sc.add(mug); K.cyl(mug, 0.5, 1.15, K.mat('#efe9d8', { roughness: 0.25 }), 0, 0.58, 0); K.cyl(mug, 0.44, 0.02, K.mat('#3a2110', { roughness: 0.2 }), 0, 1.13, 0); K.add(mug, new T.TorusGeometry(0.32, 0.075, 10, 24), K.mat('#efe9d8', { roughness: 0.25 }), 0.55, 0.6, 0);
      var cone = new T.Group(); cone.position.set(8.6, 0, -3.4); sc.add(cone); K.box(cone, 1, 0.09, 1, K.mat('#e2611e'), 0, 0.05, 0); K.cyl(cone, 0.38, 1.3, K.mat('#e2611e'), 0, 0.72, 0, 0, 0, 0, 0.08); K.cyl(cone, 0.27, 0.28, K.mat('#f4eedd'), 0, 0.75, 0, 0, 0, 0, 0.2);
      robot = buildRobot(T, K, { color: RP.color ? RP.color(opts.color || 'orange').body : '#e2611e' }); robot.root.scale.setScalar(1.36); sc.add(robot.root);
      // loose copies of the parts on the bench: what you drag
      ITEMS.forEach(function (it) {
        var src = robot.parts[it.id], g = new T.Group(), c = src.clone(true); c.visible = true; var box = new T.Box3().setFromObject(c), m = box.getCenter(new T.Vector3()); c.position.set(-m.x, -box.min.y, -m.z); g.add(c); g.scale.setScalar(1.25);
        var pad = new T.Mesh(new T.CylinderGeometry(0.95, 0.95, 0.03, 40), new T.MeshStandardMaterial({ color: '#e9b42c', roughness: 0.8, transparent: true, opacity: 0.55 })); pad.position.y = 0.01; pad.receiveShadow = true;
        g.position.set(it.at[0], 0, it.at[1]); g.rotation.y = it.turn; g.traverse(function (x) { x.userData.item = it.id; }); sc.add(g); pad.position.set(it.at[0], 0.015, it.at[1]); sc.add(pad); home[it.id] = { g: g, pad: pad, pos: g.position.clone(), rot: it.turn };
      });
      var eye = eyeCam(T, ctx, robot); eye.on = false; eye.head = false;
      S = {
        fit: function (id, yes) { var o = home[id]; robot.parts[id].visible = yes; o.g.visible = !yes; o.pad.material.opacity = yes ? 0.16 : 0.55; if (id === 'head') { eye.on = yes; eye.head = yes; } if (yes) { robot.parts[id].scale.setScalar(moving[id] === 'drag' || ND.calm() ? 1 : 1.35); moving[id] = 'pop'; } else { o.g.position.copy(o.pos); } },
        moved: function (w) { robot.turn((w.s[3] - w.s[4] * 0.06) * RP.World.DT * U / 0.34, (w.s[3] + w.s[4] * 0.06) * RP.World.DT * U / 0.34); }
      };
      Object.keys(on).forEach(function (id) { if (on[id]) S.fit(id, true); });
      eyeTag.hidden = !on.head;
      // dragging: a finger on a part holds it, a finger on the bench still scrolls the page
      var ray = new T.Raycaster(), plane = new T.Plane(new T.Vector3(0, 1, 0), -0.7), held = null, p2 = new T.Vector2(), hitAt = new T.Vector3(), el = ctx.el;
      function aim(e) { var b = el.getBoundingClientRect(); p2.set((e.clientX - b.left) / b.width * 2 - 1, -(e.clientY - b.top) / b.height * 2 + 1); ray.setFromCamera(p2, ctx.camera); }
      function hit(e) { aim(e); var q = ray.intersectObjects(ITEMS.filter(function (i) { return !on[i.id]; }).map(function (i) { return home[i.id].g; }), true)[0]; return q ? q.object.userData.item : null; }
      function start(e) { if (e.target.closest('button,a')) return; var id = hit(e); if (!id) return; held = { id: id, x: e.clientX, y: e.clientY, far: false }; el.classList.add('rpn-hold'); try { el.setPointerCapture(e.pointerId); } catch (x) { /* synthetic */ } e.preventDefault(); }
      function drag(e) {
        if (!held) { if (e.pointerType === 'mouse') el.classList.toggle('rpn-can', !!hit(e)); return; }
        if (Math.hypot(e.clientX - held.x, e.clientY - held.y) > 5) held.far = true;
        aim(e); if (ray.ray.intersectPlane(plane, hitAt)) { var g = home[held.id].g; g.position.set(Math.max(-9, Math.min(9, hitAt.x)), 0.7, Math.max(-4.5, Math.min(5, hitAt.z))); if (g.position.distanceTo(robot.root.position) < 2.1) { var id = held.id; end(); moving[id] = 'drag'; fit(id, true); } else paint(); }
      }
      function end() { if (!held) return; var o = home[held.id], id = held.id, far = held.far; held = null; el.classList.remove('rpn-hold'); if (!on[id]) { o.g.position.copy(o.pos); if (!far) fit(id, true); else tell('Drop it on the robot, or press its button.'); paint(); } }
      el.addEventListener('pointerdown', start); el.addEventListener('pointermove', drag); el.addEventListener('pointerup', end); el.addEventListener('pointercancel', end);
      function touch(e) { if (e.touches.length === 1) { var id = hit(e.touches[0]); if (id) e.preventDefault(); } } el.addEventListener('touchstart', touch, { passive: false });
      return {
        frame: function (t, dt) {
          var s = world.s; robot.root.position.set((s[0] - 0.95) * U, 0.02, -(s[1] - 0.475) * U); robot.root.rotation.y = s[2] + (driving ? 0 : 0);
          robot.root.position.y = on.wheels ? 0.02 : -0.16;
          Object.keys(moving).forEach(function (id) { var g = robot.parts[id], k = g.scale.x + (1 - g.scale.x) * Math.min(1, dt * 10); if (Math.abs(k - 1) < 0.004) { k = 1; delete moving[id]; } g.scale.setScalar(k); });
          if (!ND.calm()) { t0 += dt; robot.look(Math.sin(t0 * 0.7) * (driving ? 0 : 22), driving ? -4 : 4); ITEMS.forEach(function (it, i) { var o = home[it.id]; if (!on[it.id] && !(held && held.id === it.id)) o.g.position.y = Math.max(0, Math.sin(t0 * 1.6 + i * 1.3)) * 0.07; }); } else robot.look(0, 0);
          eye.draw();
        },
        resize: function (w, hh) {
          var a = w / hh, tight = { wheels: [-3.7, 3.0], head: [-1.9, 4.2], sonar: [0.3, 4.4], arm: [2.3, 3.7], horn: [4.1, 2.9] }; ctx.camera.fov = a < 0.9 ? 56 : a < 1.35 ? 46 : 34;
          ITEMS.forEach(function (it) { var o = home[it.id], q = a < 1.35 ? tight[it.id] : it.at; o.pos.set(q[0], 0, q[1]); o.pad.position.set(q[0], 0.015, q[1]); if (!(held && held.id === it.id)) o.g.position.copy(o.pos); }); ctx.camera.position.set(0, a < 0.9 ? 10 : 7.4, a < 0.9 ? 17.5 : 13.6); ctx.camera.lookAt(0, 0.75, a < 0.9 ? 0.4 : -0.2); ctx.camera.updateProjectionMatrix();
          eye.place(w, hh); eyeTag.style.top = (12 + eye.box.h + 6) + 'px'; eyeTag.style.width = eye.box.w + 'px';
        },
        dispose: function () { S = null; eye.dispose(); el.removeEventListener('pointerdown', start); el.removeEventListener('pointermove', drag); el.removeEventListener('pointerup', end); el.removeEventListener('pointercancel', end); el.removeEventListener('touchstart', touch); }
      };
    } });
    function stop() { if (dead) return; dead = true; clearInterval(timer); document.removeEventListener('keydown', down); document.removeEventListener('keyup', up); window.removeEventListener('blur', blur); if (stage) stage.dispose(); }
    return { stop: stop, fit: fit, drive: drive, state: function () { return { on: on, driving: driving, x: world.s[0], y: world.s[1] }; } };
  };

  /* ================================================================ the practice floor and the weekly course */
  /* host: an empty box. world: RP.VWorld. opts: {color} -> {draw(), view(mode), arena(), shot(), dispose()}; modes: above | behind | eye */
  RP.worldView = function (host, world, opts) {
    opts = opts || {};
    var map = h('canvas', 'rpn-map'), S = null, mode = 'above', tag = h('span', 'rpn-eye', 'Its camera'); map.setAttribute('aria-hidden', 'true');
    host.innerHTML = ''; host.appendChild(map); host.appendChild(tag); tag.hidden = true;
    function flat() { if (S) return; var w = Math.max(200, host.clientWidth), hh = Math.max(160, host.clientHeight), k = Math.min(2, window.devicePixelRatio || 1); if (map.width !== Math.round(w * k)) { map.width = Math.round(w * k); map.height = Math.round(hh * k); } RP.worldMap(map, world); }
    var stage = window.ND && ND.stage(host, { fov: 40, camera: [0, 26, 14], look: [0, 0, 0], build: function (ctx) {
      var T = ctx.THREE, K = kit(T), sc = ctx.scene, room = null, robot, trail, flag, cx = 0, cy = 0, pos = new T.Vector3(), look = new T.Vector3(), jump = true, lamp;
      lights(T, sc, ctx.renderer, { small: ctx.small, span: 20, from: [-9, 20, 11], exposure: 1.05 });
      robot = buildRobot(T, K, { color: RP.color ? RP.color(opts.color || 'orange').body : '#e2611e', wheels: 1, head: 1, sonar: 1, light: 1, horn: 1 }); robot.root.scale.setScalar(1.18); sc.add(robot.root);
      lamp = new T.SpotLight(0xffe6ae, 0, 22, 0.5, 0.6, 1.1); lamp.position.set(0.9, 0.9, 0); lamp.target.position.set(6, 0.2, 0); robot.root.add(lamp); robot.root.add(lamp.target);
      var tg = new T.BufferGeometry(), tp = new Float32Array(1600 * 3); tg.setAttribute('position', new T.BufferAttribute(tp, 3)); trail = new T.Line(tg, new T.LineBasicMaterial({ color: '#c4521a' })); trail.frustumCulled = false; sc.add(trail);
      function build() {
        if (room) { sc.remove(room); room.traverse(function (o) { if (o.geometry) o.geometry.dispose(); }); }
        var a = world.a; room = new T.Group(); sc.add(room); cx = a.w / 2; cy = a.h / 2; jump = true;
        var P = function (x, y) { return [(x - cx) * U, -(y - cy) * U]; };
        var fl = new T.Mesh(new T.PlaneGeometry(150, 110), new T.MeshStandardMaterial({ map: wood(K, '#b08a57', 1024, 1024, [5, 5]), roughness: 0.8 })); fl.rotation.x = -Math.PI / 2; fl.position.y = -0.01; fl.receiveShadow = true; room.add(fl);
        var tape = K.mat('#e9b42c', { roughness: 0.85 }); for (var x = 0.6; x < a.w - 0.01; x += 0.6) { var p = P(x, cy); var s = K.box(room, 0.05, 0.004, a.h * U, tape, p[0], 0.004, 0); s.castShadow = false; } for (var y = 0.6; y < a.h - 0.01; y += 0.6) { s = K.box(room, a.w * U, 0.004, 0.05, tape, 0, 0.004, P(0, y)[1]); s.castShadow = false; }
        var board = K.mat('#d8c79c', { roughness: 0.75 }), cap = K.mat('#4c5a34', { roughness: 0.7 }), boxed = {}; (a.boxes || []).forEach(function (b) { [[b[0], b[1], b[2], b[1]], [b[0], b[3], b[2], b[3]], [b[0], b[1], b[0], b[3]], [b[2], b[1], b[2], b[3]]].forEach(function (w) { boxed[w.join()] = 1; }); });
        a.walls.forEach(function (w) { if (boxed[w.join()]) return; var up = w[0] === w[2], len = (up ? w[3] - w[1] : w[2] - w[0]) * U + 0.18, c = P((w[0] + w[2]) / 2, (w[1] + w[3]) / 2); K.box(room, up ? 0.18 : len, 1.05, up ? len : 0.18, board, c[0], 0.525, c[1]); K.box(room, up ? 0.24 : len + 0.06, 0.12, up ? len + 0.06 : 0.24, cap, c[0], 1.1, c[1]); });
        (a.boxes || []).forEach(function (b, i) { var c = P((b[0] + b[2]) / 2, (b[1] + b[3]) / 2); K.box(room, (b[2] - b[0]) * U, b[4] * U, (b[3] - b[1]) * U, K.mat(i ? '#3f6f9c' : '#a8743c', { roughness: 0.7 }), c[0], b[4] * U / 2, c[1]); K.box(room, (b[2] - b[0]) * U + 0.06, 0.14, 0.5, K.mat('#e9dcb6'), c[0], b[4] * U, c[1]); });
        flag = null;
        if (a.goal) {
          var g = P(a.goal[0], a.goal[1]); flag = new T.Group(); flag.position.set(g[0], 0, g[1]); room.add(flag);
          var ch = new T.Mesh(new T.CircleGeometry(a.goal[2] * U, 48), new T.MeshStandardMaterial({ roughness: 0.8, map: K.paint(256, 256, function (c) { for (var i = 0; i < 8; i++) for (var j = 0; j < 8; j++) { c.fillStyle = (i + j) % 2 ? '#22241e' : '#f4eedd'; c.fillRect(i * 32, j * 32, 32, 32); } }) })); ch.rotation.x = -Math.PI / 2; ch.position.y = 0.012; ch.receiveShadow = true; flag.add(ch);
          K.cyl(flag, 0.06, 3.2, K.mat('#b7bcbd', { metalness: 0.7, roughness: 0.35 }), 2.1, 1.6, -2.1); K.box(flag, 1.3, 0.75, 0.04, K.mat('#e2611e', { side: T.DoubleSide }), 1.45, 2.75, -2.1);
        }
      }
      var eye = eyeCam(T, ctx, robot), size = [1, 1], built = null; eye.head = true;
      function where(now) {
        var s = world.s, x = (s[0] - cx) * U, z = -(s[1] - cy) * U, a = world.a, wide = size[0] / size[1];
        if (mode === 'behind') { look.set(x + Math.cos(s[2]) * 3, 0.6, z - Math.sin(s[2]) * 3); pos.set(x - Math.cos(s[2]) * 6, 5.4, z + Math.sin(s[2]) * 6); }
        else { var side = eye.on ? (eye.box.w + 24) / size[0] : 0, far = Math.max(a.h * U * 1.3, a.w * U * 1.46 / (wide * (1 - side))), dx = side * 0.38 * far * wide; look.set(dx, 0, a.h * 0.28); pos.set(dx, far * 1.02, far * 0.5); }
        ctx.camera.position.lerp(pos, now ? 1 : 0.12); var l = ctx.camera.userData.look || (ctx.camera.userData.look = look.clone()); l.lerp(look, now ? 1 : 0.12); ctx.camera.lookAt(l);
      }
      S = { shot: function () { place(); return eye.shot(); }, resize: fitted };
      function place() { var s = world.s; robot.root.position.set((s[0] - cx) * U, 0, -(s[1] - cy) * U); robot.root.rotation.y = s[2]; robot.look(-world.pan, 0); robot.lamp.material.emissiveIntensity = world.lights ? 2.4 : 0.15; lamp.intensity = world.lights ? 60 : 0; }
      map.hidden = true; tag.hidden = false;
      return {
        frame: function () {
          if (built !== world.a) { built = world.a; build(); }
          place(); robot.turn((world.s[3] - world.s[4] * 0.06) * 0.033 * U / 0.34, (world.s[3] + world.s[4] * 0.06) * 0.033 * U / 0.34);
          var n = Math.min(world.trail.length, 1599); for (var i = 0; i < n; i++) { tp[i * 3] = (world.trail[i][0] - cx) * U; tp[i * 3 + 1] = 0.03; tp[i * 3 + 2] = -(world.trail[i][1] - cy) * U; } tg.setDrawRange(0, n); tg.attributes.position.needsUpdate = true;
          where(jump || ND.calm()); jump = false; eye.draw();
        },
        resize: fitted,
        dispose: function () { S = null; eye.dispose(); map.hidden = false; tag.hidden = true; flat(); }
      };
      function fitted(w, hh) { size = [w, hh]; eye.on = mode !== 'above' || w >= 560; if (mode === 'eye') eye.place(w, hh, { w: Math.min(w, hh * 4 / 3) - 20, left: false, pad: 10 }); else eye.place(w, hh, { w: Math.max(104, Math.min(210, w * 0.24)) }); tag.style.top = (12 + eye.box.h + 6) + 'px'; tag.style.width = eye.box.w + 'px'; tag.hidden = mode === 'eye' || !eye.on; jump = true; }
    } });
    flat();
    var API = {
      draw: function () { flat(); if (stage) stage.redraw(); },
      view: function (m) { mode = m; if (S) S.resize(host.clientWidth, host.clientHeight); API.draw(); },
      shot: function () { return S ? S.shot() : null; },
      dispose: function () { if (stage) stage.dispose(); }
    };
    API._stage = stage;
    return API;
  };

  /* ================================================================ the robot page: the owner's parts on the model */
  /* config: robots.config. -> which model parts it has */
  RP.modelParts = function (config, color) {
    var o = { color: RP.color ? RP.color(color || 'orange').body : '#e2611e', board: (config && config.board) || 'pi', nano: config && config.board === 'pi_arduino' };
    ((config && config.parts) || []).forEach(function (p) {
      var id = (p.id + ' ' + (p.label || '')).toLowerCase();
      if (p.type === 'drive') o.wheels = 1; else if (p.type === 'distance') o.sonar = 1; else if (p.type === 'say') o.speaker = 1;
      else if (p.type === 'servo' && (p.group === 'head' || p.axis)) o.head = 1; else if (p.type === 'servo' || /claw|grip|arm/.test(id)) o.arm = 1;
      else if (p.type === 'toggle' && /light|lamp|flood|led/.test(id)) o.light = 1; else if (p.type === 'button') o.horn = 1;
    });
    if (o.board !== 'browser') o.head = 1;  // the camera has to sit somewhere
    return o;
  };
  RP.robotView = function (host, config, color) {
    var parts = RP.modelParts(config, color);
    var stage = window.ND && ND.stage(host, { fov: 30, camera: [4.6, 2.7, 4.4], look: [0.1, 0.72, 0], build: function (ctx) {
      var T = ctx.THREE, K = kit(T), a = 0.25, drag = null, hold = 0;
      lights(T, ctx.scene, ctx.renderer, { small: ctx.small, span: 4, from: [3, 7, 4] });
      var robot = buildRobot(T, K, parts); ctx.scene.add(robot.root);
      var mat = new T.Mesh(new T.CylinderGeometry(1.75, 1.8, 0.08, 64), K.mat('#4c5a34', { roughness: 0.9 })); mat.position.y = -0.04; mat.receiveShadow = true; ctx.scene.add(mat); var ring = new T.Mesh(new T.TorusGeometry(1.62, 0.018, 8, 90), K.mat('#e9b42c')); ring.rotation.x = Math.PI / 2; ring.position.y = 0.005; ctx.scene.add(ring);
      function dn(e) { drag = { x: e.clientX, a: a }; try { host.setPointerCapture(e.pointerId); } catch (x) { /* synthetic */ } } function mv(e) { if (drag) { a = drag.a + (e.clientX - drag.x) * 0.012; hold = 3; stage.redraw(); } } function off() { drag = null; }
      host.addEventListener('pointerdown', dn); host.addEventListener('pointermove', mv); host.addEventListener('pointerup', off); host.addEventListener('pointercancel', off);
      return { frame: function (t, dt) { hold -= dt; if (!drag && hold <= 0 && !ND.calm()) a += dt * 0.22; robot.root.rotation.y = a; if (!ND.calm()) robot.look(Math.sin(t * 0.8) * 30, 3); }, resize: function (w, hh) { ctx.camera.fov = w / hh < 1.1 ? 38 : 30; ctx.camera.updateProjectionMatrix(); },
        dispose: function () { host.removeEventListener('pointerdown', dn); host.removeEventListener('pointermove', mv); host.removeEventListener('pointerup', off); host.removeEventListener('pointercancel', off); } };
    } });
    return { stop: function () { if (stage) stage.dispose(); } };
  };

  /* ================================================================ drawings of the fault finder */
  var W = { box: function (x, y, w, hh, t, c) { return '<rect x="' + x + '" y="' + y + '" width="' + w + '" height="' + hh + '" rx="5" class="' + (c || 'b') + '"/>' + (t ? '<text x="' + (x + w / 2) + '" y="' + (y + hh / 2 + 5) + '">' + t + '</text>' : ''); }, line: function (d, c) { return '<path d="' + d + '" class="' + (c || 'l') + '"/>'; }, dot: function (x, y, c) { return '<circle cx="' + x + '" cy="' + y + '" r="5" class="' + (c || 'd') + '"/>'; }, t: function (x, y, t, a) { return '<text x="' + x + '" y="' + y + '" text-anchor="' + (a || 'middle') + '">' + t + '</text>'; } };
  var DRAW = {
    'switch': W.box(12, 44, 66, 40, 'Battery') + W.box(116, 40, 48, 48, 'Switch', 'h') + W.box(204, 44, 66, 40, 'Driver') + W.line('M78 64H116M164 64H204', 'p') + W.t(140, 112, 'on?') + W.t(237, 112, 'VM: 6 to 8 V'),
    standby: W.box(16, 34, 84, 64, 'Pi') + W.box(180, 34, 84, 64, 'Driver') + W.line('M100 48H180', 'l') + W.line('M100 84H132M150 84H180', 'h') + W.t(141, 40, 'signals') + W.t(141, 110, 'STBY, GPIO 25') + W.dot(100, 84) + W.dot(180, 84),
    ground: W.box(10, 20, 72, 36, 'Battery') + W.box(104, 20, 72, 36, 'Driver') + W.box(198, 20, 72, 36, 'Pi') + W.line('M46 56V96M140 56V96M234 56V96M24 96H256', 'g') + W.t(140, 118, 'one shared ground'),
    swap: W.box(20, 44, 70, 44, 'Driver') + '<circle cx="216" cy="66" r="36" class="b"/>' + W.t(216, 71, 'Motor') + W.line('M90 56C130 56 140 78 181 78M90 78C130 78 140 56 181 56', 'h') + W.t(136, 112, 'swap these two'),
    sides: W.box(96, 40, 88, 56, 'Driver') + W.line('M96 68H60M184 68H220', 'l') + '<circle cx="38" cy="68" r="22" class="b"/><circle cx="242" cy="68" r="22" class="b"/>' + W.t(38, 73, 'L') + W.t(242, 73, 'R') + W.t(140, 118, 'left on A, right on B'),
    trim: W.line('M30 104V30', 'g') + W.line('M150 104C150 70 160 50 190 30', 'h') + W.t(30, 122, 'planned') + W.t(166, 122, 'real') + W.box(204, 52, 62, 30, 'Trim', 'h'),
    light: W.box(40, 26, 200, 74, '') + '<circle cx="66" cy="48" r="8" class="r"/><circle cx="66" cy="78" r="8" class="k"/>' + W.t(86, 53, 'red: has power', 'start') + W.t(86, 83, 'green: reads its card', 'start'),
    wifi: W.box(14, 60, 60, 34, 'Robot') + W.box(206, 60, 60, 34, 'Router') + '<path d="M96 76a30 30 0 0 1 0-34M110 70a20 20 0 0 1 0-22M184 76a30 30 0 0 0 0-34M170 70a20 20 0 0 0 0-22" class="l"/>' + W.t(140, 66, '?') + W.t(140, 116, 'same Wi-Fi, no login page'),
    terminal: '<rect x="24" y="22" width="232" height="82" rx="6" class="s"/><path d="M40 46l10 8-10 8" class="q"/><path d="M60 64h46" class="q"/>' + W.t(140, 122, 'type it on the Pi'),
    cable: W.box(20, 34, 90, 60, 'Camera') + '<path d="M110 52H190V76H110Z" class="c"/>' + W.box(190, 34, 72, 60, 'Socket') + W.line('M196 34V94', 'h') + W.t(140, 118, 'blue side to the USB ports'),
    bank: W.box(12, 18, 84, 34, 'Power bank') + W.line('M96 35H176', 'l') + W.box(176, 18, 84, 34, 'Pi') + W.box(12, 74, 84, 34, '6 AA') + W.line('M96 91H176', 'p') + W.box(176, 74, 84, 34, 'Motors') + W.t(136, 66, 'two supplies'),
    ubec: W.box(8, 44, 64, 38, 'Switch', 'h') + W.line('M72 63H102', 'p') + W.box(102, 44, 74, 38, '5 V conv.') + W.line('M176 63H206', 'p') + W.box(206, 44, 64, 38, 'Servos') + W.t(140, 110, 'servos never from the Pi'),
    signal: W.box(150, 30, 100, 70, 'Part') + W.line('M150 44H60', 'y') + W.line('M150 64H60', 'p') + W.line('M150 84H60', 'g') + W.t(54, 49, 'signal', 'end') + W.t(54, 69, 'plus', 'end') + W.t(54, 89, 'ground', 'end'),
    pwm: '<path d="M20 50h20V26h14v24h40V26h14v24h40V26h14v24h40V26h14v24h30" class="l"/>' + '<path d="M20 100h18V76h20v24h34V76h8v24h50V76h24v24h28V76h12v24h32" class="h"/>' + W.t(262, 42, 'steady', 'end') + W.t(262, 118, 'twitchy', 'end'),
    divider: W.t(16, 34, 'echo 5 V', 'start') + W.line('M20 46H70', 'l') + W.box(70, 34, 52, 24, '1 kΩ') + W.line('M122 46H236M160 46V64M160 94V108', 'l') + W.box(134, 64, 52, 30, '2 kΩ') + W.t(240, 34, 'GPIO 6: 3.3 V', 'end') + W.line('M146 110H174', 'g') + W.t(206, 114, 'ground'),
    surface: W.box(14, 46, 56, 40, 'Robot') + W.line('M70 60H176M176 72H70', 'l') + W.line('M184 30V104', 'p') + W.line('M250 34C232 54 262 74 244 104', 'h') + W.t(184, 122, 'box: good') + W.t(250, 122, 'curtain') ,
    battery: W.box(60, 34, 150, 54, '') + W.box(210, 50, 12, 22, '') + '<rect x="68" y="42" width="34" height="38" class="r"/>' + W.t(140, 112, 'under 6 V: charge'),
    clock: '<circle cx="90" cy="66" r="42" class="b"/><path d="M90 40v26l18 12" class="l"/>' + W.t(196, 62, '24 hours,') + W.t(196, 82, 'then a new code')
  };
  RP.drawing = function (kind) { return '<svg class="rpn-draw" viewBox="0 0 280 130" aria-hidden="true">' + (DRAW[kind] || DRAW.signal) + '</svg>'; };
  RP._nd = { buildRobot: buildRobot, kit: kit, lights: lights };
})();
