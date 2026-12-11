/* FaceVeda front end: login, patient onboarding (intake -> scan -> doctor), and the patient / doctor / admin screens. Vanilla JS, no build step. */
(() => {
const $ = (s, r = document) => r.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const app = $('#app');
let me = null, SYSTEMS = {};
const ZONE_LABEL = { forehead: 'Forehead', left_cheek: 'Left cheek', right_cheek: 'Right cheek', nose: 'Nose', chin: 'Chin and jaw' };
const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];

const ICON = {
  home: '<path d="M3 11l9-8 9 8M5 10v10h14V10"/>', scan: '<path d="M4 8V5a1 1 0 011-1h3M16 4h3a1 1 0 011 1v3M20 16v3a1 1 0 01-1 1h-3M8 20H5a1 1 0 01-1-1v-3"/><circle cx="12" cy="10" r="3"/><path d="M6.5 18a6 6 0 0111 0"/>',
  cal: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M8 3v4M16 3v4M3 10h18"/>', doctor: '<path d="M12 3v6M9 6h6"/><circle cx="12" cy="14" r="3"/><path d="M5 21a7 7 0 0114 0"/>',
  form: '<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M9 8h6M9 12h6M9 16h4"/>', clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  users: '<circle cx="9" cy="8" r="3"/><path d="M3 20a6 6 0 0112 0M16 4a3 3 0 010 6M18 20a5 5 0 00-3-4.5"/>', plus: '<path d="M12 5v14M5 12h14"/>',
  out: '<path d="M10 4H5a1 1 0 00-1 1v14a1 1 0 001 1h5M15 8l4 4-4 4M19 12H9"/>', alert: '<path d="M12 9v4M12 17h.01"/><path d="M10.3 3.9L1.8 18a2 2 0 001.7 3h17a2 2 0 001.7-3L13.7 3.9a2 2 0 00-3.4 0z"/>',
  chart: '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>', mail: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0116 0"/>', key: '<circle cx="8" cy="15" r="4"/><path d="M11 12l9-9M16 7l3 3"/>', eye: '<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/>', check: '<path d="M5 12l5 5 9-10"/>', cam: '<path d="M4 8h3l2-3h6l2 3h3a1 1 0 011 1v10a1 1 0 01-1 1H4a1 1 0 01-1-1V9a1 1 0 011-1z"/><circle cx="12" cy="13" r="3.5"/>',
};
const icon = (n, c = '') => `<svg class="icon ${c}" viewBox="0 0 24 24" aria-hidden="true">${ICON[n] || ''}</svg>`;
const MARK = '<svg viewBox="0 0 32 32" aria-hidden="true"><circle cx="16" cy="16" r="9" fill="none" stroke="#0d3b52" stroke-width="2.2"/><circle cx="13" cy="14" r="1.4" fill="#0d3b52"/><circle cx="19" cy="14" r="1.4" fill="#0d3b52"/><path d="M12.5 19.5q3.5 3 7 0" stroke="#1f7a5c" stroke-width="2" fill="none" stroke-linecap="round"/></svg>';

window.FV_MARK = MARK;      // fallback if static/logo-mark.png is missing
const markImg = () => `<img src="/static/logo-mark.png" alt="" onerror="this.outerHTML=window.FV_MARK">`;

async function api(path, opts = {}) {
  const r = await fetch('/api' + path, { method: opts.method || 'GET', headers: opts.body ? { 'Content-Type': 'application/json' } : {}, body: opts.body ? JSON.stringify(opts.body) : undefined, credentials: 'same-origin' });
  let data = null; try { data = await r.json(); } catch { /* empty body */ }
  if (!r.ok) { const d = data && data.detail; const e = new Error(typeof d === 'string' ? d : Array.isArray(d) ? d.map(x => x.msg).join('; ') : 'Request failed'); e.status = r.status; throw e; }
  return data;
}
function toast(msg, kind = '') {
  const t = document.createElement('div'); t.className = 'toast ' + kind; t.setAttribute('role', 'status'); t.innerHTML = `<span>${esc(msg)}</span><button class="toast-close" aria-label="Dismiss">×</button>`;
  $('#toasts').append(t); t.querySelector('button').onclick = () => t.remove(); setTimeout(() => t.remove(), 5000);
}
const D = ts => new Date(String(ts).replace(' ', 'T'));
const fmtDT = ts => D(ts).toLocaleString('en-IN', { weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
const fmtDate = ts => D(ts).toLocaleDateString('en-IN', { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' });
const ymd = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
const statusBadge = s => `<span class="badge ${s === 'completed' ? 'success' : s === 'cancelled' ? 'neutral' : s === 'missed' ? 'danger' : 'info'}">${esc(s)}</span>`;
const upcoming = a => a.status === 'booked' && (a.display_status || a.status) === 'booked';
const movedBadge = a => a.reschedule_count ? ` <span class="badge accent" title="Was ${esc(fmtDT(a.rescheduled_from))}${a.reschedule_reason ? '. Reason: ' + esc(a.reschedule_reason) : ''}">Moved by ${esc(a.rescheduled_by || '')}${a.reschedule_count > 1 ? ' ×' + a.reschedule_count : ''}</span>` : '';
const reschedBtn = (a, who) => upcoming(a) ? `<button class="btn btn-secondary btn-sm" data-resched="${a.id}" data-when="${esc(fmtDT(a.start_ts))}" data-who="${esc(who)}">Reschedule</button>` : '';
const tile = (label, value, note = '', cls = '') => `<div class="tile ${cls}"><div class="tile-label">${esc(label)}</div><div class="tile-value">${value}</div>${note ? `<div class="tile-note">${esc(note)}</div>` : ''}</div>`;
const alertBox = (kind, html, ic = 'info') => `<div class="alert alert-${kind}" role="${kind === 'error' ? 'alert' : 'note'}">${icon(ic)}<div>${html}</div></div>`;
const stateBox = (title, text) => `<div class="state"><div class="state-icon">${icon('info')}</div><h3>${esc(title)}</h3><p>${esc(text)}</p></div>`;
const infoTip = text => `<span class="info-dot" tabindex="0" role="img" aria-label="${esc(text)}" data-tip="${esc(text)}">i</span>`;
const initials = n => String(n).split(' ').map(w => w[0] || '').slice(0, 2).join('').toUpperCase();
const card = (title, body, head = '') => `<section class="card"><div class="card-head"><h2>${esc(title)}</h2>${head}</div>${body}</section>`;

/* ---------------- shell ---------------- */
const PDF = '/api/patient/report.pdf';
const NAV = {      // [key, label, phone icon, sub pages [path, label]]; named by task. The first sub page is the default.
  patient: [['home', 'Home', 'home'], ['scan', 'Scan', 'scan', [['scan', 'New scan'], ['scan/photos', 'Past scans']]],
    ['why', 'Results', 'info', [['why', 'Summary'], ['why/types', 'Acne types'], ['why/reasons', 'All reasons'], ['why/answers', 'My answers'], ['why/zones', 'Face zones'], [PDF, 'Download report']]],
    ['progress', 'History', 'chart', [['progress', 'Overview'], ['progress/zones', 'By face zone'], ['progress/alerts', 'Trends and alerts'], ['progress/answers', 'Answers over time'], ['progress/scans', 'Every scan']]],
    ['appointments', 'Visits', 'cal', [['appointments', 'Book a visit'], ['appointments/list', 'My visits'], ['doctor', 'My doctor']]]],
  doctor: [['home', 'Today', 'home'], ['appointments', 'Appointments', 'cal', [['appointments', 'Upcoming'], ['appointments/previous', 'Previous']]], ['availability', 'My hours', 'clock']],
  admin: [['home', 'Overview', 'home'], ['analytics', 'Analytics', 'chart', [['analytics', 'Overview'], ['analytics/recovery', 'Recovery and scanning'], ['analytics/doctors', 'Doctors and rescheduling']]], ['calendar', 'Calendar', 'cal'], ['emails', 'Emails', 'mail'], ['add-doctor', 'Add doctor', 'plus']],
};
let curPath = 'home';
const subHref = p => p.startsWith('/') ? p : '#/' + p;
const subCur = ch => { const i = ch.findIndex(c => c[0] === curPath); return i < 0 ? 0 : i; };
const subLinks = (ch, live = true) => { const on = live ? subCur(ch) : -1; return ch.map((c, i) => `<a role="menuitem" href="${subHref(c[0])}" ${c[0].startsWith('/') ? 'download' : ''} ${i === on && !c[0].startsWith('/') ? 'aria-current="page"' : ''}>${esc(c[1])}</a>`).join(''); };
const subtabsHtml = key => { const n = NAV[me.role].find(x => x[0] === key), ch = n && n[3]; return ch && ch.length > 1 ? `<nav class="subtabs" aria-label="${esc(n[1])} sections">${subLinks(ch)}</nav>` : ''; };
const brandHtml = (href = '#/home') => `<a class="brand" href="${href}" aria-label="FaceVeda home"><span class="brand-mark">${markImg()}</span><span>Face<span class="veda">Veda</span></span></a>`;
function shell(nav, active, inner) {
  const links = nav ? `<nav class="mainnav" aria-label="Main">${NAV[me.role].map(([k, l, i, ch]) => `<div class="nav-item"><a class="nav-link" href="#/${k}" ${k === active ? 'aria-current="page"' : ''} ${ch ? 'aria-haspopup="true"' : ''}>${icon(i)}<span class="label">${l}</span></a>${ch && ch.length > 1 ? `<div class="subnav" role="menu" aria-label="${esc(l)}">${subLinks(ch, k === active)}</div>` : ''}</div>`).join('')}</nav>` : '';
  app.innerHTML = `<div class="app-shell"><header class="topbar">${brandHtml()}${links}${previewChip()}<span class="topbar-spacer"></span>
      ${me.role === 'patient' ? '' : `<span class="role-chip">${esc(ROLE_LABEL[me.role] || me.role)}</span>`}${userMenuHtml()}</header>
    <main class="main" id="main" tabindex="-1">${nav && me.role === 'patient' && active !== 'home' && active !== 'scan' ? scanBanner() : ''}${inner}</main></div>`;
  wireUserMenu();
}
const ROLE_LABEL = { admin: 'Platform admin', doctor: 'Doctor', patient: 'Patient' };
function previewChip() {
  if (!me.viewing_as) return '';
  return `<span class="preview-chip" title="You stay signed in as ${esc(me.viewing_as.admin_name)}. The preview is read-only and face photos are hidden.">${icon('eye', 'sm')} Previewing as ${ROLE_LABEL[me.role] || esc(me.role)}: ${esc(me.name)}<button class="preview-exit" type="button" data-um-exit>Exit</button></span>`;
}
function userMenuHtml() {
  const va = me.viewing_as; const mi = (k, ic, t) => `<button class="menu-item" role="menuitem" data-um="${k}">${icon(ic, 'sm')} ${t}</button>`;
  const switchable = me.role === 'admin' || !!va;      // only an admin can switch view (also while previewing, to jump straight to someone else)
  return `<div class="menu" id="usermenu"><button class="user-btn" id="umbtn" aria-haspopup="menu" aria-expanded="false"><span class="avatar">${esc(initials(me.name))}</span><span class="label">${esc(me.name)}</span><span aria-hidden="true">▾</span></button>
    <div class="menu-panel" id="umenu" role="menu" hidden><div class="menu-head"><strong>${esc(me.name)}</strong><div class="small muted">${esc(me.email)}</div><div class="small muted">${esc(ROLE_LABEL[me.role] || me.role)}</div>
    ${va ? `<div class="small muted" style="margin-top:6px">Previewing: signed in as ${esc(va.admin_name)}</div>` : ''}</div>
    ${me.role === 'patient' && !va ? mi('intake', 'form', 'My health form') + mi('doctor', 'doctor', 'My doctor') : ''}${mi('profile', 'user', 'Profile')}${va ? '' : mi('password', 'key', 'Change password')}${switchable ? mi('view', 'eye', 'Switch view') : ''}${va ? mi('exit', 'out', 'Back to admin view') : ''}${mi('logout', 'out', 'Log out')}</div></div>`;
}
function wireUserMenu() {
  const btn = $('#umbtn'), panel = $('#umenu'); if (!btn) return;
  btn.onclick = e => { e.stopPropagation(); panel.hidden = !panel.hidden; btn.setAttribute('aria-expanded', String(!panel.hidden)); };
  panel.onclick = e => { const b = e.target.closest('[data-um]'); if (!b) return; panel.hidden = true; userAction(b.dataset.um); };
  const x = $('[data-um-exit]'); if (x) x.onclick = () => userAction('exit');
}
async function userAction(k) {
  if (k === 'logout') { sessionStorage.removeItem('fvwiz'); await api('/logout', { method: 'POST' }); me = null; location.hash = ''; boot(); }
  else if (k === 'exit') { try { await api('/view-as/exit', { method: 'POST' }); me = await api('/me'); location.hash = '#/home'; route(); } catch (e) { toast(e.message, 'error'); } }
  else if (k === 'intake' || k === 'doctor') location.hash = '#/' + k;
  else if (k === 'profile') profileModal();
  else if (k === 'password') passwordModal();
  else if (k === 'view') viewAsModal();
}
async function profileModal() {
  let extra = '';
  try {
    const docs = await api('/doctors');
    if (me.role === 'doctor') { const d = docs.find(x => x.id === me.id); if (d) extra = `<dt>Specialization</dt><dd>${esc(d.specialization || '-')}</dd><dt>Focus areas</dt><dd>${esc(d.focus.map(f => SYSTEMS[f] || f).join(', ') || 'General')}</dd>`; }
    else if (me.role === 'patient') { const d = docs.find(x => x.id === me.onboarding.doctor_id); extra = `<dt>Current doctor</dt><dd>${d ? esc(d.name) : 'Not chosen yet'}</dd>`; }
  } catch { /* profile still works without the extras */ }
  modal('Profile', `<dl class="kv"><dt>Name</dt><dd>${esc(me.name)}</dd><dt>Email</dt><dd>${esc(me.email)}</dd><dt>Role</dt><dd style="text-transform:capitalize">${esc(me.role === 'admin' ? 'Platform admin' : me.role)}</dd>
    <dt>Member since</dt><dd>${esc(fmtDate(me.created.replace('T', ' ')))}</dd>${extra}</dl>`, '<button class="btn btn-secondary" data-close>Close</button>');
}
function passwordModal() {
  const m = modal('Change password', `<div class="stack"><div class="field"><label for="pw0">Current password</label><input class="input" id="pw0" type="password" autocomplete="current-password"></div>
    <div class="field"><label for="pw1">New password</label><input class="input" id="pw1" type="password" autocomplete="new-password"><span class="hint">At least 8 characters.</span></div>
    <div class="field"><label for="pw2">Repeat new password</label><input class="input" id="pw2" type="password" autocomplete="new-password"></div><div id="pwerr"></div></div>`,
    '<button class="btn btn-secondary" data-close>Cancel</button><button class="btn btn-primary" id="pwsave">Change password</button>');
  m.el.querySelector('#pwsave').onclick = async () => {
    const v = id => m.el.querySelector('#' + id).value, err = t => { m.el.querySelector('#pwerr').innerHTML = alertBox('error', esc(t), 'alert'); };
    if (v('pw1') !== v('pw2')) return err('The two new passwords do not match.');
    try { await api('/me/password', { method: 'PUT', body: { current: v('pw0'), new: v('pw1') } }); m.close(); toast('Password changed', 'success'); } catch (e) { err(e.message); }
  };
}
async function viewAsModal() {
  const cur = me.viewing_as ? { role: me.role, id: me.id } : null;
  const m = modal('Switch view', `<div class="stack"><p class="muted">See the app exactly as another kind of user would. You stay signed in as yourself: only what is shown changes. The preview is read-only, and face photos stay hidden.</p>
    <div class="field"><label for="vr">View as</label><select class="select" id="vr"><option value="doctor">Doctor</option><option value="patient">Patient</option></select></div>
    <div class="field" id="vpf"><label for="vp" id="vpl">Doctor <span class="req">*</span></label><select class="select" id="vp"><option value="">Select a doctor…</option></select><span class="field-error" id="vperr" role="alert"></span></div>
    <div class="hint" id="vst" role="status" aria-live="polite"></div></div>`, '<button class="btn btn-secondary" data-close>Cancel</button><button class="btn btn-primary" id="vapply">Switch view</button>');
  const q = id => m.el.querySelector('#' + id); let rows = [];
  const load = async () => {
    const role = q('vr').value; q('vpl').innerHTML = (role === 'doctor' ? 'Doctor' : 'Patient') + ' <span class="req">*</span>'; q('vperr').textContent = ''; q('vst').textContent = 'Loading…';
    q('vp').innerHTML = `<option value="">Select a ${role}…</option>`;
    try {
      rows = await api('/admin/users?role=' + role); q('vst').textContent = rows.length ? '' : `There are no ${role}s yet.`;
      q('vp').innerHTML += rows.map(r => `<option value="${r.id}">${esc(r.name)} — ${esc(r.detail || r.email)}</option>`).join('');
      if (cur && cur.role === role) q('vp').value = String(cur.id);
    } catch (e) { q('vst').textContent = `The list could not be loaded: ${e.message}`; }
  };
  q('vr').onchange = load; if (cur) q('vr').value = cur.role; await load();
  q('vapply').onclick = async () => {
    if (!q('vp').value) { q('vperr').textContent = `Select a ${q('vr').value}.`; return; }
    try { if (me.viewing_as) await api('/view-as/exit', { method: 'POST' }); await api('/admin/view-as', { method: 'POST', body: { user_id: +q('vp').value } }); m.close(); me = await api('/me'); location.hash = '#/home'; route(); }
    catch (er) { q('vperr').textContent = er.message; }
  };
}
async function rescheduleModal(id, when, who) {
  const m = modal('Reschedule appointment', `<div class="stack"><p class="muted">Currently <strong>${esc(when)}</strong>. ${who === 'doctor' ? 'The patient will be emailed about the new time.' : 'Your doctor will be told about the new time.'}</p>
    <div class="slot-days" id="rsdays"></div><div class="slot-times" id="rstimes"></div>
    <div class="field"><label for="rsr">${who === 'doctor' ? 'Reason (the patient will see it)' : 'Reason (optional)'}</label><input class="input" id="rsr" value="${who === 'doctor' ? 'Doctor unavailable' : ''}" maxlength="200"></div><div id="rserr"></div></div>`,
    '<button class="btn btn-secondary" data-close>Cancel</button><button class="btn btn-primary" id="rsgo" disabled>Reschedule</button>');
  let slots = {}, day = null, time = null; const q = x => m.el.querySelector(x);
  const draw = () => { q('#rsdays').innerHTML = Object.keys(slots).map(d => `<button class="slot-btn" data-d="${d}" aria-pressed="${d === day}">${esc(fmtDate(d + ' 00:00'))}</button>`).join('');
    q('#rstimes').innerHTML = (slots[day] || []).map(t => `<button class="slot-btn" data-t="${t}" aria-pressed="${t === time}">${t}</button>`).join(''); q('#rsgo').disabled = !time; };
  try { slots = await api(`/appointments/${id}/slots?days=28`); const ks = Object.keys(slots); day = ks[0] || null; if (!ks.length) q('#rsdays').innerHTML = '<p class="muted">No free slots in the next 4 weeks.</p>'; else draw(); }
  catch (e) { q('#rserr').innerHTML = alertBox('error', esc(e.message), 'alert'); }
  m.el.addEventListener('click', async e => {
    const d = e.target.closest('[data-d]'), t = e.target.closest('[data-t]');
    if (d) { day = d.dataset.d; time = null; draw(); } else if (t) { time = t.dataset.t; draw(); }
    else if (e.target.closest('#rsgo')) { try { await api(`/appointments/${id}/reschedule`, { method: 'POST', body: { start: `${day} ${time}`, reason: q('#rsr').value } }); m.close(); toast(who === 'doctor' ? 'Rescheduled: the patient has been emailed' : 'Appointment rescheduled', 'success'); route(); } catch (er) { q('#rserr').innerHTML = alertBox('error', esc(er.message), 'alert'); await rsRefresh(); } }
  });
  async function rsRefresh() { try { slots = await api(`/appointments/${id}/slots?days=28`); if (!slots[day]) day = Object.keys(slots)[0] || null; time = null; draw(); } catch { /* keep the old list */ } }
}
function scanBanner() {
  const st = me.scan_status; if (!st || !st.due) return '';
  return `<div class="page" style="margin-bottom:var(--s-5)" id="scanbanner">${alertBox(st.status === 'overdue' ? 'error' : 'warn', `<strong>Your weekly scan is ${st.status === 'overdue' ? 'overdue' : 'due'}</strong>: it has been ${st.days_since} days. <a href="#/scan">Scan my face</a>`, 'clock')}</div>`;
}
const header = (title, sub = '', actions = '', crumb = '') => `<div class="page-header"><div>${crumb ? `<p class="breadcrumb">${crumb}</p>` : ''}<h1 class="page-title" tabindex="-1">${esc(title)}</h1>${sub ? `<p class="sub">${esc(sub)}</p>` : ''}</div><div class="page-actions">${actions}</div></div>`;

/* ---------------- login ---------------- */
const ZONE_MAP = `<svg class="zone-map" viewBox="-36 0 290 270" role="img" aria-label="Drawing of a face split into the five zones the scan reports on: forehead, left cheek, right cheek, nose and chin" fill="none" stroke="#cfe3e8" stroke-width="1.4" stroke-linecap="round">
  <ellipse cx="110" cy="135" rx="72" ry="102"/><path d="M44 78q66-34 132 0M52 200q58 44 116 0" stroke-dasharray="3 5"/><path d="M110 92v78M96 176q14 8 28 0" stroke-dasharray="3 5"/>
  <g fill="#8fe0bd" stroke="none"><circle cx="86" cy="62" r="3"/><circle cx="118" cy="52" r="3"/><circle cx="136" cy="66" r="2.4"/><circle cx="72" cy="136" r="3.2"/><circle cx="82" cy="150" r="2.4"/><circle cx="150" cy="140" r="3"/><circle cx="104" cy="152" r="2.4"/><circle cx="96" cy="214" r="3"/><circle cx="126" cy="220" r="2.4"/></g>
  <g fill="#cfe3e8" stroke="none" font-size="10" font-family="Public Sans, sans-serif"><text x="186" y="64">forehead</text><text x="0" y="132">cheek</text><text x="180" y="140">cheek</text><text x="168" y="106">nose</text><text x="150" y="238">chin</text></g></svg>`;
function loginView(mode = 'login') {
  const reg = mode === 'register';
  app.innerHTML = `<div class="auth-page"><aside class="auth-aside"><div>${brandHtml('#')}</div>
      <div><h1>Know your skin, <em>week by week.</em></h1><p class="lede">Scan your face, answer a few questions, and see what kind of acne you have and what may be causing it. Then book a doctor who fits.</p></div>
      ${ZONE_MAP}
      <ol class="auth-steps"><li><b>01</b><span><strong>Scan.</strong> Three photos the first time, one after that.</span></li><li><b>02</b><span><strong>Answer.</strong> Eight short questions, picked for your type of acne.</span></li><li><b>03</b><span><strong>See why and book.</strong> The likely reasons, then a doctor and a time.</span></li></ol></aside>
    <main class="auth-main" id="main"><div class="auth-card"><h2>${reg ? 'Create your account' : 'Sign in'}</h2><p class="muted" style="margin-bottom:var(--s-5)">${reg ? 'It takes about five minutes to set up.' : 'Welcome back. Your scan is one tap away.'}</p>
    <form id="authf" class="stack tight" novalidate>${reg ? `<div class="field"><label for="n">Full name</label><input class="input" id="n" autocomplete="name" required></div>` : ''}
      <div class="field"><label for="e">Email</label><input class="input" id="e" type="email" autocomplete="username" required></div>
      <div class="field"><label for="p">Password</label><input class="input" id="p" type="password" autocomplete="${reg ? 'new-password' : 'current-password'}" required>${reg ? '<span class="hint">At least 8 characters.</span>' : ''}</div>
      <div id="aerr"></div><button class="btn btn-primary btn-lg btn-block" type="submit">${reg ? 'Create my account' : 'Sign in'}</button></form>
    <p class="auth-links">${reg ? 'Already have an account?' : 'New here?'} <button class="link-btn" id="swap">${reg ? 'Sign in' : 'Create a patient account'}</button></p>
    <p class="muted small" style="margin-top:var(--s-5)">Doctors and admins get their login from the platform admin.</p></div></main></div>`;
  $('#swap').onclick = () => loginView(reg ? 'login' : 'register');
  $('#authf').onsubmit = async ev => {
    ev.preventDefault(); const email = $('#e').value.trim(), password = $('#p').value; $('#aerr').innerHTML = '';
    try { await api(reg ? '/register' : '/login', { method: 'POST', body: reg ? { name: $('#n').value.trim(), email, password } : { email, password } }); await boot(); }
    catch (e) { $('#aerr').innerHTML = alertBox('error', esc(e.message), 'alert'); }
  };
}

/* ---------------- shared pieces ---------------- */
function reliabilityHtml(f) {
  const r = f.reliability; if (!r) return '';
  return `<p class="small ${r.low ? '' : 'muted'}">${r.low ? '<span class="badge danger">Low reliability in this zone</span> ' : ''}In our test on expert-labelled photos, the scan found about ${Math.round(r.recall * 100)}% of the lesions in this zone, and ${Math.round(r.precision * 100)}% of the spots it flagged were real.${r.low ? ' Please interpret this zone with extra caution.' : ''}</p>`;
}
const PHOTO_VIEWS = [['front', 'Front'], ['left', 'Left side'], ['right', 'Right side']];
function photoGallery(scanId, views, has3d) {
  if (!views || !views.length) return '<p class="muted small">No photos are stored for this scan.</p>';
  if (me.viewing_as) return '<p class="muted small">Face photos are hidden in admin view.</p>';
  const btn3d = has3d ? `<p style="margin:0 0 12px"><button class="btn btn-secondary btn-sm" type="button" data-face3d="${scanId}">${icon('eye', 'sm')} View 3D face map</button> <span class="muted small">your photos stitched into one face, with each spot placed once</span></p>` : '';
  return btn3d + `<div class="photo-gallery">${PHOTO_VIEWS.filter(([k]) => views.includes(k)).map(([k, l]) => `<figure><img loading="lazy" src="/api/scans/${scanId}/photo/${k}/annotated" data-sid="${scanId}" data-view="${k}" data-kind="annotated" alt="${l} photo with zones and spots marked">
    <figcaption>${l} · <button class="link-btn small" type="button" data-photo-toggle>show original</button></figcaption></figure>`).join('')}</div>`;
}

function load3dLibs() {
  if (window.FaceVeda3D) return Promise.resolve();
  const add = src => new Promise((ok, bad) => { const s = document.createElement('script'); s.src = src; s.onload = ok; s.onerror = bad; document.head.appendChild(s); });
  return add('/static/vendor/three.min.js').then(() => add('/static/face3d.js'));
}
async function open3d(scanId) {
  const m = modal('3D face map', '<div id="f3d-box"><p class="muted">Building the 3D view...</p></div>', '<button class="btn btn-secondary" data-close>Close</button>'); m.el.querySelector('.modal').classList.add('wide');
  const box = m.el.querySelector('#f3d-box');
  try {
    const [d] = await Promise.all([api(`/scans/${scanId}/face3d`), load3dLibs()]); const s = d.summary || {};
    box.innerHTML = `<p style="margin:0 0 8px"><button class="btn btn-secondary btn-sm" type="button" id="f3d-tab3">3D face</button> <button class="btn btn-secondary btn-sm" type="button" id="f3d-tabf">Flat texture (full detail)</button></p>
      <div id="f3d" style="min-height:560px"></div><div id="f3d-flat" style="min-height:560px;display:none"></div>
      <p class="small" style="margin:10px 0 4px"><span class="badge success">green</span> seen in 2+ photos &nbsp; <span class="badge progress">amber</span> seen in 1 photo &nbsp; <label><input type="checkbox" id="f3d-dots" checked> show spots</label> <span class="muted">· drag, scroll to zoom, double-click to reset</span></p>
      <p class="small muted">${s.spots_in_photos} spots in your ${s.photos_fused.length} photos became <strong>${s.unique_spots}</strong> on your face${s.merged ? ` (${s.merged} seen from two angles, counted once)` : ''}.
      Covered by the photos: ${Object.entries(s.coverage || {}).map(([z, v]) => `${ZONE_LABEL[z] || z} ${Math.round(v * 100)}%`).join(', ')}.${s.photos_not_fused.length ? ` Not used in the 3D map (face not fully visible): ${esc(s.photos_not_fused.join(', '))}.` : ''}
      The 3D shape is an average face fitted to your photos, so positions are approximate (a few millimetres). Use the flat texture to look closely at a spot.</p>`;
    const url = `/api/scans/${scanId}/face3d/atlas`; const h3 = FaceVeda3D.mount(box.querySelector('#f3d'), d, url, { height: 560 }); let hf = null;
    const dots = $('#f3d-dots', box); dots.onchange = e => { h3.setSpotsVisible(e.target.checked); if (hf) hf.setSpotsVisible(e.target.checked); };
    $('#f3d-tab3', box).onclick = () => { $('#f3d', box).style.display = ''; $('#f3d-flat', box).style.display = 'none'; h3.render(); };
    $('#f3d-tabf', box).onclick = () => { $('#f3d', box).style.display = 'none'; const fl = $('#f3d-flat', box); fl.style.display = ''; if (!hf) { hf = FaceVeda3D.mountFlat(fl, d, url, { height: 560 }); hf.setSpotsVisible(dots.checked); } };
  } catch (e) { box.innerHTML = `<p class="muted">The 3D face map is not available for this scan.</p>`; }
}
function accuracyHtml(rep) {
  const a = rep.accuracy; if (!a) return '';
  return `<details class="outlook"><summary><strong>How accurate is this scan?</strong></summary><p class="small" style="margin-top:8px">Tested on ${a.photos} expert-labelled photos of different people (${esc(a.validation)}): the scan finds about ${Math.round(a.recall * 100)}% of real lesions, about ${Math.round(a.precision * 100)}% of the spots it flags are real,
    and it names the right most-affected zone in about ${Math.round(a.zone_match * 100)}% of photos (guessing would be about 20%). It is a screening aid, not a count of acne, and it works best in even light with the whole face in view.</p></details>`;
}
function outlookHtml(f) {
  if (!f.outlook || !f.outlook.length) return '';
  return `<details class="outlook"><summary><strong>If this is not addressed: what doctors watch for</strong></summary><div class="stack" style="margin-top:12px">
    <p class="muted small">These are real conditions of the body area this zone is traditionally linked to. They are listed so a doctor can check for them. The link from facial spots to them is traditional and not proven.</p>
    ${f.outlook.map(o => `<div><strong>${esc(o.system)}</strong> <span class="badge ${o.evidence === 'traditional' ? 'accent' : 'info'}">${o.evidence === 'traditional' ? 'Traditional link' : 'Traditional + partial modern support'}</span>${o.already_reported ? ' <span class="badge progress">You reported an issue here</span>' : ''}
      <ul class="clean">${o.watch_for.map(w => `<li>${esc(w)}</li>`).join('')}</ul>${o.risk_factors.length ? `<p class="small"><strong>Factors you reported that raise attention:</strong> ${o.risk_factors.map(esc).join('; ')}.</p>` : ''}</div>`).join('')}</div></details>`;
}
function skinOutlookHtml(rep) {
  const o = rep.skin_outlook; if (!o) return '';
  return `<div class="finding"><h3>If the spots themselves are not managed <span class="badge success">Well established</span></h3><ul class="clean">${o.watch_for.map(w => `<li>${esc(w)}</li>`).join('')}</ul></div>`;
}
const LEVEL = { watch: ['progress', 'Worth watching'], mild: ['info', 'Mild'], none: ['neutral', 'Nothing flagged'] };
const evBadge = e => `<span class="badge ${/^established/.test(e) ? 'success' : /^partial/.test(e) ? 'info' : 'neutral'}">${esc(e)}</span>`;
function causesHtml(rep) {
  const c = rep.causes; if (!c) return '';
  const shown = c.drivers.filter(d => d.level !== 'none'), lv = { likely: ['progress', 'Likely contributor'], possible: ['info', 'Possible contributor'] };
  const cards = shown.map(d => `<article class="finding"><h3>${esc(d.label)} <span class="badge ${lv[d.level][0]}">${lv[d.level][1]}</span> ${evBadge(d.evidence)}</h3>
      <ul class="clean">${d.factors.map(f => `<li><strong>${esc(f.name)}:</strong> ${esc(f.detail)} <span class="muted small">(+${f.weight}, ${esc(f.evidence)})</span></li>`).join('')}</ul>
      <p class="small"><strong>How to check:</strong> ${esc(d.how_to_check)}</p></article>`).join('');
  return `<section class="stack"><h2 style="margin:8px 0 0">Why might you have these spots?</h2><p><strong>${esc(c.headline)}</strong></p>${cards}
    <details class="outlook"><summary><strong>What this cannot tell you</strong></summary><p class="small" style="margin-top:8px">${esc(c.caveat)} Not assessed here: ${c.not_assessed.map(esc).join('; ')}. Each score is the plain sum of the factors listed, and the weights come from published evidence, not from a trained model.</p></details></section>`;
}
function weatherSignalHtml(w) {
  if (!w) return '';
  const b = { humidity_pattern: ['progress', 'Follows humidity'], heat_pattern: ['progress', 'Follows heat'], no_clear_pattern: ['neutral', 'No clear pattern'], not_enough_scans: ['neutral', 'Not enough scans yet'] }[w.state];
  return card('Weather and your spots', `<div class="stack"><div class="row"><span class="badge ${b[0]}">${b[1]}</span> <span>${esc(w.message)}</span></div>
    <p class="muted small">Scans with weather data: ${w.n}. ${w.rho_humidity !== undefined ? `Humidity: rho ${w.rho_humidity} (p = ${w.p_humidity}); temperature: rho ${w.rho_temperature} (p = ${w.p_temperature}). ` : ''}Method: ${esc(w.method)}. It shows an association, not a cause.</p></div>`);
}
function cycleHtml(c) {
  if (!c) return '';
  const b = { premenstrual_pattern: ['progress', 'Premenstrual pattern'], no_clear_pattern: ['neutral', 'No clear pattern'], not_enough_scans: ['neutral', 'Not enough scans yet'] }[c.state];
  return card('Your periods and your spots', `<div class="stack"><div class="row"><span class="badge ${b[0]}">${b[1]}</span> <span>${esc(c.message)}</span></div>
    <p class="muted small">Scans in the week before a period: ${c.n_premenstrual}; other scans: ${c.n_other}. ${c.p_value !== undefined ? `Median ratio ${c.median_ratio}, p = ${c.p_value}. ` : ''}Method: ${esc(c.method)}. It assumes your cycle is regular; it shows an association, not a cause.</p></div>`);
}
function analysisHtml(rep) {
  const c = rep.context, sv = rep.severity; if (!c) return '';
  const shown = c.concerns.filter(x => x.level !== 'none');
  const items = shown.map(x => `<div class="finding"><h3>${esc(x.label)} <span class="badge ${LEVEL[x.level][0]}">${LEVEL[x.level][1]}</span> ${evBadge(x.evidence)}</h3>
      <ul class="clean">${x.factors.map(f => `<li><strong>${esc(f.name)}:</strong> ${esc(f.detail)} <span class="muted small">(+${f.weight}, ${esc(f.evidence)})</span></li>`).join('')}</ul></div>`).join('');
  return `<details class="outlook"><summary><strong>Season, region, gender and skin tone: what to watch</strong></summary><div class="stack" style="margin-top:12px">
    ${rep.weather ? `<p class="small">Local weather before this scan (${esc(rep.weather.place)}): <strong>${rep.weather.t_mean} °C</strong>, <strong>${rep.weather.rh_mean}% humidity</strong> (7-day average, highest day ${rep.weather.t_max} °C).</p>` : ''}
    <p class="small">Season: <strong>${esc(c.season_label)}</strong> · Climate: <strong>${esc(c.climate)}</strong> · Skin tone: <strong>${esc(c.skin_tone)}</strong>${sv ? ` · Spot burden: <strong>${esc(sv.tier.replace('_', ' '))}</strong>` : ''}</p>
    ${items || '<p class="muted">Nothing is flagged for your season, climate and profile.</p>'}
    <p class="muted small">Each score is the plain sum of the factors listed, so you can see exactly why it appears. The weights are written from published guidance, not learned from data, and seasonal studies disagree with each other. This is guidance to discuss with your doctor, not a diagnosis. ${sv ? esc(sv.note) : ''}</p></div></details>`;
}
function explainHtml(rep) {
  const x = rep.explanation; if (!x) return '';
  const tierTxt = { higher: 'Higher attention', typical: 'Typical', lower: 'Lower attention' };
  const blocks = x.systems.map(s => `<div class="finding"><h3>${esc(s.label)} <span class="badge ${s.tier === 'higher' ? 'progress' : 'neutral'}">${tierTxt[s.tier]}</span></h3>
      <div class="bars">${s.pushes.filter(p => p.trusted_push_pct !== 0).map(p => `<div class="bar-row"><span>${esc(p.label)}${p.evidence === 'unvalidated' ? ' <span class="badge neutral">unvalidated</span>' : ''}</span><div class="bar-track"><div class="bar-fill" style="--w:${Math.min(100, Math.abs(p.trusted_push_pct))}%"></div></div><span>${p.trusted_push_pct > 0 ? '↑ ' : '↓ '}${Math.abs(p.trusted_push_pct)}%</span></div>`).join('')}</div>
      <p class="small">${s.established_share_pct}% of this result rests on established risk factors; the rest rests on the face-zone link, which is unvalidated.</p>
      ${s.counterfactual ? `<p class="small"><strong>What would change it:</strong> ${esc(s.counterfactual.text)}</p>` : ''}</div>`).join('');
  return `<div class="stack" style="margin-top:12px"><strong>Why these levels? (explainable AI)</strong>
    ${blocks}
    <p class="muted small">↑ pushes toward higher attention, ↓ toward lower. Shares are of the total push, not probabilities. Each factor group is scored with exact Shapley values; the face-scan share is reduced by how reliable the scan is for the zones in your photos${x.scan_reliability !== null ? ` (${Math.round(x.scan_reliability * 100)}% for you)` : ''}. This explains the simulated model, not your body.</p></div>`;
}
function flareHtml(f) {
  if (!f) return '';
  const b = { flare: ['danger', 'Flare-up'], early_warning: ['progress', 'Early warning'], improving: ['success', 'Improving'], stable: ['neutral', 'Stable'], too_few_scans: ['neutral', 'Too few scans'] }[f.state];
  return card('Trend alert', `<div class="stack"><div class="row"><span class="badge ${b[0]}">${b[1]}</span> <span>${esc(f.message)}</span></div>
    ${f.drivers && f.drivers.length ? `<p class="small">Most of the rise is in: ${f.drivers.map(d => `<strong>${esc(ZONE_LABEL[d.zone] || d.zone)}</strong> (+${d.change} spots on average)`).join(', ')}.</p>` : ''}
    ${f.method ? `<p class="muted small">How this is decided: ${esc(f.method)}. It looks for a sustained rise, so one noisy scan does not trigger it. This is a trend alert, not a diagnosis.</p>` : ''}</div>`);
}
function zonesHtml(rep) {
  const bars = Object.keys(ZONE_LABEL).map(z => { const s = (rep.zone_share || {})[z] || 0; return `<div class="bar-row"><span>${ZONE_LABEL[z]}</span><div class="bar-track"><div class="bar-fill" style="--w:${Math.round(s * 100)}%"></div></div><span>${Math.round(s * 100)}%</span></div>`; }).join('');
  const finds = (rep.findings || []).map(f => `<article class="finding"><h3>${esc(f.label)} <span class="badge ${f.evidence === 'traditional' ? 'accent' : 'info'}">${f.evidence === 'traditional' ? 'Traditional indication' : 'Traditional + partial modern support'}</span>
      <span class="muted small">${f.spots} spots · ${Math.round(f.share * 100)}% of the density</span></h3>
      <div class="trad"><div><b>Traditional Chinese medicine:</b> ${esc(f.tcm)}</div><div><b>Ayurveda:</b> ${esc(f.ayurveda)}</div><div><b>Modern view:</b> ${esc(f.modern)}</div></div>
      <div class="note-box">${esc(f.personal_note)}</div>${reliabilityHtml(f)}${outlookHtml(f)}</article>`).join('');
  return `<div class="stack"><div class="bars" aria-label="Spot density by zone">${bars}</div>
    ${finds || stateBox('No clear regional pattern', 'Too few spots were found, or they are spread evenly across the face.')}</div>`;
}
function reportHtml(rep, previews = [], { canBook = false, noCta = false } = {}) {
  return `<div class="stack">
    <p><strong>${esc(rep.summary)}</strong></p>
    ${rep.suggest_appointment ? alertBox('info', `We suggest a doctor looks at this scan.${canBook ? ' <a href="#/appointments">Book a visit</a>' : ''}`) : ''}
    ${zonesHtml(rep)}
    ${typesHtml(rep)}
    ${whyHtml(rep.acne_why, { cta: canBook && !noCta, answers: false })}
    ${causesHtml(rep)}
    ${skinOutlookHtml(rep)}
    ${analysisHtml(rep)}
    ${accuracyHtml(rep)}
    ${previews.length ? `<div class="preview-grid">${previews.map(p => `<figure><img src="${p.image}" alt="${esc(p.view)} photo with face zones and spots marked"><figcaption>${esc(p.view)} view · ${p.spots} spots marked</figcaption></figure>`).join('')}</div>` : ''}</div>`;
}
function modal(title, bodyHtml, actionsHtml = '') {
  const el = document.createElement('div'); el.className = 'modal-backdrop'; el.innerHTML = `<div class="modal" role="dialog" aria-modal="true" aria-label="${esc(title)}"><div class="modal-head"><h2>${esc(title)}</h2><button class="icon-btn" aria-label="Close" data-close>×</button></div><div class="modal-body">${bodyHtml}</div><div class="modal-foot">${actionsHtml}</div></div>`;
  document.body.append(el); const close = () => el.remove(); el.addEventListener('click', e => { if (e.target === el || e.target.closest('[data-close]')) close(); }); return { el, close };
}
async function fileToDataUrl(file, max = 2000) {
  const bmp = await createImageBitmap(file); const k = Math.min(1, max / Math.max(bmp.width, bmp.height)); const c = document.createElement('canvas');
  c.width = Math.round(bmp.width * k); c.height = Math.round(bmp.height * k); c.getContext('2d').drawImage(bmp, 0, 0, c.width, c.height); return c.toDataURL('image/jpeg', 0.9);
}

/* ---------------- intake form ---------------- */
function intakeForm(initial, onSaved) {
  const v = initial || {}, L = v.lifestyle || {}, has = k => (v.conditions || []).includes(k);
  const sel = (id, opts, cur) => `<select class="select" id="${id}">${opts.map(o => `<option ${o === cur ? 'selected' : ''}>${o}</option>`).join('')}</select>`;
  const html = `<form id="intake" class="stack" novalidate>
    <div class="form-section">About you</div><div class="form-grid">
      <div class="field"><label for="h">Height (cm)</label><input class="input" id="h" type="number" min="50" max="250" value="${esc(v.height_cm ?? '')}"></div>
      <div class="field"><label for="w">Weight (kg)</label><input class="input" id="w" type="number" min="10" max="300" step="0.1" value="${esc(v.weight_kg ?? '')}"></div>
      <div class="field"><label for="a">Age</label><input class="input" id="a" type="number" min="1" max="120" value="${esc(v.age ?? '')}"></div>
      <div class="field"><label for="sx">Gender</label>${sel('sx', ['', 'Female', 'Male', 'Other'], v.sex || '')}</div></div>
    <div class="form-section">Where you live and your skin</div><div class="form-grid">
      <div class="field"><label for="cl">Climate where you live</label><select class="select" id="cl">${[['', 'Not sure'], ['hot_humid', 'Hot and humid (coastal)'], ['hot_dry', 'Hot and dry'], ['temperate', 'Moderate or mixed'], ['cold', 'Cold or hill region']].map(([k, l]) => `<option value="${k}" ${k === (v.climate || '') ? 'selected' : ''}>${l}</option>`).join('')}</select></div>
      <div class="field"><label for="tn">Skin tone</label><select class="select" id="tn">${[['', 'Not sure'], ['fair', 'Fair (burns easily, rarely tans)'], ['medium', 'Medium or olive'], ['deep', 'Brown to deep']].map(([k, l]) => `<option value="${k}" ${k === (v.skin_tone || '') ? 'selected' : ''}>${l}</option>`).join('')}</select></div>
      <div class="field"><label for="ct">City (optional)</label><input class="input" id="ct" placeholder="for example Pune" value="${esc(v.city || '')}">${v.geo ? `<span class="muted small">Using: ${esc(v.geo.name)}</span>` : ''}</div>
      <label class="choice span-2"><input type="checkbox" id="uw" ${v.use_weather ? 'checked' : ''}> Use my city to look up local weather (temperature and humidity). Only the city name is sent to Open-Meteo, a free weather service, and later only your area's coordinates, rounded to about 1 km. No name, email, photo or health data is sent.</label></div>
    <div class="form-section">Periods (optional, if they apply to you)</div><div class="form-grid">
      <div class="field"><label for="pr">Are your periods regular?</label><select class="select" id="pr">${[['', 'Not applicable'], ['regular', 'Regular'], ['irregular', 'Irregular'], ['none', 'No periods']].map(([k, l]) => `<option value="${k}" ${k === (v.period_regularity || '') ? 'selected' : ''}>${l}</option>`).join('')}</select></div>
      <div class="field"><label for="pf">Do spots get worse before your period?</label><select class="select" id="pf">${[['', 'Not sure'], ['yes', 'Yes'], ['no', 'No']].map(([k, l]) => `<option value="${k}" ${k === (v.premenstrual_flare || '') ? 'selected' : ''}>${l}</option>`).join('')}</select></div>
      <div class="field"><label for="lp">First day of your last period</label><input class="input" id="lp" type="date" value="${esc(v.last_period || '')}"></div>
      <div class="field"><label for="cd">Usual cycle length (days)</label><input class="input" id="cd" type="number" min="20" max="45" value="${esc(v.cycle_days ?? '')}"></div></div>
    <div class="form-section">Health history: do you have, or have you had, any issue with:</div>
    <div class="cond-grid">${Object.entries(SYSTEMS).map(([k, l]) => `<label class="choice"><input type="checkbox" name="cond" value="${k}" ${has(k) ? 'checked' : ''}> ${esc(l)}</label>`).join('')}</div>
    <div class="form-grid"><div class="field span-2"><label for="cn">Tell us more about any of the above</label><textarea class="textarea" id="cn">${esc(v.condition_notes || '')}</textarea></div>
      <div class="field"><label for="md">Current medicines</label><input class="input" id="md" value="${esc(v.medications || '')}"></div>
      <div class="field"><label for="al">Allergies</label><input class="input" id="al" value="${esc(v.allergies || '')}"></div>
      <div class="field span-2"><label for="fh">Family history (diabetes, thyroid, PCOS, digestive conditions...)</label><input class="input" id="fh" value="${esc(v.family_history || '')}"></div></div>
    <div class="form-section">Lifestyle</div><div class="form-grid">
      <div class="field"><label for="sl">Sleep (hours a night)</label><input class="input" id="sl" type="number" min="0" max="16" step="0.5" value="${esc(L.sleep_hours ?? '')}"></div>
      <div class="field"><label for="dt">Diet</label>${sel('dt', ['', 'Vegetarian', 'Vegan', 'Eggetarian', 'Non-vegetarian', 'Mixed'], L.diet || '')}</div>
      <div class="field"><label for="ex">Exercise</label>${sel('ex', ['', 'None', '1-2 days a week', '3-5 days a week', 'Daily'], L.exercise || '')}</div>
      <div class="field"><label for="st">Stress level</label>${sel('st', ['', 'Low', 'Moderate', 'High'], L.stress || '')}</div>
      <div class="field"><label for="sm">Smoking</label>${sel('sm', ['', 'No', 'Occasionally', 'Regularly'], L.smoking || '')}</div>
      <div class="field"><label for="ac">Alcohol</label>${sel('ac', ['', 'No', 'Occasionally', 'Regularly'], L.alcohol || '')}</div>
      <div class="field span-2"><label for="sk">Skin and hair care (products, hats or helmets, anything you changed recently)</label><textarea class="textarea" id="sk">${esc(v.skin_notes || '')}</textarea></div></div>
    <div id="ierr"></div><div class="form-actions"><button class="btn btn-primary" type="submit">Save and continue</button></div></form>`;
  const mount = root => {
    $('#intake', root).onsubmit = async ev => {
      ev.preventDefault(); const num = id => { const x = $('#' + id, root).value; return x === '' ? null : Number(x); }; const txt = id => $('#' + id, root).value.trim();
      const body = { height_cm: num('h'), weight_kg: num('w'), age: num('a'), sex: txt('sx'), conditions: [...root.querySelectorAll('input[name=cond]:checked')].map(i => i.value), condition_notes: txt('cn'),
        medications: txt('md'), allergies: txt('al'), family_history: txt('fh'), skin_notes: txt('sk'), climate: txt('cl'), skin_tone: txt('tn'), city: txt('ct'), use_weather: $('#uw', root).checked, period_regularity: txt('pr'), premenstrual_flare: txt('pf'), last_period: txt('lp'), cycle_days: num('cd'), lifestyle: { sleep_hours: num('sl'), diet: txt('dt'), exercise: txt('ex'), stress: txt('st'), smoking: txt('sm'), alcohol: txt('ac') } };
      try { await api('/patient/intake', { method: 'PUT', body }); toast('Health form saved', 'success'); onSaved(); } catch (e) { $('#ierr', root).innerHTML = alertBox('error', esc(e.message), 'alert'); }
    };
  };
  return { html, mount };
}

/* ---------------- face scan ---------------- */
const flowSteps = (labels, at) => `<ol class="flow-steps" aria-label="Progress">${labels.map((n, i) => `<li class="${i < at ? 'done' : ''}" ${i === at ? 'aria-current="step"' : ''}><b>${String(i + 1).padStart(2, '0')}</b>${esc(n)}</li>`).join('')}</ol>`;
function scanPanel(onDone, { requireAll = false } = {}) {
  const slots = [['front', 'Front', true], ['left', 'Left side', requireAll], ['right', 'Right side', requireAll]];
  const html = `<div class="stack">
    <ul class="photo-tips"><li>Daylight or an even light</li><li>Whole face in view</li><li>No make-up, no filters</li></ul>
    <div class="photo-slots">${slots.map(([k, l, req]) => `<div class="slot" data-slot="${k}"><strong>${l} <span class="muted small" style="font-weight:400">${req ? '(needed)' : '(optional)'}</span></strong><div class="thumb">No photo yet</div>
      <div class="row"><label class="btn btn-secondary btn-sm">Choose<input type="file" accept="image/*" hidden></label><label class="btn btn-ghost btn-sm" data-cam="${k}">${icon('cam', 'sm')} Camera<input type="file" accept="image/*" capture="user" hidden></label></div></div>`).join('')}</div>
    <p class="muted small">${requireAll ? 'Your first scan needs all three angles so every part of your face is covered. After this, a front photo is enough.' : 'A front photo is enough. Side photos make the result more accurate.'} Your photos are private: only you and the doctors you see can open them, and admins cannot.</p>
    <div id="serr"></div><div class="row"><button class="btn btn-primary btn-lg" id="analyse" disabled>Check my face</button><span id="busy" class="scan-busy" hidden><span class="spinner"></span> Checking your photos. This takes a few seconds.</span></div></div>`;
  const mount = root => {
    const photos = {}; const check = () => { $('#analyse', root).disabled = requireAll ? !(photos.front && photos.left && photos.right) : !photos.front; };
    const setPhoto = (k, url) => { photos[k] = url; const s = $(`[data-slot=${k}]`, root); s.classList.add('filled'); const t = s.querySelector('.thumb'); t.style.backgroundImage = `url(${url})`; t.textContent = ''; check(); };
    const fromFile = async (k, f) => { if (f) { try { setPhoto(k, await fileToDataUrl(f)); } catch { toast('That file could not be opened as a photo', 'error'); } } };
    root.querySelectorAll('[data-slot]').forEach(s => { const k = s.dataset.slot; s.querySelectorAll('input[type=file]').forEach(inp => inp.onchange = e => fromFile(k, e.target.files[0])); });
    root.querySelectorAll('[data-cam]').forEach(b => b.addEventListener('click', async e => {      // live camera where the browser allows it; otherwise the phone's own camera through the file input
      if (e.target.tagName === 'INPUT' || !(navigator.mediaDevices && navigator.mediaDevices.getUserMedia)) return;
      e.preventDefault(); let stream; try { stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'user' } }); } catch { b.querySelector('input').click(); return; }
      const m = modal('Take a photo', '<div class="cam"><video autoplay playsinline muted></video></div>', '<button class="btn btn-secondary" data-close>Cancel</button><button class="btn btn-primary" id="snap">Capture</button>');
      const vid = m.el.querySelector('video'); vid.srcObject = stream; const stop = () => stream.getTracks().forEach(t => t.stop()); m.el.addEventListener('click', ev => { if (ev.target === m.el || ev.target.closest('[data-close]')) stop(); });
      m.el.querySelector('#snap').onclick = () => { const c = document.createElement('canvas'); c.width = vid.videoWidth; c.height = vid.videoHeight; c.getContext('2d').drawImage(vid, 0, 0); setPhoto(b.dataset.cam, c.toDataURL('image/jpeg', 0.9)); stop(); m.close(); };
    }));
    $('#analyse', root).onclick = async () => {
      $('#serr', root).innerHTML = ''; $('#analyse', root).disabled = true; $('#busy', root).hidden = false;
      try { const r = await api('/patient/scan', { method: 'POST', body: photos }); me = await api('/me'); await onDone(r); return; }
      catch (e) { $('#serr', root).innerHTML = alertBox('error', esc(e.message), 'alert'); }
      $('#busy', root).hidden = true; check();
    };
  };
  return { html, mount };
}

/* The one guided flow, used for first-time setup and for the weekly scan: photos -> questions -> results.
   `at` is where its first step sits in the step bar; `start` lets setup resume after a refresh. */
function resultLead(rep, why, pr) {
  const t = rep.acne_types && rep.acne_types.profile, ch = pr && pr.change_vs_previous_pct;
  const delta = ch === null || ch === undefined ? 'This is your starting point. Next week we can compare.' : ch < 0 ? `${Math.abs(ch)}% fewer than your last scan.` : ch > 0 ? `${ch}% more than your last scan.` : 'The same as your last scan.';
  const lv = { likely: ['progress', 'Likely'], possible: ['info', 'Possible'] };
  const top = (why && why.drivers || []).slice(0, 3);
  return `<div class="result-lead"><div><p class="eyebrow">Your scan</p><div class="bignum">${rep.total_spots}<small>spots found</small></div><p class="muted" style="margin:0 0 var(--s-3)">${esc(delta)}</p>${t ? `<p><strong>${esc(t.text)}.</strong></p>` : ''}</div>
    <div>${why ? `<p class="eyebrow">Why it may be happening</p>${why.summary ? `<div class="note-box">${esc(why.summary)}</div>` : ''}
      <ol class="reasons" style="margin-top:var(--s-5)">${top.map(d => `<li><span><strong>${esc(d.label)}</strong><span class="why">${esc(((d.because || [])[0] || {}).text || d.how_to_check || '')}</span></span><span class="badge ${lv[d.level] ? lv[d.level][0] : 'neutral'}">${lv[d.level] ? lv[d.level][1] : esc(d.level)}</span></li>`).join('')}</ol>`
      : `<p class="eyebrow">Why it may be happening</p><p class="muted">Answer the questions to see the likely reasons.</p>`}</div></div>`;
}
async function checkin(box, { labels, at = 0, requireAll = false, start = 'photos', onFinish }) {
  const bar = i => flowSteps(labels, at + i);
  const photos = () => { const part = scanPanel(async () => { await questions(); }, { requireAll });
    box.innerHTML = bar(0) + `<h2 class="flow-h">Your photos</h2><p class="flow-lede">${requireAll ? 'Three quick photos so we can see your whole face.' : 'One photo is enough for your weekly check.'}</p>` + part.html; part.mount(box); };
  const questions = async () => {
    const d = await api('/patient/acne'); if (!d.types || !d.questions || !d.questions.length) return results();
    box.innerHTML = bar(1) + '<div class="q-card" id="whybox"></div>';
    whyFlow($('#whybox', box), d.questions, async A => { await api('/patient/acne/why', { method: 'POST', body: { answers: A } }); await results(); });
  };
  const results = async () => {
    const [d, pr, scans] = await Promise.all([api('/patient/acne'), api('/patient/progress'), api('/patient/scans')]);
    box.innerHTML = bar(2) + `<h2 class="flow-h">Your result</h2>` + resultLead(scans[0].report, d.result, pr) + '<div id="endcta"></div>';
    if (onFinish) onFinish($('#endcta', box), { rep: scans[0].report, why: d.result, pr });
  };
  try { if (start === 'results') await results(); else if (start === 'questions') await questions(); else photos(); }
  catch (e) { box.innerHTML = alertBox('error', esc(e.message), 'alert'); }
}

/* ---------------- doctor picker (first choice and switch) ---------------- */
async function doctorPicker(mode, onDone) {
  const rec = await api('/patient/recommended-doctors'); const cur = me.onboarding.doctor_id; const list = mode === 'switch' ? rec.filter(d => d.id !== cur) : rec;
  const top = list.findIndex(d => d.recommended && !d.generalist);
  const html = `<div class="stack"><p class="muted">${mode === 'switch' ? 'Choose a different doctor. Your previous doctor keeps read access to your record, and the new doctor sees your full history, including earlier notes. Upcoming visits with your previous doctor are cancelled.' : 'Ranked by how well each doctor\'s focus matches your scan and your answers. You can pick anyone.'}</p>
    <ul class="picker-list" role="radiogroup" aria-label="Doctors">${list.map((d, i) => `<li class="picker-item ${i === Math.max(top, 0) && mode !== 'switch' ? 'is-selected' : ''}"><input type="radio" name="doc" value="${d.id}" id="d${d.id}" data-name="${esc(d.name)}" ${i === Math.max(top, 0) && mode !== 'switch' ? 'checked' : ''}>
      <label for="d${d.id}" style="flex:1;cursor:pointer"><strong>${esc(d.name)}</strong> ${i === top ? '<span class="badge success">Best match</span>' : d.generalist ? '<span class="badge neutral">General physician</span>' : ''}<br><span class="muted small">${esc(d.specialization)}</span>
      ${d.why.length ? `<br><span class="small">Fits your: ${d.why.map(esc).join(', ')}</span>` : ''}</label></li>`).join('')}</ul>
    ${mode === 'switch' ? '<div class="field"><label for="why">Why are you switching? (shared with both doctors)</label><input class="input" id="why" placeholder="e.g. new hormonal concern"></div>' : ''}
    <div id="derr"></div><div class="form-actions sticky-actions"><button class="btn btn-primary btn-lg" id="pick">${mode === 'switch' ? 'Switch doctor' : 'Choose this doctor'}</button></div></div>`;
  const mount = root => {
    const sync = () => { const c = root.querySelector('input[name=doc]:checked'); root.querySelectorAll('.picker-item').forEach(x => x.classList.toggle('is-selected', x.contains(c))); if (mode !== 'switch' && c) $('#pick', root).textContent = `Choose ${c.dataset.name}`; };
    root.querySelectorAll('.picker-item').forEach(li => li.onclick = () => { li.querySelector('input').checked = true; sync(); }); sync();
    $('#pick', root).onclick = async () => {
      const sel = root.querySelector('input[name=doc]:checked'); if (!sel) { $('#derr', root).innerHTML = alertBox('error', 'Please choose a doctor.', 'alert'); return; }
      try { await api(mode === 'switch' ? '/patient/switch-doctor' : '/patient/doctor', { method: 'POST', body: mode === 'switch' ? { doctor_id: +sel.value, reason: ($('#why', root) || {}).value || '' } : { doctor_id: +sel.value } }); toast(mode === 'switch' ? 'Doctor changed' : 'Doctor chosen', 'success'); onDone(sel.dataset.name); }
      catch (e) { $('#derr', root).innerHTML = alertBox('error', esc(e.message), 'alert'); }
    };
  };
  return { html, mount };
}

/* ---------------- pick a time (used when setting up and on the Visits page) ---------------- */
const fmtDay = d => D(d + ' 00:00').toLocaleDateString('en-IN', { weekday: 'short', day: 'numeric', month: 'short' });
function slotBooker(slots, { reason = '', onBooked } = {}) {
  const days = Object.keys(slots);
  const html = days.length ? `<div id="booker"><p class="eyebrow">1 · Pick a day</p><div class="slot-days" id="days">${days.map((d, i) => `<button class="slot-btn" data-day="${d}" aria-pressed="${i === 0}">${esc(fmtDay(d))}</button>`).join('')}</div>
      <p class="eyebrow" style="margin-top:var(--s-5)">2 · Pick a time</p><div class="slot-times" id="times"></div>
      <div class="field" style="margin-top:var(--s-5);max-width:520px"><label for="rs">What would you like to discuss?</label><input class="input" id="rs" value="${esc(reason)}" placeholder="e.g. spots on my forehead"></div>
      <div class="form-actions"><button class="btn btn-primary btn-lg" id="book" disabled>Book this time</button></div><div id="berr"></div></div>` : stateBox('No free times', 'Your doctor has nothing open in the next 4 weeks. Please check back soon.');
  const mount = root => {
    const el = $('#booker', root); if (!el) return; let day = days[0], time = null;
    const draw = () => { $('#times', el).innerHTML = (slots[day] || []).map(t => `<button class="slot-btn" data-t="${t}" aria-pressed="${t === time}">${t}</button>`).join(''); $('#book', el).disabled = !time; $('#book', el).textContent = time ? `Book ${fmtDay(day)}, ${time}` : 'Book this time'; }; draw();
    el.addEventListener('click', async e => {
      const d = e.target.closest('[data-day]'), t = e.target.closest('[data-t]');
      if (d) { day = d.dataset.day; time = null; el.querySelectorAll('[data-day]').forEach(x => x.setAttribute('aria-pressed', x === d)); draw(); }
      else if (t) { time = t.dataset.t; draw(); }
      else if (e.target.closest('#book')) { try { await api('/appointments', { method: 'POST', body: { start: `${day} ${time}`, reason: $('#rs', el).value } }); await onBooked(`${fmtDay(day)}, ${time}`); } catch (er) { $('#berr', el).innerHTML = alertBox('error', esc(er.message), 'alert'); } }
    });
  };
  return { html, mount };
}

/* ---------------- progress charts (inline SVG, no library) ---------------- */
const PALETTE = ['#0d3b52', '#1f7a5c', '#b5471b', '#8a5a00', '#6b7a8f'];
const AX = '#5b6a7e', GRID = 'rgba(20,40,61,.13)';
function lineChart(series, labels, label) {
  const W = 720, H = 250, m = { l: 44, r: 16, t: 14, b: 38 }, n = labels.length; const max = Math.max(1, ...series.flatMap(s => s.values)) * 1.15;
  const x = i => m.l + (n === 1 ? (W - m.l - m.r) / 2 : i * (W - m.l - m.r) / (n - 1)), y = v => H - m.b - v / max * (H - m.t - m.b);
  const grid = [0, 1, 2, 3, 4].map(k => { const v = max * k / 4, yy = y(v); return `<line x1="${m.l}" x2="${W - m.r}" y1="${yy}" y2="${yy}" stroke="${GRID}"/><text x="${m.l - 8}" y="${yy + 4}" font-size="11" text-anchor="end" fill="${AX}">${Math.round(v)}</text>`; }).join('');
  const xl = labels.map((l, i) => (n <= 8 || i % Math.ceil(n / 8) === 0 || i === n - 1) ? `<text x="${x(i)}" y="${H - 14}" font-size="11" text-anchor="middle" fill="${AX}">${esc(l)}</text>` : '').join('');
  const lines = series.map(s => `<polyline fill="none" stroke="${s.color}" stroke-width="2.5" points="${s.values.map((v, i) => `${x(i)},${y(v)}`).join(' ')}"/>${s.values.map((v, i) => `<circle cx="${x(i)}" cy="${y(v)}" r="4" fill="${s.color}"><title>${esc(s.name)}: ${v} on ${esc(labels[i])}</title></circle>`).join('')}`).join('');
  return `<svg viewBox="0 0 ${W} ${H}" style="width:100%;height:auto" role="img" aria-label="${esc(label)}">${grid}${xl}${lines}</svg>`;
}
function whyProgressCard(list, patient) {
  if (!list || !list.length) return card('Why the spots look this way', `<p class="muted">${patient ? 'No answers yet. <a href="#/why">Answer a few short questions</a> and the reason will show here.' : 'The patient has not answered the questions yet.'}</p>`);
  const trail = list.length > 1 ? `<ol class="qa-trail" aria-label="Top contributor over time">${list.slice().reverse().map((w, i) => `${i ? '<li aria-hidden="true" class="muted">&rarr;</li>' : ''}<li><span class="muted small">${esc(fmtDate(w.date))}</span> <span class="badge neutral">${esc(w.top || 'No clear reason')}</span></li>`).join('')}</ol>` : '';
  return card('Why the spots look this way', `<p class="muted small" style="margin-bottom:12px">${list.length} set${list.length === 1 ? '' : 's'} of answers, newest first. Open one to see what was answered and why.</p>${trail}${whySessions(list)}`, patient ? '<a class="btn btn-secondary btn-sm" href="#/why">Answer again</a>' : '');
}
function progressHtml(pr, { patient = false, scans = [], part = '' } = {}) {
  if (!pr.n) return stateBox('No scans yet', 'Progress appears here after the first scan.');
  const S = pr.series, labels = S.map(p => D(p.date).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' }));
  const statusBadgeS = { on_track: '<span class="badge success">On track</span>', due: '<span class="badge progress">Due now</span>', overdue: '<span class="badge danger">Overdue</span>' }[pr.status];
  const ch = pr.change_vs_first_pct, chTxt = ch === null ? '-' : (ch > 0 ? '+' : '') + ch + '%';
  const zoneSeries = Object.keys(ZONE_LABEL).map((z, i) => ({ name: ZONE_LABEL[z], color: PALETTE[i], values: S.map(p => (p.zones || {})[z] || 0) }));
  const rows = S.slice().reverse().map((p, i, arr) => { const prev = arr[i + 1]; const d = prev && prev.total ? Math.round(100 * (p.total - prev.total) / prev.total) : null;
    const top = Object.entries(p.share && Object.keys(p.share).length ? p.share : p.zones || {}).sort((a, b) => b[1] - a[1])[0];
    const sc = scans.find(x => x.created === p.date); return `<tr><td class="cell-title">${esc(fmtDate(p.date))}</td><td class="num">${p.total}</td><td class="num">${d === null ? '-' : (d > 0 ? '+' : '') + d + '%'}</td><td>${top ? esc(ZONE_LABEL[top[0]] || top[0]) : '-'}</td><td class="actions">${sc && sc.photos.length ? `<button class="btn btn-secondary btn-sm" data-scan-photos="${sc.id}" data-views="${sc.photos.join(',')}" data-3d="${sc.face3d ? 1 : 0}" data-date="${esc(fmtDate(sc.created))}">Photos</button>` : ''}</td></tr>`; }).join('');
  const wk = pr.adherence.weeks_with_scan;
  const parts = {
    overview: `<div class="stack"><div class="grid cols-4">${tile('Scans taken', pr.n)}${tile('Last scan', esc(fmtDate(pr.series[S.length - 1].date)), pr.days_since + ' days ago', 'sm')}
      ${tile('Next scan due', esc(fmtDate(pr.next_due)), '', 'sm')}${tile('Change since first scan', chTxt, ch === null ? 'Need two scans to compare' : ch < 0 ? 'fewer spots found' : ch > 0 ? 'more spots found' : 'no change', ch > 0 ? 'warn' : '')}</div>
    <div class="row">${statusBadgeS} <span class="muted small">Weekly streak: <strong>${pr.streak_weeks}</strong> week${pr.streak_weeks === 1 ? '' : 's'}</span></div>
    ${card('Total spots found over time', S.length > 1 ? lineChart([{ name: 'Total spots', color: PALETTE[0], values: S.map(p => p.total) }], labels, 'Total spots found per scan') : `<p class="muted">One scan so far. ${patient ? 'Take another next week to start seeing a trend.' : ''}</p>${lineChart([{ name: 'Total spots', color: PALETTE[0], values: S.map(p => p.total) }], labels, 'Total spots found per scan')}`)}
    ${card('Scanning habit', `<div class="bars"><div class="bar-row"><span>Weeks with a scan (last 8)</span><div class="bar-track"><div class="bar-fill" style="--w:${Math.round(100 * wk / 8)}%"></div></div><span>${wk}/8</span></div></div>`)}</div>`,
    zones: `<div class="stack">    ${card('Spots by face zone', lineChart(zoneSeries, labels, 'Spots found per zone per scan') + `<ul class="legend" style="grid-template-columns:repeat(auto-fit,minmax(170px,1fr))">${zoneSeries.map(z => `<li><span class="swatch" style="background:${z.color}"></span>${esc(z.name)}</li>`).join('')}</ul>`)}</div>`,
    alerts: `<div class="stack">    ${flareHtml(pr.flare)}
    ${cycleHtml(pr.cycle)}
    ${weatherSignalHtml(pr.weather_signal)}</div>`,
    answers: `<div class="stack">    ${whyProgressCard(pr.why, patient)}</div>`,
    scans: `<div class="stack">    ${card('Every scan', `<div class="table-wrap"><table class="table"><thead><tr><th>Date</th><th class="num">Spots</th><th class="num">vs previous</th><th>Most affected zone</th><th></th></tr></thead><tbody>${rows}</tbody></table></div>`)}
    ${alertBox('info', 'Spot counts depend on lighting, distance and camera. For a fair comparison, scan in similar light, at a similar distance, without make-up. Treat changes as a guide and talk to your doctor about what they mean.')}</div>`,
  };
  return part ? parts[part] || parts.overview : `<div class="stack">${['overview', 'alerts', 'zones', 'answers', 'scans'].map(k => parts[k]).join('')}</div>`;
}
async function pProgress(arg) {
  const [pr, scans] = await Promise.all([api('/patient/progress'), api('/patient/scans')]);
  const tab = ['zones', 'alerts', 'answers', 'scans'].includes(arg) ? arg : 'overview';
  return { title: 'History', sub: { overview: 'How your scans change over time.', zones: 'Spots in each part of your face, scan by scan.', alerts: 'Flare-ups and patterns with periods and weather.', answers: 'What you answered each time, and the main reason.', scans: 'Every scan, with its photos.' }[tab], actions: '<a class="btn btn-primary" href="#/scan">Scan my face</a>', html: `<div class="stack">${progressHtml(pr, { patient: true, scans, part: tab })}</div>` };
}
async function aEmails() {
  const d = await api('/admin/emails'); const st = { sent: 'success', dry_run: 'info', failed: 'danger' };
  return { title: 'Emails', sub: d.live ? 'Sent through your mail server.' : 'Saved here. Sending through a mail server is not switched on yet.', actions: '<button class="btn btn-secondary" id="runrem">Run reminders now</button>',
    html: card('Recent emails', d.rows.length ? `<div class="table-wrap"><table class="table"><thead><tr><th>When</th><th>To</th><th>Subject</th><th>Type</th><th>Status</th></tr></thead><tbody>${d.rows.map(e => `<tr><td>${esc(fmtDT(e.created.replace('T', ' ')))}</td><td>${esc(e.to_addr)}</td><td>${esc(e.subject)}</td><td>${esc(e.kind)}</td><td><span class="badge ${st[e.status] || 'neutral'}">${esc(e.status === 'dry_run' ? 'saved' : e.status)}</span>${e.error ? `<div class="cell-sub">${esc(e.error)}</div>` : ''}</td></tr>`).join('')}</tbody></table></div>` : stateBox('No emails yet', 'Booking an appointment or running reminders will add rows here.')),
    mount(r) { $('#runrem').onclick = async () => { const x = await api('/admin/run-reminders', { method: 'POST' }); toast(`${x.processed.length} reminder(s) processed`, 'success'); route(); }; } };
}

/* ---------------- patient ---------------- */
const go = h => { if (location.hash === h) route(); else location.hash = h; };
const fmtTime = ts => D(ts).toLocaleString('en-IN', { weekday: 'long', day: 'numeric', month: 'long', hour: 'numeric', minute: '2-digit' });
function spark(values) {
  const W = 260, H = 70, n = values.length, mx = Math.max(...values), mn = Math.min(...values), x = i => n === 1 ? W / 2 : 6 + i * (W - 12) / (n - 1), y = v => H - 8 - (v - mn) / ((mx - mn) || 1) * (H - 20);
  return `<svg class="spark" viewBox="0 0 ${W} ${H}" role="img" aria-label="Spots found in your last ${n} scans: ${values.join(', ')}"><polyline fill="none" style="stroke:var(--deep)" stroke-width="2" stroke-linejoin="round" points="${values.map((v, i) => `${x(i)},${y(v)}`).join(' ')}"/><circle cx="${x(n - 1)}" cy="${y(values[n - 1])}" r="4.5" style="fill:var(--accent)"/></svg>`;
}
const WIZ = ['Your details', 'Scan', 'Questions', 'Results', 'Doctor and visit'];
async function wizard() {
  const ob = me.onboarding, stage = sessionStorage.getItem('fvwiz'), first = esc(me.name.split(' ')[0]);
  const frame = inner => { shell(false, '', `<div class="flow">${inner}</div>`); return $('#main'); };
  if (ob.needs_intake) {
    const part = intakeForm(null, async () => { me = await api('/me'); route(); });
    frame(`${flowSteps(WIZ, 0)}<h2 class="flow-h">Welcome, ${first}. Tell us about you.</h2><p class="flow-lede">We ask this once. Your doctor reads it before your visit, and you can change it any time. Skip anything you do not know.</p>${part.html}`); part.mount($('#main')); return;
  }
  if (stage === 'doctor' || stage === 'book') {
    if (stage === 'doctor') {
      const part = await doctorPicker('first', () => { sessionStorage.setItem('fvwiz', 'book'); api('/me').then(m => { me = m; route(); }); });
      frame(`${flowSteps(WIZ, 4)}<h2 class="flow-h">Choose your doctor</h2>${part.html}`); part.mount($('#main')); return;
    }
    const [slots, docs] = await Promise.all([api('/slots?days=28'), api('/doctors')]); const doc = docs.find(d => d.id === me.onboarding.doctor_id) || { name: 'your doctor' };
    const done = () => { sessionStorage.removeItem('fvwiz'); go('#/home'); };
    const bk = slotBooker(slots, { reason: 'Review of my face scan', onBooked: async when => { toast(`Booked for ${when}. ${doc.name} can see it now.`, 'success'); done(); } });
    frame(`${flowSteps(WIZ, 4)}<h2 class="flow-h">Book a time with ${esc(doc.name)}</h2><p class="flow-lede">They will see your scan and your answers before you meet. You can also skip this and book later.</p>${bk.html}<p style="margin-top:var(--s-5)"><button class="link-btn" id="skipbook">Skip, I will book later</button></p>`);
    bk.mount($('#main')); $('#skipbook').onclick = done; return;
  }
  const box = frame('<div id="flowbox"></div>') && $('#flowbox');
  const end = el => { el.innerHTML = `<div class="next-step"><p>Next, pick a doctor who fits what we found. You will see who matches best.</p><button class="btn btn-primary btn-lg" id="tonext">Choose my doctor</button></div>`; $('#tonext', el).onclick = () => { sessionStorage.setItem('fvwiz', 'doctor'); route(); }; };
  let start = 'photos';
  if (!ob.needs_scan) { const d = await api('/patient/acne'); start = d.result ? 'results' : 'questions'; }
  checkin(box, { labels: WIZ, at: 1, requireAll: true, start, onFinish: end });
}
async function pHome() {
  const [appts, docs, pr] = await Promise.all([api('/patient/appointments'), api('/doctors'), api('/patient/progress')]);
  const doc = docs.find(d => d.id === me.onboarding.doctor_id), first = esc(me.name.split(' ')[0]);
  const next = appts.filter(upcoming).sort((a, b) => a.start_ts.localeCompare(b.start_ts))[0], note = appts.find(a => a.note);
  const S = pr.series, last = S[S.length - 1], ch = pr.change_vs_previous_pct, w = (pr.why || [])[0];
  const head = pr.status === 'overdue' ? `Your scan is <em>overdue</em>, ${first}.` : pr.status === 'due' ? `Time for this week's <em>scan</em>, ${first}.` : `Good going, <em>${first}</em>.`;
  const ago = pr.days_since === 0 ? 'today' : `${pr.days_since} day${pr.days_since === 1 ? '' : 's'} ago`;
  const lede = pr.status === 'on_track' ? `You last scanned ${ago}. The next one is due ${esc(fmtDate(pr.next_due))}. Scanning sooner is fine if something changes.` : `It has been ${pr.days_since} days since your last scan. A front photo is enough, and it takes about two minutes.`;
  const delta = ch === null || ch === undefined ? 'your starting point' : ch < 0 ? `${Math.abs(ch)}% fewer than the scan before` : ch > 0 ? `${ch}% more than the scan before` : 'the same as the scan before';
  const rows = S.slice(-4).reverse().map((p, i, arr) => { const prev = S[S.length - 2 - i]; const d = prev && prev.total ? Math.round(100 * (p.total - prev.total) / prev.total) : null; return `<tr><td class="cell-title">${esc(fmtDate(p.date))}</td><td class="num">${p.total}</td><td class="num">${d === null ? '-' : (d > 0 ? '+' : '') + d + '%'}</td></tr>`; }).join('');
  return { bare: true, html: `<section class="hero"><div><p class="eyebrow">${esc(new Date().toLocaleDateString('en-IN', { weekday: 'long', day: 'numeric', month: 'long' }))}</p><h1>${head}</h1><p class="lede">${lede}</p>
      <div class="hero-actions"><a class="btn btn-primary btn-lg" href="#/scan">Scan my face</a><a class="btn btn-ghost" href="#/progress">See my history</a></div></div>
      <aside class="hero-side" aria-label="Your last scan"><p class="eyebrow">Last scan · ${esc(fmtDate(last.date))}</p><div class="bignum">${last.total}<small>spots found</small></div><p class="muted" style="margin:var(--s-2) 0 var(--s-3)">${esc(delta)}</p>${S.length > 1 ? spark(S.slice(-12).map(p => p.total)) : ''}
      ${w && w.top ? `<p style="margin-top:var(--s-3)">Main reason right now: <strong>${esc(w.top)}</strong>. <a href="#/why">See why</a></p>` : `<p style="margin-top:var(--s-3)"><a href="#/why">Answer the questions to see why</a></p>`}</aside></section>
    <div class="columns">
      <section class="card"><div class="card-head"><h2>Next visit</h2></div>${next ? `<p class="tile-value" style="font-size:var(--t-xl)">${esc(fmtTime(next.start_ts))}</p><p class="muted">with ${esc(next.doctor)}</p><a href="#/appointments">Manage visits</a>` : `<p class="muted">Nothing booked.</p><a class="btn btn-secondary btn-sm" href="#/appointments">Book a visit</a>`}</section>
      <section class="card"><div class="card-head"><h2>Your doctor</h2></div>${doc ? `<p style="margin:0"><strong>${esc(doc.name)}</strong></p><p class="muted">${esc(doc.specialization)}</p><a href="#/doctor">Change doctor</a>` : '<p class="muted">Not chosen yet.</p>'}</section>
      <section class="card"><div class="card-head"><h2>From your doctor</h2></div>${note ? `<div class="note-box">${esc(note.note)}</div><p class="muted small" style="margin-top:var(--s-2)">${esc(note.doctor)} · ${esc(fmtDate(note.start_ts))}</p>` : `<p class="muted">After a visit, your doctor's summary shows up here.</p>`}</section></div>
    <div class="split" style="margin-top:var(--s-7)"><section class="card"><div class="card-head"><h2>Why your spots look this way</h2></div>${w && w.summary ? `<div class="note-box">${esc(w.summary)}</div><p style="margin-top:var(--s-4)"><a href="#/why">Read the reasons and your answers</a></p>` : `<p class="muted">Eight short questions show the likely reasons.</p><a class="btn btn-secondary btn-sm" href="#/why">Answer them now</a>`}</section>
      <section class="card"><div class="card-head"><h2>Recent scans</h2><a href="#/progress" class="small">All history</a></div><div class="table-wrap"><table class="table"><thead><tr><th>Date</th><th class="num">Spots</th><th class="num">Change</th></tr></thead><tbody>${rows}</tbody></table></div></section></div>` };
}
function weeklyEnd(el, { rep }) {
  el.innerHTML = `<div class="next-step"><p>${rep.suggest_appointment ? 'A doctor review is suggested for this scan. Pick a time that suits you.' : 'That is all for this week. Your next scan is due in seven days.'}</p>
    ${rep.suggest_appointment ? '<a class="btn btn-primary btn-lg" href="#/appointments">Book a visit</a><a class="btn btn-ghost" href="#/why">See the full report</a>' : '<a class="btn btn-primary btn-lg" href="#/why">See the full report</a><a class="btn btn-ghost" href="#/home">Back to home</a>'}</div>`;
}
async function pScan(arg) {
  if (arg === 'photos') {
    const scans = await api('/patient/scans');
    return { title: 'Past scans', sub: 'Every scan you have taken, with its photos.', html: scans.length ? card('Your scans', `<div class="table-wrap"><table class="table"><thead><tr><th>Date</th><th class="num">Spots</th><th>Summary</th><th></th></tr></thead><tbody>${scans.map(s => `<tr><td class="cell-title">${esc(fmtDate(s.created))}</td><td class="num">${s.report.total_spots}</td><td>${esc(s.report.summary)}</td><td class="actions">${s.photos.length ? `<button class="btn btn-secondary btn-sm" data-scan-photos="${s.id}" data-views="${s.photos.join(',')}" data-3d="${s.face3d ? 1 : 0}" data-date="${esc(fmtDate(s.created))}">View photos</button>` : ''}</td></tr>`).join('')}</tbody></table></div>`) : stateBox('No scans yet', 'Your scans will be listed here.') };
  }
  return { title: 'This week\'s scan', sub: 'Photos, a few questions, then your result.', html: '<div class="flow" id="flowbox"></div>', mount: r => checkin($('#flowbox', r), { labels: ['Photos', 'Questions', 'Result'], at: 0, requireAll: false, onFinish: weeklyEnd }) };
}
async function pAppointments(arg) {
  const [slots, appts, docs] = await Promise.all([api('/slots?days=28'), api('/patient/appointments'), api('/doctors')]); const doc = docs.find(d => d.id === me.onboarding.doctor_id) || { name: 'your doctor', specialization: '' };
  const next = appts.filter(upcoming).sort((a, b) => a.start_ts.localeCompare(b.start_ts))[0];
  const bk = slotBooker(slots, { onBooked: async when => { toast(`Booked for ${when}. ${doc.name} can see it now.`, 'success'); route(); } });
  const rows = appts.map(a => `<tr><td class="cell-title">${esc(fmtDT(a.start_ts))}<div class="cell-sub">${esc(a.doctor)}</div></td><td>${statusBadge(a.display_status || a.status)}${movedBadge(a)}</td><td>${esc(a.reason || '')}</td><td>${a.note ? `<div class="note-box">${esc(a.note)}</div>` : '<span class="muted">-</span>'}</td>
    <td class="actions">${reschedBtn(a, 'patient')} ${upcoming(a) ? `<button class="btn btn-secondary btn-sm" data-cancel="${a.id}">Cancel</button>` : ''}</td></tr>`).join('');
  const all = card('All visits', appts.length ? `<div class="table-wrap"><table class="table"><thead><tr><th>When</th><th>Status</th><th>Reason</th><th>Doctor's note</th><th></th></tr></thead><tbody>${rows}</tbody></table></div>` : stateBox('No visits yet', 'Booked visits and your doctor\'s notes will show up here.'));
  const cancelH = r => r.addEventListener('click', async e => { const c = e.target.closest('[data-cancel]'); if (c && confirm('Cancel this appointment?')) { await api('/appointments/' + c.dataset.cancel, { method: 'DELETE' }); toast('Appointment cancelled', 'success'); route(); } });
  if (arg === 'list') return { title: 'My visits', sub: 'Your visits and your doctor\'s notes.', html: `<div class="stack">${all}</div>`, mount: cancelH };
  return { title: 'Book a visit', sub: 'Pick a day and a time with your doctor.', html: `<div class="stack"><div class="split"><section class="card"><div class="card-head"><h2>Book a visit</h2></div>${bk.html}</section>
      <aside class="stack"><section class="card"><div class="card-head"><h2>Your doctor</h2></div><p style="margin:0"><strong>${esc(doc.name)}</strong></p><p class="muted">${esc(doc.specialization)}</p><a href="#/doctor">Change doctor</a></section>
      <section class="card"><div class="card-head"><h2>Next visit</h2></div>${next ? `<p class="tile-value" style="font-size:var(--t-xl)">${esc(fmtTime(next.start_ts))}</p>` : '<p class="muted">Nothing booked yet.</p>'}</section></aside></div>
</div>`,
    mount(r) { bk.mount(r); cancelH(r); } };
}
async function pDoctor() {
  const [docs, hist] = await Promise.all([api('/doctors'), api('/patient/doctors-history')]); const doc = docs.find(d => d.id === me.onboarding.doctor_id); const picker = await doctorPicker('switch', async () => { me = await api('/me'); go('#/appointments'); });
  return { title: 'My doctor', sub: 'Who you see now, who you saw before, and how to switch.', crumb: '<a href="#/appointments">Visits</a> / Doctor', html: `<div class="stack"><div class="split"><section class="card"><div class="card-head"><h2>Current doctor</h2></div><div class="doc-line"><span class="name">${esc(doc.name)}</span><span class="muted">${esc(doc.specialization)}</span></div></section>
    <section class="card"><div class="card-head"><h2>Doctor history</h2></div><table class="table"><thead><tr><th>Doctor</th><th>From</th><th>To</th></tr></thead><tbody>${hist.map(h => `<tr><td class="cell-title">${esc(h.doctor)}${h.reason ? `<div class="cell-sub">${esc(h.reason)}</div>` : ''}</td><td>${esc(fmtDate(h.start_ts))}</td><td>${h.end_ts ? esc(fmtDate(h.end_ts)) : '<span class="badge success">Current</span>'}</td></tr>`).join('')}</tbody></table></section></div>
    ${card('Switch to another doctor', picker.html)}</div>`, mount: r => picker.mount(r) };
}
async function pIntake() {
  const cur = await api('/patient/intake'); const part = intakeForm(cur, () => { go('#/home'); });
  return { title: 'My health form', sub: 'Keep this up to date. It shapes your results, and your doctor reads it.', html: part.html, mount: r => part.mount(r) };
}

/* ---------------- doctor / admin shared record view ---------------- */
function scanSections(p) {
  if (p.scan_summary) return card('Face scans', `<p>${p.scan_summary.count} scan${p.scan_summary.count === 1 ? '' : 's'}${p.scan_summary.last ? `, the latest on ${esc(fmtDate(p.scan_summary.last))}` : ''}.</p>
    <div class="alert alert-info">${icon('info')}<div>Face photos and scan results are private to the patient and the doctors they have been under. Administrators cannot view them.</div></div>`);
  if (!p.scans || !p.scans.length) return card('Face scan', stateBox('No scan yet', ''));
  const photos = p.scans.map((s, i) => `<details class="outlook" style="margin-bottom:10px" ${i === 0 ? 'open' : ''}><summary><strong>${esc(fmtDate(s.created))}</strong> · ${s.report.total_spots} spots · ${s.photos.length} photo${s.photos.length === 1 ? '' : 's'}</summary><div style="margin-top:12px">${photoGallery(s.id, s.photos, s.face3d)}</div></details>`).join('');
  return card(`Latest face scan · ${fmtDate(p.scans[0].created)}`, reportHtml(p.scans[0].report)) + card('Face photos (every scan, newest first)', photos);
}
function recordHtml(p, { canNote = false } = {}) {
  const it = p.intake, L = (it && it.lifestyle) || {}; const conds = it ? (it.conditions || []).map(k => SYSTEMS[k] || k) : [];
  const kv = it ? `<dl class="kv"><dt>Height / weight</dt><dd>${it.height_cm || '-'} cm / ${it.weight_kg || '-'} kg ${it.bmi ? `(BMI ${it.bmi})` : ''}</dd><dt>Age / gender</dt><dd>${it.age || '-'} / ${esc(it.sex || '-')}</dd>
    <dt>Reported issues</dt><dd>${conds.length ? conds.map(esc).join(', ') : 'None reported'}</dd>${it.condition_notes ? `<dt>Details</dt><dd>${esc(it.condition_notes)}</dd>` : ''}<dt>Medicines</dt><dd>${esc(it.medications || '-')}</dd><dt>Allergies</dt><dd>${esc(it.allergies || '-')}</dd>
    <dt>Family history</dt><dd>${esc(it.family_history || '-')}</dd><dt>Lifestyle</dt><dd>${esc(Object.entries(L).filter(([, x]) => x !== '' && x !== null).map(([k, x]) => `${k.replace('_', ' ')}: ${x}`).join(' · ') || '-')}</dd></dl>` : stateBox('No health form yet', 'The patient has not filled it in.');
  const appts = (p.appointments || []).map(a => `<tr><td class="cell-title">${esc(fmtDT(a.start_ts))}<div class="cell-sub">${esc(a.doctor || '')}</div></td><td>${statusBadge(a.display_status || a.status)}${movedBadge(a)}</td><td>${esc(a.reason || '')}</td><td>${a.note ? `<div class="note-box">${esc(a.note)}</div>` : '<span class="muted">-</span>'}</td>
    <td class="actions">${canNote && a.doctor === me.name ? reschedBtn(a, 'doctor') : ''} ${canNote && a.doctor === me.name && a.status !== 'cancelled' ? `<button class="btn btn-secondary btn-sm" data-note="${a.id}" data-text="${esc(a.note || '')}">${a.note ? 'Edit note' : 'Add note'}</button>` : ''}</td></tr>`).join('');
  return `<div class="stack">${scanSections(p)}${p.progress && p.progress.n ? card('Scan progress and answers over time', progressHtml(p.progress)) : ''}${card('Health form', kv)}
    ${card('Doctors', `<table class="table"><thead><tr><th>Doctor</th><th>From</th><th>To</th><th>Reason</th></tr></thead><tbody>${(p.assignments || []).map(h => `<tr><td class="cell-title">${esc(h.doctor)}</td><td>${esc(fmtDate(h.start_ts))}</td><td>${h.end_ts ? esc(fmtDate(h.end_ts)) : '<span class="badge success">Current</span>'}</td><td>${esc(h.reason || '')}</td></tr>`).join('')}</tbody></table>`)}
    ${card('Appointments and notes (all doctors)', appts ? `<div class="table-wrap"><table class="table"><thead><tr><th>When / doctor</th><th>Status</th><th>Reason</th><th>Note</th><th></th></tr></thead><tbody>${appts}</tbody></table></div>` : stateBox('No appointments', ''))}</div>`;
}
function noteHandlers(r, reload) {
  r.addEventListener('click', e => {
    const b = e.target.closest('[data-note]'); if (!b) return; const m = modal('Summary note for the patient', `<p class="muted small">The patient can read this note.</p><textarea class="textarea" id="nt" rows="6">${esc(b.dataset.text)}</textarea><div id="nerr"></div>`, '<button class="btn btn-secondary" data-close>Cancel</button><button class="btn btn-primary" id="savenote">Save note</button>');
    m.el.querySelector('#savenote').onclick = async () => { const s = m.el.querySelector('#nt').value.trim(); if (!s) return; try { await api(`/doctor/appointments/${b.dataset.note}/note`, { method: 'POST', body: { summary: s } }); m.close(); toast('Note saved', 'success'); reload(); } catch (er) { m.el.querySelector('#nerr').innerHTML = alertBox('error', esc(er.message), 'alert'); } };
  });
}

/* ---------------- doctor ---------------- */
async function dHome() {
  const s = await api('/doctor/summary'); const today = ymd(new Date());
  const todays = s.upcoming.filter(a => a.start_ts.startsWith(today)), later = s.upcoming.filter(a => !a.start_ts.startsWith(today));
  const needs = s.patients.filter(p => p.last_scan && p.last_scan.suggest_appointment && !p.next_appointment);
  const visits = list => `<div class="table-wrap"><table class="table"><thead><tr><th>When</th><th>Patient</th><th>Reason</th><th></th></tr></thead><tbody>${list.map(a => `<tr><td class="cell-title">${esc(fmtDT(a.start_ts))}${movedBadge(a)}</td><td><a href="#/patient/${a.patient_id}">${esc(a.patient)}</a></td><td>${esc(a.reason || '')}</td><td class="actions">${reschedBtn(a, 'doctor')}</td></tr>`).join('')}</tbody></table></div>`;
  const pr = s.patients.map(p => `<tr><td class="cell-title">${esc(p.name)}<div class="cell-sub">${esc(p.email)}</div></td><td>${p.intake ? '<span class="badge success">Done</span>' : '<span class="badge progress">Pending</span>'}</td>
    <td>${p.last_scan ? esc(p.last_scan.summary) + (p.last_scan.suggest_appointment ? ' <span class="badge accent">Look at this</span>' : '') : '<span class="muted">No scan yet</span>'}</td><td>${p.next_appointment ? esc(fmtDT(p.next_appointment)) : '-'}</td><td class="actions"><a class="btn btn-secondary btn-sm" href="#/patient/${p.id}">Open record</a></td></tr>`).join('');
  return { title: 'Today', sub: fmtDate(today + ' 00:00'), html: `<div class="grid cols-4">${tile('Visits today', todays.length)}${tile('Coming up', later.length)}${tile('Need a look', needs.length, 'flagged scan, no visit booked', needs.length ? 'warn' : '')}${tile('My patients', s.patients.length, s.former_patients.length + ' former, read-only')}</div>
    <div class="split" style="margin-top:var(--s-7)"><div class="stack"><section class="card"><div class="card-head"><h2>Today's visits</h2></div>${todays.length ? visits(todays) : '<p class="muted">No visits today.</p>'}</section>
      <section class="card"><div class="card-head"><h2>Coming up</h2>${later.length > 6 ? '<a href="#/appointments" class="small">All appointments (' + later.length + ')</a>' : ''}</div>${later.length ? visits(later.slice(0, 6)) : '<p class="muted">Nothing else booked.</p>'}</section></div>
      <section class="card"><div class="card-head"><h2>Need a look</h2></div>${needs.length ? `<ul class="picker-list">${needs.map(p => `<li class="picker-item" style="cursor:default"><div style="flex:1"><strong>${esc(p.name)}</strong><br><span class="small muted">${esc(p.last_scan.summary)}</span></div><a class="btn btn-secondary btn-sm" href="#/patient/${p.id}">Open</a></li>`).join('')}</ul>` : '<p class="muted">Every flagged scan already has a visit booked.</p>'}</section></div>
    <div class="stack" style="margin-top:var(--s-7)">${card('My patients', pr ? `<div class="table-wrap"><table class="table"><thead><tr><th>Patient</th><th>Health form</th><th>Latest scan</th><th>Next visit</th><th></th></tr></thead><tbody>${pr}</tbody></table></div>` : stateBox('No patients yet', 'Patients show up here once they choose you.'))}
    ${s.former_patients.length ? card('Former patients (moved to another doctor)', `<ul class="legend">${s.former_patients.map(f => `<li><a href="#/patient/${f.id}">${esc(f.name)}</a><span class="count muted small">left ${esc(fmtDate(f.left_on))}</span></li>`).join('')}</ul>`) : ''}</div>` };
}
async function dPatient(id) {
  const p = await api('/doctor/patients/' + id);
  return { title: p.name, sub: p.is_current_doctor ? 'Current patient' : 'Former patient: you have read-only access to this record', crumb: '<a href="#/home">Today</a> / Patient', html: recordHtml(p, { canNote: true }), mount: r => noteHandlers(r, route) };
}
async function dAppointments(arg) {
  const s = await api('/doctor/summary'); const row = a => `<tr><td class="cell-title">${esc(fmtDT(a.start_ts))}</td><td><a href="#/patient/${a.patient_id}">${esc(a.patient)}</a></td><td>${statusBadge(a.display_status || a.status)}${movedBadge(a)}</td><td>${esc(a.reason || '')}</td><td>${a.note ? `<div class="note-box">${esc(a.note)}</div>` : '-'}</td>
    <td class="actions">${reschedBtn(a, 'doctor')} <button class="btn btn-secondary btn-sm" data-note="${a.id}" data-text="${esc(a.note || '')}">${a.note ? 'Edit note' : 'Add note'}</button></td></tr>`;
  const tbl = rows => rows.length ? `<div class="table-wrap"><table class="table"><thead><tr><th>When</th><th>Patient</th><th>Status</th><th>Reason</th><th>Note</th><th></th></tr></thead><tbody>${rows.map(row).join('')}</tbody></table></div>` : stateBox('None', '');
  const prev = arg === 'previous'; return { title: prev ? 'Previous appointments' : 'Upcoming appointments', sub: prev ? 'Completed and missed visits, with your notes.' : 'Booked visits from now on.', html: `<div class="stack">${prev ? card('Previous', tbl(s.previous)) : card('Upcoming', tbl(s.upcoming))}</div>`, mount: r => noteHandlers(r, route) };
}
async function dAvailability() {
  const rows = await api('/doctor/availability'); const by = d => rows.filter(r => r.weekday === d);
  const win = (d, w) => `<div class="win" data-d="${d}"><input class="input" type="time" value="${w.start}" data-f="start" aria-label="Start"> to <input class="input" type="time" value="${w.end}" data-f="end" aria-label="End">
    <select class="select" data-f="slot" aria-label="Slot length">${[10, 15, 20, 30, 45, 60].map(m => `<option value="${m}" ${m === w.slot_minutes ? 'selected' : ''}>${m} min</option>`).join('')}</select><button class="btn btn-ghost btn-sm" data-rm type="button">Remove</button></div>`;
  return { title: 'My hours', sub: 'Patients can only book inside these hours.', html: card('Weekly hours', `<div class="stack">${DAYS.map((n, d) => `<div data-day="${d}"><strong>${n}</strong>${by(d).length ? '' : ' <span class="muted small">Not available</span>'}<div class="wins">${by(d).map(w => win(d, w)).join('')}</div><button class="btn btn-ghost btn-sm" data-add="${d}" type="button">${icon('plus', 'sm')} Add hours</button></div>`).join('<hr>')}</div>
    <p class="muted small" style="margin-top:16px">Changing your hours never cancels visits that are already booked.</p><div id="aerr"></div><div class="form-actions"><button class="btn btn-primary" id="savehrs">Save my hours</button></div>`),
    mount(r) {
      r.addEventListener('click', async e => {
        if (e.target.closest('[data-rm]')) e.target.closest('.win').remove();
        const add = e.target.closest('[data-add]'); if (add) { const d = +add.dataset.add; const h = document.createElement('div'); h.innerHTML = win(d, { start: '10:00', end: '13:00', slot_minutes: 20 }); r.querySelector(`[data-day="${d}"] .wins`).append(h.firstElementChild); }
        if (e.target.closest('#savehrs')) { const out = [...r.querySelectorAll('.win')].map(w => ({ weekday: +w.dataset.d, start: w.querySelector('[data-f=start]').value, end: w.querySelector('[data-f=end]').value, slot_minutes: +w.querySelector('[data-f=slot]').value }));
          try { await api('/doctor/availability', { method: 'PUT', body: out }); toast('Availability saved', 'success'); route(); } catch (er) { $('#aerr', r).innerHTML = alertBox('error', esc(er.message), 'alert'); } }
      });
    } };
}

/* ---------------- admin ---------------- */
async function aHome() {
  const [st, docs] = await Promise.all([api('/admin/stats'), api('/admin/doctors')]);
  return { title: 'Overview', sub: 'Patients, doctors, scans and visits across FaceVeda.', html: `<div class="grid cols-4">${tile('Doctors', st.doctors)}${tile('Patients', st.patients, st.unassigned_patients + ' not yet assigned')}${tile('Face scans', st.scans)}${tile('Booked appointments', st.booked)}</div>
    <div style="margin-top:24px">${card('Doctors', `<div class="table-wrap"><table class="table"><thead><tr><th>Doctor</th><th>Focus</th><th class="num">Patients${infoTip('Patients who currently have this doctor.')}</th><th class="num">Upcoming${infoTip('Appointments already booked with this doctor from now onward.')}</th><th></th></tr></thead><tbody>${docs.map(d => `<tr><td class="cell-title">${esc(d.name)}<div class="cell-sub">${esc(d.email)}</div></td><td>${esc(d.specialization)}</td><td class="num">${d.patients}</td><td class="num">${d.upcoming}</td><td class="actions"><a class="btn btn-secondary btn-sm" href="#/adoctor/${d.id}">View patients</a></td></tr>`).join('')}</tbody></table></div>`)}</div>` };
}
const A_COL = { completed: '#2b6e43', upcoming: '#164e69', missed: '#b5382a', cancelled: '#9aa5b4' };
function stackedBars(weeks) {
  const W = 760, H = 270, m = { l: 40, r: 12, t: 12, b: 40 }, n = weeks.length, bw = (W - m.l - m.r) / n; const max = Math.max(4, ...weeks.map(w => w.completed + w.upcoming + w.missed + w.cancelled)) * 1.1;
  const y = v => H - m.b - v / max * (H - m.t - m.b); const thisWeek = ymd((() => { const d = new Date(); d.setHours(0, 0, 0, 0); d.setDate(d.getDate() - ((d.getDay() + 6) % 7)); return d; })());
  const grid = [0, 1, 2, 3, 4].map(k => { const v = max * k / 4; return `<line x1="${m.l}" x2="${W - m.r}" y1="${y(v)}" y2="${y(v)}" stroke="${GRID}"/><text x="${m.l - 6}" y="${y(v) + 4}" font-size="11" text-anchor="end" fill="${AX}">${Math.round(v)}</text>`; }).join('');
  const bars = weeks.map((w, i) => { let acc = 0; const x = m.l + i * bw + bw * 0.14, ww = bw * 0.72; const segs = ['completed', 'upcoming', 'missed', 'cancelled'].map(k => { const v = w[k]; if (!v) return ''; const y0 = y(acc + v), h = y(acc) - y0; acc += v; return `<rect x="${x}" y="${y0}" width="${ww}" height="${h}" fill="${A_COL[k]}"><title>${k}: ${v} (week of ${w.week})</title></rect>`; }).join('');
    const cur = w.week === thisWeek; return segs + `<text x="${x + ww / 2}" y="${H - 22}" font-size="11" text-anchor="middle" fill="${cur ? '#0d3b52' : AX}" font-weight="${cur ? 700 : 400}">${esc(D(w.week + ' 00:00').toLocaleDateString('en-IN', { day: 'numeric', month: 'short' }))}</text>${cur ? `<text x="${x + ww / 2}" y="${H - 8}" font-size="10" text-anchor="middle" fill="#0d3b52">this week</text>` : ''}`; }).join('');
  return `<svg viewBox="0 0 ${W} ${H}" style="width:100%;height:auto" role="img" aria-label="Appointments per week by outcome">${grid}${bars}</svg>`;
}
const pick = (arg, o) => o[arg] || Object.values(o)[0];
const pctOf = (v, t) => t ? Math.round(100 * v / t) : 0;
async function aAnalytics(arg) {
  const d = await api('/admin/analytics'), A = d.appointments, R = d.recovery, rs = d.reschedules, sc = d.scanning;
  const att = A.attendance_rate === null ? '-' : Math.round(A.attendance_rate * 100) + '%'; const scored = R.improved + R.stable + R.worsened; const spt = d.totals.patients || 1;
  const legend = items => `<ul class="legend">${items.map(([c, l, v, p]) => `<li><span class="swatch ${c}"></span>${esc(l)}<span class="count">${v}${p !== undefined ? ` <span class="muted small">(${p}%)</span>` : ''}</span></li>`).join('')}</ul>`;
  const stack = parts => { const t = parts.reduce((a, [, v]) => a + v, 0) || 1; return `<div class="stackbar">${parts.map(([c, v]) => `<span class="${c}" style="--w:${100 * v / t}%" title="${v}"></span>`).join('')}</div>`; };
  const edgeLabels = ['Down 40% or more', 'Down 15 to 40%', 'About the same (within 15%)', 'Up 15 to 40%', 'Up 40% or more']; const hmax = Math.max(1, ...R.histogram.counts);
  const days = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']; const dmax = Math.max(1, ...d.by_weekday); const recBy = Object.fromEntries(R.by_doctor.map(x => [x.doctor_id, x]));
  const drows = d.doctors.map(x => { const r = recBy[x.id] || { improved: 0, stable: 0, worsened: 0 };
    return `<tr><td class="cell-title">${esc(x.name)}<div class="cell-sub">${esc(x.specialization)}</div></td><td class="num">${x.patients}</td><td class="num">${x.completed}</td><td class="num">${x.missed}</td><td class="num">${x.cancelled}</td><td class="num">${x.upcoming}</td>
      <td class="num">${x.attendance_rate === null ? '-' : Math.round(x.attendance_rate * 100) + '%'}</td><td style="min-width:110px"><div class="bar-track" title="${x.utilisation === null ? '' : Math.round(x.utilisation * 100) + '% of slots booked'}"><div class="bar-fill" style="--w:${Math.round(100 * (x.utilisation || 0))}%"></div></div></td>
      <td class="num">${x.rescheduled}</td><td style="min-width:120px">${stack([['c-green', r.improved], ['c-blue', r.stable], ['c-red', r.worsened]])}</td></tr>`; }).join('');
  return { title: 'Analytics', sub: 'Appointments, doctors and patient recovery across the platform',
    html: pick(arg, { overview: `<div class="stack"><div class="grid cols-4">${tile('Doctors', d.totals.doctors)}${tile('Patients', d.totals.patients, d.totals.scans + ' face scans in total')}${tile('Appointments', d.totals.appointments, 'all time, including cancelled')}${tile('Attendance rate', att, 'completed visits out of completed + missed')}</div>
    <div class="grid auto">${tile('Completed', A.completed)}${tile('Upcoming', A.upcoming)}${tile('Missed', A.missed, 'booked, time passed, not completed', A.missed ? 'warn' : '')}${tile('Cancelled', A.cancelled)}${tile('Rescheduled', A.rescheduled, 'times an appointment was moved')}</div>
    ${card('Appointments by week', stackedBars(d.weekly) + legend([['c-green', 'Completed', d.weekly.reduce((a, w) => a + w.completed, 0)], ['c-blue', 'Upcoming', d.weekly.reduce((a, w) => a + w.upcoming, 0)], ['c-red', 'Missed', d.weekly.reduce((a, w) => a + w.missed, 0)], ['c-gray', 'Cancelled', d.weekly.reduce((a, w) => a + w.cancelled, 0)]]).replace('class="legend"', 'class="legend" style="grid-template-columns:repeat(auto-fit,minmax(170px,1fr))"'), `<span class="muted small">last 8 weeks and next 4</span>`)}</div>`, recovery: `<div class="stack">
    <div class="grid cols-2">
      ${card('Patient recovery', `<p class="muted small" style="margin-bottom:8px">Compares each patient's first scans with their latest scans (average spots found). ${infoTip('Improved = 15% or more fewer spots; worsened = 15% or more more spots; otherwise stable. Needs at least 2 scans.')}</p>
        <div class="tile-value" style="margin-bottom:8px">${R.rate === null ? '-' : Math.round(R.rate * 100) + '%'} <span class="muted small" style="font-weight:400">of patients improved</span></div>${stack([['c-green', R.improved], ['c-blue', R.stable], ['c-red', R.worsened]])}
        ${legend([['c-green', 'Improved', R.improved, pctOf(R.improved, scored)], ['c-blue', 'Stable', R.stable, pctOf(R.stable, scored)], ['c-red', 'Worsened', R.worsened, pctOf(R.worsened, scored)], ['c-gray', 'Not enough scans yet', R.insufficient]])}
        <div class="bars" style="margin-top:12px">${edgeLabels.map((l, i) => `<div class="bar-row"><span>${l}</span><div class="bar-track"><div class="bar-fill ${i < 2 ? '' : i === 2 ? '' : 'accent'}" style="--w:${100 * R.histogram.counts[i] / hmax}%"></div></div><span>${R.histogram.counts[i]}</span></div>`).join('')}</div>`)}
      <div class="stack">${card('Weekly scanning', `<p class="muted small" style="margin-bottom:8px">How up to date patients are with their weekly face scan.</p>${stack([['c-green', sc.scanned_last_7_days], ['c-amber', sc.due], ['c-red', sc.overdue], ['c-gray', sc.never]])}
        ${legend([['c-green', 'Scanned in the last 7 days', sc.scanned_last_7_days, pctOf(sc.scanned_last_7_days, spt)], ['c-amber', 'Due (7 to 9 days)', sc.due, pctOf(sc.due, spt)], ['c-red', 'Overdue (10+ days)', sc.overdue, pctOf(sc.overdue, spt)], ['c-gray', 'Never scanned', sc.never, pctOf(sc.never, spt)]])}`)}
      ${card('Busiest days', `<div class="bars">${days.map((l, i) => `<div class="bar-row"><span>${l}</span><div class="bar-track"><div class="bar-fill" style="--w:${100 * d.by_weekday[i] / dmax}%"></div></div><span>${d.by_weekday[i]}</span></div>`).join('')}</div>`)}</div></div></div>`, doctors: `<div class="stack">
    ${card('Doctors', `<div class="table-wrap"><table class="table"><thead><tr><th>Doctor</th><th class="num">Patients</th><th class="num">Completed</th><th class="num">Missed</th><th class="num">Cancelled</th><th class="num">Upcoming</th>
      <th class="num">Attendance${infoTip('Completed visits out of completed + missed. Cancelled visits are not counted.')}</th><th>Utilisation${infoTip('Share of the doctor’s weekly slots that are booked, over the last 8 and next 4 weeks.')}</th><th class="num">Moved${infoTip('Appointments that were rescheduled at least once.')}</th><th>Patient recovery${infoTip('Green improved, blue stable, red worsened.')}</th></tr></thead><tbody>${drows}</tbody></table></div>`)}
    ${card('Rescheduling', `<div class="grid cols-2" style="margin-bottom:12px">${tile('Moved by patients', rs.by_patient)}${tile('Moved by doctors', rs.by_doctor, 'for example doctor unavailable')}</div>${rs.top_reasons.length ? `<table class="table"><thead><tr><th>Reason</th><th>By</th><th class="num">Times</th></tr></thead><tbody>${rs.top_reasons.map(x => `<tr><td class="cell-title" style="text-transform:capitalize">${esc(x.reason)}</td><td>${esc(x.by)}</td><td class="num">${x.count}</td></tr>`).join('')}</tbody></table>` : '<p class="muted">No reasons recorded yet.</p>'}`)}
    <div class="alert alert-info">${icon('info')}<div>Recovery and scanning figures are aggregates. Individual scans, results and photos stay private to the patient and the doctors they have been under.</div></div></div>` }) };
}
async function aDoctor(id) {
  const [docs, pats] = await Promise.all([api('/admin/doctors'), api(`/admin/doctors/${id}/patients`)]); const d = docs.find(x => x.id === +id);
  return { title: d.name, sub: d.specialization, crumb: '<a href="#/home">Overview</a> / Doctor', html: card('Patients under this doctor', pats.length ? `<table class="table"><thead><tr><th>Patient</th><th>Health form</th><th class="num">Scans</th><th></th></tr></thead><tbody>${pats.map(p => `<tr><td class="cell-title">${esc(p.name)}<div class="cell-sub">${esc(p.email)}</div></td><td>${p.intake_done ? '<span class="badge success">Done</span>' : '<span class="badge progress">Pending</span>'}</td><td class="num">${p.scans}</td><td class="actions"><a class="btn btn-secondary btn-sm" href="#/apatient/${p.id}">Open record</a></td></tr>`).join('')}</tbody></table>` : stateBox('No patients', '')) };
}
async function aPatient(id) {
  const p = await api('/admin/patients/' + id); return { title: p.name, sub: p.email, crumb: '<a href="#/home">Overview</a> / Patient', html: recordHtml(p) };
}
let calWeek = null;
async function aCalendar() {
  const base = calWeek || (() => { const d = new Date(); d.setHours(0, 0, 0, 0); d.setDate(d.getDate() - ((d.getDay() + 6) % 7)); return d; })(); calWeek = base;
  const end = new Date(base); end.setDate(end.getDate() + 7); const ap = await api(`/admin/calendar?start=${ymd(base)} 00:00&end=${ymd(end)} 00:00`);
  const palette = ['#0d3b52', '#1f7a5c', '#b5471b', '#8a5a00', '#6b7a8f', '#164e69', '#7a3b2e']; const col = id => palette[id % palette.length]; const todayS = ymd(new Date());
  const cols = Array.from({ length: 7 }, (_, i) => { const d = new Date(base); d.setDate(d.getDate() + i); const k = ymd(d); const list = ap.filter(a => a.start_ts.startsWith(k));
    return `<div class="day ${k === todayS ? 'today' : ''}"><h4>${d.toLocaleDateString('en-IN', { weekday: 'short', day: 'numeric', month: 'short' })}</h4>${list.map(a => `<div class="appt-chip" style="--c:${col(a.doctor_id)}"><b>${esc(a.start_ts.slice(11))} ${esc(a.doctor)}</b>${esc(a.patient)}${a.reason ? '<br>' + esc(a.reason) : ''} ${a.status === 'completed' ? '✓' : ''}</div>`).join('') || '<span class="muted small">Free</span>'}</div>`; }).join('');
  const docsInWeek = [...new Map(ap.map(a => [a.doctor_id, a.doctor])).entries()];
  return { title: 'Calendar', sub: `Week of ${fmtDate(ymd(base) + ' 00:00')}: all doctors`, actions: '<button class="btn btn-secondary" data-w="-1">‹ Last week</button><button class="btn btn-secondary" data-w="0">This week</button><button class="btn btn-secondary" data-w="1">Next week ›</button>',
    html: `<div class="week">${cols}</div>${docsInWeek.length ? `<ul class="legend">${docsInWeek.map(([id, n]) => `<li><span class="swatch" style="background:${col(id)}"></span>${esc(n)}</li>`).join('')}</ul>` : ''}`,
    mount(r) { document.querySelectorAll('[data-w]').forEach(b => b.onclick = () => { const w = +b.dataset.w; if (w === 0) calWeek = null; else { calWeek = new Date(base); calWeek.setDate(calWeek.getDate() + 7 * w); } route(); }); } };
}
async function aAddDoctor() {
  return { title: 'Add a doctor', sub: 'They start with Monday to Friday, 10:00 to 13:00, and can change it themselves.', html: card('Doctor details', `<form id="nd" class="stack" novalidate><div class="form-grid"><div class="field"><label for="dn">Full name</label><input class="input" id="dn" required></div><div class="field"><label for="de">Email</label><input class="input" id="de" type="email" required></div>
    <div class="field"><label for="dp">Temporary password</label><input class="input" id="dp" type="password" autocomplete="new-password" required><span class="hint">At least 8 characters. Ask the doctor to keep it private.</span></div><div class="field"><label for="ds">Specialization</label><input class="input" id="ds" placeholder="e.g. Ayurveda: digestive health"></div></div>
    <div class="form-section">Areas this doctor treats (used to recommend them to patients; leave empty for a general physician)</div><div class="cond-grid">${Object.entries(SYSTEMS).map(([k, l]) => `<label class="choice"><input type="checkbox" name="focus" value="${k}"> ${esc(l)}</label>`).join('')}</div>
    <div id="nderr"></div><div class="form-actions"><button class="btn btn-primary" type="submit">Create doctor</button></div></form>`),
    mount(r) { $('#nd', r).onsubmit = async ev => { ev.preventDefault(); try { await api('/admin/doctors', { method: 'POST', body: { name: $('#dn', r).value.trim(), email: $('#de', r).value.trim(), password: $('#dp', r).value, specialization: $('#ds', r).value.trim(), focus: [...r.querySelectorAll('input[name=focus]:checked')].map(i => i.value) } }); toast('Doctor created', 'success'); location.hash = '#/home'; } catch (e) { $('#nderr', r).innerHTML = alertBox('error', esc(e.message), 'alert'); } }; } };
}


/* ---------------- acne types, the questionnaire, and the 'why' ---------------- */
const TYPES = ['comedone', 'papule', 'pustule', 'nodule', 'cyst'];
const TYPE_LABEL = { comedone: 'Comedones', papule: 'Papules', pustule: 'Pustules', nodule: 'Nodules', cyst: 'Cysts' };
const TYPE_HELP = { comedone: 'blackheads and whiteheads', papule: 'red bumps', pustule: 'pus-filled', nodule: 'deep hard lumps', cyst: 'deep, pus-filled' };
function typesHtml(rep) {
  const a = rep.acne_types; if (!a) return '';
  const p = a.profile, V = [['left', 'Left side'], ['front', 'Front'], ['right', 'Right side']], est = (a.source.estimated_views || []);
  const bars = TYPES.map(t => `<div class="bar-row"><span>${TYPE_LABEL[t]} <span class="muted small">${TYPE_HELP[t]}</span></span><div class="bar-track"><div class="bar-fill" style="--w:${Math.round(p.shares[t] * 100)}%"></div></div><span>${p.counts[t]}</span></div>`).join('');
  const rows = V.map(([k, l]) => `<tr><td>${l}${est.includes(k) ? ' <span class="badge neutral">estimated</span>' : ''}</td>${TYPES.map(t => `<td>${((a.views[k] || {})[t]) ?? 0}</td>`).join('')}</tr>`).join('');
  return `<section class="stack"><h2 style="margin:8px 0 0">What kind of acne is it?</h2><p><strong>${esc(p.text)}</strong> <span class="muted small">(${p.total} spots)</span></p><div class="bars" aria-label="Acne types">${bars}</div>
    <details class="outlook"><summary><strong>Left, front and right counts</strong></summary><div class="table-wrap"><table class="table"><thead><tr><th></th>${TYPES.map(t => `<th>${TYPE_LABEL[t]}</th>`).join('')}</tr></thead><tbody>${rows}</tbody></table></div></details></section>`;
}
const answersHtml = (list, h = true) => list && list.length ? `${h ? '<h3 style="margin:8px 0 0">Answers given</h3>' : ''}<div class="qa-grid">${list.map((x, i) => `<div class="qa"><span class="qa-n">${i + 1}</span><div><div class="qa-q">${esc(x.q)}</div><div class="qa-a">${(x.l || [x.a]).map(a => `<span class="qa-chip">${esc(a)}</span>`).join('')}</div></div></div>`).join('')}</div>` : '';
const whySessions = (list, open = 1) => list.map((w, i) => `<details class="qa-session" ${i < open ? 'open' : ''}><summary><span class="qa-date">${esc(fmtDate(w.date))}</span>${i === 0 && open ? ' <span class="badge success">Latest</span>' : ''}${w.top ? ` <span class="badge info">Top: ${esc(w.top)}</span>` : ''}${w.scan_text ? `<span class="muted small">Scan: ${esc(w.scan_text.toLowerCase())}</span>` : ''}</summary>
  <div class="stack" style="margin-top:12px">${w.summary ? `<div class="note-box">${esc(w.summary)}</div>` : ''}${answersHtml(w.answers)}</div></details>`).join('');
const KIND_LABEL = { 'your acne type': 'From your acne type', 'your answer': 'From your answer', 'real weather': 'From the real weather' };
function whyHtml(w, { cta = false, answers = true } = {}) {
  if (!w) return cta ? `<section class="stack"><h2 style="margin:8px 0 0">Why do you have these spots?</h2><p>Answer 8 short questions chosen for your type of acne and we will show the likely reasons. <a class="btn btn-primary btn-sm" href="#/why">Start the questions</a></p></section>` : '';
  const lv = { likely: ['progress', 'Likely contributor'], possible: ['info', 'Possible contributor'] };
  const cards = w.drivers.map(d => `<article class="finding"><h3>${esc(d.label)} <span class="badge ${lv[d.level][0]}">${lv[d.level][1]}</span> ${evBadge(d.evidence)}</h3>
    <ul class="clean">${d.because.map(b => `<li><span class="muted small">${KIND_LABEL[b.kind] || b.kind}:</span> ${esc(b.text)}</li>`).join('')}</ul>
    <p class="small"><strong>How to check:</strong> ${esc(d.how_to_check)}</p><details class="outlook"><summary class="small">Evidence</summary><ul class="clean small">${d.refs.map(r => `<li>${esc(r)}</li>`).join('')}</ul></details></article>`).join('');
  const notes = w.notes.map(n => alertBox(n.kind === 'urgent' ? 'error' : 'info', esc(n.text), n.kind === 'urgent' ? 'alert' : 'info')).join('');
  const sys = w.body_systems.length ? `<h3 style="margin:8px 0 0">Which body system might be involved?</h3><ul class="clean">${w.body_systems.map(b => `<li><strong>${esc(b.system)}</strong> <span class="muted small">(${esc(b.evidence)}; from ${b.from.map(esc).join(', ')})</span></li>`).join('')}</ul>` : '';
  return `<section class="stack"><h2 style="margin:8px 0 0">Why might you have these spots?</h2>${w.summary ? `<div class="note-box">${esc(w.summary)}</div>` : ''}${answers ? answersHtml(w.answer_list) : ''}<p><strong>${esc(w.headline)}</strong></p>${notes}${cards}${sys}
    <details class="outlook"><summary><strong>What this cannot tell you</strong></summary><p class="small" style="margin-top:8px">${esc(w.caveat)}</p></details></section>`;
}
const matches = (ans, any) => (Array.isArray(ans) ? ans : [ans]).some(v => any.includes(v));
function whyFlow(box, qs, onDone) {
  const A = {}; let i = 0;
  const vis = () => qs.filter(q => !q.ask_if || (A[q.ask_if.q] !== undefined && matches(A[q.ask_if.q], q.ask_if.any)));
  const draw = () => {
    const V = vis(), q = V[i]; if (!q) return finish();
    const mains = V.filter(x => !x.followup && x.id !== 'sex').length, done = V.slice(0, i).filter(x => !x.followup && x.id !== 'sex').length;
    const cur = A[q.id], sel = v => Array.isArray(cur) ? cur.includes(v) : cur === v;
    box.innerHTML = `<div class="stack"><div class="q-progress" role="progressbar" aria-valuemin="0" aria-valuemax="${mains}" aria-valuenow="${done}"><div class="bar-fill" style="--w:${Math.max(4, Math.round(100 * done / mains))}%"></div></div>
      <p class="eyebrow">${q.id === 'sex' ? 'A quick first question' : q.followup ? 'A follow-up' : `Question ${Math.min(done + 1, mains)} of ${mains}`}</p><h2>${esc(q.text)}</h2>${q.kind === 'many' ? '<p class="muted small">Pick all that apply.</p>' : ''}
      <div class="stack tight" role="${q.kind === 'many' ? 'group' : 'radiogroup'}" aria-label="${esc(q.text)}">${q.options.map(o => `<label class="optrow"><input type="${q.kind === 'many' ? 'checkbox' : 'radio'}" name="q" value="${esc(o.v)}" ${sel(o.v) ? 'checked' : ''}> <span>${esc(o.l)}</span></label>`).join('')}</div>
      <details class="outlook"><summary class="small">Why we ask this</summary><p class="small" style="margin-top:6px">${esc(q.why)}</p>${q.ref.length ? `<ul class="clean small">${q.ref.map(r => `<li>${esc(r)}</li>`).join('')}</ul>` : ''}</details>
      <div class="row-actions"><button class="btn btn-primary btn-lg" id="wnext">${i + 1 >= V.length ? 'See my results' : 'Next'}</button><button class="btn btn-ghost" id="wback" ${i === 0 ? 'disabled' : ''}>Back</button><button class="btn btn-ghost" id="wskip">Skip this one</button></div></div>`;
    box.querySelectorAll('input').forEach(inp => inp.onchange = () => {
      if (q.kind === 'many') { let v = [...box.querySelectorAll('input:checked')].map(x => x.value); if (inp.value === 'none' && inp.checked) { v = ['none']; box.querySelectorAll('input').forEach(x => x.checked = x.value === 'none'); } else if (inp.checked) { v = v.filter(x => x !== 'none'); box.querySelectorAll('input').forEach(x => { if (x.value === 'none') x.checked = false; }); } A[q.id] = v; }
      else A[q.id] = inp.value;
    });
    $('#wback', box).onclick = () => { i = Math.max(0, i - 1); draw(); };
    $('#wskip', box).onclick = () => { delete A[q.id]; i++; draw(); };
    $('#wnext', box).onclick = () => { if (A[q.id] === undefined || (Array.isArray(A[q.id]) && !A[q.id].length)) { toast('Pick an answer or press Skip'); return; } i++; draw(); };
  };
  const finish = async () => { box.innerHTML = '<div class="state"><span class="spinner"></span></div>'; try { await onDone(A); } catch (e) { box.innerHTML = alertBox('error', esc(e.message), 'alert') + '<p><button class="btn btn-secondary" id="retry">Try again</button></p>'; $('#retry', box).onclick = () => draw(); } };
  draw();
}
async function pWhy(arg) {
  const [d, scans, pr] = await Promise.all([api('/patient/acne'), api('/patient/scans'), api('/patient/progress')]);
  if (!d.types || !scans.length) return { title: 'Results', sub: 'What your scan shows, and why.', html: `<section class="card">${stateBox('No scan yet', 'The questions are picked from the kind of acne your scan finds.')}<a class="btn btn-primary btn-lg" href="#/scan">Scan my face</a></section>` };
  const last = scans[0], answered = !!d.result, tab = ['types', 'reasons', 'answers', 'zones'].includes(arg) ? arg : 'summary';
  const ask = (title, lead) => card(title, `${lead ? `<p class="muted">${lead}</p>` : ''}<div id="whybox"></div>`);
  const needAnswers = '<section class="card">' + stateBox('Answer the questions first', 'Eight short questions, picked for your type of acne, unlock the reasons and your answers here.') + '<a class="btn btn-primary" href="#/why">Answer them</a></section>';
  const T = {
    summary: { title: 'Results', sub: `From your scan on ${fmtDate(last.created)}.`, html: `<div class="stack">${resultLead(last.report, d.result, pr)}
      ${answered ? `<div class="next-step"><div style="flex:1 1 320px"><h2 style="font-size:var(--t-xl);margin-bottom:var(--s-1)">Your full report</h2><p class="muted" style="margin:0">A PDF with your summary, the type of acne, every reason with its evidence, what you answered, where on your face, and your recent scans. Easy to keep or show your doctor.</p></div><a class="btn btn-primary btn-lg" href="${PDF}" download>Download my report</a></div>
      <p class="muted small" style="margin-top:var(--s-4)">${last.report.suggest_appointment ? 'We suggest a doctor looks at this scan. <a href="#/appointments">Book a visit</a> · ' : ''}See <a href="#/why/reasons">every reason</a> or <a href="#/why/answers">what you answered</a>.</p>` : ask('Answer a few questions to see why')}</div>` },
    types: { title: 'Acne types', sub: 'The kinds of spots found in your latest scan.', html: typesHtml({ acne_types: last.report.acne_types || d.types }) || stateBox('No type information', '') },
    reasons: { title: 'All reasons', sub: 'Every likely reason, with the evidence behind it.', html: answered ? whyHtml(d.result, { answers: false }) : needAnswers },
    answers: { title: 'My answers', sub: 'What you answered, and your earlier answers.', html: answered ? `<div class="stack">${card('Your latest answers', answersHtml(d.result.answer_list, false) + `<p class="muted small" style="margin-top:var(--s-4)">Things changed? <button class="link-btn" id="redo">Answer the questions again</button>. We keep this set in your history.</p><div id="whybox" style="margin-top:var(--s-5)"></div>`)}${d.history && d.history.length > 1 ? card('Earlier answers', whySessions(d.history.slice(1), 0)) : ''}</div>` : `<div class="stack">${ask('Answer a few questions')}</div>` },
    zones: { title: 'Face zones', sub: 'Where on your face the spots are.', html: `<div class="stack">${zonesHtml(last.report)}${card('Photos from this scan', photoGallery(last.id, last.photos, last.face3d))}</div>` },
  }[tab];
  return { ...T, actions: tab === 'summary' ? '<a class="btn btn-primary" href="#/scan">New scan</a>' : '',
    mount(r) {
      const box = $('#whybox', r); if (!box) return;
      const run = () => whyFlow(box, d.questions, async A => { await api('/patient/acne/why', { method: 'POST', body: { answers: A } }); toast('Saved', 'success'); route(); });
      if (!answered) run(); else { const b = $('#redo', r); if (b) b.onclick = () => { run(); box.scrollIntoView({ behavior: 'smooth', block: 'center' }); }; }
    } };
}
/* ---------------- router ---------------- */
const PAGES = {
  patient: { home: pHome, scan: pScan, why: pWhy, progress: pProgress, appointments: pAppointments, doctor: pDoctor, intake: pIntake },
  doctor: { home: dHome, appointments: dAppointments, availability: dAvailability, patient: dPatient },
  admin: { home: aHome, analytics: aAnalytics, calendar: aCalendar, emails: aEmails, 'add-doctor': aAddDoctor, adoctor: aDoctor, apatient: aPatient },
};
async function route() {
  if (!me) return loginView();
  if (me.role === 'patient' && (me.onboarding.needs_intake || me.onboarding.needs_scan || me.onboarding.needs_doctor || sessionStorage.getItem('fvwiz'))) return wizard();
  const [page = 'home', arg] = (location.hash.replace(/^#\//, '') || 'home').split('/'); const fn = PAGES[me.role][page] || PAGES[me.role].home; curPath = arg && !/^\d+$/.test(arg) ? page + '/' + arg : page;
  shell(true, NAV[me.role].some(n => n[0] === page) ? page : 'home', `<div class="page"><div class="state"><span class="spinner"></span></div></div>`);
  try {
    const r = await fn(arg); const act = NAV[me.role].some(n => n[0] === page) ? page : (page === 'doctor' || page === 'intake' ? 'appointments' : 'home');
    shell(true, act, `<div class="page">${r.bare ? '' : header(r.title, r.sub || '', r.actions || '', r.crumb || '')}${subtabsHtml(act)}${r.html}</div>`);
    window.scrollTo(0, 0);
    if (r.mount) r.mount($('#main')); const h = $('.page-title'); if (h) h.focus({ preventScroll: true });
  } catch (e) { if (e.status === 401) { me = null; return loginView(); } shell(true, 'home', `<div class="page">${alertBox('error', esc(e.message), 'alert')}</div>`); }
}
async function boot() {
  try { me = await api('/me'); SYSTEMS = await api('/systems'); } catch { me = null; }
    route();
}
document.addEventListener('click', e => {
  const p = $('#umenu'); if (p && !p.hidden && !e.target.closest('#usermenu')) { p.hidden = true; $('#umbtn').setAttribute('aria-expanded', 'false'); }
  const t = e.target.closest('[data-photo-toggle]');
  if (t) { const img = t.closest('figure').querySelector('img'), orig = img.dataset.kind === 'annotated'; img.dataset.kind = orig ? 'original' : 'annotated'; img.src = `/api/scans/${img.dataset.sid}/photo/${img.dataset.view}/${img.dataset.kind}`; t.textContent = orig ? 'show spots marked' : 'show original'; }
  const f3 = e.target.closest('[data-face3d]'); if (f3) open3d(f3.dataset.face3d);
  const rs = e.target.closest('[data-resched]'); if (rs) rescheduleModal(rs.dataset.resched, rs.dataset.when, rs.dataset.who);
  const b = e.target.closest('[data-scan-photos]'); if (b) modal(`Photos · ${b.dataset.date}`, photoGallery(b.dataset.scanPhotos, b.dataset.views.split(','), b.dataset['3d'] === '1'), '<button class="btn btn-secondary" data-close>Close</button>').el.querySelector('.modal').classList.add('wide');
});
document.addEventListener('keydown', e => { if (e.key === 'Escape') { const p = $('#umenu'); if (p && !p.hidden) { p.hidden = true; $('#umbtn').focus(); } } });
addEventListener('hashchange', route);
boot();
})();
