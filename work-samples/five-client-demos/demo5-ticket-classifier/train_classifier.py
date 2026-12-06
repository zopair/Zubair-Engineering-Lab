#!/usr/bin/env python3
"""Train and honestly evaluate a support-ticket classifier (Arabic), fully local.

Model: TF-IDF (word 1-2 + char 2-5) -> Logistic Regression.
Two evaluations:
  1. random split of the training phrasings  (optimistic: the same wording appears in train and test)
  2. unseen phrasings                        (the honest number: wording never seen in training)

Outputs: output/model.joblib, output/metrics.json, output/REPORT.md, output/confusion_matrix.png

Usage: python train_classifier.py [--data sample_data/tickets.csv] [--out output]
"""
import argparse
import json
import os
import time
from collections import Counter

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import joblib
import arabic_reshaper
from bidi.algorithm import get_display
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, classification_report, confusion_matrix,
                             f1_score)
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import FeatureUnion, Pipeline

CAT_AR = {
    "billing": "الفواتير والمدفوعات",
    "technical": "مشكلة تقنية",
    "delivery": "الشحن والتوصيل",
    "returns": "الاسترجاع والاستبدال",
    "product": "استفسار عن منتج",
    "account": "الحساب والدخول",
}


def ar(t):
    return get_display(arabic_reshaper.reshape("\u200f" + str(t)))


def build_model():
    return Pipeline([
        ("features", FeatureUnion([
            ("word", TfidfVectorizer(analyzer="word", ngram_range=(1, 2), min_df=2, sublinear_tf=True)),
            ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), min_df=2, sublinear_tf=True)),
        ])),
        ("clf", LogisticRegression(max_iter=2000, C=5.0, class_weight="balanced")),
    ])


def evaluate(model, X, y):
    pred = model.predict(X)
    proba = model.predict_proba(X).max(axis=1)
    labels = sorted(set(y) | set(pred))
    report = classification_report(y, pred, output_dict=True, zero_division=0)
    return {
        "accuracy": round(float(accuracy_score(y, pred)), 4),
        "macro_f1": round(float(f1_score(y, pred, average="macro")), 4),
        "per_class": {k: {m: round(float(v[m]), 4) for m in ("precision", "recall", "f1-score")}
                      for k, v in report.items() if k in CAT_AR},
        "support": {k: int(v["support"]) for k, v in report.items() if k in CAT_AR},
        "mean_confidence": round(float(proba.mean()), 4),
        "low_confidence_share": round(float((proba < 0.45).mean()), 4),
        "confusion_matrix": confusion_matrix(y, pred, labels=labels).tolist(),
        "labels": labels,
        "errors": int((pred != np.array(y)).sum()),
        "n": int(len(y)),
    }


