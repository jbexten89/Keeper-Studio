// Keeper Studio UI — extract. Plain scripts sharing one global scope, loaded in order by index.html.
'use strict';
/* ============================================================= Extract ==== */
// "today", "yesterday", "3 days ago" for a time in ms.
function ago(t) { const d = Math.floor((Date.now() - t) / 864e5); return !t ? '' : d <= 0 ? 'today' : d === 1 ? 'yesterday' : `${d} days ago`; }
const Cut = {
  scope: 'all', outDir: '', outCustom: false, existing: {}, job: null, jobState: null, result: null, ready: null, view: 'cut', errors: [],
  quality: 'best', device: 'auto', status: null, qLoaded: false, refined: {},
  async libraryLoaded() {
    this.result = null; this.existing = {}; this.errors = [];
    const saved = S.root ? await DB.get('kv', 'cutout|' + S.root).catch(() => null) : null;
    this.outCustom = !!saved; this.outDir = saved || (S.root ? `${S.root}_cutouts` : '');
  },
  async refresh() {
    if (!this.qLoaded) { this.qLoaded = true; const q = await DB.get('kv', 'cutout|quality').catch(() => null); if (q === 'best' || q === 'fast') this.quality = q; const dv = await DB.get('kv', 'cutout|device').catch(() => null); if (['auto', 'gpu', 'cpu'].includes(dv)) this.device = dv; }
    try { this.status = await api('/api/cutout/status', {}); this.ready = !!this.status.ready[this.quality]; } catch {}
    this.warm();
    if (this.outDir && S.photos.length) {
      try { this.existing = (await api('/api/cutout/existing', { paths: S.photos.map(p => p.path), out_dir: this.outDir })).existing; } catch {}
      try { this.refined = Object.fromEntries((await api('/api/refine/info', { paths: Object.keys(this.existing), out_dir: this.outDir })).refined.map(p => [p, true])); } catch {}
    }
    if (S.module === 'cutout') this.render();
  },
  // With photos selected, Extract works on the selection, not the whole filmstrip.
  enter() { if (S.selected.size && !this.job) this.scope = 'selected'; this.refresh(); this.render(); },
  render() { renderView(); renderLeft(); renderRight(); },
  // Load the model in the background while you pick photos, so Extract starts right away.
  warm() { if (this.ready && !this.job) api('/api/cutout/warm', { quality: this.quality, device: this.device }).catch(() => {}); },
  setDevice(d) { this.device = d; DB.put('kv', 'cutout|device', d).catch(() => {}); this.warm(); renderLeft(); },
  gpuOk() { return !!(this.status && this.status.gpu && this.status.gpu.available); },
  // Where Extract runs, and the timer: each run's seconds per photo, kept for comparing.
  deviceHTML() {
    const g = this.status && this.status.gpu, ok = this.gpuOk();
    const T = prefs.cutTimes || {}, fmtS = v => v == null ? '' : v < 10 ? v.toFixed(1) + ' s' : Math.round(v) + ' s';
    const row = (q, d) => { const t = T[`${q}|${d}`]; return t ? `<div class="spd-row"><span>${d === 'gpu' ? 'Graphics card' : 'CPU'}</span><b>${fmtS(t.per)}</b><i>a photo · ${plural(t.n, 'photo')} ${ago(t.at)}</i></div>` : ''; };
    const q = this.quality, a = T[`${q}|gpu`], c = T[`${q}|cpu`];
    const cmp = a && c && a.per > 0 ? `<div class="spd-x">Graphics card is <b>${(c.per / a.per).toFixed(1)}×</b> ${c.per >= a.per ? 'faster' : 'slower'} with ${q === 'best' ? 'Best' : 'Fast'}</div>` : '';
    return `<div class="pad">${segHTML('cutDevice', this.device, [['auto', 'Auto'], ['gpu', 'Graphics card'], ['cpu', 'CPU']])}
      <div class="hint tight" style="margin-top:6px">${!this.status ? 'Checking…' : ok ? `Graphics card found (${esc(g.engine)}). Auto uses it.` : 'No graphics card this app can use was found, so everything runs on the CPU.'}</div>
      ${row(q, 'gpu') || row(q, 'cpu') ? `<div class="spd">${row(q, 'gpu')}${row(q, 'cpu')}${cmp}</div>` : `<div class="hint tight">Run Extract to time it. Try both to compare.</div>`}</div>`;
  },
  setQuality(q) { this.quality = q; DB.put('kv', 'cutout|quality', q).catch(() => {}); this.ready = this.status ? !!this.status.ready[q] : null; this.warm(); renderLeft(); },
  qualityHTML() {
    const st = this.status, m = st && st.models[this.quality], free = st && st.free_gb;
    const about = this.quality === 'best'
      ? 'BiRefNet: the cleanest edges on hair and pom-poms. Slower, and needs about 7 GB of free memory while it runs.'
      : 'ISNet: a few seconds a photo and about 3 GB of memory. Edges on loose hair are softer.';
    const model = !st ? 'Checking…' : st.ready[this.quality] ? `${m.label} model ready` : `${m.label} model downloads on first use (about ${m.mb} MB)`;
    const low = free != null && m && free < m.ram_gb;
    return `<div class="pad">${segHTML('cutQuality', this.quality, [['best', 'Best'], ['fast', 'Fast']])}
      <div class="hint tight" style="margin-top:6px">${about}</div>
      <div class="model-line"><span class="st-dot ${st && st.ready[this.quality] ? 'ok' : 'none'}"></span>${esc(model)}</div>
      ${free != null ? `<div class="model-line ${low ? 'warn' : ''}"><span class="st-dot ${low ? 'warn' : 'ok'}"></span>Free memory now: ${free.toFixed(1)} GB${low ? ' · close other programs or use Fast' : ''}</div>` : ''}</div>`;
  },
  left() {
    const list = scopeList(this.scope);
    const html = sectionHTML('cu-scope', 'Photos', `<div class="pad">${segHTML('cutScope', this.scope, [['all', `Filmstrip · ${S.view.length}`], ['selected', `Selected · ${S.selected.size}`]])}</div>`)
      + sectionHTML('cu-out', 'Save extracted photos to', `<div class="pad"><div class="pathrow"><span class="path" title="${esc(this.outDir)}">${esc(this.outDir || 'Open a folder first')}</span></div>
        <div class="btn-row"><button class="btn sm" data-cut="out-change">Change…</button>${this.outCustom ? '<button class="btn sm" data-cut="out-default">Use default</button>' : ''}</div>
        <div class="hint tight">Each photo becomes a PNG with a transparent background, named like the original.</div></div>`)
      + sectionHTML('cu-quality', 'Quality', this.qualityHTML())
      + sectionHTML('cu-device', 'Run on', this.deviceHTML());
    let foot = '';
    const clock = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
    if (this.job && this.jobState && !this.jobState.finished) foot = progressHTML(this.jobState, 'Extracting') + `<div class="spd-live">⏱ ${clock((Date.now() - this.t0) / 1000)}${this.jobState.device ? ` · on the ${this.jobState.device === 'gpu' ? 'graphics card' : 'CPU'}` : ''}</div>`;
    else if (this.result) { const R = this.result; foot = `<div class="job-card done"><div class="job-top"><b>${R.cancelled ? 'Stopped' : 'Done'}</b>${R.seconds != null ? `<span class="spd-done">⏱ ${clock(R.seconds)}</span>` : ''}</div><div class="hint tight">${plural(R.ok, 'photo')} extracted${this.errors.length ? ` · ${this.errors.length} failed` : ''}${R.per_photo ? ` · ${R.per_photo < 10 ? R.per_photo.toFixed(1) : Math.round(R.per_photo)} s a photo on the ${R.device === 'gpu' ? 'graphics card' : 'CPU'}` : ''}.${R.load_seconds > 1 ? ` Loading the model took ${Math.round(R.load_seconds)} s more.` : ''}</div><div class="btn-row"><button class="btn sm" data-cut="open-out">Open folder</button></div></div>`; }
    $('#left').innerHTML = `<div class="scroll">${html}</div><div class="left-foot col">${foot}<button class="btn primary big" data-cut="run" ${this.job || !list.length ? 'disabled' : ''}>Extract (${list.length})</button></div>`;
  },
  right() {
    if (Rf.on) { $('#right').innerHTML = `<div class="scroll">${Rf.right()}</div>`; return; }
    const p = S.byId.get(S.active);
    $('#right').innerHTML = `<div class="scroll">${sectionHTML('cu-about', 'About', `<div class="hint">Cuts the subject out of each photo with BiRefNet, the same model PhotoExtractor uses — clean edges on hair and pom-poms. It runs on this computer; nothing is uploaded.</div>`)}
      ${p ? sectionHTML('cu-this', 'This photo', `<div class="hint">${this.existing[p.path] ? `Extracted: ${esc(baseName(this.existing[p.path]))}` : 'Not extracted yet.'}</div>${this.existing[p.path] ? `<div class="pad"><div class="btn-row"><button class="btn sm primary" data-cut="refine" title="Brush parts back in or away">Fine-tune…</button><button class="btn sm" data-cut="reveal-one">Show in folder</button></div>${this.refined[p.path] ? '<div class="hint tight">Has your brush fixes. Re-running Extract keeps them.</div>' : ''}</div>` : ''}`) : ''}
      ${this.errors.length ? sectionHTML('cu-err', `Problems · ${this.errors.length}`, this.errors.map(e => `<div class="hint"><b>${esc(baseName(e.path))}</b><br>${esc(e.error)}</div>`).join('')) : ''}</div>`;
  },
  center() {
    const v = $('#modView'); v.dataset.mod = 'cutout';
    if (Rf.on) return Rf.center(v);
    const p = S.byId.get(S.active);
    if (!p) { v.innerHTML = '<div class="msg">Select a photo in the filmstrip.</div>'; return; }
    const cut = this.existing[p.path]; const showCut = cut && this.view === 'cut';
    v.innerHTML = `<div class="cut-stage ${showCut ? 'checker' : ''}"><img src="${showCut ? fileUrl(cut, this.stamp || 1) : previewUrl(p.path, 2048)}" alt=""></div>
      <div class="cut-hud">${cut ? segHTML('cutView', this.view, [['orig', 'Original'], ['cut', 'Extracted']]) + '<button class="btn sm" data-cut="refine">Fine-tune…</button>' : '<span class="muted small">This photo hasn’t been extracted yet</span>'}<span class="hud-name">${esc(p.name)}</span></div>`;
  },
  modbar() { $('#modbar').innerHTML = Rf.on ? `<span class="muted small">E erase · R restore · X swap · [ ] size · Alt plain brush · \\ original · Enter save · Esc done</span><div class="tb-spacer"></div>` : `<span class="muted small">← → step through photos · press Extract to process the photos on the left · Fine-tune to brush edges</span><div class="tb-spacer"></div>`; },
  async setOut(path, custom) {
    this.outDir = path; this.outCustom = custom;
    if (S.root) { if (custom) DB.put('kv', 'cutout|' + S.root, path).catch(() => {}); else DB.del('kv', 'cutout|' + S.root).catch(() => {}); }
    this.refresh();
  },
  // Checks before a long run: low memory for Best, or a big batch.
  async run() {
    const list = scopeList(this.scope); if (!list.length || this.job) return;
    try { this.status = await api('/api/cutout/status', {}); } catch {}
    const st = this.status, m = st && st.models[this.quality], free = st && st.free_gb;
    const ask = (title, sub, buttons) => openModal(`<h3>${esc(title)}</h3><p class="muted">${sub}</p><div class="m-actions"><button class="btn" data-close>Cancel</button>${buttons}</div>`,
      card => card.addEventListener('click', e => { const b = e.target.closest('[data-go]'); if (!b) return; closeModal(); if (b.dataset.go === 'fast') this.setQuality('fast'); this.run2(list, b.dataset.go === 'more'); }));
    if (this.quality === 'best' && free != null && m && free < m.ram_gb) {
      return ask('Not much free memory', `Best needs about ${m.ram_gb} GB of free memory and this computer has ${free.toFixed(1)} GB free right now. It may run very slowly. Close other programs, or use Fast (about 3 GB).`,
        `<button class="btn" data-go="more">Run Best anyway</button><button class="btn primary" data-go="fast">Use Fast</button>`);
    }
    this.run2(list, false);
  },
  async run2(list, checked) {
    if (list.length > 5 && !checked) {
      const [lo, hi] = this.quality === 'best' ? [15, 45] : [3, 10];
      const mins = n => n < 90 ? `${Math.round(n)} seconds` : `${Math.round(n / 60)} minutes`;
      return openModal(`<h3>Extract ${list.length} photos?</h3><p class="muted">With ${this.quality === 'best' ? 'Best' : 'Fast'} that's roughly ${mins(list.length * lo)} to ${mins(list.length * hi)}, depending on the computer. The progress card shows the time left, and Cancel stops after the current photo.${this.scope === 'all' ? '<br><br>This is the whole filmstrip. To do just some photos, select them and choose Selected.' : ''}</p>
        <div class="m-actions"><button class="btn" data-close>Cancel</button><button class="btn primary" data-go>Extract ${list.length}</button></div>`,
        card => $('[data-go]', card).addEventListener('click', () => { closeModal(); this.run2(list, true); }));
    }
    let id; try { id = (await api('/api/cutout/run', { paths: list.map(p => p.path), out_dir: this.outDir, quality: this.quality, device: this.device })).job; } catch (e) { return toast(esc(e.message)); }
    this.t0 = Date.now(); clearInterval(this.tick); this.tick = setInterval(() => { if (S.module === 'cutout' && this.job) { const el = $('#left .spd-live'); if (el) el.firstChild.textContent = el.firstChild.textContent.replace(/⏱ [\d:]+/, `⏱ ${Math.floor((Date.now() - this.t0) / 60000)}:${String(Math.floor((Date.now() - this.t0) / 1000) % 60).padStart(2, '0')}`); } }, 1000);
    this.job = id; this.errors = []; this.result = null; this.jobState = { id, busy: true, total: list.length, done: 0, message: 'Getting the model ready…' }; renderLeft();
    const fin = await pollJob(id, s => {
      this.jobState = s;
      for (const it of s.items) { if (it.output) this.existing[it.path] = it.output; else this.errors.push(it); }
      this.stamp = Date.now();
      if (S.module === 'cutout') { renderLeft(); if (s.items.some(it => it.path === (S.byId.get(S.active) || {}).path)) renderView(); }
    });
    this.job = null; this.jobState = null; clearInterval(this.tick); this.refresh();
    if (fin.error) { this.render(); return toast('Extract failed: ' + esc(fin.error), 6000); }
    this.result = fin.result;
    if (fin.result.per_photo && fin.result.ok >= 1) { prefs.cutTimes = { ...(prefs.cutTimes || {}), [`${fin.result.quality}|${fin.result.device}`]: { per: fin.result.per_photo, n: fin.result.ok, at: Date.now() } }; savePrefs(); }
    this.render();
    toast(`${plural(fin.result.ok, 'photo')} extracted <button class="toast-link" onclick="reveal(${esc(JSON.stringify(fin.result.out_dir))})">Show</button>`, 5000);
  },
  key(e, k) { return Rf.key(e, k); },
};


