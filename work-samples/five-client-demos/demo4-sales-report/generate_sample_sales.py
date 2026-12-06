#!/usr/bin/env python3
"""Generate SAMPLE sales data for a clothing store (12 months) - not real client data.

Writes sample_data/products.csv, sample_data/sales.csv, sample_data/stock_snapshot.csv

Usage: python generate_sample_sales.py [--seed 20261206]
"""
import argparse
import csv
import os
import random
from datetime import date, timedelta

# sku, name, category, cost, price, profile, on_hand
PRODUCTS = [
    ("TS-101", "تيشيرت قطن أساسي", "تيشيرتات", 120, 259, "summer", 40),
    ("TS-102", "تيشيرت مطبوع", "تيشيرتات", 135, 289, "summer", 35),
    ("TS-103", "تيشيرت بولو", "تيشيرتات", 175, 379, "all", 28),
    ("TS-104", "تيشيرت أوفرسايز", "تيشيرتات", 150, 329, "summer", 46),
    ("SH-201", "قميص كلاسيك", "قمصان", 240, 519, "all", 22),
    ("SH-202", "قميص كتان", "قمصان", 265, 579, "summer", 18),
    ("SH-203", "قميص مقلم", "قمصان", 230, 499, "all", 25),
    ("JN-301", "بنطلون جينز سليم", "بناطيل", 320, 699, "all", 30),
    ("JN-302", "بنطلون جينز واسع", "بناطيل", 335, 729, "all", 34),
    ("JN-303", "بنطلون قماش", "بناطيل", 290, 639, "all", 26),
    ("JN-304", "بنطلون كارغو", "بناطيل", 305, 679, "summer", 20),
    ("JN-305", "بنطلون رياضي", "بناطيل", 210, 459, "all", 31),
    ("DR-401", "فستان سواريه", "فساتين", 780, 1690, "eid", 12),
    ("DR-402", "فستان كاجوال", "فساتين", 420, 899, "eid", 24),
    ("DR-403", "فستان صيفي", "فساتين", 380, 829, "summer", 27),
    ("DR-404", "فستان محتشم", "فساتين", 450, 979, "ramadan", 19),
    ("DR-405", "فستان سهرة", "فساتين", 950, 1990, "eid", 9),
    ("JK-501", "جاكيت جينز", "جاكيتات", 520, 1090, "winter", 16),
    ("JK-502", "جاكيت شتوي", "جاكيتات", 760, 1349, "winter", 21),
    ("JK-503", "جاكيت بومبر", "جاكيتات", 580, 1249, "winter", 14),
    ("KN-504", "بلوفر تريكو", "جاكيتات", 330, 729, "winter", 29),
    ("AB-601", "عباية سادة", "عبايات", 380, 849, "ramadan", 33),
    ("AB-602", "عباية مطرزة", "عبايات", 520, 1149, "ramadan", 17),
    ("AB-603", "عباية كاجوال", "عبايات", 340, 749, "all", 23),
    ("SC-701", "طرحة قطن", "طرح وأوشحة", 55, 149, "all", 90),
    ("SC-702", "طرحة حرير", "طرح وأوشحة", 95, 249, "ramadan", 64),
    ("SC-703", "شال صوف", "طرح وأوشحة", 120, 299, "winter", 52),
    ("SC-704", "حجاب جيرسي", "طرح وأوشحة", 60, 159, "all", 78),
    ("BG-801", "حقيبة كتف", "شنط", 300, 499, "all", 21),
    ("BG-802", "حقيبة يد", "شنط", 380, 599, "eid", 15),
    ("FW-901", "حذاء رياضي", "أحذية", 470, 799, "all", 26),
    ("FW-902", "صندل صيفي", "أحذية", 330, 529, "summer", 33),
    ("FW-903", "حذاء بكعب", "أحذية", 430, 679, "eid", 18),
    ("AC-1001", "حزام جلد", "إكسسوارات", 52, 179, "all", 44),
    ("AC-1002", "نظارة شمس", "إكسسوارات", 95, 269, "summer", 38),
]

# deliberately dead SKUs: stop selling after month 4, big stock left
DEAD_AFTER = {"DR-405": 3, "JK-503": 2, "FW-903": 4, "BG-802": 3, "AB-602": 2, "SH-202": 4, "AC-1002": 4}

MONTHS = [(2025, 12), (2026, 1), (2026, 2), (2026, 3), (2026, 4), (2026, 5),
          (2026, 6), (2026, 7), (2026, 8), (2026, 9), (2026, 10), (2026, 11)]
ORDERS = [860, 720, 1120, 900, 800, 760, 720, 830, 880, 800, 1010, 950]

