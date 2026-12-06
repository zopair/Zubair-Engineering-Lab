'use strict';
const $ = id => document.getElementById(id);
// Safe DOM builder: text always goes through textContent, never innerHTML.
function h(tag, attrs, ...kids) { const e = document.createElement(tag); for (const k in (attrs || {})) { if (k === 'class') e.className = attrs[k]; else if (k.startsWith('on')) e.addEventListener(k.slice(2), attrs[k]); else e.setAttribute(k, attrs[k]); } kids.flat().forEach(c => e.append(c instanceof Node ? c : document.createTextNode(c == null ? '' : String(c)))); return e; }
let S = null;
async function api(method, url, data) {
  const r = await fetch(url, { method, headers: data ? { 'Content-Type': 'application/json' } : {}, body: data ? JSON.stringify(data) : undefined, credentials: 'same-origin' });
  if (url.endsWith('.xlsx') && r.ok) return r.blob();
  const j = await r.json().catch(() => ({})); if (!r.ok) { const e = new Error(j.error || 'خطأ'); e.status = r.status; throw e; } return j;
}
function toast(t, ok) { const m = $('msg'); m.textContent = t; m.className = 'toast' + (ok ? ' ok' : ''); m.hidden = false; clearTimeout(toast.t); toast.t = setTimeout(() => m.hidden = true, 4000); }
async function refresh() { try { S = await api('GET', '/api/state'); } catch (e) { if (e.status === 401) return showLogin(); return toast(e.message); } $('login').hidden = true; $('app').hidden = false; render(); }
function showLogin() { $('app').hidden = true; $('login').hidden = false; }
$('loginForm').onsubmit = async ev => { ev.preventDefault(); $('loginErr').textContent = ''; try { await api('POST', '/api/login', { username: $('u').value, password: $('p').value }); $('p').value = ''; $('login').hidden = true; $('app').hidden = false; await refresh(); } catch (e) { $('loginErr').textContent = e.message; } };
$('logout').onclick = async () => { await api('POST', '/api/logout'); S = null; showLogin(); };
document.querySelectorAll('[data-tab]').forEach(b => b.onclick = () => { document.querySelectorAll('[data-tab],.panel').forEach(x => x.classList.remove('active')); b.classList.add('active'); $(b.dataset.tab).classList.add('active'); });
const isAdmin = () => S.user.role === 'admin';
function render() {
  $('who').textContent = S.user.name + ' (' + (isAdmin() ? 'مدير' : 'موظف') + ')';
  $('export').hidden = !isAdmin(); $('prodForm').hidden = !isAdmin();
  $('invNote').textContent = isAdmin() ? 'عدّل الكمية واضغط حفظ. الكمية تنخفض تلقائياً مع كل طلب جديد.' : 'عرض فقط. تعديل المخزون للمدير.';
  const low = S.products.filter(p => p.qty <= p.min);
  $('alerts').replaceChildren(...low.map(p => h('div', { class: 'warn' }, 'تنبيه مخزون منخفض: ' + p.name + ' — المتبقي ' + p.qty + ' (حد إعادة الطلب ' + p.min + ')')));
  // order lines
  if (!$('lines').children.length) addLine();
  document.querySelectorAll('.lineProd').forEach(sel => { const v = sel.value; sel.replaceChildren(...S.products.map(p => h('option', { value: p.id }, p.name + ' (متاح ' + p.qty + ')'))); if (v) sel.value = v; });
  $('ordersList').replaceChildren(...S.orders.slice().reverse().map(o => {
    const next = { 'جديد': 'قيد التجهيز', 'قيد التجهيز': 'تم الشحن', 'تم الشحن': 'مكتمل' };
    const allowed = o.status === 'ملغي' ? [] : isAdmin() ? S.statuses : [o.status, next[o.status]].filter(Boolean);
    const sel = h('select', { 'aria-label': 'تغيير حالة الطلب ' + o.id, onchange: async e => { try { await api('PATCH', '/api/orders/' + o.id + '/status', { status: e.target.value }); toast('تم تحديث الحالة', true); } catch (er) { toast(er.message); } refresh(); } }, allowed.map(s => h('option', s === o.status ? { selected: '' } : {}, s)));
    if (!allowed.length) sel.disabled = true;
    return h('div', { class: 'item' }, h('div', {}, h('strong', {}, '#' + o.id + ' · ' + o.customer)), h('span', { class: 'badge' }, o.status), h('div', { class: 'meta muted' }, o.items.map(i => i.name + ' × ' + i.qty).join('، ') + ' · ' + o.createdAt.slice(0, 16).replace('T', ' ')), h('div', { class: 'meta' }, sel));
  }));
  if (!S.orders.length) $('ordersList').append(h('p', { class: 'muted' }, 'لا توجد طلبات بعد.'));
  $('invList').replaceChildren(...S.products.map(p => {
    const inp = h('input', { type: 'number', min: '0', value: p.qty, 'aria-label': 'كمية ' + p.name }), min = h('input', { type: 'number', min: '0', value: p.min, 'aria-label': 'حد إعادة الطلب ' + p.name });
    const ctrl = isAdmin() ? h('div', { class: 'meta inline' }, 'الكمية', inp, 'الحد', min, h('button', { class: 'btn', onclick: async () => { try { await api('PUT', '/api/products/' + p.id, { qty: inp.value, min: min.value }); toast('تم الحفظ', true); } catch (e) { toast(e.message); } refresh(); } }, 'حفظ')) : h('div', { class: 'meta muted' }, 'المتاح ' + p.qty + ' · الحد ' + p.min);
    return h('div', { class: 'item' + (p.qty <= p.min ? ' low' : '') }, h('strong', {}, p.name), p.qty <= p.min ? h('span', { class: 'badge low' }, 'منخفض') : h('span', { class: 'badge' }, 'متوفر'), ctrl);
  }));
}
function addLine() { const sel = h('select', { class: 'lineProd', 'aria-label': 'الصنف' }, (S ? S.products : []).map(p => h('option', { value: p.id }, p.name + ' (متاح ' + p.qty + ')'))); const q = h('input', { type: 'number', min: '1', value: '1', class: 'lineQty', 'aria-label': 'الكمية' }); const row = h('div', { class: 'line' }, h('div', {}, sel), h('div', {}, q), h('button', { type: 'button', class: 'btn ghost', 'aria-label': 'حذف السطر', onclick: () => { if ($('lines').children.length > 1) row.remove(); } }, '×')); $('lines').append(row); }
$('addLine').onclick = addLine;
$('orderForm').onsubmit = async ev => { ev.preventDefault(); const items = [...document.querySelectorAll('.line')].map(l => ({ productId: +l.querySelector('select').value, qty: +l.querySelector('.lineQty').value })); try { await api('POST', '/api/orders', { customer: $('cust').value, items }); $('cust').value = ''; $('lines').replaceChildren(); toast('تم حفظ الطلب وخصم المخزون', true); await refresh(); addLine(); render(); } catch (e) { toast(e.message); } };
$('export').onclick = async () => { try { const b = await api('GET', '/api/export.xlsx'); const a = h('a', { href: URL.createObjectURL(b), download: 'orders.xlsx' }); document.body.append(a); a.click(); a.remove(); } catch (e) { toast(e.message); } };
$('prodForm').onsubmit = async ev => { ev.preventDefault(); try { await api('POST', '/api/products', { name: $('pn').value, qty: $('pq').value, min: $('pm').value }); ev.target.reset(); toast('تمت إضافة الصنف', true); refresh(); } catch (e) { toast(e.message); } };
refresh();
