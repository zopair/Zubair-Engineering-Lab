#!/usr/bin/env python3
"""Independent checks on the ticket classifier demo.

Run: python verify_demo5.py
"""
import csv
import json
import os
import re
import subprocess
import sys
import time
import urllib.request

failures = []


def check(ok, msg):
    print(("PASS  " if ok else "FAIL  ") + msg)
    if not ok:
        failures.append(msg)


def main():
    rows = list(csv.DictReader(open("sample_data/tickets.csv", encoding="utf-8-sig")))
    metrics = json.load(open("output/metrics.json", encoding="utf-8"))
    replies = json.load(open("replies.json", encoding="utf-8"))
    cats = {r["category"] for r in rows}

    check(len(cats) == 6, f"عدد الفئات في البيانات = 6 ({sorted(cats)})")
    check(len(rows) == 1500, f"عدد التذاكر = 1500 ({len(rows)})")
    train = [r for r in rows if r["split"] == "train"]
    unseen = [r for r in rows if r["split"] == "unseen"]
    check(len(train) + len(unseen) == len(rows), f"انقسام البيانات سليم: تدريب {len(train)} / غير مرئي {len(unseen)}")
    check(all(r["text"].strip() for r in rows), "لا توجد تذاكر بنص فارغ")

    # ---- metrics honesty
    rnd = metrics["random_split"]["accuracy"]
    uns = metrics["unseen_phrasings"]["accuracy"]
    check(0.5 <= uns <= 0.95, f"دقة الصياغات غير المرئية في نطاق واقعي ({uns:.1%})")
    check(rnd >= uns, f"دقة التقسيم العشوائي ({rnd:.1%}) لا تقل عن الصياغات غير المرئية ({uns:.1%}) كما هو متوقع")
    check(len(metrics["unseen_phrasings"]["per_class"]) == 6, "تفصيل الفئات موجود لكل الفئات الست")
    check(sum(metrics["unseen_phrasings"]["support"].values()) == metrics["unseen_phrasings"]["n"],
          "مجموع عدد التذاكر لكل فئة = إجمالي التذاكر المقاسة")
    check(metrics["cross_validation"]["folds"] == 5, "التحقق المتقاطع 5 مرات")
    check(metrics["data"]["sample_data"] is True, "المقاييس موسومة أنها على بيانات تجريبية")

    # ---- model really works
    import joblib
    model = joblib.load("output/model.joblib")
    cases = [
        ("الأوردر ORD-100234 متأخر 5 أيام ومفيش تحديث للتتبع", "delivery"),
        ("مش قادر أرفع صورة البروفايل، بيقولي خطأ في الرفع", "technical"),
        ("عايز أرجع الفستان لأن المقاس كبير", "returns"),
    ]
    for text, expected in cases:
        pred = model.predict([text])[0]
        check(pred == expected, f"تصنيف تذكرة معروفة -> {pred} (المتوقع {expected})")

    # ---- replies
    for cat in cats:
        check(cat in replies and len(replies[cat]) > 40, f"رد أول مقترح موجود لفئة {cat}")
    check("low_confidence_threshold" in replies.get("_meta", {}), "حد الثقة المنخفضة موثق في replies.json")

    # ---- report + artefacts
    report = open("output/REPORT.md", encoding="utf-8").read()
    check(f"{uns:.1%}" in report and f"{rnd:.1%}" in report, "التقرير يذكر رقمي التقييم")
    check("Sample data" in report or "تجريبية" in report, "التقرير يوضح أن البيانات تجريبية")
    check("كيف يُدرَّب على تذاكر العميل" in report, "التقرير يحتوي خطوات إعادة التدريب على بيانات العميل")
    check(os.path.getsize("output/confusion_matrix.png") > 20000, "صورة مصفوفة الالتباس موجودة")
    shot = "output/screenshots/web_ui.png"
    if os.path.exists(shot):
        check(os.path.getsize(shot) > 20000, "صورة واجهة الاستخدام موجودة")
    else:
        print("NOTE  لا توجد صورة واجهة (تُنشأ عند فتح الواجهة وتصويرها) - ليست مطلوبة للتشغيل")

    # ---- no network / no pretrained model
    for path in ("train_classifier.py", "classify.py", "app.py"):
        src = open(path, encoding="utf-8").read()
        check("requests" not in src and "urllib.request" not in src,
              f"{path} لا يتصل بأي خدمة خارجية")

    # ---- the web app really serves and classifies
    proc = subprocess.Popen([sys.executable, "app.py", "--port", "8126"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(2.5)
        page = urllib.request.urlopen("http://127.0.0.1:8126/", timeout=5).read().decode("utf-8")
        check("مصنّف تذاكر الدعم" in page, "صفحة الويب تفتح وتحتوي العنوان العربي")
        req = urllib.request.Request("http://127.0.0.1:8126/classify",
                                     data=json.dumps({"text": "اتخصم من الكارت 750 جنيه ومفيش أوردر اتسجل"}).encode(),
                                     headers={"Content-Type": "application/json"})
        res = json.loads(urllib.request.urlopen(req, timeout=5).read().decode("utf-8"))
        check(res["category"] == "billing", f"الواجهة تصنّف تذكرة فواتير صحيحة ({res['category']})")
        check(0 < res["confidence"] <= 1 and res["reply"], "الواجهة ترجع الثقة والرد المقترح")
    finally:
        proc.terminate()

    print()
    if failures:
        print(f"النتيجة: {len(failures)} اختبار فشل")
        sys.exit(1)
    print("النتيجة: كل الاختبارات نجحت")


if __name__ == "__main__":
    main()