BASE_MONTH = [1.05, 0.85, 1.15, 1.35, 0.95, 1.10, 0.90, 0.85, 1.00, 1.10, 0.95, 1.30]
PROFILE = {
    "all":     [1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0],
    "winter":  [1.6, 1.4, 0.8, 0.4, 0.2, 0.1, 0.1, 0.2, 0.4, 0.8, 1.3, 1.7],
    "summer":  [0.4, 0.5, 0.8, 1.0, 1.4, 1.6, 1.7, 1.6, 1.2, 0.8, 0.5, 0.4],
    "ramadan": [0.9, 0.9, 1.9, 2.2, 0.9, 0.7, 0.7, 0.7, 0.8, 0.8, 0.8, 0.9],
    "eid":     [1.2, 1.0, 1.8, 2.0, 1.0, 1.7, 1.0, 0.9, 0.9, 0.9, 1.1, 1.3],
}
CITIES = ["القاهرة", "الجيزة", "الإسكندرية", "المنصورة", "طنطا"]
CITY_W = [0.34, 0.22, 0.18, 0.14, 0.12]
SIZES = ["S", "M", "L", "XL", "XXL"]
SIZE_W = [0.15, 0.3, 0.3, 0.18, 0.07]
RETURN_REASONS = ["المقاس غير مناسب", "اللون مختلف عن الصورة", "المنتج به عيب", "تغيير رأي العميل", "وصل متأخر"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=20261206)
    ap.add_argument("--out", default="sample_data")
    args = ap.parse_args()
    rnd = random.Random(args.seed)
    os.makedirs(args.out, exist_ok=True)

    popularity = {p[0]: rnd.uniform(0.45, 2.1) for p in PRODUCTS}

    with open(os.path.join(args.out, "products.csv"), "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["sku", "name", "category", "unit_cost", "unit_price", "profile"])
        for sku, name, cat, cost, price, prof, _ in PRODUCTS:
            w.writerow([sku, name, cat, cost, price, prof])

    with open(os.path.join(args.out, "stock_snapshot.csv"), "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["sku", "on_hand_units", "snapshot_date"])
        for sku, name, cat, cost, price, prof, on_hand in PRODUCTS:
            units = on_hand
            if sku in DEAD_AFTER:
                units = rnd.randrange(55, 190)
            w.writerow([sku, units, "2026-11-30"])

    rows = []
    order_seq = 100000
    for m_idx, (yy, mm) in enumerate(MONTHS):
        # product weights for this month
        weights = []
        for sku, name, cat, cost, price, prof, _ in PRODUCTS:
            w = popularity[sku] * PROFILE[prof][m_idx] * BASE_MONTH[m_idx]
            if sku in DEAD_AFTER and m_idx > DEAD_AFTER[sku]:
                w = 0.0
            weights.append(w)
        total_w = sum(weights)
        n_orders = int(ORDERS[m_idx] * rnd.uniform(0.92, 1.08))
        for _ in range(n_orders):
            order_seq += 1
            order_id = f"ORD-{order_seq}"
            day = rnd.randrange(1, 29)
            d = date(yy, mm, day)
            if m_idx == 3 and day > 18:      # Ramadan / Eid rush in the second half of March
                pass
            channel = "أونلاين" if rnd.random() < 0.38 else "فرع"
            city = rnd.choices(CITIES, weights=CITY_W)[0]
            n_lines = rnd.choices([1, 2, 3], weights=[0.62, 0.28, 0.10])[0]
            picked = set()
            for _line in range(n_lines):
                r = rnd.uniform(0, total_w)
                acc = 0.0
                idx = 0
                for i, w in enumerate(weights):
                    acc += w
                    if r <= acc:
                        idx = i
                        break
                sku, name, cat, cost, price, prof, _ = PRODUCTS[idx]
                if sku in picked:
                    continue
                picked.add(sku)
                qty = rnd.choices([1, 2, 3], weights=[0.78, 0.18, 0.04])[0]
                disc = 0.0
                if mm in (3, 11) and rnd.random() < 0.35:
                    disc = rnd.choice([0.10, 0.15, 0.20])
                elif mm in (8,) and rnd.random() < 0.25:
                    disc = rnd.choice([0.10, 0.15])
                returned = 0
                p_return = 0.035 if channel == "فرع" else 0.065
                if sku in ("DR-401", "FW-903", "DR-405"):
                    p_return += 0.09
                if rnd.random() < p_return:
                    returned = qty if rnd.random() < 0.75 else 1
                rows.append([order_id, d.isoformat(), sku, name, cat, qty, price, cost,
                             round(disc, 2), channel, city, rnd.choices(SIZES, weights=SIZE_W)[0],
                             returned, (rnd.choice(RETURN_REASONS) if returned else "")])

    rows.sort(key=lambda r: (r[1], r[0]))
    with open(os.path.join(args.out, "sales.csv"), "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["order_id", "date", "sku", "product", "category", "qty", "unit_price",
                    "unit_cost", "discount", "channel", "city", "size", "returned_qty", "return_reason"])
        w.writerows(rows)

    print(f"products: {len(PRODUCTS)} | sales lines: {len(rows)} | orders: {len({r[0] for r in rows})}")
    print(f"period: {rows[0][1]} .. {rows[-1][1]}")
    print(f"files: {args.out}/products.csv, sales.csv, stock_snapshot.csv")


if __name__ == "__main__":
    main()
