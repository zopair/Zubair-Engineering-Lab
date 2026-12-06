#!/usr/bin/env python3
"""Generate SAMPLE support tickets (Arabic) for 6 categories - not real client data.

Each category has 12 phrasings. The first 8 are used for training and evaluation,
the last 4 are kept aside as "unseen phrasings" so accuracy can be measured on
wording the model never saw during training.

Usage: python generate_sample_tickets.py [--seed 20261206]
"""
import argparse
import csv
import os
import random

CATEGORIES = {
    "billing": "الفواتير والمدفوعات",
    "technical": "مشكلة تقنية",
    "delivery": "الشحن والتوصيل",
    "returns": "الاسترجاع والاستبدال",
    "product": "استفسار عن منتج",
    "account": "الحساب والدخول",
}

TEMPLATES = {
    "billing": [
        "دفعت {amount} جنيه على الأوردر {order} والفلوس اتخصمت مرتين",
        "مش عارف أدفع بالفيزا، بيقولي العملية مرفوضة",
        "عايز فاتورة ضريبية للأوردر {order}",
        "اتخصم من الكارت {amount} جنيه ومفيش أوردر اتسجل",
        "الدفع عند الاستلام متاح ولا لأ؟",
        "الكوبون {code} مش شغال وبيقول غير صالح",
        "عايز أعرف ليه اتخصم مبلغ زيادة {amount} جنيه",
        "الفاتورة اللي وصلت مع الأوردر {order} فيها سعر مختلف عن الموقع",
        "ممكن أقسط؟ عايز أعرف خيارات التقسيط المتاحة",
        "الدفع اتم مرتين وأنا عايز استرداد المبلغ الزيادة",
        "التحويل البنكي اتم من {days} أيام والأوردر لسه معلق",
        "عايز أغير طريقة الدفع لأوردر {order}",
    ],
    "technical": [
        "التطبيق بيقفل لوحده لما أحاول أضيف منتج للسلة",
        "الموقع بطيء جدًا ومش بيفتح خالص من الصبح",
        "صفحة المنتج بتطلع لي شاشة بيضاء",
        "مش قادر أرفع صورة البروفايل، بيقولي خطأ في الرفع",
        "الأبلكيشن بيهنج على الموبايل بعد آخر تحديث",
        "لما بضغط على زر الشراء مفيش حاجة بتحصل",
        "الفلتر في صفحة البحث مش شغال",
        "بيطلع لي رسالة خطأ 500 عند تسجيل الدخول",
        "الإشعارات مش بتوصل على الموبايل نهائي",
        "السلة بتفضى لوحدها كل ما أعمل تحديث للصفحة",
        "مش عارف أفتح الموقع من المتصفح على اللاب توب",
        "بعد تحديث التطبيق مابقيتش أقدر أضيف عنوان جديد",
    ],
    "delivery": [
        "الأوردر {order} متأخر {days} أيام ومفيش تحديث للتتبع",
        "مفيش حد اتصل بيا قبل التسليم والطلب رجع",
        "عايز أعرف الأوردر {order} فين دلوقتي",
        "الشحنة وصلت لمدينة غلط وأنا في {city}",
        "ممكن أغير عنوان التوصيل لأوردر {order}؟",
        "المندوب مشي ومقاليش، عايز أعيد التسليم",
        "وقت التوصيل لـ{city} كام يوم؟",
        "الطلب اتسلم في مكان تاني ومحدش استلمه",
        "عايز أستلم من الفرع بدل التوصيل",
        "الشحن اتأخر وبعدين اتحول لمرتجع من غير ما أطلب",
        "رقم التتبع مش بيعمل تحديث من {days} أيام",
        "الأوردر اتقسم لجزئين وأنا استلمت جزء واحد بس",
    ],
    "returns": [
        "عايز أرجع {product} لأن المقاس كبير",
        "المنتج وصل فيه عيب في الخياطة، عايز استبدال",
        "ممكن أستبدل {product} بمقاس أكبر؟",
        "عملت طلب استرجاع من {days} أيام ومحدش جالي",
        "اللون مختلف عن الصور، عايز أرجع المنتج",
        "عايز أعرف سياسة الاسترجاع كام يوم؟",
        "الفلوس لسه مجتش بعد الاسترجاع",
        "استلمت منتج مقطوع، عايز استبدال فوري",
        "ممكن أرجع المنتج من غير الفاتورة؟",
        "الاستبدال اترفض في الفرع وأنا عندي إيصال",
        "عايز أرجع أوردر {order} كله",
        "المنتج مش زي الوصف، عايز استرجاع كامل",
    ],
    "product": [
        "عايز أعرف {product} متوفر بمقاس L؟",
        "القماش بتاع {product} قطن ولا بوليستر؟",
        "ممكن صور أوضح لـ{product}؟",
        "المنتج {product} هيترجع تاني في المخزون إمتى؟",
        "إيه الفرق بين {product} والموديل التاني؟",
        "مقاسات {product} بتجي على المقاس ولا أصغر؟",
        "عايز أعرف تفاصيل الخامة والغسيل لـ{product}",
        "{product} متوفر بألوان إيه؟",
        "ممكن تقترحوا مقاس مناسب لطول 170 ووزن 75؟",
        "هل {product} مناسب للاستخدام اليومي؟",
        "عايز أعرف وزن الشنطة {product} وكام لتر؟",
        "عندكم {product} في فرع {city}؟",
    ],
    "account": [
        "نسيت كلمة السر ومش قادر أعمل استعادة",
        "الإيميل بتاعي اتغير ومش عارف أدخل على الحساب",
        "الكود اللي بيتبعت على الموبايل مش بيوصل",
        "عايز أحذف حسابي نهائيًا",
        "الحساب اتحظر من غير سبب",
        "عايز أغيّر رقم الموبايل المرتبط بالحساب",
        "دخلت على حسابي ولقيت طلبات مش بتاعتي",
        "عايز أضيف عنوان تاني للشحن في حسابي",
        "مش قادر أسجل حساب جديد، بيقول الإيميل مستخدم",
        "عايز أوقف رسائل الواتساب الترويجية",
        "تفعيل الحساب مش بيكتمل بعد تأكيد الكود",
        "عايز أدمج حسابين على نفس رقم الموبايل",
    ],
}

