/* Timeline-driven animation. All timings come from audio WordBoundary data in TIMELINE. */
(function () {
  const sceneEls = Array.from(document.querySelectorAll('.scene'));
  const byId = (id) => document.getElementById(id);
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const ease = (p) => 1 - Math.pow(1 - p, 3);
  const FADE = 0.58;

  const elCache = new Map();
  function setOp(el, p) {
    if (!el) return;
    const v = Math.round(clamp(p, 0, 1) * 1000) / 1000;
    if (elCache.get(el) === v) return;
    elCache.set(el, v);
    el.style.opacity = String(v);
    el.style.visibility = v <= 0.001 ? 'hidden' : 'visible';
  }
  function reveal(el, local, t0, dur) {
    if (!el) return;
    dur = dur || FADE;
    const p = ease(clamp((local - t0) / dur, 0, 1));
    setOp(el, p);
  }
  function show(el) { setOp(el, 1); }

  const captions = ['captionText', 'capKicker', 'captionBarBg', 'progressBar', 'progressTrack', 'actNum', 'actLabel'].map(byId);
  captions.forEach((el) => elCache.delete(el));

  let active = -1;

  function activate(i) {
    if (active === i) return;
    sceneEls.forEach((el, k) => el.classList.toggle('active', k === i));
    active = i;
  }

  function sceneTitle(idx, sc, local) {
    const b = sc.beats || {};
    const bt = (k, f) => (b[k] !== undefined ? b[k] : f);

    if (idx === 0) {
      show(byId('t-left'));
      reveal(byId('t-formula'), local, bt('title', 0.8), 0.7);
      reveal(byId('t-diagram'), local, 0.1, 0.7);
      reveal(byId('t-shell-dash'), local, bt('shell', 5.3), 0.8);
      reveal(byId('t-shell-label'), local, bt('shell', 5.3) + 0.35, 0.6);
      ['t-kicker', 't-title1', 't-title2', 't-sub'].forEach((id) => show(byId(id)));
      return;
    }
    if (idx === 1) {
      reveal(byId('pre-left'), local, 0.45, 0.7);
      reveal(byId('pre-mid'), local, bt('attn', 4.0), 0.7);
      reveal(byId('pre-right'), local, bt('softmax', 8.0), 0.7);
      const pn = bt('softmax', 8.0) + 4.2;
      reveal(byId('pre-note'), local, Math.min(pn, Math.max(0.6, sc.duration - 1.4)), 0.6);
      return;
    }
    if (idx === 2) {
      const def = bt('def', 1.5);
      reveal(byId('op-formula'), local, def, 0.7);
      const proj = bt('proj', 4.5);
      reveal(byId('op-shapes'), local, proj, 0.6);
      reveal(byId('op-desc'), local, proj + 0.45, 0.6);
      const ctr = bt('center', 8.5);
      reveal(byId('op-grid'), local, ctr, 0.7);
      reveal(byId('op-grid-cap'), local, ctr + 0.4, 0.5);
      const pi = bt('pi', 12.5);
      reveal(byId('op-note'), local, pi, 0.6);
      reveal(byId('op-note-text'), local, pi + 0.15, 0.55);
      return;
    }
    if (idx === 3) {
      reveal(byId('inv-left'), local, bt('shift', 1.2), 0.7);
      const inv = bt('inv', 7.5);
      [1, 2, 3, 4].forEach((n, k) => reveal(byId('inv-' + n), local, inv + k * 0.3, 0.55));
      reveal(byId('inv-exact'), local, bt('exact', 15.5), 0.6);
      return;
    }
    if (idx === 4) {
      reveal(byId('ld-bars'), local, bt('ledger', 0.6), 0.75);
      reveal(byId('ld-right'), local, bt('cover', 2.8), 0.7);
      reveal(byId('ld-note'), local, bt('trade', 8.0), 0.6);
      return;
    }
    if (idx === 5) {
      const eff = bt('eff', 1.0);
      reveal(byId('rk-formula'), local, eff, 0.7);
      reveal(byId('rk-spec'), local, eff + 0.45, 0.7);
      const bnd = bt('bound', 6.0);
      [1, 2, 3].forEach((n, k) => reveal(byId('rk-' + n), local, bnd + k * 0.35, 0.55));
      reveal(byId('rk-min'), local, bt('min', 13.0), 0.65);
      return;
    }
    if (idx === 6) {
      reveal(byId('un-left'), local, bt('head', 0.6), 0.7);
      reveal(byId('un-right'), local, bt('aniso', 4.5), 0.7);
      reveal(byId('un-same'), local, bt('same', 9.5), 0.65);
      return;
    }
    if (idx === 7) {
      reveal(byId('mh-no'), local, bt('no', 3.5), 0.55);
      reveal(byId('mh-cond'), local, bt('count', 10.0), 0.7);
      return;
    }
    if (idx === 8) {
      reveal(byId('sk-dims'), local, bt('sink', 0.8), 0.7);
      reveal(byId('sk-tight'), local, bt('tight', 10.0), 0.7);
      return;
    }
    if (idx === 9) {
      reveal(byId('co-left'), local, bt('cor', 0.5), 0.7);
      reveal(byId('co-out'), local, bt('out', 4.0), 0.65);
      reveal(byId('co-right'), local, bt('bal', 9.0), 0.7);
      return;
    }
    if (idx === 10) {
      reveal(byId('c-kicker'), local, bt('land', 0.4), 0.6);
      const rev = bt('rev', 1.5);
      reveal(byId('c-line1'), local, rev, 0.75);
      reveal(byId('c-line2'), local, rev + 1.1, 0.7);
      const two = bt('two', 7.5);
      reveal(byId('c-flow'), local, two, 0.8);
      reveal(byId('c-badge'), local, two + 0.9, 0.6);
      return;
    }
  }

  function setTime(t) {
    const total = TIMELINE.total;
    t = clamp(t, 0, total);
    lastT = t;
    const scenes = TIMELINE.scenes;
    let idx = 0;
    for (let i = 0; i < scenes.length; i++) {
      if (t + 1e-6 >= scenes[i].start) idx = i;
    }
    activate(idx);
    const sc = scenes[idx];
    const local = t - sc.start;
    sceneTitle(idx, sc, local);

    const bar = byId('progressBar');
    bar.setAttribute('width', (1792 * t / total).toFixed(2));
    const num = String(idx + 1).padStart(2, '0');
    const an = byId('actNum');
    const al = byId('actLabel');
    if (an.textContent !== num) an.textContent = num;
    if (al.textContent !== sc.label) al.textContent = sc.label;

    const caps = sc.captions || [];
    const sw = sc.caption_switch !== undefined ? sc.caption_switch : 1e9;
    const text = local < sw ? (caps[0] || '') : (caps[1] || caps[0] || '');
    const ctext = byId('captionText');
    if (ctext.textContent !== text) ctext.textContent = text;
    const captionSize = text.length > 30 ? 27 : text.length > 22 ? 31 : 39;
    if (ctext.getAttribute('font-size') !== String(captionSize)) {
      ctext.setAttribute('font-size', String(captionSize));
    }
    const kicker = String(idx + 1).padStart(2, '0') + ' / ' + scenes.length + '  ·  旁白同步';
    const ck = byId('capKicker');
    if (ck.textContent !== kicker) ck.textContent = kicker;
  }

  window.setTime = setTime;
  window.__TIMELINE__ = TIMELINE;
  setTime(0);
})();