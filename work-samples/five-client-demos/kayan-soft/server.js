'use strict';
// Kayan Soft - orders & inventory. Node >= 18, only dependency: exceljs (xlsx export).
const http = require('http');
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const ExcelJS = require('exceljs');

const PORT = process.env.PORT || 3000;
// Local-only by default: demo credentials must never be exposed on a network.
const HOST = process.env.HOST || '127.0.0.1';
const DATA_DIR = path.join(__dirname, 'data');
const STORE = process.env.STORE_FILE || path.join(DATA_DIR, 'store.json');
const PUBLIC = path.join(__dirname, 'public');
const STATUSES = ['جديد', 'قيد التجهيز', 'تم الشحن', 'مكتمل', 'ملغي'];
const STAFF_FLOW = { 'جديد': 'قيد التجهيز', 'قيد التجهيز': 'تم الشحن', 'تم الشحن': 'مكتمل' };

function hash(pw, salt) { salt = salt || crypto.randomBytes(16).toString('hex'); return salt + ':' + crypto.scryptSync(pw, salt, 32).toString('hex'); }
function verify(pw, stored) { const [s, h] = stored.split(':'); const a = Buffer.from(hash(pw, s).split(':')[1], 'hex'); const b = Buffer.from(h, 'hex'); return a.length === b.length && crypto.timingSafeEqual(a, b); }

function seed() {
  return {
    users: [
      { username: 'admin', name: 'المدير', role: 'admin', pass: hash('admin123') },
      { username: 'staff', name: 'موظف', role: 'staff', pass: hash('staff123') }
    ],
    products: [
      { id: 1, name: 'قميص', qty: 3, min: 5 },
      { id: 2, name: 'بنطال', qty: 14, min: 4 },
      { id: 3, name: 'حذاء', qty: 2, min: 3 }
    ],
    orders: [], nextOrder: 1001, nextProduct: 4
  };
}
let db;
function load() { fs.mkdirSync(path.dirname(STORE), { recursive: true }); db = fs.existsSync(STORE) ? JSON.parse(fs.readFileSync(STORE, 'utf8')) : seed(); save(); }
function save() { const t = STORE + '.tmp'; fs.writeFileSync(t, JSON.stringify(db, null, 2)); fs.renameSync(t, STORE); }

// CLI: node server.js --set-password <user> <newpass>
if (process.argv[2] === '--set-password') {
  load(); const u = db.users.find(x => x.username === process.argv[3]);
  if (!u || !process.argv[4] || process.argv[4].length < 6) { console.error('Usage: node server.js --set-password <admin|staff> <password (6+ chars)>'); process.exit(1); }
  u.pass = hash(process.argv[4]); save(); console.log('Password updated for ' + u.username); process.exit(0);
}

