'use strict';
const assert = require('assert'); const os = require('os'); const path = require('path'); const fs = require('fs');
process.env.STORE_FILE = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'kayan-')), 'store.json');
const { createServer } = require('../server');
const srv = createServer();
srv.listen(0, async () => {
  const base = 'http://127.0.0.1:' + srv.address().port;
  const call = async (m, u, b, c) => { const r = await fetch(base + u, { method: m, headers: Object.assign(b ? { 'Content-Type': 'application/json' } : {}, c ? { cookie: c } : {}), body: b ? JSON.stringify(b) : undefined }); return r; };
  const login = async (u, p) => { const r = await call('POST', '/api/login', { username: u, password: p }); return { r, c: (r.headers.get('set-cookie') || '').split(';')[0] }; };
  try {
    assert.strictEqual((await call('GET', '/api/state')).status, 401);
    assert.strictEqual((await login('admin', 'bad')).r.status, 401);
    const A = (await login('admin', 'admin123')).c, T = (await login('staff', 'staff123')).c;
    assert(A && T);
    let r = await call('POST', '/api/orders', { customer: '<b>سارة</b>', items: [{ productId: 2, qty: 4 }] }, T); assert.strictEqual(r.status, 201);
    let st = await (await call('GET', '/api/state', null, T)).json(); assert.strictEqual(st.products.find(p => p.id === 2).qty, 10, 'stock deducted');
    r = await call('POST', '/api/orders', { customer: 'x', items: [{ productId: 3, qty: 5 }] }, T); assert.strictEqual(r.status, 409, 'oversell blocked');
    r = await call('PUT', '/api/products/2', { qty: 99 }, T); assert.strictEqual(r.status, 403, 'staff cannot edit stock');
    r = await call('PATCH', '/api/orders/1001/status', { status: 'ملغي' }, T); assert.strictEqual(r.status, 403, 'staff cannot cancel');
    r = await call('PATCH', '/api/orders/1001/status', { status: 'قيد التجهيز' }, T); assert.strictEqual(r.status, 200);
    r = await call('GET', '/api/export.xlsx', null, T); assert.strictEqual(r.status, 403, 'staff cannot export');
    r = await call('PATCH', '/api/orders/1001/status', { status: 'ملغي' }, A); assert.strictEqual(r.status, 200);
    st = await (await call('GET', '/api/state', null, A)).json(); assert.strictEqual(st.products.find(p => p.id === 2).qty, 14, 'cancel restores stock');
    r = await call('PUT', '/api/products/3', { qty: 20 }, A); assert.strictEqual(r.status, 200);
    r = await call('GET', '/api/export.xlsx', null, A); assert.strictEqual(r.status, 200);
    const buf = Buffer.from(await r.arrayBuffer()); assert.strictEqual(buf.slice(0, 2).toString(), 'PK', 'real xlsx zip');
    console.log('API tests passed (xlsx ' + buf.length + ' bytes)');
  } catch (e) { console.error('FAIL', e); process.exitCode = 1; }
  srv.close();
});
