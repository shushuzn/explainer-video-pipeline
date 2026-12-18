/* Generic timeline-driven animation for the template SVG.
   - TIMELINE is declared by the generated SVG before this script runs.
   - Every element carrying data-beat="<key>" is revealed at scene.beats[key] (seconds, local to the scene).
   - No scene-specific ids or hard-coded beats live here. */
(function () {
  const sceneEls = Array.from(document.querySelectorAll('.scene'));
  const byId = (id) => document.getElementById(id);
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const ease = (p) => 1 - Math.pow(1 - p, 3);
  const FADE = 0.55;

  const beatsByScene = sceneEls.map((el) => Array.from(el.querySelectorAll('[data-beat]')));
  const opCache = new WeakMap();
  function setOp(el, p) {
    const v = Math.round(clamp(p, 0, 1) * 1000) / 1000;
    if (opCache.get(el) === v) return;
    opCache.set(el, v);
    el.style.opacity = String(v);
  }

  const ctext = byId('captionText');
  const ck = byId('capKicker');
  const an = byId('actNum');
  const al = byId('actLabel');
  const bar = byId('progressBar');
  let active = -1;
  let lastT = 0;

  function activate(i) {
    if (active === i) return;
    sceneEls.forEach((el, k) => el.classList.toggle('active', k === i));
    active = i;
  }

  function setTime(t) {
    const total = TIMELINE.total;
    t = clamp(t, 0, total);
    lastT = t;
    const scenes = TIMELINE.scenes;
    let idx = 0;
    for (let i = 0; i < scenes.length; i += 1) {
      if (t + 1e-6 >= scenes[i].start) idx = i;
    }
    activate(idx);
    const sc = scenes[idx];
    const local = t - sc.start;

    scenes.forEach((s, j) => {
      const on = j === idx;
      const beats = s.beats || {};
      beatsByScene[j].forEach((el) => {
        if (!on) { setOp(el, 0); return; }
        const key = el.getAttribute('data-beat');
        const t0 = beats[key];
        if (t0 === undefined) { setOp(el, 1); return; }
        setOp(el, ease(clamp((local - t0) / FADE, 0, 1)));
      });
    });

    if (bar) bar.setAttribute('width', (1676 * t / total).toFixed(2));
    const num = String(idx + 1).padStart(2, '0') + '/' + String(scenes.length).padStart(2, '0');
    if (an && an.textContent !== num) an.textContent = num;
    if (al && al.textContent !== sc.label) al.textContent = sc.label;

    const caps = sc.captions || [];
    const sw = sc.caption_switch !== undefined ? sc.caption_switch : 1e9;
    const text = local < sw ? (caps[0] || '') : (caps[1] || caps[0] || '');
    if (ctext && ctext.textContent !== text) ctext.textContent = text;
    if (ctext) {
      const size = text.length > 34 ? 27 : text.length > 26 ? 31 : 39;
      const cur = ctext.getAttribute('font-size');
      if (cur !== String(size)) ctext.setAttribute('font-size', String(size));
    }
    const kicker = 'SCENE ' + String(idx + 1).padStart(2, '0') + ' · ' + sc.label;
    if (ck && ck.textContent !== kicker) ck.textContent = kicker;
  }

  window.setTime = setTime;
  window.__TIMELINE__ = TIMELINE;
  setTime(0);
})();