GREETINGS = ["", "", "", "السلام عليكم، ", "صباح الخير، ", "مساء الخير، ", "لو سمحتم، ", "أهلاً، "]
CLOSINGS = ["", "", " شكرًا.", " وبارك الله فيكم.", " أرجو الرد سريعًا.", " ممكن حد يرد عليّا؟", " في انتظار ردكم."]
PRODUCTS = ["فستان كاجوال", "جاكيت جينز", "تيشيرت قطن", "بنطلون جينز", "عباية سادة",
            "حقيبة كتف", "حذاء رياضي", "طرحة حرير", "قميص كتان", "بلوفر تريكو"]
CITIES = ["القاهرة", "الجيزة", "الإسكندرية", "المنصورة", "طنطا", "أسيوط", "بورسعيد"]
WEIGHTS = {"technical": 0.25, "billing": 0.22, "delivery": 0.18, "returns": 0.15, "product": 0.12, "account": 0.08}


def fill(template, rnd):
    return (template
            .replace("{amount}", str(rnd.choice([150, 220, 350, 480, 600, 750, 899, 1200])))
            .replace("{order}", f"ORD-{rnd.randrange(100000, 100999)}")
            .replace("{code}", f"SAVE{rnd.randrange(10, 99)}")
            .replace("{days}", str(rnd.choice([2, 3, 5, 7, 10, 14])))
            .replace("{product}", rnd.choice(PRODUCTS))
            .replace("{city}", rnd.choice(CITIES)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=20261206)
    ap.add_argument("--total", type=int, default=1500)
    ap.add_argument("--out", default="sample_data")
    args = ap.parse_args()
    rnd = random.Random(args.seed)
    os.makedirs(args.out, exist_ok=True)

    rows = []
    cats = list(WEIGHTS)
    n_train = int(args.total * 0.7)
    n_unseen = args.total - n_train
    for i in range(n_train):
        cat = rnd.choices(cats, weights=[WEIGHTS[c] for c in cats])[0]
        tpl = rnd.choice(TEMPLATES[cat][:8])
        text = rnd.choice(GREETINGS) + fill(tpl, rnd) + rnd.choice(CLOSINGS)
        rows.append([f"T-{i+1:04d}", text, cat, CATEGORIES[cat], "train"])
    for i in range(n_unseen):
        cat = rnd.choices(cats, weights=[WEIGHTS[c] for c in cats])[0]
        tpl = rnd.choice(TEMPLATES[cat][8:])
        text = rnd.choice(GREETINGS) + fill(tpl, rnd) + rnd.choice(CLOSINGS)
        rows.append([f"T-{n_train+i+1:04d}", text, cat, CATEGORIES[cat], "unseen"])
    rnd.shuffle(rows)

    with open(os.path.join(args.out, "tickets.csv"), "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["ticket_id", "text", "category", "category_ar", "split"])
        w.writerows(rows)

    from collections import Counter
    print(f"tickets: {len(rows)} | train split: {n_train} | unseen phrasings: {n_unseen}")
    print("by category:", dict(Counter(r[2] for r in rows)))
    print(f"file: {args.out}/tickets.csv")


if __name__ == "__main__":
    main()
