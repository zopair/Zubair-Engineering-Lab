'use strict';
const $ = id => document.getElementById(id);
let rows = [], charts = {}, label = '', isSample = false;
const fmt = n => n.toLocaleString('en-US', { maximumFractionDigits: 0 });
const pct = n => (n * 100).toLocaleString('en-US', { maximumFractionDigits: 1 }) + ' %';
function sampleRows() { return fetch('sample-sales.csv').then(r => r.text()); }
function say(kind, text) { const d = document.createElement('div'); d.className = kind; d.textContent = text; return d; }
function load(text, name, sample) {
  const { rows: r, report } = SalesParse.parseSales(text, { dayFirst: $('dayFirst').checked });
  const st = $('status'); st.replaceChildren();
  if (report.missingColumns.length) { st.append(say('report', 'الملف ناقص أعمدة مطلوبة: ' + report.missingColumns.join('، ') + '. الأعمدة المطلوبة: التاريخ، المنتج، المدينة، المبلغ.')); return; }
  if (!r.length) { st.append(say('report', 'لا توجد صفوف صالحة في الملف.')); return; }
  rows = r; label = name; isSample = !!sample;
  if (sample) st.append(say('banner', 'بيانات تجريبية مولّدة عشوائياً للعرض فقط، وليست مبيعات حقيقية. ارفع ملفك لرؤية أرقامك.'));
  else st.append(say('banner', 'الصفوف المقبولة: ' + report.accepted + ' من ' + report.total + (report.hasReturnedColumn ? '' : ' · لا يوجد عمود مرتجع، نسبة المرتجع = 0') + ' · الملف: ' + name));
  if (report.rejected.length) { const box = say('report', 'تم تجاهل ' + report.rejected.length + ' صف: ' + report.rejected.slice(0, 8).map(x => 'سطر ' + x.line + ' (' + x.reason + ')').join('، ') + (report.rejected.length > 8 ? ' ...' : '')); st.append(box); }
  if (report.ambiguousDates) st.append(say('banner', report.ambiguousDates + ' تاريخ يحتمل يوم/شهر أو شهر/يوم، تم تفسيره ' + ($('dayFirst').checked ? 'يوم/شهر' : 'شهر/يوم') + '. غيّر الخيار أعلاه لو لزم.'));
  if (!sample) try { localStorage.setItem('matgar-last', JSON.stringify({ text, name })); } catch (e) { /* too large: skip */ }
  draw();
}
function group(keyFn) { const m = new Map(); rows.forEach(r => { const k = keyFn(r), g = m.get(k) || { sum: 0, n: 0, ret: 0 }; g.sum += r.amount; g.n++; if (r.returned) g.ret++; m.set(k, g); }); return m; }
function chart(id, cfg) { if (charts[id]) charts[id].destroy(); cfg.options = Object.assign({ responsive: true, maintainAspectRatio: false, animation: false }, cfg.options || {}); charts[id] = new Chart($(id), cfg); }
function draw() {
  $('dash').hidden = false;
  const total = rows.reduce((a, r) => a + r.amount, 0), ret = rows.filter(r => r.returned).length;
  const k = [['إجمالي المبيعات', fmt(total)], ['عدد الطلبات', fmt(rows.length)], ['متوسط الطلب', fmt(total / rows.length)], ['نسبة المرتجع', pct(ret / rows.length)]];
  $('kpis').replaceChildren(...k.map(([a, b]) => { const d = document.createElement('div'); d.className = 'card kpi'; const s = document.createElement('span'); s.className = 'muted'; s.textContent = a; const v = document.createElement('b'); v.textContent = b; d.append(s, v); return d; }));
  const months = [...group(r => r.date.slice(0, 7))].sort((a, b) => a[0] < b[0] ? -1 : 1);
  chart('cMonthly', { type: 'bar', data: { labels: months.map(m => m[0]), datasets: [{ label: 'المبيعات', data: months.map(m => Math.round(m[1].sum)), backgroundColor: '#2b6a96' }] }, options: { plugins: { legend: { display: false } } } });
  chart('cReturn', { type: 'line', data: { labels: months.map(m => m[0]), datasets: [{ label: 'نسبة المرتجع %', data: months.map(m => +(m[1].ret / m[1].n * 100).toFixed(1)), borderColor: '#b42318', tension: .25 }] }, options: { scales: { y: { beginAtZero: true } }, plugins: { legend: { display: false } } } });
  const n = +$('topN').value, prods = [...group(r => r.product)].sort((a, b) => b[1].sum - a[1].sum).slice(0, n);
  chart('cTop', { type: 'bar', data: { labels: prods.map(p => p[0]), datasets: [{ label: 'المبيعات', data: prods.map(p => Math.round(p[1].sum)), backgroundColor: '#d69e36' }] }, options: { indexAxis: 'y', plugins: { legend: { display: false } } } });
  const cities = [...group(r => r.city)].sort((a, b) => b[1].sum - a[1].sum);
  chart('cCity', { type: 'bar', data: { labels: cities.map(c => c[0]), datasets: [{ label: 'المبيعات', data: cities.map(c => Math.round(c[1].sum)), backgroundColor: '#18794e' }] }, options: { plugins: { legend: { display: false } } } });
}
async function readFile(f) { if (!f) return; load(await f.text(), f.name, false); }
$('pick').onclick = () => $('file').click(); $('file').onchange = e => readFile(e.target.files[0]);
$('sample').onclick = async () => load(await sampleRows(), 'sample', true);
$('topN').onchange = () => rows.length && draw();
$('dayFirst').onchange = () => { try { const s = JSON.parse(localStorage.getItem('matgar-last')); if (s && !isSample) load(s.text, s.name, false); } catch (e) { } };
const drop = $('drop'); ['dragenter', 'dragover'].forEach(t => drop.addEventListener(t, e => { e.preventDefault(); drop.classList.add('over'); })); ['dragleave', 'drop'].forEach(t => drop.addEventListener(t, e => { e.preventDefault(); drop.classList.remove('over'); }));
drop.addEventListener('drop', e => readFile(e.dataTransfer.files[0]));
try { const s = JSON.parse(localStorage.getItem('matgar-last') || 'null'); if (s) load(s.text, s.name, false); } catch (e) { }
