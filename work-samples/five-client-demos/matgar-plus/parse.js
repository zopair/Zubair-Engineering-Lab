(function (root) {
  'use strict';
  const AR = '٠١٢٣٤٥٦٧٨٩', FA = '۰۱۲۳۴۵۶۷۸۹';
  const digits = s => String(s == null ? '' : s).replace(/[٠-٩]/g, c => AR.indexOf(c)).replace(/[۰-۹]/g, c => FA.indexOf(c)).replace(/٫/g, '.').replace(/٬/g, ',');
  const ALIASES = {
    date: ['date', 'التاريخ', 'تاريخ', 'order date', 'order_date'],
    product: ['product', 'المنتج', 'منتج', 'الصنف', 'item', 'product name', 'sku'],
    city: ['city', 'المدينة', 'مدينة', 'المحافظة', 'governorate'],
    amount: ['amount', 'المبلغ', 'مبلغ', 'الإجمالي', 'الاجمالي', 'total', 'sales', 'price', 'السعر', 'revenue'],
    returned: ['returned', 'مرتجع', 'المرتجع', 'return', 'is_returned', 'refund', 'مرتجعة']
  };
  function detectDelimiter(line) { const c = { ',': 0, ';': 0, '\t': 0 }; let q = false; for (const ch of line) { if (ch === '"') q = !q; else if (!q && ch in c) c[ch]++; } return Object.keys(c).sort((a, b) => c[b] - c[a])[0]; }
  function parseCsv(text) {
    text = String(text).replace(/^\uFEFF/, ''); const first = text.split(/\r?\n/, 1)[0]; const d = detectDelimiter(first);
    const rows = []; let row = [], v = '', q = false;
    for (let i = 0; i < text.length; i++) {
      const c = text[i];
      if (q) { if (c === '"' && text[i + 1] === '"') { v += '"'; i++; } else if (c === '"') q = false; else v += c; }
      else if (c === '"') q = true; else if (c === d) { row.push(v); v = ''; }
      else if (c === '\n' || c === '\r') { if (c === '\r' && text[i + 1] === '\n') i++; row.push(v); v = ''; if (row.some(x => x.trim() !== '')) rows.push(row); row = []; }
      else v += c;
    }
    row.push(v); if (row.some(x => x.trim() !== '')) rows.push(row);
    return rows;
  }
  function mapHeaders(hdr) {
    const out = {}; const norm = hdr.map(h => String(h).trim().toLowerCase());
    for (const k in ALIASES) { const i = norm.findIndex(h => ALIASES[k].includes(h)); if (i >= 0) out[k] = i; }
    return out;
  }
  const pad = n => String(n).padStart(2, '0');
  function validYMD(y, m, d) { const t = new Date(Date.UTC(y, m - 1, d)); return t.getUTCFullYear() === y && t.getUTCMonth() === m - 1 && t.getUTCDate() === d; }
  function parseDate(raw, dayFirst) {
    let s = digits(raw).trim(); if (!s) return null;
    let m;
    if ((m = s.match(/^(\d{4})[-\/.](\d{1,2})[-\/.](\d{1,2})/))) { const [y, mo, d] = [+m[1], +m[2], +m[3]]; return validYMD(y, mo, d) ? y + '-' + pad(mo) + '-' + pad(d) : null; }
    if ((m = s.match(/^(\d{1,2})[-\/.](\d{1,2})[-\/.](\d{4}|\d{2})/))) {
      let a = +m[1], b = +m[2], y = +m[3]; if (m[3].length === 2) y += 2000;
      let d = dayFirst ? a : b, mo = dayFirst ? b : a;
      if (mo > 12 && d <= 12) { [d, mo] = [mo, d]; } // unambiguous swap
      return validYMD(y, mo, d) ? y + '-' + pad(mo) + '-' + pad(d) : null;
    }
    if (/^\d{5}(\.\d+)?$/.test(s)) { const n = Math.floor(+s); if (n < 20000 || n > 80000) return null; const t = new Date(Date.UTC(1899, 11, 30) + n * 86400000); return t.getUTCFullYear() + '-' + pad(t.getUTCMonth() + 1) + '-' + pad(t.getUTCDate()); }
    return null;
  }
  function parseAmount(raw) {
    let s = digits(raw).replace(/[^\d.,\-]/g, ''); if (!s || !/\d/.test(s)) return null;
    if (/,/.test(s) && /\./.test(s)) s = s.replace(/,/g, '');
    else if (/,/.test(s)) s = /,\d{3}(,|$)/.test(s) ? s.replace(/,/g, '') : s.replace(',', '.');
    const n = parseFloat(s); return isFinite(n) ? n : null;
  }
  const YES = ['true', 'yes', 'y', '1', 'نعم', 'ايوه', 'أيوه', 'ايوة', 'مرتجع', 'مرتجعة', 'returned', 'refunded'];
  const NO = ['false', 'no', 'n', '0', 'لا', 'مش مرتجع', '', 'not returned', 'null', '-'];
  function parseBool(raw) { const s = digits(raw).trim().toLowerCase(); if (YES.includes(s)) return true; if (NO.includes(s)) return false; return null; }
  function parseSales(text, opts) {
    opts = opts || {}; const dayFirst = opts.dayFirst !== false;
    const table = parseCsv(text); const rep = { total: 0, accepted: 0, rejected: [], ambiguousDates: 0, missingColumns: [] };
    if (table.length < 2) { rep.missingColumns = ['date', 'product', 'city', 'amount']; return { rows: [], report: rep }; }
    const idx = mapHeaders(table[0]);
    ['date', 'product', 'city', 'amount'].forEach(k => { if (!(k in idx)) rep.missingColumns.push(k); });
    if (rep.missingColumns.length) return { rows: [], report: rep };
    const rows = [];
    table.slice(1).forEach((r, i) => {
      rep.total++; const line = i + 2, why = [];
      const date = parseDate(r[idx.date], dayFirst), amount = parseAmount(r[idx.amount]);
      const product = String(r[idx.product] || '').trim(), city = String(r[idx.city] || '').trim();
      let ret = false; if ('returned' in idx) { ret = parseBool(r[idx.returned]); if (ret === null) why.push('قيمة المرتجع غير مفهومة'); }
      if (!date) why.push('تاريخ غير مفهوم'); if (amount === null) why.push('مبلغ غير صحيح'); if (!product) why.push('منتج فارغ'); if (!city) why.push('مدينة فارغة');
      const ds = digits(r[idx.date]).trim(); if (date && /^(\d{1,2})[-\/.](\d{1,2})[-\/.]/.test(ds)) { const m = ds.match(/^(\d{1,2})[-\/.](\d{1,2})/); if (+m[1] <= 12 && +m[2] <= 12 && m[1] !== m[2]) rep.ambiguousDates++; }
      if (why.length) rep.rejected.push({ line, reason: why.join('، ') }); else { rows.push({ date, product, city, amount, returned: ret }); rep.accepted++; }
    });
    rep.hasReturnedColumn = 'returned' in idx;
    return { rows, report: rep };
  }
  const api = { parseCsv, parseDate, parseAmount, parseBool, parseSales };
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.SalesParse = api;
})(typeof window !== 'undefined' ? window : globalThis);
