#!/usr/bin/env python3
"""Classify one support ticket and suggest a first reply.

Usage:
  python classify.py --text "الموقع مش بيفتح من الصبح"
  echo "عايز أرجع الفستان" | python classify.py
"""
import argparse
import json
import os
import re
import sys

import joblib

HERE = os.path.dirname(os.path.abspath(__file__))
LOW_CONF = 0.45


def load():
    model = joblib.load(os.path.join(HERE, "output", "model.joblib"))
    replies = json.load(open(os.path.join(HERE, "replies.json"), encoding="utf-8"))
    return model, replies


def extract(text):
    order = re.search(r"ORD-\d+", text, re.I)
    if not order:
        m = re.search(r"\b(\d{5,7})\b", text)
        order = m
    product = None
    for name in ["فستان كاجوال", "جاكيت جينز", "تيشيرت قطن", "بنطلون جينز", "عباية سادة",
                 "حقيبة كتف", "حذاء رياضي", "طرحة حرير", "قميص كتان", "بلوفر تريكو"]:
        if name in text:
            product = name
            break
    return (order.group(0) if order else None), product


def classify(text, model, replies):
    proba = model.predict_proba([text])[0]
    classes = model.classes_
    order = sorted(zip(classes, proba), key=lambda kv: -kv[1])
    top, conf = order[0]
    order_id, product = extract(text)
    reply = replies.get(top, "").replace("{order_id}", order_id or "الخاص بك").replace("{product}", product or "المنتج")
    return {
        "category": top,
        "confidence": round(float(conf), 4),
        "alternatives": [{"category": c, "confidence": round(float(p), 4)} for c, p in order[1:3]],
        "reply": reply,
        "needs_human": bool(conf < LOW_CONF),
        "order_id": order_id,
        "product": product,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--text")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    text = args.text or sys.stdin.read()
    if not text.strip():
        sys.exit("لا يوجد نص")
    model, replies = load()
    result = classify(text, model, replies)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return
    print(f"الفئة: {result['category']}  (ثقة {result['confidence']:.0%})")
    if result["needs_human"]:
        print("تنبيه: الثقة منخفضة - يُحوَّل لموظف بشري")
    alts = "، ".join("{} {:.0%}".format(a["category"], a["confidence"]) for a in result["alternatives"])
    print("بدائل: " + alts)
    print(f"\nالرد المقترح:\n{result['reply']}")


if __name__ == "__main__":
    main()