const sessions = new Map(); // token -> {username, exp}
const attempts = new Map(); // ip -> {n, until}
function parseCookies(req) { return Object.fromEntries((req.headers.cookie || '').split(';').map(c => c.trim().split('=')).filter(x => x[0])); }
function authUser(req) { const t = parseCookies(req).sid; const s = t && sessions.get(t); if (!s || s.exp < Date.now()) return null; return db.users.find(u => u.username === s.username) || null; }
function send(res, code, obj, headers) { const b = JSON.stringify(obj); res.writeHead(code, Object.assign({ 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' }, headers)); res.end(b); }
function body(req) { return new Promise((ok, no) => { let d = ''; req.on('data', c => { d += c; if (d.length > 1e6) { no(new Error('big')); req.destroy(); } }); req.on('end', () => { try { ok(d ? JSON.parse(d) : {}); } catch (e) { no(e); } }); }); }
const clean = s => String(s == null ? '' : s).trim().slice(0, 100);
const num = v => { const n = Number(v); return Number.isInteger(n) && n >= 0 && n < 1e7 ? n : null; };

async function api(req, res, url) {
  const m = req.method, p = url.pathname;
  if (m === 'POST' && p === '/api/login') {
    const ip = req.socket.remoteAddress, a = attempts.get(ip) || { n: 0, until: 0 };
    if (a.until > Date.now()) return send(res, 429, { error: 'محاولات كثيرة، حاول بعد دقيقة' });
    const b = await body(req); const u = db.users.find(x => x.username === clean(b.username));
    if (!u || !verify(String(b.password || ''), u.pass)) { a.n++; if (a.n >= 5) { a.n = 0; a.until = Date.now() + 60000; } attempts.set(ip, a); return send(res, 401, { error: 'اسم المستخدم أو كلمة المرور غير صحيحة' }); }
    attempts.delete(ip);
    const t = crypto.randomBytes(24).toString('hex'); sessions.set(t, { username: u.username, exp: Date.now() + 8 * 3600e3 });
    return send(res, 200, { username: u.username, name: u.name, role: u.role }, { 'Set-Cookie': 'sid=' + t + '; HttpOnly; SameSite=Strict; Path=/; Max-Age=28800' });
  }
  const user = authUser(req);
  if (!user) return send(res, 401, { error: 'يلزم تسجيل الدخول' });
  if (m === 'POST' && p === '/api/logout') { sessions.delete(parseCookies(req).sid); return send(res, 200, { ok: true }, { 'Set-Cookie': 'sid=; Max-Age=0; Path=/' }); }
  if (m === 'GET' && p === '/api/state') return send(res, 200, { user: { username: user.username, name: user.name, role: user.role }, products: db.products, orders: db.orders, statuses: STATUSES });
  if (m === 'POST' && p === '/api/orders') {
    const b = await body(req), customer = clean(b.customer);
    if (!customer) return send(res, 400, { error: 'اسم العميل مطلوب' });
    const items = Array.isArray(b.items) ? b.items : [];
    const lines = [];
    for (const it of items) {
      const pr = db.products.find(x => x.id === it.productId), q = num(it.qty);
      if (!pr || !q || q < 1) return send(res, 400, { error: 'صنف أو كمية غير صحيحة' });
      const prev = lines.find(l => l.pr === pr); if (prev) prev.q += q; else lines.push({ pr, q });
    }
    if (!lines.length) return send(res, 400, { error: 'أضف صنفاً واحداً على الأقل' });
    for (const l of lines) if (l.pr.qty < l.q) return send(res, 409, { error: 'المخزون غير كافٍ لـ ' + l.pr.name + ' (المتاح ' + l.pr.qty + ')' });
    lines.forEach(l => { l.pr.qty -= l.q; });
    const o = { id: db.nextOrder++, customer, items: lines.map(l => ({ productId: l.pr.id, name: l.pr.name, qty: l.q })), status: 'جديد', by: user.username, createdAt: new Date().toISOString() };
    db.orders.push(o); save(); return send(res, 201, o);
  }
  let mm = p.match(/^\/api\/orders\/(\d+)\/status$/);
  if (m === 'PATCH' && mm) {
    const o = db.orders.find(x => x.id === +mm[1]); if (!o) return send(res, 404, { error: 'الطلب غير موجود' });
    const st = (await body(req)).status; if (!STATUSES.includes(st)) return send(res, 400, { error: 'حالة غير صحيحة' });
    if (user.role !== 'admin' && STAFF_FLOW[o.status] !== st) return send(res, 403, { error: 'الموظف يقدر ينقل الطلب للمرحلة التالية فقط. الإلغاء والتراجع للمدير.' });
    if (o.status === 'ملغي') return send(res, 409, { error: 'الطلب ملغي ولا يمكن تغييره' });
    if (st === 'ملغي') o.items.forEach(i => { const pr = db.products.find(x => x.id === i.productId); if (pr) pr.qty += i.qty; });
    o.status = st; save(); return send(res, 200, o);
  }
  if (m === 'POST' && p === '/api/products') {
    if (user.role !== 'admin') return send(res, 403, { error: 'للمدير فقط' });
    const b = await body(req), name = clean(b.name), qty = num(b.qty), min = num(b.min);
    if (!name || qty === null || min === null) return send(res, 400, { error: 'بيانات الصنف غير صحيحة' });
    const pr = { id: db.nextProduct++, name, qty, min }; db.products.push(pr); save(); return send(res, 201, pr);
  }
  mm = p.match(/^\/api\/products\/(\d+)$/);
  if (m === 'PUT' && mm) {
    if (user.role !== 'admin') return send(res, 403, { error: 'تعديل المخزون للمدير فقط' });
    const pr = db.products.find(x => x.id === +mm[1]); if (!pr) return send(res, 404, { error: 'الصنف غير موجود' });
    const b = await body(req), qty = num(b.qty), min = b.min === undefined ? pr.min : num(b.min);
    if (qty === null || min === null) return send(res, 400, { error: 'كمية غير صحيحة' });
    pr.qty = qty; pr.min = min; save(); return send(res, 200, pr);
  }
  if (m === 'GET' && p === '/api/export.xlsx') {
    if (user.role !== 'admin') return send(res, 403, { error: 'التصدير للمدير فقط' });
    const wb = new ExcelJS.Workbook(); wb.views = [{ rightToLeft: true }];
    const ws = wb.addWorksheet('الطلبات', { views: [{ rightToLeft: true }] });
    ws.columns = [{ header: 'رقم الطلب', key: 'id', width: 12 }, { header: 'العميل', key: 'c', width: 24 }, { header: 'الأصناف', key: 'i', width: 36 }, { header: 'الحالة', key: 's', width: 14 }, { header: 'التاريخ', key: 'd', width: 20 }, { header: 'بواسطة', key: 'b', width: 12 }];
    ws.getRow(1).font = { bold: true };
    const safe = v => /^[=+\-@]/.test(v) ? "'" + v : v; // block formula injection
    db.orders.forEach(o => ws.addRow({ id: o.id, c: safe(o.customer), i: safe(o.items.map(i => i.name + ' × ' + i.qty).join('، ')), s: o.status, d: o.createdAt.replace('T', ' ').slice(0, 16), b: o.by }));
    const ws2 = wb.addWorksheet('المخزون', { views: [{ rightToLeft: true }] });
    ws2.columns = [{ header: 'الصنف', key: 'n', width: 24 }, { header: 'المتاح', key: 'q', width: 10 }, { header: 'حد إعادة الطلب', key: 'm', width: 16 }, { header: 'تنبيه', key: 'a', width: 14 }];
    ws2.getRow(1).font = { bold: true };
    db.products.forEach(x => ws2.addRow({ n: safe(x.name), q: x.qty, m: x.min, a: x.qty <= x.min ? 'منخفض' : '' }));
    const buf = await wb.xlsx.writeBuffer();
    res.writeHead(200, { 'Content-Type': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', 'Content-Disposition': 'attachment; filename="orders.xlsx"', 'Cache-Control': 'no-store' });
    return res.end(Buffer.from(buf));
  }
  return send(res, 404, { error: 'غير موجود' });
}

const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.svg': 'image/svg+xml' };
function serve(req, res, url) {
  let f = url.pathname === '/' ? '/index.html' : url.pathname;
  const full = path.normalize(path.join(PUBLIC, f));
  if (!full.startsWith(PUBLIC + path.sep) || !fs.existsSync(full) || !fs.statSync(full).isFile()) { res.writeHead(404); return res.end('Not found'); }
  res.writeHead(200, { 'Content-Type': TYPES[path.extname(full)] || 'application/octet-stream', 'X-Content-Type-Options': 'nosniff' });
  fs.createReadStream(full).pipe(res);
}

function createServer() {
  load();
  return http.createServer(async (req, res) => {
    try {
      const url = new URL(req.url, 'http://x');
      if (url.pathname.startsWith('/api/')) {
        if (req.method !== 'GET' && (req.headers.origin && new URL(req.headers.origin).host !== req.headers.host)) return send(res, 403, { error: 'origin' });
        return await api(req, res, url);
      }
      serve(req, res, url);
    } catch (e) { send(res, 400, { error: 'طلب غير صحيح' }); }
  });
}
module.exports = { createServer };
if (require.main === module) createServer().listen(PORT, HOST, () => console.log('Kayan Soft running: http://' + HOST + ':' + PORT + ' (change demo passwords before network access; see README)'));