def plot_confusion(cm, labels, path):
    cm = np.array(cm)
    fig, ax = plt.subplots(figsize=(6.2, 5.2), dpi=200)
    im = ax.imshow(cm, cmap="Blues")
    ax.set_xticks(range(len(labels)))
    ax.set_yticks(range(len(labels)))
    ax.set_xticklabels([ar(CAT_AR[l]) for l in labels], rotation=35, ha="right", fontsize=8)
    ax.set_yticklabels([ar(CAT_AR[l]) for l in labels], fontsize=8)
    for i in range(len(labels)):
        for j in range(len(labels)):
            v = cm[i, j]
            if v:
                ax.text(j, i, str(v), ha="center", va="center", fontsize=8,
                        color="white" if v > cm.max() / 2 else "#1B2430")
    ax.set_xlabel(ar("الفئة المتوقعة"), fontsize=9)
    ax.set_ylabel(ar("الفئة الحقيقية"), fontsize=9)
    fig.colorbar(im, ax=ax, shrink=0.8)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="sample_data/tickets.csv")
    ap.add_argument("--out", default="output")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    t0 = time.time()

    import csv
    rows = list(csv.DictReader(open(args.data, encoding="utf-8-sig")))
    train_rows = [r for r in rows if r["split"] == "train"]
    unseen_rows = [r for r in rows if r["split"] == "unseen"]
    X_train_all = [r["text"] for r in train_rows]
    y_train_all = [r["category"] for r in train_rows]
    X_unseen = [r["text"] for r in unseen_rows]
    y_unseen = [r["category"] for r in unseen_rows]
    print(f"train phrasings: {len(X_train_all)} | unseen phrasings: {len(X_unseen)}")

    # 1) random split of the training data
    X_tr, X_te, y_tr, y_te = train_test_split(X_train_all, y_train_all, test_size=0.2,
                                              random_state=42, stratify=y_train_all)
    m_random = build_model().fit(X_tr, y_tr)
    res_random = evaluate(m_random, X_te, y_te)
    print(f"random split accuracy: {res_random['accuracy']} | macro F1: {res_random['macro_f1']}")

    # 2) 5-fold cross-validation on the training data
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    cv_scores = cross_val_score(build_model(), X_train_all, y_train_all, cv=cv, scoring="accuracy")
    print(f"5-fold CV accuracy: {cv_scores.mean():.4f} +/- {cv_scores.std():.4f}")

    # 3) final model on all training phrasings, tested on unseen phrasings
    final = build_model().fit(X_train_all, y_train_all)
    res_unseen = evaluate(final, X_unseen, y_unseen)
    print(f"unseen-phrasing accuracy: {res_unseen['accuracy']} | macro F1: {res_unseen['macro_f1']}")

    plot_confusion(res_unseen["confusion_matrix"], res_unseen["labels"],
                   os.path.join(args.out, "confusion_matrix.png"))
    joblib.dump(final, os.path.join(args.out, "model.joblib"))

    metrics = {
        "trained_at": time.strftime("%Y-%m-%d %H:%M"),
        "model": "TF-IDF (word 1-2 + char_wb 2-5) + LogisticRegression",
        "data": {
            "total_tickets": len(rows),
            "train_phrasings": len(X_train_all),
            "unseen_phrasings": len(X_unseen),
            "categories": dict(Counter(y_train_all)),
            "sample_data": True,
        },
        "random_split": res_random,
        "unseen_phrasings": res_unseen,
        "cross_validation": {
            "folds": 5,
            "accuracy_mean": round(float(cv_scores.mean()), 4),
            "accuracy_std": round(float(cv_scores.std()), 4),
            "scores": [round(float(s), 4) for s in cv_scores],
        },
        "seconds": round(time.time() - t0, 2),
    }
    with open(os.path.join(args.out, "metrics.json"), "w", encoding="utf-8") as fh:
        json.dump(metrics, fh, ensure_ascii=False, indent=2)

    # ---------------- written report (Arabic)
    def rows_md(res):
        out = ["| الفئة | Precision | Recall | F1 | عدد التذاكر |", "|---|---|---|---|---|"]
        for cat in sorted(res["per_class"], key=lambda c: -res["support"][c]):
            m = res["per_class"][cat]
            out.append(f"| {CAT_AR[cat]} | {m['precision']:.2f} | {m['recall']:.2f} | {m['f1-score']:.2f} | {res['support'][cat]} |")
        return "\n".join(out)

    md = f"""# تقرير مصنّف تذاكر الدعم — دليل تك

> البيانات المستخدمة **تجريبية (Sample data)** وليست تذاكر العميل الحقيقية. الأرقام أدناه تقيس الأداء على هذه العينات فقط، وليست وعدًا بدقة مماثلة على بيانات حقيقية.

## ما تم بناؤه

- مصنّف نصوص عربي محلي بالكامل: TF-IDF (كلمات 1-2 + مقاطع حروف 2-5) مع Logistic Regression.
- ست فئات: {", ".join(CAT_AR.values())}.
- تدريب وتقييم على {len(rows)} تذكرة مولّدة، منها {len(X_train_all)} صياغة تدريب و{len(X_unseen)} صياغة محجوزة لم تُرَ في التدريب.
- نموذج محفوظ في `output/model.joblib`، ومقاييس كاملة في `output/metrics.json`، ومصفوفة الالتباس في `output/confusion_matrix.png`.
- رد أول مقترح لكل فئة في `replies.json` (يُملأ رقم الأوردر أو اسم المنتج تلقائيًا عند توفرهما).

## النتائج

| التقييم | الدقة | Macro F1 |
|---|---|---|
| تقسيم عشوائي 80/20 من صياغات التدريب | {res_random['accuracy']:.1%} | {res_random['macro_f1']:.3f} |
| تحقق متقاطع 5 مرات | {cv_scores.mean():.1%} ± {cv_scores.std():.3f} | — |
| **صياغات لم تُرَ في التدريب** | **{res_unseen['accuracy']:.1%}** | **{res_unseen['macro_f1']:.3f}** |

الرقم الأول متفائل بطبيعته: الصياغات نفسها موجودة في التدريب والاختبار، فأي مصنّف جيد سيحفظها. الرقم الثالث هو الأقرب للواقع لأنه يقيس تذاكر بصياغة جديدة كليًا. **لا يصح تقديم {res_random['accuracy']:.1%} على أنها دقة المصنّف في الواقع.**

### تفصيل الفئات على الصياغات غير المرئية

{rows_md(res_unseen)}

### أين يخطئ النموذج

- عدد الأخطاء: {res_unseen['errors']} من {res_unseen['n']} تذكرة.
- متوسط الثقة في التنبؤ: {res_unseen['mean_confidence']:.2f}، ونسبة التذاكر بثقة أقل من 0.45: {res_unseen['low_confidence_share']:.1%}.
- التذاكر منخفضة الثقة تُوجَّه تلقائيًا لموظف بشري بدل الرد الآلي.

## كيف يُدرَّب على تذاكر العميل الحقيقية

1. تصدير التذاكر القديمة بملف CSV بعمودين: نص التذكرة، والفئة الصحيحة (5000 تذكرة كما ذُكر في المتطلبات).
2. مراجعة التصنيف البشري لعينة 200 تذكرة قبل التدريب للتأكد من اتساق الوسوم.
3. تشغيل: `python train_classifier.py --data client_tickets.csv --out client_output`
4. قراءة `metrics.json` و`REPORT.md` الجديدين؛ لو فئة ضعيفة، زيادة أمثلتها أو دمج فئتين متشابهتين.
5. إعادة التدريب شهريًا على أحدث التذاكر: السكربت يعيد بناء النموذج من الصفر في ثوانٍ على المعالج العادي.

## حدود صريحة

- البيانات مولّدة من قوالب، فالتنوع اللغوي أقل من تذاكر حقيقية (لهجات، أخطاء إملائية، تذاكر متعددة الموضوعات). الدقة الحقيقية ستكون أقل من رقم الصياغات غير المرئية.
- لا يفهم النموذج سياق المحادثة ولا التذاكر الطويلة متعددة الموضوعات؛ يصنّف نصًا واحدًا إلى فئة واحدة.
- لا يتصل بأي خدمة خارجية ولا يستخدم نموذجًا جاهزًا أو أوزانًا من الإنترنت.
- الردود قوالب جاهزة تحتاج مراجعة بشرية قبل الإرسال للعميل.
"""
    with open(os.path.join(args.out, "REPORT.md"), "w", encoding="utf-8") as fh:
        fh.write(md)

    print(f"model: {os.path.join(args.out, 'model.joblib')}")
    print(f"report: {os.path.join(args.out, 'REPORT.md')} | time: {metrics['seconds']}s")


if __name__ == "__main__":
    main()
