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
      const left = byId('t-left');
      show(left);
      reveal(byId('t-formula'), local, bt('title', 0.8), 0.7);
      reveal(byId('t-graph-wrap'), local, 0.1, 0.7);
      reveal(byId('t-shell-dash'), local, bt('shell', 5.3), 0.8);
      reveal(byId('t-shell-label'), local, bt('shell', 5.3) + 0.35, 0.6);
      // title words stay readable from the first frame
      ['t-kicker', 't-title1', 't-title2', 't-sub'].forEach((id) => show(byId(id)));
      return;
    }
    if (idx === 1) {
      reveal(byId('pre-left'), local, 0.45, 0.7);
      reveal(byId('pre-right'), local, bt('algebra', 9.5), 0.7);
      reveal(byId('pre-note'), local, bt('note', 17.0), 0.6);
      return;
    }
    if (idx === 2) {
      show(byId('g-panel'));
      reveal(byId('g-graph-wrap'), local, bt('graph', 0.4), 0.7);
      reveal(byId('g-edge-label'), local, bt('ideal', 2.7) + 0.15, 0.5);
      reveal(byId('g-formula'), local, bt('ideal', 2.7), 0.7);
      reveal(byId('g-power-1'), local, bt('powers', 10.5), 0.6);
      reveal(byId('g-power-2'), local, bt('powers', 10.5) + 0.55, 0.6);
      const vs = byId('g-right').querySelector('circle');
      reveal(vs, local, bt('powers', 10.5) + 1.05, 0.4);
      return;
    }
    if (idx === 3) {
      const left = byId('d-left');
      show(left);
      reveal(byId('d-outer'), local, bt('include', 0.4), 0.7);
      reveal(byId('d-inner'), local, bt('define', 3.0), 0.7);
      reveal(byId('d-shell'), local, bt('measure', 10.55), 0.8);
      reveal(byId('d-shell-label'), local, bt('measure', 10.55) + 0.35, 0.6);
      reveal(byId('d-card1'), local, bt('define', 3.0) + 0.7, 0.6);
      reveal(byId('d-card2'), local, bt('zero', 13.95), 0.6);
      return;
    }
    if (idx === 4) {
      const seq = bt('seq', 0.4);
      ['s-box0', 's-arrow0', 's-box1', 's-arrow1', 's-box2'].forEach((id, k) => reveal(byId(id), local, seq + k * 0.18, 0.55));
      reveal(byId('s-exact'), local, seq + 1.25, 0.6);
      reveal(byId('s-impl'), local, bt('ineq', 5.7), 0.7);
      return;
    }
    if (idx === 5) {
      show(byId('b-left'));
      reveal(byId('b-cycle'), local, bt('cycle', 0.4), 0.7);
      reveal(byId('b-hood'), local, bt('neigh', 3.6), 0.7);
      reveal(byId('b-residual'), local, bt('sum', 9.9), 0.6);
      reveal(byId('b-formula'), local, bt('sum', 9.9), 0.7);
      reveal(byId('b-note1'), local, bt('sum', 9.9) + 0.9, 0.6);
      reveal(byId('b-note2'), local, bt('induct', 14.7), 0.6);
      return;
    }
    if (idx === 6) {
      show(byId('tools-center'));
      const keys = ['hall', 'cover', 'colon', 'exchange', 'ge'];
      const defs = [2.4, 3.8, 5.2, 7.5, 10.5];
      keys.forEach((k, i) => {
        const t0 = bt(k, defs[i]);
        reveal(byId('tl-' + k), local, t0, 0.45);
        reveal(byId('tool-' + k), local, t0 + 0.08, 0.6);
      });
      return;
    }
    if (idx === 7) {
      show(byId('three-left'));
      const lv = bt('levels', 0.4);
      reveal(byId('three-bar1'), local, lv, 0.6);
      reveal(byId('three-bar2'), local, lv + 0.45, 0.6);
      reveal(byId('three-bar3'), local, lv + 0.9, 0.6);
      const md = bt('modules', 5.1);
      reveal(byId('three-c1'), local, md, 0.6);
      reveal(byId('three-c2'), local, md + 0.5, 0.6);
      reveal(byId('three-c3'), local, md + 1.0, 0.6);
      reveal(byId('three-conn'), local, bt('support', 11.7), 0.5);
      reveal(byId('three-note'), local, bt('support', 11.7) + 0.2, 0.6);
      return;
    }
    if (idx === 8) {
      reveal(byId('w-card1'), local, bt('single', 0.4), 0.7);
      reveal(byId('w-c1'), local, bt('q', 1.8), 0.6);
      reveal(byId('w-card2'), local, bt('pair', 9.3), 0.7);
      return;
    }
    if (idx === 9) {
      show(byId('f-left'));
      reveal(byId('f-layer-q'), local, bt('first', 0.4), 0.6);
      reveal(byId('f-card1'), local, bt('split', 1.9), 0.6);
      reveal(byId('f-card2'), local, bt('betti', 3.3), 0.6);
      reveal(byId('f-card3'), local, bt('cm', 4.7), 0.6);
      return;
    }
    if (idx === 10) {
      show(byId('cm-left'));
      reveal(byId('cm-del'), local, bt('delete', 1.6), 0.6);
      reveal(byId('cm-orphan'), local, bt('deleted', 6.8), 0.55);
      reveal(byId('cm-cycle'), local, bt('delete', 1.6) + 0.45, 0.7);
      reveal(byId('cm-dom'), local, bt('dom', 3.5), 0.7);
      reveal(byId('cm-checks'), local, bt('iff', 10.4), 0.7);
      reveal(byId('cm-check'), local, bt('iff', 10.4) + 0.5, 0.5);
      reveal(byId('cm-formula'), local, bt('depth', 12.8), 0.7);
      return;
    }
    if (idx === 11) {
      show(byId('l-left'));
      reveal(byId('l-graph'), local, bt('local', 0.4), 0.7);
      ['1', '3', '5'].forEach((n) => reveal(byId('l-ind-' + n), local, bt('firstlayer', 6.3), 0.6));
      reveal(byId('l-count'), local, bt('firstlayer', 6.3) + 0.65, 0.6);
      reveal(byId('l-card1'), local, bt('compare', 9.5), 0.7);
      reveal(byId('l-card2'), local, bt('closure', 12.9), 0.7);
      reveal(byId('l-poly'), local, bt('poly', 17.2), 0.65);
      return;
    }
    if (idx === 12) {
      reveal(byId('e-beam'), local, bt('edge', 1.2), 0.6);
      reveal(byId('e-layer1'), local, bt('edge', 1.2) + 0.15, 0.6);
      const cp = bt('copies', 3.1);
      reveal(byId('e-layer2'), local, cp, 0.6);
      reveal(byId('e-arrow0'), local, cp + 0.3, 0.4);
      reveal(byId('e-layer3'), local, cp + 0.55, 0.6);
      reveal(byId('e-arrow1'), local, cp + 0.85, 0.4);
      reveal(byId('e-layer4'), local, cp + 1.1, 0.6);
      reveal(byId('e-arrow2'), local, cp + 1.4, 0.4);
      reveal(byId('e-ass'), local, bt('ass', 6.6), 0.7);
      reveal(byId('e-persist'), local, bt('persist', 9.7), 0.6);
      return;
    }
    if (idx === 13) {
      reveal(byId('c-kicker'), local, bt('problem', 0.4), 0.6);
      reveal(byId('c-line1'), local, bt('module', 7.3), 0.8);
      reveal(byId('c-line2'), local, bt('module', 7.3) + 0.55, 0.7);
      reveal(byId('c-flow'), local, bt('land', 8.4), 0.8);
      reveal(byId('c-badge'), local, bt('land', 8.4) + 0.8, 0.6);
      reveal(byId('c-cycle'), local, 0.2, 0.8);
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