/* ============================================ Extract · Refine (brushes) ==== */
// Brush the cut-out back (Restore) or away (Erase). Edge-aware: the brush only takes
// pixels close in colour to the spot under its centre, so it follows edges (hold Alt for a plain brush).
const Rf = {
  on: false, s: null, mode: 'erase', size: 60, soft: 30, edge: true, tol: 45, view: 'red', busy: false,
  k: 1, ox: 0, oy: 0, cursor: null, space: false, panning: null, compare: false, painting: null,
  async open() {
    const p = S.byId.get(S.active); if (!p || !Cut.existing[p.path]) return;
    let r; try { r = await api('/api/refine/load', { path: p.path, out_dir: Cut.outDir }); } catch (e) { return toast(esc(e.message)); }
    const load = url => new Promise((ok, no) => { const im = new Image(); im.onload = () => ok(im); im.onerror = no; im.src = url; });
    const [src, auto, edits] = await Promise.all([load(fileUrl(r.src, r.stamp)), load(fileUrl(r.auto, r.stamp)), r.edits ? load(fileUrl(r.edits, r.stamp)) : null]);
    const W = r.w, H = r.h, px = im => { const c = document.createElement('canvas'); c.width = W; c.height = H; const g = c.getContext('2d'); g.drawImage(im, 0, 0, W, H); return g.getImageData(0, 0, W, H).data; };
    const sp = px(src), ap = px(auto), n = W * H;
    const rgb = new Uint8ClampedArray(n * 3), base = new Uint8Array(n), delta = new Int16Array(n);
    for (let i = 0; i < n; i++) { rgb[i * 3] = sp[i * 4]; rgb[i * 3 + 1] = sp[i * 4 + 1]; rgb[i * 3 + 2] = sp[i * 4 + 2]; base[i] = ap[i * 4]; }
    if (edits) { const ep = px(edits); for (let i = 0; i < n; i++) delta[i] = ep[i * 4] - ep[i * 4 + 1]; }
    const off = document.createElement('canvas'); off.width = W; off.height = H;
    this.s = { path: p.path, W, H, rgb, base, delta, off, img: off.getContext('2d').createImageData(W, H), undo: [], redo: [], dirty: false, srcImg: src };
    if (!this.sizeSet) { this.size = Math.round(Math.max(W, H) / 40); this.sizeSet = true; }
    this.on = true; this.repaint(0, 0, W, H); Cut.render(); Cut.modbar(); this.fit();
  },
  close(force) {
    if (!force && this.s && this.s.dirty) {
      return openModal(`<h3>Keep your brushing?</h3><p class="muted">You changed this cut-out and haven't saved.</p><div class="m-actions"><button class="btn" data-close>Keep brushing</button><button class="btn" data-rf-go="drop">Don't save</button><button class="btn primary" data-rf-go="save">Save</button></div>`,
        card => card.addEventListener('click', e => { const b = e.target.closest('[data-rf-go]'); if (!b) return; closeModal(); if (b.dataset.rfGo === 'save') this.save(true); else this.close(true); }));
    }
    this.on = false; this.s = null; Cut.render(); Cut.modbar();
  },
  alpha(i) { const v = this.s.base[i] + this.s.delta[i]; return v < 0 ? 0 : v > 255 ? 255 : v; },
  // rebuild the on-screen picture for a rectangle
  repaint(x0, y0, x1, y1) {
    const s = this.s, d = s.img.data, W = s.W, red = this.view === 'red';
    x0 = Math.max(0, x0 | 0); y0 = Math.max(0, y0 | 0); x1 = Math.min(W, Math.ceil(x1)); y1 = Math.min(s.H, Math.ceil(y1));
    for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) {
      const i = y * W + x, a = this.alpha(i), j = i * 4, r = s.rgb[i * 3], g = s.rgb[i * 3 + 1], b = s.rgb[i * 3 + 2];
      if (red) { const t = (255 - a) / 255 * .6; d[j] = r * (1 - t) + 255 * t; d[j + 1] = g * (1 - t) + 40 * t; d[j + 2] = b * (1 - t) + 40 * t; d[j + 3] = 255; }
      else { d[j] = r; d[j + 1] = g; d[j + 2] = b; d[j + 3] = a; }
    }
    if (x1 > x0 && y1 > y0) s.off.getContext('2d').putImageData(s.img, 0, 0, x0, y0, x1 - x0, y1 - y0);
  },
  fit() {
    const cv = $('#rfCanvas'); if (!cv || !this.s) return;
    const r = cv.parentElement.getBoundingClientRect(); cv.width = r.width * devicePixelRatio; cv.height = r.height * devicePixelRatio;
    this.k = Math.min(cv.width / this.s.W, cv.height / this.s.H) * .94;
    this.ox = (cv.width - this.s.W * this.k) / 2; this.oy = (cv.height - this.s.H * this.k) / 2; this.draw();
  },
  draw() {
    const cv = $('#rfCanvas'), s = this.s; if (!cv || !s) return;
    const g = cv.getContext('2d'); g.setTransform(1, 0, 0, 1, 0, 0);
    g.fillStyle = '#0B0C0F'; g.fillRect(0, 0, cv.width, cv.height);
    g.setTransform(this.k, 0, 0, this.k, this.ox, this.oy);
    if (!this.compare && this.view !== 'red') {
      if (this.view === 'checker') { if (!this.pat) { const c = document.createElement('canvas'); c.width = c.height = 24; const q = c.getContext('2d'); q.fillStyle = '#2a2d33'; q.fillRect(0, 0, 24, 24); q.fillStyle = '#3a3e45'; q.fillRect(0, 0, 12, 12); q.fillRect(12, 12, 12, 12); this.pat = g.createPattern(c, 'repeat'); } g.fillStyle = this.pat; }
      else g.fillStyle = this.view === 'white' ? '#fff' : '#000';
      g.fillRect(0, 0, s.W, s.H);
    }
    g.imageSmoothingEnabled = this.k < 2;
    g.drawImage(this.compare ? s.srcImg : s.off, 0, 0, s.W, s.H);
    if (this.cursor && !this.space && !this.panning && !this.compare) {
      const { x, y } = this.cursor; g.lineWidth = 1.5 / this.k;
      g.strokeStyle = this.mode === 'erase' ? '#E3A04F' : '#2F9BFF'; g.beginPath(); g.arc(x, y, this.size / 2, 0, Math.PI * 2); g.stroke();
      g.strokeStyle = 'rgba(0,0,0,.6)'; g.beginPath(); g.arc(x, y, this.size / 2 + 1.5 / this.k, 0, Math.PI * 2); g.stroke();
      if (this.edge && !this.altDown) { g.fillStyle = g.strokeStyle = '#fff'; g.beginPath(); g.arc(x, y, 2.5 / this.k, 0, Math.PI * 2); g.fill(); }
    }
  },
  toImg(e) { const cv = $('#rfCanvas'), r = cv.getBoundingClientRect(); const cx = (e.clientX - r.left) * devicePixelRatio, cy = (e.clientY - r.top) * devicePixelRatio; return { x: (cx - this.ox) / this.k, y: (cy - this.oy) / this.k, cx, cy }; },
  // one dab of the brush
  dab(x, y, plain) {
    const s = this.s, W = s.W, rad = this.size / 2, core = Math.max(0, 1 - this.soft / 100) * rad;
    const x0 = Math.max(0, Math.floor(x - rad)), x1 = Math.min(W, Math.ceil(x + rad)), y0 = Math.max(0, Math.floor(y - rad)), y1 = Math.min(s.H, Math.ceil(y + rad));
    const ci = (Math.round(clamp(y, 0, s.H - 1)) * W + Math.round(clamp(x, 0, W - 1))) * 3;
    const cr = s.rgb[ci], cg = s.rgb[ci + 1], cb = s.rgb[ci + 2], tol = this.tol, edge = this.edge && !plain;
    const erase = this.mode === 'erase';
    for (let yy = y0; yy < y1; yy++) for (let xx = x0; xx < x1; xx++) {
      const dd = Math.hypot(xx + .5 - x, yy + .5 - y); if (dd > rad) continue;
      let w = dd <= core ? 1 : 1 - (dd - core) / Math.max(1e-3, rad - core);
      const i = yy * W + xx;
      if (edge) {
        const k3 = i * 3, cd = Math.hypot(s.rgb[k3] - cr, s.rgb[k3 + 1] - cg, s.rgb[k3 + 2] - cb);
        w *= cd <= tol ? 1 : cd >= tol * 2 ? 0 : 1 - (cd - tol) / tol;
      }
      if (w <= 0) continue;
      const a = this.alpha(i), na = erase ? a * (1 - w) : a + (255 - a) * w;
      s.delta[i] = Math.round(na) - s.base[i];
    }
    const b = this.painting.box; b[0] = Math.min(b[0], x0); b[1] = Math.min(b[1], y0); b[2] = Math.max(b[2], x1); b[3] = Math.max(b[3], y1);
    this.repaint(x0, y0, x1, y1);
  },
  begin(pt, plain) {
    const s = this.s; s.before = s.before && s.before.length === s.delta.length ? s.before : new Int16Array(s.delta.length);
    s.before.set(s.delta);
    this.painting = { last: pt, plain, box: [1e9, 1e9, -1, -1] }; this.dab(pt.x, pt.y, plain); this.draw();
  },
  end() {
    const P = this.painting; if (!P) return; this.painting = null;
    const s = this.s, [x0, y0, x1, y1] = P.box; if (x1 < 0) return;
    const w = x1 - x0, h = y1 - y0, old = new Int16Array(w * h);
    for (let y = 0; y < h; y++) old.set(s.before.subarray((y0 + y) * s.W + x0, (y0 + y) * s.W + x0 + w), y * w);
    s.undo.push({ x0, y0, w, h, data: old }); if (s.undo.length > 40) s.undo.shift(); s.redo = []; s.dirty = true; renderRight();
  },
  swapPatch(from, to) {
    const s = this.s, u = from.pop(); if (!u) return;
    const cur = new Int16Array(u.w * u.h);
    for (let y = 0; y < u.h; y++) { const o = (u.y0 + y) * s.W + u.x0; cur.set(s.delta.subarray(o, o + u.w), y * u.w); s.delta.set(u.data.subarray(y * u.w, (y + 1) * u.w), o); }
    to.push({ x0: u.x0, y0: u.y0, w: u.w, h: u.h, data: cur }); s.dirty = true;
    this.repaint(u.x0, u.y0, u.x0 + u.w, u.y0 + u.h); this.draw(); renderRight();
  },
  async save(thenClose) {
    const s = this.s; if (!s || this.busy) return;
    this.busy = true; renderRight();
    const c = document.createElement('canvas'); c.width = s.W; c.height = s.H; const g = c.getContext('2d'), im = g.createImageData(s.W, s.H), d = im.data;
    for (let i = 0; i < s.delta.length; i++) { const v = s.delta[i]; d[i * 4] = v > 0 ? v : 0; d[i * 4 + 1] = v < 0 ? -v : 0; d[i * 4 + 3] = 255; }
    g.putImageData(im, 0, 0);
    try {
      const r = await api('/api/refine/save', { path: s.path, out_dir: Cut.outDir, edits: c.toDataURL('image/png') });
      Cut.stamp = r.stamp; Cut.refined[s.path] = true; s.dirty = false; toast('Cut-out saved');
      if (thenClose) this.close(true);
    } catch (e) { toast(esc(e.message), 5000); }
    this.busy = false; if (this.on) renderRight();
  },
  async reset() {
    const s = this.s; if (!s) return;
    openModal(`<h3>Start over?</h3><p class="muted">This removes all your brushing on this photo and goes back to Extract's own cut-out.</p><div class="m-actions"><button class="btn" data-close>Cancel</button><button class="btn primary" data-rf-go="reset">Start over</button></div>`,
      card => $('[data-rf-go]', card).addEventListener('click', async () => {
        closeModal();
        try { const r = await api('/api/refine/reset', { path: s.path, out_dir: Cut.outDir }); Cut.stamp = r.stamp; delete Cut.refined[s.path]; } catch (e) { return toast(esc(e.message)); }
        s.delta.fill(0); s.undo = []; s.redo = []; s.dirty = false; this.repaint(0, 0, s.W, s.H); this.draw(); renderRight();
      }));
  },
  setSize(v) { this.size = clamp(Math.round(v), 2, 900); this.draw(); const r = $('[data-rf-size]'); if (r) r.value = this.size; const b = $('#rfSizeVal'); if (b) b.textContent = this.size + ' px'; },
  setSoft(v) { this.soft = clamp(Math.round(v), 0, 100); const r = $('[data-rf-soft]'); if (r) r.value = this.soft; const b = $('#rfSoftVal'); if (b) b.textContent = this.soft + '%'; },
  setTol(v) { this.tol = clamp(Math.round(v), 5, 150); const b = $('#rfTolVal'); if (b) b.textContent = this.tol; },
  setMode(m) { this.mode = m; this.draw(); renderRight(); },
  setView(v) { this.view = v; const s = this.s; if (s) { this.repaint(0, 0, s.W, s.H); this.draw(); } renderRight(); },
  center(v) {
    v.innerHTML = `<div class="rf-stage"><canvas id="rfCanvas"></canvas></div>`;
    const cv = $('#rfCanvas');
    requestAnimationFrame(() => this.fit());
    cv.addEventListener('pointerdown', e => {
      if (!this.s) return; e.preventDefault(); cv.setPointerCapture(e.pointerId);
      const pt = this.toImg(e);
      if (this.space || e.button === 1) { this.panning = { x: pt.cx, y: pt.cy, ox: this.ox, oy: this.oy }; this.draw(); return; }
      if (e.button !== 0) return;
      this.begin(pt, e.altKey);
    });
    cv.addEventListener('pointermove', e => {
      if (!this.s) return; const pt = this.toImg(e); this.cursor = pt; this.altDown = e.altKey;
      if (this.panning) { this.ox = this.panning.ox + pt.cx - this.panning.x; this.oy = this.panning.oy + pt.cy - this.panning.y; return this.draw(); }
      const P = this.painting;
      if (P) {
        const d = Math.hypot(pt.x - P.last.x, pt.y - P.last.y), step = Math.max(1, this.size * .15);
        for (let t = step; t <= d; t += step) this.dab(P.last.x + (pt.x - P.last.x) * t / d, P.last.y + (pt.y - P.last.y) * t / d, P.plain);
        if (d >= step) P.last = pt;
      }
      this.draw();
    });
    const up = () => { if (this.panning) { this.panning = null; this.draw(); } else this.end(); };
    cv.addEventListener('pointerup', up); cv.addEventListener('pointercancel', up);
    cv.addEventListener('pointerleave', () => { this.cursor = null; this.draw(); });
    cv.addEventListener('wheel', e => {
      e.preventDefault(); const pt = this.toImg(e), f = e.deltaY < 0 ? 1.15 : 1 / 1.15;
      const k = clamp(this.k * f, .05, 16); this.ox = pt.cx - (pt.cx - this.ox) * k / this.k; this.oy = pt.cy - (pt.cy - this.oy) * k / this.k; this.k = k; this.draw();
    }, { passive: false });
    cv.style.cursor = 'none';
  },
  right() {
    const s = this.s;
    return sectionHTML('rf-tools', 'Fine-tune the cut-out', `<div class="pad">${segHTML('rfMode', this.mode, [['restore', 'Restore <kbd>R</kbd>'], ['erase', 'Erase <kbd>E</kbd>']])}</div>
        <div class="slider-row"><span>Size</span><input type="range" min="2" max="600" value="${this.size}" data-rf-size><b id="rfSizeVal">${this.size} px</b></div>
        <div class="slider-row" title="How gradually the brush fades at its edge"><span>Softness</span><input type="range" min="0" max="100" value="${this.soft}" data-rf-soft><b id="rfSoftVal">${this.soft}%</b></div>
        <label class="chk pad-x"><input type="checkbox" data-rf-edge ${this.edge ? 'checked' : ''}> Edge-aware <span class="muted small">(hold Alt for a plain brush)</span></label>
        ${this.edge ? `<div class="slider-row" title="How different a colour can be from the spot under the brush centre and still be painted"><span>Tolerance</span><input type="range" min="5" max="150" value="${this.tol}" data-rf-tol><b id="rfTolVal">${this.tol}</b></div>` : ''}
        <div class="hint tight pad-x">${this.mode === 'erase' ? 'Put the brush centre on what should go (wall, floor) and sweep along the edge.' : 'Put the brush centre on what should come back (arm, hair, ball) and sweep along the edge.'}</div>`)
      + sectionHTML('rf-view', 'Show', `<div class="pad">${segHTML('rfView', this.view, [['red', 'Red'], ['checker', 'Checker'], ['black', 'Black'], ['white', 'White']])}</div>
        <div class="hint tight pad-x">Red shades what's cut away. Hold <kbd>\\</kbd> to see the original photo.</div>`)
      + `<div class="pad"><div class="btn-row"><button class="btn sm" data-rf="undo" ${s && s.undo.length ? '' : 'disabled'}>Undo</button><button class="btn sm" data-rf="redo" ${s && s.redo.length ? '' : 'disabled'}>Redo</button><button class="btn sm" data-rf="reset">Start over</button></div>
        <div class="btn-row" style="margin-top:8px"><button class="btn" data-rf="close">${s && s.dirty ? 'Cancel' : 'Done'}</button><button class="btn primary" data-rf="save" ${this.busy || !(s && s.dirty) ? 'disabled' : ''}>${this.busy ? 'Saving…' : 'Save  ⏎'}</button></div></div>
        <div class="hint pad-x"><kbd>[</kbd> <kbd>]</kbd> size · <kbd>Shift</kbd>+<kbd>[</kbd> <kbd>]</kbd> softness · <kbd>X</kbd> swap brush · wheel zoom · <kbd>Space</kbd>+drag pan · <kbd>F</kbd> fit · <kbd>Ctrl</kbd>+<kbd>Z</kbd> undo</div>`;
  },
  key(e, k) {
    if (!this.on) return false;
    const mod = e.ctrlKey || e.metaKey;
    if (mod && k === 'z') { e.shiftKey ? this.swapPatch(this.s.redo, this.s.undo) : this.swapPatch(this.s.undo, this.s.redo); return true; }
    if (mod && k === 'y') { this.swapPatch(this.s.redo, this.s.undo); return true; }
    if (mod) return false;
    if (e.type === 'keyup') return false;
    if (k === 'e') { this.setMode('erase'); return true; }
    if (k === 'r') { this.setMode('restore'); return true; }
    if (k === 'x') { this.setMode(this.mode === 'erase' ? 'restore' : 'erase'); return true; }
    if (k === 'f' || e.key === '0') { this.fit(); return true; }
    if (e.key === '{' || (e.key === '[' && e.shiftKey)) { this.setSoft(this.soft + 10); return true; }
    if (e.key === '}' || (e.key === ']' && e.shiftKey)) { this.setSoft(this.soft - 10); return true; }
    if (e.key === '[') { this.setSize(this.size / 1.15); return true; }
    if (e.key === ']') { this.setSize(this.size * 1.15); return true; }
    if (e.key === ' ') { if (!this.space) { this.space = true; this.draw(); } return true; }
    if (e.key === '\\') { if (!this.compare) { this.compare = true; this.draw(); } return true; }
    if (e.key === 'Enter') { this.save(false); return true; }
    if (e.key === 'Escape') { this.close(); return true; }
    return ['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown'].includes(e.key);   // no stepping photos mid-brush
  },
  keyup(e) {
    if (!this.on) return;
    if (e.key === ' ') { this.space = false; this.draw(); }
    if (e.key === '\\') { this.compare = false; this.draw(); }
    if (e.key === 'Alt') { this.altDown = false; this.draw(); }
  },
};
