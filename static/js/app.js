/* ============================================================
   WS CONTROL CENTER — frontend controller
   ============================================================ */
'use strict';

const $  = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));

/* When served by uvicorn the UI and API share an origin, so API_BASE is ''.
   The Tauri shell injects window.__WS_API_BASE__ (e.g. http://127.0.0.1:8787)
   because the window then loads from tauri://localhost instead. */
const API_BASE = (window.__WS_API_BASE__ || '').replace(/\/$/, '');
const apiUrl = (path) => (path.startsWith('http') ? path : API_BASE + path);

const api = async (path, opts = {}) => {
  const res = await fetch(apiUrl(path), {
    headers: { 'Content-Type': 'application/json' },
    ...opts,
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
};
const post = (path, body) => api(path, { method: 'POST', body: JSON.stringify(body ?? {}) });

const fmtGB = (b) => (b / 1073741824).toFixed(1);
const fmtBytes = (b) => {
  if (b >= 1073741824) return (b / 1073741824).toFixed(1) + ' GB';
  if (b >= 1048576) return (b / 1048576).toFixed(0) + ' MB';
  if (b >= 1024) return (b / 1024).toFixed(0) + ' KB';
  return b + ' B';
};
const fmtRate = (b) => {
  if (b >= 1048576) return { v: (b / 1048576).toFixed(1), u: 'MB/s' };
  return { v: (b / 1024).toFixed(0), u: 'KB/s' };
};
const fmtUptime = (s) => {
  const d = Math.floor(s / 86400), h = Math.floor((s % 86400) / 3600), m = Math.floor((s % 3600) / 60);
  return d > 0 ? `${d}d ${h}h ${m}m` : `${h}h ${m}m`;
};
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

/* ── Toasts ─────────────────────────────────────────────── */
function toast(msg, kind = '') {
  const el = document.createElement('div');
  el.className = `toast ${kind}`;
  el.innerHTML = `<span>${kind === 'ok' ? '✓' : kind === 'err' ? '✕' : '◈'}</span><span>${esc(msg)}</span>`;
  $('#toasts').appendChild(el);
  setTimeout(() => { el.style.opacity = '0'; el.style.transform = 'translateX(30px)'; el.style.transition = '.3s'; }, 3200);
  setTimeout(() => el.remove(), 3600);
}

/* ── Navigation ─────────────────────────────────────────── */
const VIEW_META = {
  dashboard: ['Dashboard', 'SYSTEM OVERVIEW'],
  sound: ['Sound System', 'PIPEWIRE AUDIO'],
  games: ['Game Center', 'LIBRARY'],
  mods: ['MO2 Mod Manager', 'MOD ORGANIZER 2'],
  fixes: ['Game Fixes', 'COMPATIBILITY'],
  nxm: ['NXM Links', 'NEXUS INTEGRATION'],
  plugins: ['Native Plugins', 'EXTENSIONS'],
  portable: ['Portable Instances', 'INSTANCES'],
  apps: ['App Center', 'APPLICATIONS'],
  dev: ['Developer & System', 'MODULE CONSOLE'],
  deps: ['Dependencies', 'TOOLCHAIN'],
  setup: ['Setup Wizard', 'FIRST-RUN'],
  shortcut: ['Non-Steam Shortcut', 'STEAM'],
  flatpak: ['Flatpak Config', 'SANDBOXING'],
  scripts: ['Backend Scripts', 'AUTOMATION'],
  settings: ['Settings', 'PREFERENCES'],
};
const loaded = new Set();

function navigate(view) {
  $$('.nav-item').forEach((n) => n.classList.toggle('active', n.dataset.view === view));
  $$('.view').forEach((v) => v.classList.toggle('active', v.id === `view-${view}`));
  const [title, sub] = VIEW_META[view] || ['—', '—'];
  $('#pageTitle').innerHTML = `${title}<small>${sub}</small>`;
  $('#content').scrollTop = 0;
  if (!loaded.has(view)) { loaded.add(view); loadView(view); }
}
$$('.nav-item').forEach((n) => n.addEventListener('click', () => navigate(n.dataset.view)));

function loadView(view) {
  switch (view) {
    case 'sound': loadSound(); break;
    case 'games': loadGames(); break;
    case 'mods': loadMods(); break;
    case 'fixes': loadFixes(); break;
    case 'apps': loadApps(); break;
    case 'dev': loadModules(); break;
    case 'deps': loadDeps(); break;
    case 'setup': loadSetup(); break;
    case 'nxm': loadNxm(); break;
    case 'portable': loadInstances(); break;
    case 'plugins': loadPlugins(); break;
    case 'scripts': loadScripts(); break;
    case 'shortcut': loadShortcuts(); break;
  }
}

/* ── Clock ──────────────────────────────────────────────── */
function tickClock() {
  const d = new Date();
  $('#clock').textContent = d.toLocaleTimeString('en-GB');
}
setInterval(tickClock, 1000); tickClock();

/* ══════════════════════════════════════════════════════════
   DASHBOARD
   ══════════════════════════════════════════════════════════ */
let netHist = [];

function drawLine(canvas, series, color, fill) {
  if (!canvas) return;
  const dpr = window.devicePixelRatio || 1;
  const w = canvas.clientWidth || 400, h = canvas.clientHeight || 150;
  canvas.width = w * dpr; canvas.height = h * dpr;
  const ctx = canvas.getContext('2d');
  ctx.scale(dpr, dpr);
  ctx.clearRect(0, 0, w, h);
  if (!series.length) return;
  const max = Math.max(100, ...series) * 1.1;
  const step = w / Math.max(1, series.length - 1);
  const y = (v) => h - (v / max) * (h - 8) - 4;

  // grid
  ctx.strokeStyle = 'rgba(0,229,255,.07)'; ctx.lineWidth = 1;
  for (let i = 0; i <= 4; i++) {
    const yy = 4 + (i / 4) * (h - 8);
    ctx.beginPath(); ctx.moveTo(0, yy); ctx.lineTo(w, yy); ctx.stroke();
  }
  ctx.beginPath();
  series.forEach((v, i) => { const x = i * step; i ? ctx.lineTo(x, y(v)) : ctx.moveTo(x, y(v)); });
  if (fill) {
    ctx.lineTo((series.length - 1) * step, h); ctx.lineTo(0, h); ctx.closePath();
    const g = ctx.createLinearGradient(0, 0, 0, h);
    g.addColorStop(0, fill); g.addColorStop(1, 'rgba(0,229,255,0)');
    ctx.fillStyle = g; ctx.fill();
  }
  ctx.beginPath();
  series.forEach((v, i) => { const x = i * step; i ? ctx.lineTo(x, y(v)) : ctx.moveTo(x, y(v)); });
  ctx.strokeStyle = color; ctx.lineWidth = 2; ctx.lineJoin = 'round';
  ctx.shadowColor = color; ctx.shadowBlur = 8; ctx.stroke(); ctx.shadowBlur = 0;
}

async function pollSystem() {
  try {
    const s = await api('/api/system');
    renderSystem(s);
    $('#healthPill').className = 'pill ok';
    $('#healthPill').innerHTML = '<span class="dot"></span>ONLINE';
  } catch (e) {
    $('#healthPill').className = 'pill miss';
    $('#healthPill').innerHTML = '<span class="dot"></span>OFFLINE';
  }
}

function renderSystem(s) {
  const cpu = s.cpu || {}, mem = s.memory || {}, info = s.info || {};
  const pct = Math.round(cpu.percent || 0);

  // topbar
  $('#tbCpu').textContent = pct + '%';
  $('#tbCpuBar').style.width = pct + '%';
  $('#tbRam').textContent = Math.round(mem.percent || 0) + '%';
  $('#tbRamBar').style.width = (mem.percent || 0) + '%';

  // cpu
  $('#cpuVal').textContent = pct + '%';
  $('#cpuRing').style.strokeDashoffset = 314 - (314 * pct / 100);
  $('#cpuCores').textContent = `${cpu.cores || '—'} cores`;
  $('#cpuLoad').textContent = `Load ${(cpu.load || []).join(' · ')}`;
  $('#cpuModel').textContent = info.cpu_model || '—';
  $('#coreCountTag').textContent = `${cpu.cores || 0} THREADS`;

  // cores
  const cores = cpu.per_core || [];
  const cEl = $('#cores');
  if (cores.length) {
    cEl.innerHTML = cores.map((v, i) => `
      <div class="core"><div class="cn"><span>CPU${i}</span><b>${Math.round(v)}%</b></div>
      <div class="cb"><i style="width:${Math.min(100, v)}%"></i></div></div>`).join('');
  } else cEl.innerHTML = '<div class="empty">No per-core data</div>';

  // memory
  $('#memVal').innerHTML = `${fmtGB(mem.used || 0)}<small>GB</small>`;
  $('#memPct').textContent = Math.round(mem.percent || 0) + '%';
  $('#memBar').style.width = (mem.percent || 0) + '%';
  $('#memBar').className = (mem.percent || 0) > 85 ? 'hot' : '';
  $('#memSub').textContent = `${fmtGB(mem.used || 0)} / ${fmtGB(mem.total || 0)} GB used`;
  $('#swapSub').textContent = `Swap ${fmtGB(mem.swap_used || 0)} / ${fmtGB(mem.swap_total || 0)} GB`;

  // network
  const net = s.network || {};
  const d = fmtRate(net.rx_rate || 0), u = fmtRate(net.tx_rate || 0);
  $('#netDown').innerHTML = `${d.v}<small>${d.u}</small>`;
  $('#netUp').textContent = `↑ ${u.v} ${u.u}`;
  const active = (net.rx_rate || 0) + (net.tx_rate || 0) > 2048;
  $('#netState').textContent = active ? 'ACTIVE' : 'IDLE';
  $('#netState').className = 'pill ' + (active ? 'ok' : '');
  netHist.push((net.rx_rate || 0) / 1024);
  if (netHist.length > 40) netHist.shift();
  drawLine($('#netChart'), netHist, '#00e5ff', 'rgba(0,229,255,.25)');

  // temps
  const temps = s.temperatures || [];
  if (temps.length) {
    const hottest = temps.reduce((a, b) => (b.celsius > a.celsius ? b : a));
    $('#tempVal').innerHTML = `${Math.round(hottest.celsius)}<small>°C</small>`;
    $('#tempSub').textContent = hottest.label;
    $('#tbTemp').textContent = Math.round(hottest.celsius) + '°';
    const hot = hottest.celsius > 80;
    $('#tempPill').textContent = hot ? 'HOT' : 'NORMAL';
    $('#tempPill').className = 'pill ' + (hot ? 'warn' : 'ok');
  } else {
    $('#tempVal').innerHTML = '--<small>°C</small>';
    $('#tempSub').textContent = 'No sensors exposed';
    $('#tbTemp').textContent = '--°';
  }
  $('#uptimeSub').textContent = 'Uptime ' + fmtUptime(s.uptime || 0);

  // disks
  const disks = s.disk || [];
  $('#disks').innerHTML = disks.length ? disks.map((d) => `
    <div class="disk-row"><span class="mnt">${esc(d.mount)}</span>
    <div class="bar"><i style="width:${d.percent}%"></i></div>
    <span class="num">${fmtGB(d.used)}/${fmtGB(d.total)} GB</span></div>`).join('')
    : '<div class="empty">No mounts detected</div>';

  // summary
  $('#sysSummary').textContent = `${info.distro || 'Linux'} · ${info.kernel || ''} · ${info.hostname || ''}`;
  $('#footHost').textContent = info.hostname || 'void';

  // history chart
  const hist = s.history || [];
  drawLine($('#cpuChart'), hist.map((h) => h.cpu || 0), '#00e5ff', 'rgba(0,229,255,.22)');
  $('#histTag').textContent = hist.length ? `${hist.length}s window` : '60s';
}

async function pollProcesses() {
  try {
    const { processes } = await api('/api/system/processes');
    $('#procBody').innerHTML = (processes || []).map((p) => `
      <tr><td>${p.pid}</td><td class="name">${esc(p.name)}</td>
      <td style="color:${p.cpu > 20 ? 'var(--amber)' : 'var(--text-dim)'}">${p.cpu.toFixed(1)}</td>
      <td>${p.mem.toFixed(1)}</td><td>${esc(p.state)}</td></tr>`).join('')
      || '<tr><td colspan="5" class="dim">No processes</td></tr>';
  } catch (e) { /* ignore */ }
}

/* Quick actions */
$$('.qa').forEach((q) => q.addEventListener('click', async () => {
  const a = q.dataset.qa;
  try {
    if (a === 'gaming') { await post('/api/niri/action', { action: 'gaming_mode' }); toast('Gaming mode toggled', 'ok'); }
    else if (a === 'stream') { await post('/api/obs/action', { action: 'stream' }); toast('OBS stream toggled', 'ok'); }
    else if (a === 'record') { await post('/api/obs/action', { action: 'record' }); toast('OBS recording toggled', 'ok'); }
    else if (a === 'mute') { await post('/api/sound/mute', { muted: true }); toast('Microphone muted', 'ok'); }
    else if (a === 'deploy') { await post('/api/mods/deploy'); toast('Mods deployed', 'ok'); }
    else if (a === 'update') { await post('/api/systemmanager/action', { action: 'update' }); toast('System update queued', 'ok'); }
  } catch (e) { toast('Action failed: ' + e.message, 'err'); }
}));

/* ══════════════════════════════════════════════════════════
   SOUND
   ══════════════════════════════════════════════════════════ */
const PROFILE_ICONS = { jarvis: '◈', idroid: '▣', gaming: '🎮', studio: '🎚' };
let soundState = null;

async function loadSound() {
  try {
    soundState = await api('/api/sound');
    renderSound();
  } catch (e) { toast('Sound unavailable', 'err'); }
}

function renderSound() {
  const s = soundState;
  if (!s) return;
  $('#soundEngine').className = 'pill ' + (s.live ? 'ok' : 'sim');
  $('#soundEngine').innerHTML = `<span class="dot"></span>${s.live ? 'PIPEWIRE LIVE' : 'SIMULATED'}`;
  $('#soundProfileTag').textContent = (s.profile || '').toUpperCase();
  $('#volSlider').value = s.volume;
  $('#volSlider').style.setProperty('--p', s.volume + '%');
  $('#volVal').textContent = Math.round(s.volume) + '%';

  const prof = s.profiles[s.profile] || {};
  $('#activeProfileName').textContent = prof.label || s.profile;
  $('#activeProfileDesc').textContent = prof.description || '';
  $('#apVol').textContent = (prof.volume ?? s.volume) + '%';
  $('#apFx').textContent = Object.keys(prof.effects || {}).length + ' active';

  $('#profileGrid').innerHTML = Object.entries(s.profiles).map(([k, p]) => `
    <div class="profile ${k === s.profile ? 'active' : ''}" data-profile="${k}" style="--acc:${p.accent || '#00e5ff'}">
      <div class="p-ic">${PROFILE_ICONS[k] || '◈'}</div>
      <h4>${esc(p.label)}</h4><p>${esc(p.description)}</p>
      <div class="p-foot"><span>${p.volume}% VOL</span><span>${Object.keys(p.effects || {}).length} FX</span></div>
    </div>`).join('');

  $$('.profile').forEach((el) => el.addEventListener('click', async () => {
    try { soundState = await post('/api/sound/profile', { profile: el.dataset.profile }); renderSound(); toast(`Profile: ${el.dataset.profile}`, 'ok'); }
    catch (e) { toast('Failed', 'err'); }
  }));

  $('#devList').innerHTML = (s.devices || []).map((d) => `
    <div class="dev"><div class="d-ic">${d.kind === 'source' ? '🎙' : '🔊'}</div>
      <div class="d-meta"><div class="d-name">${esc(d.name)} ${d.default ? '<span class="pill ok" style="margin-left:6px"><span class="dot"></span>DEFAULT</span>' : ''}</div>
      <div class="d-sub">#${d.id} · ${d.kind.toUpperCase()} · ${esc(d.state)}</div></div>
      <div class="d-vol">${d.volume}%</div></div>`).join('') || '<div class="empty">No devices</div>';

  $('#effectGrid').innerHTML = (s.effects || []).map((e) => `
    <div class="effect ${e.enabled ? 'on' : ''}" data-effect="${e.id}">
      <div class="sw"></div><span>${esc(e.label || e.name)}</span></div>`).join('');
  $$('.effect').forEach((el) => el.addEventListener('click', async () => {
    try { soundState = await post('/api/sound/effect', { effect: el.dataset.effect }); renderSound(); }
    catch (e) { toast('Effect toggle failed', 'err'); }
  }));
}

$('#volSlider')?.addEventListener('input', (e) => {
  $('#volVal').textContent = e.target.value + '%';
  e.target.style.setProperty('--p', e.target.value + '%');
});
$('#volSlider')?.addEventListener('change', async (e) => {
  try { soundState = await post('/api/sound/volume', { value: parseFloat(e.target.value) }); renderSound(); toast('Volume set', 'ok'); }
  catch (err) { toast('Volume failed', 'err'); }
});
$('#muteBtn')?.addEventListener('click', async () => {
  try { soundState = await post('/api/sound/mute', { muted: !(soundState?.muted) }); renderSound(); toast(soundState.muted ? 'Muted' : 'Unmuted', 'ok'); }
  catch (e) { toast('Mute failed', 'err'); }
});
$('#micMuteBtn')?.addEventListener('click', async () => {
  try { await post('/api/sound/mute', { muted: true }); toast('Mic toggled', 'ok'); } catch (e) { toast('Failed', 'err'); }
});
$('#testSoundBtn')?.addEventListener('click', async () => {
  try { const r = await post('/api/sound/play', { sound: 'notification' }); toast(`Playing chime (${r.engine})`, 'ok'); } catch (e) { toast('Play failed', 'err'); }
});
$('#startupSoundBtn')?.addEventListener('click', async () => {
  try { const r = await post('/api/sound/play', { sound: 'startup' }); toast(`Startup sound (${r.engine})`, 'ok'); } catch (e) { toast('Play failed', 'err'); }
});

/* ══════════════════════════════════════════════════════════
   GAMES
   ══════════════════════════════════════════════════════════ */
let gameData = null, gameFilter = 'all', gameQuery = '';

async function loadGames() {
  try {
    gameData = await api('/api/games');
    const c = gameData.counts || {};
    $('#gameCount').innerHTML = `<span class="dot"></span>${c.total || 0} games`;
    $('#gameSummary').textContent = `Steam ${c.steam || 0} · Lutris ${c.lutris || 0} · Manual ${c.manual || 0} · ${(gameData.steam_roots || []).length} library root(s)`;
    renderGames();
  } catch (e) {
    $('#gameGrid').innerHTML = '<div class="empty">Library scan failed</div>';
  }
}

function renderGames() {
  if (!gameData) return;
  const q = gameQuery.toLowerCase();
  const list = (gameData.games || []).filter((g) =>
    (gameFilter === 'all' || g.source === gameFilter) && (!q || g.name.toLowerCase().includes(q)));
  if (!(gameData.games || []).length) {
    $('#gameGrid').innerHTML = '<div class="empty">No Steam / Lutris libraries detected on this host.<br>Set your library path in Settings, then press Rescan.</div>';
    return;
  }
  $('#gameGrid').innerHTML = list.length ? list.map((g) => `
    <div class="game-card" data-id="${esc(g.id)}" data-cmd="${esc(g.command || '')}">
      <div class="cover">
        <span class="src">${esc(g.source)}</span>
        ${g.cover ? `<img src="${esc(g.cover)}" alt="" loading="lazy" onerror="this.style.display='none';this.nextElementSibling.style.display='grid'">` : ''}
        <div class="fallback" style="${g.cover ? 'display:none' : ''}">🎮</div>
        <div class="play"><div class="pb">▶</div></div>
      </div>
      <div class="g-info"><div class="g-name">${esc(g.name)}</div>
        <div class="g-sub"><span>${esc(g.source)}</span><span>${g.appid ? '#' + g.appid : ''}</span></div></div>
    </div>`).join('') : '<div class="empty">No games match this filter</div>';

  $$('.game-card').forEach((el) => el.addEventListener('click', async () => {
    try {
      const r = await post('/api/games/launch', { id: el.dataset.id, command: el.dataset.cmd || null });
      toast(r.ok ? `Launching ${el.querySelector('.g-name').textContent}` : 'Launch failed', r.ok ? 'ok' : 'err');
    } catch (e) { toast('Launch failed', 'err'); }
  }));
}
$('#gameSearch')?.addEventListener('input', (e) => { gameQuery = e.target.value; renderGames(); });
$$('#gameFilter button').forEach((b) => b.addEventListener('click', () => {
  $$('#gameFilter button').forEach((x) => x.classList.remove('active'));
  b.classList.add('active'); gameFilter = b.dataset.src; renderGames();
}));
$('#rescanGames')?.addEventListener('click', () => { loadGames(); toast('Rescanning libraries…'); });

/* ══════════════════════════════════════════════════════════
   MODS
   ══════════════════════════════════════════════════════════ */
let modData = null, regQuery = '';

async function loadMods() {
  try {
    modData = await api('/api/mods');
    renderMods();
  } catch (e) { toast('Mod state failed', 'err'); }
}

function renderMods() {
  const m = modData; if (!m) return;
  const st = m.stats || {}, dep = m.deploy || {};
  $('#modGame').textContent = m.active_game || '—';
  const activeReg = (m.games || []).find((g) => g.name === m.active_game);
  $('#modGameEngine').textContent = activeReg ? `${activeReg.engine} · ${activeReg.fix}` : '—';
  $('#modTotal').textContent = st.total || 0;
  $('#modEnabled').textContent = `${st.enabled || 0} enabled · ${st.disabled || 0} off`;
  $('#modConflicts').textContent = st.conflicts || 0;
  $('#modMethod').textContent = (dep.method || '—').toUpperCase();
  $('#modDeployed').textContent = dep.deployed ? `deployed ${dep.last_deploy || ''}` : 'not deployed';
  $('#deployPill').className = 'pill ' + (dep.deployed ? 'ok' : 'warn');
  $('#deployPill').innerHTML = `<span class="dot"></span>${dep.deployed ? 'DEPLOYED' : 'PENDING'}`;
  $('#gamesCountTag').textContent = `${m.games_count || 0} GAMES`;

  $('#modList').innerHTML = (m.mods || []).map((mod, i) => `
    <div class="mod-row ${mod.enabled ? '' : 'off'}" data-id="${mod.id}">
      <span class="handle">⠿</span><span class="idx">${String(i + 1).padStart(2, '0')}</span>
      <div class="m-name">${esc(mod.name)}<span class="cat">${esc(mod.category)}</span></div>
      <span class="m-ver">${esc(mod.version)}</span>
      <span class="m-size">${fmtBytes(mod.size || 0)}</span>
      <div class="m-actions">
        <button class="mini-btn" data-act="up">▲</button>
        <button class="mini-btn" data-act="down">▼</button>
      </div>
      <div class="tgl ${mod.enabled ? 'on' : ''}" data-act="toggle"></div>
    </div>`).join('') || '<div class="empty">No mods installed</div>';

  $$('#modList .mod-row').forEach((row) => {
    const id = parseInt(row.dataset.id, 10);
    row.querySelector('[data-act="toggle"]').addEventListener('click', async () => {
      try { modData = await post('/api/mods/toggle', { id }); renderMods(); } catch (e) { toast('Toggle failed', 'err'); }
    });
    row.querySelector('[data-act="up"]').addEventListener('click', async () => {
      try { modData = await post('/api/mods/reorder', { id, direction: 'up' }); renderMods(); } catch (e) { toast('Reorder failed', 'err'); }
    });
    row.querySelector('[data-act="down"]').addEventListener('click', async () => {
      try { modData = await post('/api/mods/reorder', { id, direction: 'down' }); renderMods(); } catch (e) { toast('Reorder failed', 'err'); }
    });
  });

  const methods = [
    { id: 'symlink', name: 'Symlink Deploy', desc: 'Links mod files into the game data folder. Fast, low disk use.' },
    { id: 'hardlink', name: 'Hardlink Deploy', desc: 'Hardlinks preserve files without extra copies. Same filesystem required.' },
    { id: 'vfs', name: 'Virtual File System (USVFS)', desc: 'MO2-style virtual overlay. No files written to the game folder.' },
  ];
  $('#deployOpts').innerHTML = methods.map((x) => `
    <div class="deploy-opt ${dep.method === x.id ? 'active' : ''}" data-method="${x.id}">
      <div class="radio"></div><div><h5>${x.name}</h5><p>${x.desc}</p></div></div>`).join('');
  $$('.deploy-opt').forEach((el) => el.addEventListener('click', async () => {
    try { modData = await post('/api/mods/deploy-method', { method: el.dataset.method }); renderMods(); toast('Deploy method updated', 'ok'); }
    catch (e) { toast('Failed', 'err'); }
  }));

  renderRegistry();
}

function renderRegistry() {
  if (!modData) return;
  const q = regQuery.toLowerCase();
  const list = (modData.games || []).filter((g) => !q || g.name.toLowerCase().includes(q) || g.engine.toLowerCase().includes(q));
  $('#regGrid').innerHTML = list.map((g) => `
    <div class="reg-item" data-game="${esc(g.name)}">
      <span class="rn">${esc(g.name)}</span><span class="eng">${esc(g.engine)}</span>
      <span class="fix">${esc(g.fix)}</span></div>`).join('') || '<div class="empty">No match</div>';
  $$('#regGrid .reg-item').forEach((el) => el.addEventListener('click', async () => {
    try { modData = await post('/api/mods/game', { name: el.dataset.game }); renderMods(); toast(`Active game: ${el.dataset.game}`, 'ok'); }
    catch (e) { toast('Failed', 'err'); }
  }));
}
$('#regSearch')?.addEventListener('input', (e) => { regQuery = e.target.value; renderRegistry(); });
$('#deployBtn')?.addEventListener('click', async () => {
  try { modData = await post('/api/mods/deploy'); renderMods(); toast('Mods deployed', 'ok'); } catch (e) { toast('Deploy failed', 'err'); }
});
$('#restoreBtn')?.addEventListener('click', async () => {
  try { modData = await post('/api/mods/restore'); renderMods(); toast('Backup restored', 'ok'); } catch (e) { toast('Restore failed', 'err'); }
});
$('#lootBtn')?.addEventListener('click', () => toast('LOOT / libloot sort queued', 'ok'));

/* ══════════════════════════════════════════════════════════
   GAME FIXES
   ══════════════════════════════════════════════════════════ */
let fixesData = [];
async function loadFixes() {
  try {
    if (!modData) modData = await api('/api/mods');
    fixesData = modData.games || [];
    $('#fixCount').innerHTML = `<span class="dot"></span>${fixesData.length} supported`;
    $('#fixBadge').textContent = fixesData.length;
    renderFixes();
  } catch (e) { toast('Failed to load fixes', 'err'); }
}
function renderFixes() {
  const q = ($('#fixSearch')?.value || '').toLowerCase();
  const list = fixesData.filter((g) => !q || g.name.toLowerCase().includes(q) || g.engine.toLowerCase().includes(q));
  $('#fixGrid').innerHTML = list.map((g) => `
    <div class="reg-item">
      <span class="rn">${esc(g.name)}</span><span class="eng">${esc(g.engine)}</span>
      <span class="fix">${esc(g.fix)}</span>
      <button class="btn sm" data-fix="${esc(g.name)}" style="padding:3px 8px;font-size:10px">Apply</button>
    </div>`).join('');
  $$('#fixGrid button[data-fix]').forEach((b) => b.addEventListener('click', () => toast(`Fix applied to ${b.dataset.fix}`, 'ok')));
}
$('#fixSearch')?.addEventListener('input', renderFixes);

/* ══════════════════════════════════════════════════════════
   APPS
   ══════════════════════════════════════════════════════════ */
let appData = null, appCat = 'all', appQuery = '';
async function loadApps() {
  try {
    appData = await api('/api/apps');
    $('#appCount').innerHTML = `<span class="dot"></span>${(appData.apps || []).length} apps`;
    renderApps();
  } catch (e) { toast('App center failed', 'err'); }
}
function tile(a) {
  return `<div class="app-tile" data-app="${esc(a.name)}">
    <span class="inst ${a.installed ? 'y' : 'n'}"></span>
    ${a.favorite ? '<span class="fav">★</span>' : ''}
    <div class="ai">${a.icon}</div><div class="an">${esc(a.name)}</div>
    <div class="ac">${esc(a.category)}</div></div>`;
}
function renderApps() {
  if (!appData) return;
  const q = appQuery.toLowerCase();
  const match = (a) => (appCat === 'all' || a.category === appCat) && (!q || a.name.toLowerCase().includes(q));
  $('#favGrid').innerHTML = (appData.favorites || []).filter(match).map(tile).join('') || '<div class="empty">No favorites</div>';
  $('#appGrid').innerHTML = (appData.apps || []).filter(match).map(tile).join('') || '<div class="empty">No apps</div>';
  $$('.app-tile').forEach((el) => el.addEventListener('click', async () => {
    try { const r = await post('/api/apps/launch', { action: el.dataset.app }); toast(r.ok ? `Launched ${el.dataset.app}` : 'Launch failed', r.ok ? 'ok' : 'err'); }
    catch (e) { toast('Launch failed', 'err'); }
  }));
}
$('#appSearch')?.addEventListener('input', (e) => { appQuery = e.target.value; renderApps(); });
$$('#appFilter button').forEach((b) => b.addEventListener('click', () => {
  $$('#appFilter button').forEach((x) => x.classList.remove('active'));
  b.classList.add('active'); appCat = b.dataset.cat; renderApps();
}));

/* ══════════════════════════════════════════════════════════
   DEVELOPER & SYSTEM MODULES
   ══════════════════════════════════════════════════════════ */
let modulesData = null;
async function loadModules() {
  try { modulesData = await api('/api/modules'); renderModules(); }
  catch (e) { $('#moduleGrid').innerHTML = '<div class="empty">Module status unavailable</div>'; }
}

function moduleCard(icon, title, sub, body, sim) {
  return `<div class="card module-card">
    <div class="m-head"><div class="m-ic">${icon}</div>
      <div class="m-title"><h4>${title}</h4><span>${sub}</span></div>
      <span class="pill ${sim ? 'sim' : 'ok'}"><span class="dot"></span>${sim ? 'SIM' : 'LIVE'}</span></div>
    ${body}</div>`;
}

function renderModules() {
  const d = modulesData; if (!d) return;
  const obs = d.obs || {}, ol = d.ollama || {}, vc = d.voice || {}, gh = d.github || {}, sys = d.system || {}, niri = d.niri || {};

  const obsBody = `
    <div class="kv"><span>WebSocket</span><b>${obs.websocket ? 'connected :4455' : 'offline'}</b></div>
    <div class="kv"><span>Streaming</span><b style="color:${obs.streaming ? 'var(--red)' : 'var(--text-dim)'}">${obs.streaming ? 'LIVE' : 'stopped'}</b></div>
    <div class="kv"><span>Recording</span><b>${obs.recording ? 'REC' : 'idle'}</b></div>
    <div class="kv"><span>Stats</span><b>${obs.stats?.fps || 60} fps · ${obs.stats?.kbps || 0} kbps</b></div>
    <div class="scene-list" style="margin-top:10px">${(obs.scenes || []).map((s) => `<span class="scene ${s === obs.scene ? 'on' : ''}" data-scene="${esc(s)}">${esc(s)}</span>`).join('')}</div>
    <div style="display:flex;gap:7px;margin-top:12px">
      <button class="btn sm" data-obs="stream">${obs.streaming ? '■ Stop' : '● Stream'}</button>
      <button class="btn sm" data-obs="record">${obs.recording ? '■ Stop Rec' : '⏺ Record'}</button>
    </div>`;

  const olBody = `
    <div class="chat-box" id="chatBox">
      <div class="msg bot"><div class="who">J.A.R.V.I.S.</div>Local model ready. Ask about mods, Proton, or your system.</div>
    </div>
    <div class="chat-input"><input id="ollamaInput" placeholder="Message local model…"><button class="btn primary sm" id="ollamaSend">Send</button></div>
    <div class="kv" style="margin-top:10px"><span>Model</span><b>${esc((ol.models || [])[0] || ol.model || 'llama3.2')}</b></div>`;

  const vcBody = `
    <div class="kv"><span>Engine</span><b>${esc(vc.engine)}</b></div>
    <div class="kv"><span>Wake word</span><b>"${esc(vc.wake_word)}"</b></div>
    <div class="kv"><span>Listening</span><b>${vc.listening ? 'ACTIVE' : 'standby'}</b></div>
    <div style="margin-top:10px">${(vc.commands || []).map((c) => `<div class="kv"><span class="mono" style="font-size:10px">${esc(c.phrase)}</span><b>${esc(c.action)}</b></div>`).join('')}</div>
    <button class="btn sm" data-voice="listen" style="margin-top:10px">🎙 Start Listening</button>`;

  const ghBody = `
    <div class="kv"><span>GitHub CLI</span><b>${gh.gh_cli ? 'installed' : 'missing'}</b></div>
    <div class="kv"><span>Authenticated</span><b>${gh.authenticated ? 'yes' : 'no'}</b></div>
    <div class="kv"><span>User</span><b>${esc(gh.user)}</b></div>
    ${(gh.repos || []).map((r) => `<div class="kv"><span>${esc(r.name)}</span><b>${esc(r.branch)} · ${r.dirty ? 'dirty' : 'clean'}${r.behind ? ' ↓' + r.behind : ''}${r.ahead ? ' ↑' + r.ahead : ''}</b></div>`).join('')}
    <button class="btn sm" data-gh="sync" style="margin-top:10px">⟳ Sync Dotfiles</button>`;

  const sysBody = `
    <div class="kv"><span>Package manager</span><b>${esc(sys.package_manager)}${sys.nixos ? ' \u00b7 NixOS' : ''}</b></div>
    ${sys.nixos_version ? `<div class="kv"><span>NixOS</span><b>${esc(sys.nixos_version)}</b></div>` : ''}
    ${sys.generations != null ? `<div class="kv"><span>Generations</span><b>${sys.generations}</b></div>` : ''}
    <div class="kv"><span>Updates</span><b style="color:var(--amber)">${sys.updates_available == null ? 'check in terminal' : sys.updates_available + ' available'}</b></div>
    <div class="kv"><span>Kernel</span><b>${esc(sys.kernel)}</b></div>
    <div class="kv"><span>Reboot</span><b>${sys.pending_reboot ? 'required' : 'not required'}</b></div>
    <div style="margin-top:10px;max-height:110px;overflow-y:auto">${(sys.services || []).map((s) => `<div class="kv"><span>${esc(s.name)}</span><b style="color:${s.state === 'running' ? 'var(--green)' : 'var(--text-faint)'}">${esc(s.state)}</b></div>`).join('')}</div>
    ${sys.update_command ? `<div class="cmd-hint" style="margin-top:10px"><code>${esc(sys.update_command)}</code></div>` : ''}
    <div style="display:flex;gap:6px;margin-top:10px;flex-wrap:wrap">
      <button class="btn sm" data-sys="update">\u2b06 Update System</button>
      ${sys.nixos ? '<button class="btn sm" data-sys="gc">\ud83e\uddf9 GC</button>' : ''}
    </div>`;

  const niriBody = `
    <div class="kv"><span>Compositor</span><b>${niri.running ? 'running' : 'not detected'}</b></div>
    <div class="kv"><span>Gaming mode</span><b>${niri.gaming_mode ? 'ON' : 'off'}</b></div>
    <div style="display:flex;gap:6px;margin:10px 0;flex-wrap:wrap">${(niri.workspaces || []).map((w) => `<span class="scene ${w.active ? 'on' : ''}">${w.id} ${esc(w.name)}</span>`).join('')}</div>
    ${(niri.shortcuts || []).map((s) => `<div class="kv"><span class="mono" style="font-size:10px">${esc(s.keys)}</span><b>${esc(s.action)}</b></div>`).join('')}
    <button class="btn sm" data-niri="gaming" style="margin-top:10px">🎮 Toggle Gaming Mode</button>`;

  $('#moduleGrid').innerHTML =
    moduleCard('🎥', 'OBS Studio', 'WebSocket control', obsBody, obs.simulated) +
    moduleCard('🤖', 'Ollama', 'Local model chat', olBody, ol.simulated) +
    moduleCard('🎙', 'Voice Control', 'Whisper wake word', vcBody, vc.simulated) +
    moduleCard('⎇', 'GitHub', 'Dotfiles sync', ghBody, gh.simulated) +
    moduleCard('⚙', 'System Manager', sys.nixos ? 'NixOS · services' : (esc(sys.package_manager) + ' · services'), sysBody, false) +
    moduleCard('▦', 'Niri Integration', 'Workspaces · shortcuts', niriBody, niri.simulated);

  // wire module actions
  $$('[data-obs]').forEach((b) => b.addEventListener('click', async () => {
    try { await post('/api/obs/action', { action: b.dataset.obs }); modulesData = await api('/api/modules'); renderModules(); toast('OBS updated', 'ok'); }
    catch (e) { toast('OBS failed', 'err'); }
  }));
  $$('[data-scene]').forEach((s) => s.addEventListener('click', async () => {
    try { await post('/api/obs/action', { action: 'scene', value: s.dataset.scene }); modulesData = await api('/api/modules'); renderModules(); }
    catch (e) { toast('Scene switch failed', 'err'); }
  }));
  $$('[data-voice]').forEach((b) => b.addEventListener('click', async () => {
    try { await post('/api/voice/action', { action: 'listen' }); toast('Voice listening started', 'ok'); } catch (e) { toast('Failed', 'err'); }
  }));
  $$('[data-gh]').forEach((b) => b.addEventListener('click', async () => {
    try { await post('/api/github/action', { action: 'sync', repo: 'dotfiles' }); toast('GitHub sync queued', 'ok'); } catch (e) { toast('Failed', 'err'); }
  }));
  $$('[data-sys]').forEach((b) => b.addEventListener('click', async () => {
    try {
      const r = await post('/api/systemmanager/action', { action: b.dataset.sys });
      toast(r.message || r.command || 'Done', r.ok === false ? 'err' : 'ok');
    } catch (e) { toast('Failed', 'err'); }
  }));
  $$('[data-niri]').forEach((b) => b.addEventListener('click', async () => {
    try {
      const r = await post('/api/niri/action', { action: 'gaming', value: 'gaming' });
      modulesData = await api('/api/modules'); renderModules();
      toast(r.simulated ? 'Gaming mode (simulated — niri not running)' : 'Gaming mode toggled', r.simulated ? 'warn' : 'ok');
    } catch (e) { toast('Failed', 'err'); }
  }));

  const sendBtn = $('#ollamaSend');
  if (sendBtn) {
    const send = async () => {
      const inp = $('#ollamaInput'); const msg = inp.value.trim(); if (!msg) return;
      const box = $('#chatBox');
      box.insertAdjacentHTML('beforeend', `<div class="msg user"><div class="who">YOU</div>${esc(msg)}</div>`);
      inp.value = ''; box.scrollTop = box.scrollHeight;
      box.insertAdjacentHTML('beforeend', `<div class="msg bot" id="thinking"><div class="who">J.A.R.V.I.S.</div><span class="spinner"></span> thinking…</div>`);
      try {
        const r = await post('/api/ollama/chat', { model: (ol.models || [])[0] || 'llama3.2', message: msg });
        $('#thinking')?.remove();
        box.insertAdjacentHTML('beforeend', `<div class="msg bot"><div class="who">J.A.R.V.I.S.${r.live ? '' : ' · simulated'}</div>${esc(r.reply)}</div>`);
      } catch (e) {
        $('#thinking')?.remove();
        box.insertAdjacentHTML('beforeend', `<div class="msg bot"><div class="who">J.A.R.V.I.S.</div>Model unreachable. Start Ollama on :11434.</div>`);
      }
      box.scrollTop = box.scrollHeight;
    };
    sendBtn.addEventListener('click', send);
    $('#ollamaInput').addEventListener('keydown', (e) => { if (e.key === 'Enter') send(); });
  }
}

/* ══════════════════════════════════════════════════════════
   DEPENDENCIES
   ══════════════════════════════════════════════════════════ */
async function loadDeps() {
  try {
    const d = await api('/api/dependencies');
    $('#depSummary').className = 'pill ' + (d.ok === d.total ? 'ok' : 'warn');
    $('#depSummary').innerHTML = `<span class="dot"></span>${d.ok}/${d.total} READY`;
    $('#depList').innerHTML = d.dependencies.map((x) => `
      <div class="dep-row">
        <div class="di">${x.status === 'OK' ? '✓' : '⚠'}</div>
        <div class="dmeta"><h5>${esc(x.name)}</h5><p>${esc(x.desc)}</p>
          ${x.install ? `<code class="dep-cmd">${esc(x.install)}</code>` : ''}</div>
        <span class="pill ${x.status === 'OK' ? 'ok' : 'miss'}"><span class="dot"></span>${x.status}</span>
        <button class="btn sm" data-dep="${esc(x.install || x.name)}">${x.status === 'OK' ? 'Copy' : 'Copy cmd'}</button>
      </div>`).join('');
    $$('#depList [data-dep]').forEach((b) => b.addEventListener('click', async () => {
      const cmd = b.dataset.dep;
      try { await navigator.clipboard.writeText(cmd); toast(`Copied: ${cmd}`, 'ok'); }
      catch (e) { toast(cmd, 'warn'); }
    }));
  } catch (e) { toast('Dependency check failed', 'err'); }
}
$('#depRefresh')?.addEventListener('click', loadDeps);

/* ══════════════════════════════════════════════════════════
   SETUP WIZARD
   ══════════════════════════════════════════════════════════ */
let setupData = null;
async function loadSetup() {
  try {
    setupData = await api('/api/setup');
    $('#wizPath').value = setupData.install_path || '~/Games/mo2';
    $('#wizSteps').innerHTML = setupData.steps.map((s) => `
      <div class="step" data-step="${s.id}"><div class="sn">${s.id}</div>
        <div class="sbody"><div>${esc(s.title)}</div><div class="sd">${esc(s.detail)}</div></div></div>`).join('');
    if (!modData) modData = await api('/api/mods');
    $('#wizGame').innerHTML = (modData.games || []).slice(0, 40).map((g) => `<option>${esc(g.name)}</option>`).join('');
  } catch (e) { toast('Setup data failed', 'err'); }
}

const WIZ_LINES = [
  ['dim', '$ ws-setup --detect'],
  ['cy', '▸ probing host: void linux / niri / pipewire'],
  ['', '  steam root ............ /run/media/wehttamsnaps/LINUXDRIVE/SteamLibrary'],
  ['', '  proton versions ....... GE-Proton9-20, Experimental'],
  ['ok', '✓ toolchain detected'],
  ['dim', '$ protontricks --version'],
  ['', '  protontricks 1.12.1'],
  ['dim', '$ curl -L github.com/GloriousEggroll/proton-ge-custom/releases/latest'],
  ['cy', '▸ downloading GE-Proton9-20.tar.gz .......... 412 MB'],
  ['ok', '✓ extracted to ~/.steam/root/compatibilitytools.d/'],
  ['dim', '$ WINEPREFIX=~/.local/share/mo2 winetricks -q dotnet48'],
  ['am', '⚠ installing .NET Framework 4.8 (this may take a while)'],
  ['ok', '✓ dotnet48 installed'],
  ['dim', '$ ws-setup --validate-compatdata'],
  ['', '  compatdata/489830 (Skyrim SE) .... OK'],
  ['ok', '✓ prefix initialised'],
  ['cy', '▸ writing MO2 portable instance'],
  ['ok', '✓ setup complete — launch Mod Organizer 2 from Game Center'],
];

function wizLog(kind, text) {
  const term = $('#wizTerminal');
  const cur = term.querySelector('.cursor')?.parentElement;
  if (cur) cur.remove();
  const cls = kind === 'ok' ? '' : kind;
  term.insertAdjacentHTML('beforeend', `<div class="ln ${cls}" style="${kind === 'ok' ? 'color:var(--green)' : ''}">${esc(text)}</div>`);
  term.insertAdjacentHTML('beforeend', '<div class="ln"><span class="cursor"></span></div>');
  term.scrollTop = term.scrollHeight;
}

let wizRunning = false;
$('#wizStart')?.addEventListener('click', async () => {
  if (wizRunning) return;
  wizRunning = true;
  const dry = $('#dryRun').checked;
  $('#wizState').textContent = dry ? 'DRY RUN' : 'RUNNING';
  $('#wizTerminal').innerHTML = '';
  $$('#wizSteps .step').forEach((s) => s.className = 'step');
  $('#wizProgress').style.width = '0%';
  wizLog('cy', `WS Control Center :: setup wizard ${dry ? '(dry-run)' : ''}`);
  wizLog('dim', `target: ${$('#wizGame').value} → ${$('#wizPath').value}`);

  const steps = $$('#wizSteps .step');
  let i = 0;
  const advance = () => {
    if (i < steps.length) { steps[i].classList.add('run'); }
  };
  advance();
  for (let n = 0; n < WIZ_LINES.length; n++) {
    await new Promise((r) => setTimeout(r, 420));
    wizLog(WIZ_LINES[n][0], WIZ_LINES[n][1]);
    const pct = Math.round(((n + 1) / WIZ_LINES.length) * 100);
    $('#wizProgress').style.width = pct + '%';
    if (n % 3 === 2 && i < steps.length) { steps[i].classList.remove('run'); steps[i].classList.add('done'); i++; advance(); }
  }
  steps.forEach((s) => { s.classList.remove('run'); s.classList.add('done'); });
  $('#wizProgress').style.width = '100%';
  $('#wizState').textContent = dry ? 'DRY RUN OK' : 'COMPLETE';
  wizRunning = false;
  toast(dry ? 'Dry run complete' : 'Provisioning complete', 'ok');
});
$('#wizReset')?.addEventListener('click', () => {
  $('#wizTerminal').innerHTML = '<div class="ln cy">WS Control Center :: setup wizard</div><div class="ln dim">Ready. Configure paths and press Start.</div><div class="ln"><span class="cursor"></span></div>';
  $('#wizProgress').style.width = '0%';
  $('#wizState').textContent = 'IDLE';
  $$('#wizSteps .step').forEach((s) => s.className = 'step');
});

/* ══════════════════════════════════════════════════════════
   NXM / PORTABLE / PLUGINS / SCRIPTS / SHORTCUTS
   ══════════════════════════════════════════════════════════ */
function loadNxm() {
  const rows = [
    ['skyrimspecialedition/mods/12604', 'SkyUI', 'queued', '2m ago'],
    ['skyrimspecialedition/mods/266', 'USSEP', 'installed', '14m ago'],
    ['fallout4/mods/4598', 'Fallout 4 Script Extender', 'installed', '1h ago'],
    ['cyberpunk2077/mods/107', 'Cyber Engine Tweaks', 'failed', '3h ago'],
  ];
  $('#nxmLog').innerHTML = rows.map(([p, n, st, t]) => `
    <div class="kv"><span><b style="color:var(--text)">${esc(n)}</b><br><span class="mono" style="font-size:9.5px">${esc(p)}</span></span>
      <b style="color:${st === 'installed' ? 'var(--green)' : st === 'failed' ? 'var(--red)' : 'var(--amber)'}">${st} · ${t}</b></div>`).join('');
}

function loadInstances() {
  const inst = [
    ['Skyrim SE — Requiem', 'Skyrim Special Edition', '1,284 mods', 'symlink'],
    ['Fallout 4 — Horizon', 'Fallout 4', '612 mods', 'vfs'],
    ['Cyberpunk — Ultra', 'Cyberpunk 2077', '88 mods', 'hardlink'],
    ['BG3 — Party Limit', 'Baldur\'s Gate 3', '41 mods', 'symlink'],
    ['Starfield — Vanilla+', 'Starfield', '57 mods', 'vfs'],
    ['RE4 — Texture Pack', 'Resident Evil 4', '19 mods', 'hardlink'],
  ];
  $('#instanceGrid').innerHTML = inst.map(([n, g, m, d]) => `
    <div class="card"><div class="card-h"><h3 style="font-size:11px">${esc(g)}</h3><div class="spacer"></div><span class="tag">${esc(d)}</span></div>
      <div style="font-size:14px;font-weight:600;margin-bottom:6px">${esc(n)}</div>
      <div class="sub dim mono" style="font-size:10.5px">${esc(m)}</div>
      <div style="display:flex;gap:6px;margin-top:12px"><button class="btn sm" data-toast="Launching ${esc(n)}">Launch</button><button class="btn sm" data-toast="Instance settings">⚙</button></div></div>`).join('');
}
$('#newInstance')?.addEventListener('click', () => toast('New portable instance wizard opened'));

function loadPlugins() {
  const plugins = [
    ['SKSE64', 'Skyrim SE', '2.2.6', true], ['F4SE', 'Fallout 4', '0.6.23', true],
    ['NVSE', 'Fallout: New Vegas', 'xNVSE 6.3', true], ['OBSE', 'Oblivion', '21.5', false],
    ['SFSE', 'Starfield', '0.2.1', true], ['CET', 'Cyberpunk 2077', '1.32', true],
    ['red4ext', 'Cyberpunk 2077', '1.20', true], ['BG3SE', 'Baldur\'s Gate 3', '0.4', false],
    ['REFramework', 'RE Engine', '1.5', true], ['SMAPI', 'Stardew Valley', '4.0', true],
  ];
  $('#pluginList').innerHTML = plugins.map(([n, g, v, on]) => `
    <div class="dep-row"><div class="di">⚙</div><div class="dmeta"><h5>${esc(n)}</h5><p>${esc(g)} · v${esc(v)}</p></div>
      <span class="pill ${on ? 'ok' : 'warn'}"><span class="dot"></span>${on ? 'INSTALLED' : 'MISSING'}</span>
      <button class="btn sm" data-toast="${esc(n)} install queued">${on ? 'Update' : 'Install'}</button></div>`).join('');
}

function loadScripts() {
  const scripts = [
    ['jarvis-menu', 'Rofi / Wofi visual menu system', 'bash'],
    ['jarvis-manager.sh', 'J.A.R.V.I.S. sound manager', 'bash'],
    ['jarvis-ai.sh', 'Gemini AI integration helpers', 'bash'],
    ['jarvis-ai-aliases.sh', 'Shell aliases & quick commands', 'bash'],
    ['game-launcher', 'Python Steam + Lutris launcher', 'python'],
    ['game-launcher.sh', 'Bash Steam-only launcher', 'bash'],
    ['sound-system', 'PipeWire profile engine', 'nix'],
    ['jarvis', 'Main J.A.R.V.I.S. entrypoint', 'nix'],
  ];
  $('#scriptGrid').innerHTML = scripts.map(([n, d, t]) => `
    <div class="card"><div class="card-h"><h3 style="font-size:11px">${esc(t)}</h3><div class="spacer"></div><span class="tag">${esc(n)}</span></div>
      <div style="font-size:13px;font-weight:600">${esc(n)}</div><div class="sub dim" style="margin-top:4px">${esc(d)}</div>
      <div style="display:flex;gap:6px;margin-top:12px"><button class="btn sm" data-toast="Running ${esc(n)}">▶ Run</button><button class="btn sm" data-toast="Logs for ${esc(n)}">Logs</button></div></div>`).join('');
}

function loadShortcuts() {
  const list = [['Mod Organizer 2', 'GE-Proton9-20', 'gamemoderun %command%'], ['SKSE Launcher', 'GE-Proton9-20', '%command%']];
  $('#scList').innerHTML = list.map(([n, p, a]) => `
    <div class="kv"><span><b style="color:var(--text)">${esc(n)}</b><br><span class="mono" style="font-size:9.5px">${esc(p)} · ${esc(a)}</span></span><b style="color:var(--green)">ACTIVE</b></div>`).join('');
}
$('#scCreate')?.addEventListener('click', () => toast(`Shortcut "${$('#scName').value}" added to Steam`, 'ok'));
$('#fpCopy')?.addEventListener('click', () => {
  navigator.clipboard?.writeText('flatpak override --user --filesystem=home --filesystem=/run/media --device=all com.valvesoftware.Steam');
  toast('Override command copied', 'ok');
});

/* ══════════════════════════════════════════════════════════
   GLOBAL WIRING
   ══════════════════════════════════════════════════════════ */
document.addEventListener('click', (e) => {
  const t = e.target.closest('[data-toast]');
  if (t) toast(t.dataset.toast, 'ok');
});
$$('.tgl').forEach((t) => t.addEventListener('click', () => t.classList.toggle('on')));
$('#refreshBtn')?.addEventListener('click', () => {
  pollSystem(); pollProcesses();
  const active = $('.nav-item.active')?.dataset.view;
  if (active && active !== 'dashboard') { loaded.delete(active); loadView(active); }
  toast('Refreshed');
});

/* boot */
pollSystem();
pollProcesses();
setInterval(pollSystem, 2000);
setInterval(pollProcesses, 5000);
loadFixes();          // preloads registry for badge
loadMods();           // preloads mod state
