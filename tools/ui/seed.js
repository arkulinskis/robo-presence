/* For screenshots of member pages: sign up a fresh account and add one item. Resolves to window.SEED.
   Extend it so every member page has something to show (the app's own main objects). */
(async function () {
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  async function until(fn, what, ms) {
    const end = Date.now() + (ms || 30000);
    while (Date.now() < end) { try { const v = fn(); if (v) return v; } catch (e) {} await sleep(150); }
    throw new Error('timed out waiting for: ' + what);
  }
  const $ = (s) => document.querySelector(s), $$ = (s) => Array.from(document.querySelectorAll(s));
  function type(input, value) {
    input.focus(); input.value = value;
    input.dispatchEvent(new Event('input', { bubbles: true })); input.dispatchEvent(new Event('change', { bubbles: true }));
  }
  try {
    if (location.hash !== '#auth/signup') window.UI_READY = false;
    location.hash = '#auth/signup';
    await until(() => window.UI_READY && $$('.au-card input').length >= 3, 'sign-up');
    const inputs = $$('.au-card input[type=text], .au-card input[type=email], .au-card input[type=password]');
    type(inputs[0], 'Sam Rivera'); type(inputs[1], 'shots' + Date.now() + '@example.com'); type(inputs[2], 'Hb-' + Math.random().toString(36).slice(2) + '-Kq7');
    const tick = $('.au-card input[type=checkbox]'); if (tick && !tick.checked) tick.click();
    $$('.anvil-role-btn-block button').find((b) => /Create account/.test(b.textContent)).click();
    await until(() => location.hash.length > 1 && !/^#auth/.test(location.hash) && window.UI_READY, 'the first page after sign-up', 60000);
    // sample data, inside the free limits: one robot with wiring, log, patrol and a public sheet; one class with two teams
    const api = (...a) => window.UI.api(...a), h = (n, ...a) => '#' + [n].concat(a.map(encodeURIComponent)).join('/');
    const r = (await api('create_robot', 'Pip', 'pi', 'orange')).robot;
    const w = (await api('workshop_get', r.id)).workshop;
    for (const s of w.steps.slice(0, 4)) await api('workshop_tick', r.id, s.id, true);
    await api('calib_save', r.id, 26, 130);
    await api('log_save', r.id, '2026-12-20', { minutes: 25, fault: 'It pulled to the left.', fix: 'Trim set to 6.', note: 'Wooden floor.' });
    await api('log_save', r.id, '2026-12-21', { minutes: 40, fault: '', fix: '', note: 'Carpet: slower.' });
    await api('route_save', r.id, 'Kitchen round', [{ do: 'forward', n: 60 }, { do: 'snapshot' }, { do: 'left', n: 90 }, { do: 'forward', n: 40 }, { do: 'snapshot' }], null);
    await api('sheet_save', r.id, true, 'Looks after the plants while we are away.', { cost: 160, currency: 'CAD', changes: 'A bigger battery holder from the start.' });
    const k = (await api('class_create', 'Robotics 7B')).klass, t = await api('team_join', k.code, 'Green Bolts');
    await api('team_join', k.code, 'Night Owls');
    await api('team_task', t.token, 'drive', true); await api('team_task', t.token, 'parts', true);
    await api('team_program', t.token, 'forward(50)\nright(90)\nforward(50)\n');
    window.UI.store.set('rp_team', t.token);
    window.SEED = { home: location.hash, robot: h('robot', r.id), workshop: h('robot', r.id, 'workshop'), rcode: h('code', r.id), patrol: h('patrol', r.id), klass: h('class', k.id), build: h('build', r.id), join: h('join', k.code) };
    return window.SEED;
  } catch (e) {
    return { error: String(e && e.message || e) };
  }
})();
