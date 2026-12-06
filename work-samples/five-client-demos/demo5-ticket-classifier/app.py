#!/usr/bin/env python3
"""Tiny local web page for the classifier - no framework, no internet.

Run: python app.py  ->  open http://localhost:8000
"""
import argparse
import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlsplit

import joblib

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = joblib.load(os.path.join(HERE, "output", "model.joblib"))
REPLIES = json.load(open(os.path.join(HERE, "replies.json"), encoding="utf-8"))
LOW_CONF = 0.45
CAT_AR = {"billing": "الفواتير والمدفوعات", "technical": "مشكلة تقنية", "delivery": "الشحن والتوصيل",
          "returns": "الاسترجاع والاستبدال", "product": "استفسار عن منتج", "account": "الحساب والدخول"}

PAGE = """<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>مصنّف تذاكر الدعم - دليل تك</title>
<style>
:root{--navy:#1f4e79;--teal:#2e86ab;--gold:#d9a441;--red:#c0392b}
body{font-family:"Noto Naskh Arabic",Tahoma,Arial,sans-serif;background:#eef2f7;margin:0;color:#1b2430}
.wrap{max-width:820px;margin:0 auto;padding:28px 18px 60px}
h1{color:var(--navy);margin:0 0 6px;font-size:26px}
.sub{color:#5b6b7f;margin-bottom:22px}
.card{background:#fff;border-radius:14px;padding:18px;box-shadow:0 2px 8px rgba(16,42,67,.08);margin-bottom:18px}
textarea{width:100%;min-height:110px;border:1px solid #cdd8e3;border-radius:10px;padding:12px;font-size:15px;font-family:inherit;resize:vertical}
button{background:var(--navy);color:#fff;border:0;border-radius:10px;padding:11px 22px;font-size:15px;cursor:pointer;font-family:inherit}
button:hover{background:#173d5e}
.samples button{background:#f3f7fb;color:var(--navy);border:1px solid #d7e2ec;margin:4px 0 0 6px;padding:7px 12px;font-size:13px}
#out{display:none}
.badge{display:inline-block;background:#eaf3fa;color:var(--navy);border-radius:8px;padding:6px 12px;font-weight:700}
.bar{height:10px;background:#e6ecf3;border-radius:6px;overflow:hidden;margin:10px 0 4px}
.bar>div{height:100%;background:var(--teal);width:0}
.warn{color:var(--red);font-weight:700;margin-top:8px}
.reply{background:#f7fafc;border-right:4px solid var(--gold);padding:12px 14px;border-radius:8px;line-height:1.9;margin-top:6px}
.alt{color:#5b6b7f;font-size:13px;margin-top:8px}
.meta{color:#8a97a6;font-size:12px;margin-top:26px;text-align:center}
</style></head><body><div class="wrap">
<h1>مصنّف تذاكر الدعم</h1>
<div class="sub">الصق نص التذكرة واحصل على الفئة والرد الأول المقترح. كل شيء يعمل محليًا على الجهاز.</div>
<div class="card">
  <textarea id="txt" placeholder="مثال: الأوردر ORD-100234 متأخر 5 أيام ومفيش تحديث للتتبع"></textarea>
  <div class="samples">
    <button onclick="setText('التطبيق بيقفل لوحده لما أحاول أضيف منتج للسلة')">مشكلة تقنية</button>
    <button onclick="setText('عايز أرجع الفستان الكاجوال لأن المقاس كبير')">استرجاع</button>
    <button onclick="setText('اتخصم من الكارت 750 جنيه ومفيش أوردر اتسجل')">فواتير</button>
    <button onclick="setText('عايز أعرف الجاكيت الجينز متوفر بمقاس L')">استفسار منتج</button>
  </div>
  <div style="margin-top:14px"><button onclick="run()">صنّف التذكرة</button></div>
</div>
<div class="card" id="out">
  <div class="badge" id="cat"></div>
  <div class="bar"><div id="bar"></div></div>
  <div id="conf" style="color:#5b6b7f;font-size:13px"></div>
  <div id="warn" class="warn" style="display:none">الثقة منخفضة - يُحوَّل لموظف بشري</div>
  <div style="margin-top:14px;font-weight:700;color:#1f4e79">الرد الأول المقترح</div>
  <div class="reply" id="reply"></div>
  <div class="alt" id="alt"></div>
</div>
<div class="meta">نموذج مدرَّب محليًا على بيانات تجريبية - الأرقام في output/REPORT.md</div>
</div>
<script>
function setText(t){document.getElementById('txt').value=t;run();}
window.addEventListener('load',()=>{const q=new URLSearchParams(location.search).get('text');if(q){setText(q);}});
async function run(){
  const text=document.getElementById('txt').value.trim();
  if(!text){return;}
  const r=await fetch('/classify',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text})});
  const d=await r.json();
  document.getElementById('out').style.display='block';
  document.getElementById('cat').textContent=d.category_ar;
  document.getElementById('bar').style.width=Math.round(d.confidence*100)+'%';
  document.getElementById('conf').textContent='الثقة: '+Math.round(d.confidence*100)+'%';
  document.getElementById('warn').style.display=d.needs_human?'block':'none';
  document.getElementById('reply').textContent=d.reply;
  document.getElementById('alt').textContent='بدائل: '+d.alternatives.map(a=>a.category_ar+' '+Math.round(a.confidence*100)+'%').join(' / ');
}
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path in ("/", "/index.html"):
            self._send(200, PAGE, "text/html; charset=utf-8")
        else:
            self._send(404, json.dumps({"error": "not found"}))

    def do_POST(self):
        if urlsplit(self.path).path != "/classify":
            self._send(404, json.dumps({"error": "not found"}))
            return
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length).decode("utf-8")
        try:
            text = json.loads(raw).get("text", "")
        except json.JSONDecodeError:
            text = parse_qs(raw).get("text", [""])[0]
        if not text.strip():
            self._send(400, json.dumps({"error": "نص فارغ"}, ensure_ascii=False))
            return
        proba = MODEL.predict_proba([text])[0]
        pairs = sorted(zip(MODEL.classes_, proba), key=lambda kv: -kv[1])
        top, conf = pairs[0]
        reply = REPLIES.get(top, "").replace("{order_id}", "الخاص بك").replace("{product}", "المنتج")
        self._send(200, json.dumps({
            "category": top,
            "category_ar": CAT_AR.get(top, top),
            "confidence": round(float(conf), 4),
            "needs_human": bool(conf < LOW_CONF),
            "reply": reply,
            "alternatives": [{"category": c, "category_ar": CAT_AR.get(c, c), "confidence": round(float(p), 4)}
                             for c, p in pairs[1:3]],
        }, ensure_ascii=False))

    def log_message(self, *args):
        pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8000)
    args = ap.parse_args()
    print(f"http://localhost:{args.port}")
    HTTPServer(("127.0.0.1", args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
