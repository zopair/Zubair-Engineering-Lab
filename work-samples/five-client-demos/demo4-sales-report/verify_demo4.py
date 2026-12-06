#!/usr/bin/env python3
"""Independent checks on the sales report: recompute the numbers from the CSVs,
compare them with output/summary.json, and inspect the generated PDF.

Run: python verify_demo4.py
"""
import csv
import json
import os
import re
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timedelta

failures = []


def check(ok, msg):
    print(("PASS  " if ok else "FAIL  ") + msg)
    if not ok:
        failures.append(msg)


def main():
    sales = list(csv.DictReader(open("sample_data/sales.csv", encoding="utf-8-sig")))
    products = {p["sku"]: p for p in csv.DictReader(open("sample_data/products.csv", encoding="utf-8-sig"))}
    stock = {s["sku"]: int(s["on_hand_units"]) for s in csv.DictReader(open("sample_data/stock_snapshot.csv", encoding="utf-8-sig"))}
    summary = json.load(open("output/summary.json", encoding="utf-8"))

    # ---- independent recomputation
    revenue = profit = gross = returns = 0.0
    units = 0
    orders = set()
    monthly = defaultdict(lambda: [0.0, 0.0])
    per_prod = defaultdict(lambda: [0.0, 0.0, 0, None])   # revenue, profit, units, last sale
    for r in sales:
        d = datetime.strptime(r["date"], "%Y-%m-%d").date()
        qty, ret = int(r["qty"]), int(r["returned_qty"])
        price, cost, disc = float(r["unit_price"]), float(r["unit_cost"]), float(r["discount"])
        g = qty * price * (1 - disc)
        rv = ret * price * (1 - disc)
        net = g - rv
        net_units = qty - ret
        pf = net - net_units * cost
        gross += g
        returns += rv
        revenue += net
        profit += pf
        units += net_units
        orders.add(r["order_id"])
        monthly[(d.year, d.month)][0] += net
        monthly[(d.year, d.month)][1] += pf
        p = per_prod[r["sku"]]
        p[0] += net
        p[1] += pf
        p[2] += net_units
        p[3] = d if p[3] is None or d > p[3] else p[3]

    t = summary["totals"]
    check(abs(t["net_revenue"] - revenue) < 1, f"الإيراد الصافي في summary.json = إعادة الحساب ({revenue:,.0f})")
    check(abs(t["gross_profit"] - profit) < 1, f"إجمالي الربح = إعادة الحساب ({profit:,.0f})")
    check(abs(t["margin"] - profit / revenue) < 0.0005, f"الهامش = إعادة الحساب ({profit/revenue:.4f})")
    check(t["orders"] == len(orders), f"عدد الطلبات = إعادة الحساب ({len(orders)})")
    check(abs(t["return_rate"] - returns / gross) < 0.0005, f"نسبة المرتجعات = إعادة الحساب ({returns/gross:.4f})")
    check(len(monthly) == 12, f"عدد الشهور في البيانات = 12 ({len(monthly)})")

    # peak month
    peak_key = max(monthly, key=lambda k: monthly[k][0])
    check(summary["peak_months"][0]["revenue"] == round(monthly[peak_key][0], 2),
          f"أقوى شهر في summary.json = إعادة الحساب ({peak_key})")

    # top product by profit
    best_sku = max(per_prod, key=lambda k: per_prod[k][1])
    check(summary["top_products"][0]["sku"] == best_sku,
          f"أعلى منتج ربحًا = إعادة الحساب ({best_sku} {products[best_sku]['name']})")

    # dead stock correctness
    end = max(datetime.strptime(r["date"], "%Y-%m-%d").date() for r in sales)
    cutoff = end - timedelta(days=90)
    expected_dead = {sku for sku, v in per_prod.items()
                     if v[3] is not None and v[3] <= cutoff and stock.get(sku, 0) > 0}
    reported_dead = {d["sku"] for d in summary["dead_stock"]}
    check(expected_dead == reported_dead,
          f"المخزون الراكد = إعادة الحساب ({len(expected_dead)} منتجًا؛ فرق: {expected_dead ^ reported_dead})")
    tied = sum(stock[sku] * float(products[sku]["unit_cost"]) for sku in expected_dead)
    check(abs(tied - summary["tied_capital"]) < 1, f"رأس المال المحتجز = إعادة الحساب ({tied:,.0f} جنيه)")

    # ---- PDF checks
    pdf = "output/SALES_REPORT.pdf"
    check(os.path.exists(pdf), "ملف PDF موجود")
    info = subprocess.run(["pdfinfo", pdf], capture_output=True, text=True).stdout
    pages = int(re.search(r"Pages:\s+(\d+)", info).group(1))
    check(4 <= pages <= 6, f"عدد صفحات التقرير بين 4 و6 ({pages} صفحات)")
    text = subprocess.run(["pdftotext", "-layout", pdf, "-"], capture_output=True, text=True).stdout
    check(f"{revenue:,.0f}" in text, f"الإيراد الصافي مكتوب داخل التقرير ({revenue:,.0f})")
    check(f"{profit:,.0f}" in text, f"إجمالي الربح مكتوب داخل التقرير ({profit:,.0f})")
    check(products[best_sku]["name"] in text.replace("\n", " ") or best_sku in text,
          "أعلى منتج مذكور داخل التقرير")
    check("Sample data" in text, "التقرير يذكر أن البيانات تجريبية")
    # every page must carry visible text (no blank page)
    for i in range(1, pages + 1):
        page_text = subprocess.run(["pdftotext", "-f", str(i), "-l", str(i), pdf, "-"],
                                   capture_output=True, text=True).stdout
        check(len(page_text.strip()) > 80, f"الصفحة {i} غير فارغة ({len(page_text.strip())} حرفًا)")

    # ---- charts
    for name in ("monthly_revenue_profit", "top_products_profit", "category_revenue", "dead_stock"):
        path = f"output/charts/{name}.png"
        check(os.path.exists(path) and os.path.getsize(path) > 20000, f"الرسم {name}.png موجود وحجمه معقول")

    print()
    if failures:
        print(f"النتيجة: {len(failures)} اختبار فشل")
        sys.exit(1)
    print("النتيجة: كل الاختبارات نجحت")


if __name__ == "__main__":
    main()
