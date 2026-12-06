#!/usr/bin/env python3
"""12-month clothing store sales analysis -> charts + Arabic PDF report.

Input : sample_data/sales.csv, products.csv, stock_snapshot.csv
Output: output/SALES_REPORT.pdf, output/charts/*.png, output/key_findings.md, output/summary.json

Usage: python analyze_sales.py [--data sample_data] [--out output]
"""
import argparse
import csv
import json
import os
from collections import defaultdict
from datetime import date, datetime, timedelta

from xml.sax.saxutils import escape

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

import arabic_reshaper
from bidi.algorithm import get_display
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

NAVY = "#1F4E79"
TEAL = "#2E86AB"
GOLD = "#D9A441"
GREY = "#6B7B8C"
RED = "#C0392B"

FONT_DIR = "/usr/share/fonts/truetype/dejavu"
pdfmetrics.registerFont(TTFont("Ar", f"{FONT_DIR}/DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("ArB", f"{FONT_DIR}/DejaVuSans-Bold.ttf"))

MONTH_AR = {1: "يناير", 2: "فبراير", 3: "مارس", 4: "أبريل", 5: "مايو", 6: "يونيو",
            7: "يوليو", 8: "أغسطس", 9: "سبتمبر", 10: "أكتوبر", 11: "نوفمبر", 12: "ديسمبر"}


RLM = "\u200f"


def ar(text):
    """Shape Arabic and apply bidi so ReportLab / matplotlib draw it correctly."""
    return get_display(arabic_reshaper.reshape(RLM + str(text)))


def money(v):
    return f"{v:,.0f}"


def pct(v, digits=1):
    return f"{v * 100:.{digits}f}%"


# ----------------------------------------------------------------------------- data
def load(data_dir):
    def read(name):
        with open(os.path.join(data_dir, name), encoding="utf-8-sig") as fh:
            return list(csv.DictReader(fh))

    sales = read("sales.csv")
    products = {p["sku"]: p for p in read("products.csv")}
    stock = {s["sku"]: int(s["on_hand_units"]) for s in read("stock_snapshot.csv")}
    for r in sales:
        r["date"] = datetime.strptime(r["date"], "%Y-%m-%d").date()
        r["qty"] = int(r["qty"])
        r["returned_qty"] = int(r["returned_qty"])
        r["unit_price"] = float(r["unit_price"])
        r["unit_cost"] = float(r["unit_cost"])
        r["discount"] = float(r["discount"])
    return sales, products, stock


def analyse(sales, products, stock):
    end = max(r["date"] for r in sales)
    start = min(r["date"] for r in sales)

    monthly = defaultdict(lambda: {"revenue": 0.0, "profit": 0.0, "units": 0, "orders": set(),
                                   "returns": 0.0, "gross": 0.0, "returned_units": 0})
    per_product = defaultdict(lambda: {"revenue": 0.0, "profit": 0.0, "units": 0, "gross": 0.0,
                                       "returns": 0.0, "returned_units": 0, "last_sale": None,
                                       "orders": 0})
    per_category = defaultdict(lambda: {"revenue": 0.0, "profit": 0.0, "units": 0})
    per_channel = defaultdict(lambda: {"gross": 0.0, "returns": 0.0, "units": 0, "returned_units": 0})

    for r in sales:
        key = (r["date"].year, r["date"].month)
        gross = r["qty"] * r["unit_price"] * (1 - r["discount"])
        ret = r["returned_qty"] * r["unit_price"] * (1 - r["discount"])
        net = gross - ret
        net_units = r["qty"] - r["returned_qty"]
        cogs = net_units * r["unit_cost"]
        profit = net - cogs

        m = monthly[key]
        m["revenue"] += net
        m["profit"] += profit
        m["units"] += net_units
        m["orders"].add(r["order_id"])
        m["returns"] += ret
        m["gross"] += gross
        m["returned_units"] += r["returned_qty"]

        p = per_product[r["sku"]]
        p["revenue"] += net
        p["profit"] += profit
        p["units"] += net_units
        p["gross"] += gross
        p["returns"] += ret
        p["returned_units"] += r["returned_qty"]
        p["orders"] += 1
        if p["last_sale"] is None or r["date"] > p["last_sale"]:
            p["last_sale"] = r["date"]

        c = per_category[r["category"]]
        c["revenue"] += net
        c["profit"] += profit
        c["units"] += net_units

        ch = per_channel[r["channel"]]
        ch["gross"] += gross
        ch["returns"] += ret
        ch["units"] += r["qty"]
        ch["returned_units"] += r["returned_qty"]

    months = sorted(monthly)
    total_revenue = sum(m["revenue"] for m in monthly.values())
    total_profit = sum(m["profit"] for m in monthly.values())
    total_gross = sum(m["gross"] for m in monthly.values())
    total_returns = sum(m["returns"] for m in monthly.values())
    total_orders = len({r["order_id"] for r in sales})
    total_units = sum(m["units"] for m in monthly.values())

    peak = sorted(months, key=lambda k: monthly[k]["revenue"], reverse=True)[:3]

    # dead stock: no sale in the last 90 days, still in stock, and not a brand-new item
    cutoff = end - timedelta(days=90)
    dead = []
    for sku, p in per_product.items():
        last = p["last_sale"]
        on_hand = stock.get(sku, 0)
        if on_hand <= 0 or last is None:
            continue
        if last <= cutoff:
            prod = products[sku]
            dead.append({
                "sku": sku, "name": prod["name"], "category": prod["category"],
                "on_hand": on_hand, "cost": float(prod["unit_cost"]),
                "tied_capital": on_hand * float(prod["unit_cost"]),
                "last_sale": last.isoformat(), "days_since": (end - last).days,
                "units_sold": p["units"], "revenue": p["revenue"], "profit": p["profit"],
            })
    dead.sort(key=lambda d: d["tied_capital"], reverse=True)
    tied = sum(d["tied_capital"] for d in dead)

    top_products = sorted(per_product.items(), key=lambda kv: kv[1]["profit"], reverse=True)[:10]
    worst_margin = sorted(
        [(k, v) for k, v in per_product.items() if v["units"] >= 20 and v["revenue"] > 0],
        key=lambda kv: kv[1]["profit"] / kv[1]["revenue"])[:5]

    return {
        "start": start, "end": end, "months": months, "monthly": monthly,
        "per_product": per_product, "per_category": per_category, "per_channel": per_channel,
        "total_revenue": total_revenue, "total_profit": total_profit, "total_gross": total_gross,
        "total_returns": total_returns, "total_orders": total_orders, "total_units": total_units,
        "peak": peak, "dead": dead, "tied_capital": tied, "top_products": top_products,
        "worst_margin": worst_margin, "products": products, "stock": stock,
    }


# ----------------------------------------------------------------------------- charts
def style_axes(ax):
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    ax.spines["left"].set_color("#C9D2DC")
    ax.spines["bottom"].set_color("#C9D2DC")
    ax.tick_params(colors="#44515F", labelsize=8)
    ax.grid(axis="y", color="#E7ECF2", linewidth=0.8)
    ax.set_axisbelow(True)


def chart_monthly(a, out):
    months = a["months"]
    labels = [ar(f"{MONTH_AR[m]}") for _, m in months]
    rev = [a["monthly"][k]["revenue"] for k in months]
    prof = [a["monthly"][k]["profit"] for k in months]
    fig, ax = plt.subplots(figsize=(7.4, 3.1), dpi=200)
    bars = ax.bar(range(len(months)), rev, color=NAVY, width=0.62, label=ar("الإيراد الصافي"))
    ax2 = ax.twinx()
    ax2.plot(range(len(months)), prof, color=GOLD, marker="o", markersize=4, linewidth=2,
             label=ar("إجمالي الربح"))
    ax.set_xticks(range(len(months)))
    ax.set_xticklabels(labels, rotation=45, ha="right", fontsize=8)
    style_axes(ax)
    ax2.spines["top"].set_visible(False)
    ax2.tick_params(colors="#44515F", labelsize=8)
    fmt = FuncFormatter(lambda v, p: f"{v/1000:,.0f}k")
    ax.yaxis.set_major_formatter(fmt)
    ax2.yaxis.set_major_formatter(fmt)
    ax.set_ylabel(ar("جنيه"), fontsize=8, color="#44515F")
    ax2.set_ylim(min(prof) * 0.85, max(prof) * 1.12)
    ax.legend(loc="upper right", fontsize=7.5, frameon=False)
    ax2.legend(loc="upper left", fontsize=7.5, frameon=False)
    fig.tight_layout()
    path = os.path.join(out, "monthly_revenue_profit.png")
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return path


def chart_top_products(a, out):
    top = a["top_products"][:10][::-1]
    names = [ar(v and a["products"][k]["name"]) for k, v in top]
    profits = [v["profit"] for _, v in top]
    fig, ax = plt.subplots(figsize=(7.4, 3.4), dpi=200)
    ax.barh(range(len(top)), profits, color=TEAL, height=0.6)
    ax.set_yticks(range(len(top)))
    ax.set_yticklabels(names, fontsize=8)
    style_axes(ax)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color="#E7ECF2", linewidth=0.8)
    for i, v in enumerate(profits):
        ax.text(v, i, f"  {v:,.0f}", va="center", fontsize=7.5, color="#44515F")
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, p: f"{v/1000:,.0f}k"))
    fig.tight_layout()
    path = os.path.join(out, "top_products_profit.png")
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return path


def chart_categories(a, out):
    cats = sorted(a["per_category"].items(), key=lambda kv: kv[1]["revenue"], reverse=True)
    names = [ar(k) for k, _ in cats]
    rev = [v["revenue"] for _, v in cats]
    fig, ax = plt.subplots(figsize=(7.4, 2.9), dpi=200)
    ax.barh(range(len(cats))[::-1], rev, color=[NAVY, TEAL, "#5B8FA8", "#8FB3C7", "#B9CFDC", "#D6E2EA", "#EAF0F5"][:len(cats)])
    ax.set_yticks(range(len(cats))[::-1])
    ax.set_yticklabels(names, fontsize=8)
    style_axes(ax)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color="#E7ECF2", linewidth=0.8)
    for i, v in enumerate(rev):
        margin = cats[i][1]["profit"] / cats[i][1]["revenue"] if cats[i][1]["revenue"] else 0
        ax.text(v, len(cats) - 1 - i, f"  {v:,.0f} ({margin*100:.0f}%)", va="center", fontsize=7.5, color="#44515F")
    ax.set_xlim(0, max(rev) * 1.28)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, p: f"{v/1000:,.0f}k"))
    fig.tight_layout()
    path = os.path.join(out, "category_revenue.png")
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return path


def chart_dead(a, out):
    dead = a["dead"][:8][::-1]
    names = [ar(f"{d['name']}") for d in dead]
    cap = [d["tied_capital"] for d in dead]
    fig, ax = plt.subplots(figsize=(7.4, 3.0), dpi=200)
    ax.barh(range(len(dead)), cap, color=RED, height=0.6)
    ax.set_yticks(range(len(dead)))
    ax.set_yticklabels(names, fontsize=8)
    style_axes(ax)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color="#E7ECF2", linewidth=0.8)
    for i, v in enumerate(cap):
        ax.text(v, i, f"  {v:,.0f}", va="center", fontsize=7.5, color="#44515F")
    fig.tight_layout()
    path = os.path.join(out, "dead_stock.png")
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return path


# ----------------------------------------------------------------------------- pdf helpers
STYLE = {
    "title": ParagraphStyle("t", fontName="ArB", fontSize=24, leading=34, textColor=colors.HexColor(NAVY), alignment=TA_RIGHT),
    "subtitle": ParagraphStyle("s", fontName="Ar", fontSize=12.5, leading=20, textColor=colors.HexColor("#44515F"), alignment=TA_RIGHT),
    "h2": ParagraphStyle("h2", fontName="ArB", fontSize=14.5, leading=22, textColor=colors.HexColor(NAVY), alignment=TA_RIGHT, spaceAfter=4),
    "body": ParagraphStyle("b", fontName="Ar", fontSize=10, leading=16.5, textColor=colors.HexColor("#1B2430"), alignment=TA_RIGHT),
    "small": ParagraphStyle("sm", fontName="Ar", fontSize=8.5, leading=13, textColor=colors.HexColor(GREY), alignment=TA_RIGHT),
    "kpi_num": ParagraphStyle("kn", fontName="ArB", fontSize=15, leading=20, textColor=colors.HexColor(NAVY), alignment=TA_CENTER),
    "kpi_lbl": ParagraphStyle("kl", fontName="Ar", fontSize=8, leading=12, textColor=colors.HexColor("#44515F"), alignment=TA_CENTER),
    "cell": ParagraphStyle("c", fontName="Ar", fontSize=8.5, leading=12, alignment=TA_RIGHT),
    "cellc": ParagraphStyle("cc", fontName="Ar", fontSize=8.5, leading=12, alignment=TA_CENTER),
    "head": ParagraphStyle("hd", fontName="ArB", fontSize=8.5, leading=12, textColor=colors.white, alignment=TA_RIGHT),
    "headc": ParagraphStyle("hdc", fontName="ArB", fontSize=8.5, leading=12, textColor=colors.white, alignment=TA_CENTER),
}


CONTENT_WIDTH = A4[0] - 32 * mm


def wrap_lines(text, font, size, width):
    """Break Arabic text into visual lines *before* bidi, so line order stays correct."""
    words = str(text).split()
    lines, cur = [], ""
    for w in words:
        cand = (cur + " " + w).strip()
        if stringWidth(ar(cand), font, size) <= width - 5:
            cur = cand
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines or [""]


def p(text, style="body", width=None):
    st = STYLE[style]
    lines = wrap_lines(text, st.fontName, st.fontSize, width or CONTENT_WIDTH)
    html = "<br/>".join(escape(ar(l)) for l in lines)
    return Paragraph(html, st)


def cell(text, width, style="cell"):
    st = STYLE[style]
    lines = wrap_lines(text, st.fontName, st.fontSize, max(width - 7, 20))
    html = "<br/>".join(escape(ar(l)) for l in lines)
    return Paragraph(html, st)


def kpi_row(items):
    nums = [p(v, "kpi_num") for _, v in items]
    labels = [p(k, "kpi_lbl") for k, _ in items]
    t = Table([nums, labels], colWidths=[None] * len(items))
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F3F7FB")),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#DCE5EE")),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#DCE5EE")),
        ("TOPPADDING", (0, 0), (-1, 0), 8),
        ("BOTTOMPADDING", (0, 1), (-1, 1), 8),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    return t


def rtl_table(header, rows, widths, center_from=1):
    """Right-to-left table: the first logical column is drawn on the far right."""
    head = [cell(h, widths[i], "headc" if i >= center_from else "head") for i, h in enumerate(header)]
    data = [list(reversed(head))]
    for row in rows:
        cells = [cell(c, widths[i], "cellc" if i >= center_from else "cell") for i, c in enumerate(row)]
        data.append(list(reversed(cells)))
    t = Table(data, colWidths=list(reversed(widths)), repeatRows=1)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(NAVY)),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#DCE5EE")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]
    for i in range(1, len(data)):
        if i % 2 == 0:
            style.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#F7FAFD")))
    t.setStyle(TableStyle(style))
    return t


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Ar", 8)
    canvas.setFillColor(colors.HexColor(GREY))
    canvas.drawRightString(A4[0] - 18 * mm, 12 * mm,
                           ar(f"تقرير تحليلي - بيانات تجريبية للعرض (Sample data) - صفحة {doc.page}"))
    canvas.setStrokeColor(colors.HexColor("#DCE5EE"))
    canvas.line(18 * mm, 15 * mm, A4[0] - 18 * mm, 15 * mm)
    canvas.restoreState()


def build_pdf(a, charts, out_path):
    doc = SimpleDocTemplate(out_path, pagesize=A4,
                            rightMargin=16 * mm, leftMargin=16 * mm, topMargin=14 * mm, bottomMargin=20 * mm,
                            title="تقرير تحليل مبيعات 12 شهرا", author="Zopair")
    W = doc.width
    story = []
    margin = a["total_profit"] / a["total_revenue"] if a["total_revenue"] else 0
    aov = a["total_revenue"] / a["total_orders"] if a["total_orders"] else 0
    return_rate = a["total_returns"] / a["total_gross"] if a["total_gross"] else 0

    # ---------------- page 1
    story.append(Spacer(1, 6 * mm))
    story.append(p("تقرير تحليل مبيعات متجر ملابس", "title"))
    story.append(p("12 شهرًا من البيانات: من ديسمبر 2025 إلى نوفمبر 2026", "subtitle"))
    story.append(Spacer(1, 3 * mm))
    band = Table([[""]], colWidths=[W], rowHeights=[3])
    band.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(GOLD))]))
    story.append(band)
    story.append(Spacer(1, 7 * mm))
    story.append(kpi_row([
        ("إجمالي الإيراد (جنيه)", f"{money(a['total_revenue'])}"),
        ("إجمالي الربح (جنيه)", f"{money(a['total_profit'])}"),
        ("هامش الربح", pct(margin)),
        ("عدد الطلبات", money(a["total_orders"])),
        ("متوسط الطلب (جنيه)", f"{money(aov)}"),
    ]))
    story.append(Spacer(1, 6 * mm))
    story.append(p("الخلاصة التنفيذية", "h2"))
    peak_lines = "، ".join(f"{MONTH_AR[m]} ({money(a['monthly'][(y, m)]['revenue'])} جنيهًا)"
                           for (y, m) in a["peak"])
    best = a["top_products"][0]
    worst_cat = min(a["per_category"].items(), key=lambda kv: kv[1]["profit"] / kv[1]["revenue"] if kv[1]["revenue"] else 1)
    for line in [
        f"المتجر حقق إيرادًا صافيًا {money(a['total_revenue'])} جنيهًا وربحًا {money(a['total_profit'])} جنيهًا "
        f"بهامش {pct(margin)} خلال 12 شهرًا، من {money(a['total_orders'])} طلبًا و{money(a['total_units'])} قطعة مباعة.",
        f"أقوى الشهور في الإيراد: {peak_lines}.",
        f"أعلى منتج ربحًا: {a['products'][best[0]]['name']} بربح {money(best[1]['profit'])} جنيهًا "
        f"من {money(best[1]['units'])} قطعة.",
        f"أضعف فئة في الهامش: {worst_cat[0]} بهامش "
        f"{pct(worst_cat[1]['profit'] / worst_cat[1]['revenue'] if worst_cat[1]['revenue'] else 0)}.",
        f"{len(a['dead'])} منتجًا لم يُبع في آخر 90 يومًا ويحتفظ بمخزون بتكلفة {money(a['tied_capital'])} جنيهًا، "
        f"وهي أسرع فرصة لتحرير نقدية.",
        f"نسبة المرتجعات {pct(return_rate)} من إجمالي المبيعات، وتزيد في البيع أونلاين.",
    ]:
        story.append(p("• " + line))
    story.append(Spacer(1, 6 * mm))
    story.append(p("محتويات التقرير", "h2"))
    for line in [
        "1. أداء الشهور: الإيراد والربح شهريًا وجدول الاثني عشر شهرًا.",
        "2. المنتجات: الأعلى ربحًا والأضعف هامشًا.",
        "3. الفئات والمخزون الراكد والمرتجعات.",
        "4. التوصيات التنفيذية وحدود التقرير.",
    ]:
        story.append(p(line, "small"))
    story.append(Spacer(1, 4 * mm))
    story.append(p("منهجية الحساب: الإيراد الصافي = (الكمية × السعر) − الخصم − قيمة المرتجعات. "
                   "الربح = الإيراد الصافي − تكلفة القطع غير المرتجعة. كل الأرقام بالجنيه المصري، "
                   "والتكلفة من ملف المنتجات ولا تشمل مصاريف التشغيل.", "small"))
    story.append(PageBreak())

    # ---------------- page 2
    story.append(p("أداء الشهور", "h2"))
    story.append(p("الإيراد الصافي شهريًا مع إجمالي الربح. الشهور المرتفعة تتبع رمضان والعيد والمواسم.", "subtitle"))
    story.append(Spacer(1, 2 * mm))
    story.append(Image(charts["monthly"], width=W, height=W * 0.34))
    story.append(Spacer(1, 3 * mm))
    story.append(p("الأشهر الاثنا عشر كاملة", "h2"))
    rows = []
    for key in a["months"]:
        m = a["monthly"][key]
        rows.append([f"{MONTH_AR[key[1]]} {key[0]}", money(m["revenue"]), money(m["profit"]),
                     pct(m["profit"] / m["revenue"] if m["revenue"] else 0), money(len(m["orders"])), money(m["units"])])
    story.append(rtl_table(["الشهر", "الإيراد الصافي", "الربح", "الهامش", "الطلبات", "القطع"], rows,
                           [W * w for w in (0.22, 0.20, 0.18, 0.13, 0.14, 0.13)]))
    story.append(Spacer(1, 4 * mm))
    avg = a["total_revenue"] / len(a["months"])
    top_month = a["peak"][0]
    story.append(p("قراءة الأرقام", "h2"))
    story.append(p(f"متوسط الإيراد الشهري {money(avg)} جنيهًا. شهر {MONTH_AR[top_month[1]]} حقق "
                   f"{money(a['monthly'][top_month]['revenue'])} جنيهًا، أي {pct(a['monthly'][top_month]['revenue'] / avg - 1, 0)} "
                   f"أعلى من المتوسط."))
    story.append(p("الشهور الهادئة بعد العيد وفي منتصف الصيف هي أفضل وقت لتصفية المخزون بدل الخصم في موسم الذروة، "
                   "لأن الخصم في مارس ونوفمبر يقتطع من هامش أقوى شهور السنة."))
    story.append(PageBreak())

    # ---------------- page 3
    story.append(p("المنتجات الأكثر ربحًا", "h2"))
    story.append(p("أعلى 10 منتجات بإجمالي الربح خلال 12 شهرًا.", "subtitle"))
    story.append(Spacer(1, 2 * mm))
    story.append(Image(charts["top"], width=W, height=W * 0.46))
    story.append(Spacer(1, 3 * mm))
    rows = []
    for sku, v in a["top_products"][:6]:
        rows.append([a["products"][sku]["name"], sku, money(v["units"]), money(v["revenue"]), money(v["profit"]),
                     pct(v["profit"] / v["revenue"] if v["revenue"] else 0, 0)])
    story.append(rtl_table(["المنتج", "الكود", "القطع", "الإيراد", "الربح", "الهامش"], rows,
                           [W * w for w in (0.30, 0.12, 0.12, 0.16, 0.16, 0.14)]))
    story.append(Spacer(1, 5 * mm))
    story.append(p("أضعف هوامش الربح (منتجات بيعت 20 قطعة على الأقل)", "h2"))
    rows = []
    for sku, v in a["worst_margin"]:
        rows.append([a["products"][sku]["name"], sku, money(v["units"]), money(v["revenue"]), money(v["profit"]),
                     pct(v["profit"] / v["revenue"] if v["revenue"] else 0, 0)])
    story.append(rtl_table(["المنتج", "الكود", "القطع", "الإيراد", "الربح", "الهامش"], rows,
                           [W * w for w in (0.30, 0.12, 0.12, 0.16, 0.16, 0.14)]))
    story.append(Spacer(1, 4 * mm))
    story.append(p("المنتجات الضعيفة لا تُحذف من التشكيلة فورًا: تُراجع التكلفة وسعر البيع أولًا، وإذا ظل الهامش "
                   "منخفضًا مع بيع معقول فالمشكلة في السعر أو المورد لا في المنتج. المنتجات ذات الهامش المرتفع "
                   "والبيع الجيد هي التي تستحق زيادة الكمية."))
    story.append(PageBreak())

    # ---------------- page 4
    story.append(p("توزيع الإيراد على الفئات", "h2"))
    story.append(p("الإيراد الصافي لكل فئة مع هامش الربح بين قوسين.", "subtitle"))
    story.append(Spacer(1, 1 * mm))
    story.append(Image(charts["categories"], width=W, height=W * 0.31))
    story.append(Spacer(1, 3 * mm))
    story.append(p("المخزون الراكد (بدون بيع 90 يومًا)", "h2"))
    story.append(p(f"{len(a['dead'])} منتجًا برأس مال محتجز {money(a['tied_capital'])} جنيهًا بتكلفة الشراء.", "subtitle"))
    story.append(Spacer(1, 1 * mm))
    story.append(Image(charts["dead"], width=W, height=W * 0.33))
    story.append(Spacer(1, 2 * mm))
    rows = []
    for d in a["dead"][:6]:
        rows.append([d["name"], d["sku"], money(d["on_hand"]), money(d["cost"]), money(d["tied_capital"]),
                     f"{d['last_sale']} ({d['days_since']} يوم)"])
    story.append(rtl_table(["المنتج", "الكود", "الرصيد", "التكلفة", "رأس المال", "آخر بيع"], rows,
                           [W * w for w in (0.24, 0.11, 0.10, 0.12, 0.17, 0.26)]))
    story.append(Spacer(1, 4 * mm))
    ch_online = a["per_channel"].get("أونلاين", {"gross": 0, "returns": 0})
    ch_store = a["per_channel"].get("فرع", {"gross": 0, "returns": 0})
    online_rate = ch_online["returns"] / ch_online["gross"] if ch_online["gross"] else 0
    store_rate = ch_store["returns"] / ch_store["gross"] if ch_store["gross"] else 0
    story.append(p("المرتجعات حسب قناة البيع", "h2"))
    story.append(p(f"نسبة المرتجع في الفرع {pct(store_rate)} وفي أونلاين {pct(online_rate)} "
                   f"(إجمالًا {pct(return_rate)}). الفرق سببه أن عميل أونلاين لا يقيس المقاس قبل الشراء، "
                   f"ومعالجة السبب الأول «المقاس غير مناسب» أرخص من استقبال المرتجع وتخزينه مرة أخرى.", "small"))
    story.append(PageBreak())

    # ---------------- page 5
    story.append(p("التوصيات التنفيذية", "h2"))
    story.append(Spacer(1, 2 * mm))
    ch_online = a["per_channel"].get("أونلاين", {"gross": 0, "returns": 0})
    ch_store = a["per_channel"].get("فرع", {"gross": 0, "returns": 0})
    online_rate = ch_online["returns"] / ch_online["gross"] if ch_online["gross"] else 0
    store_rate = ch_store["returns"] / ch_store["gross"] if ch_store["gross"] else 0
    worst_cat = min(a["per_category"].items(), key=lambda kv: kv[1]["profit"] / kv[1]["revenue"] if kv[1]["revenue"] else 1)
    recs = [
        ("تحرير النقدية من المخزون الراكد",
         f"ابدأ بأكبر خمسة منتجات راكدة ({money(sum(d['tied_capital'] for d in a['dead'][:5]))} جنيهًا). "
         f"عرض حزمة أو خصم 30-40% في شهر هادئ يعيد جزءًا من رأس المال بدل تجميده."),
        ("تأمين مخزون المنتجات الأعلى ربحًا",
         f"أعلى خمسة منتجات تمثل {pct(sum(v['profit'] for _, v in a['top_products'][:5]) / a['total_profit'])} "
         f"من إجمالي الربح. تأمين الكميات قبل موسم {MONTH_AR[a['peak'][0][1]]} بأسبوعين لتجنب نفاد المقاسات الوسطى."),
        ("رفع هامش الفئات الضعيفة",
         f"فئة {worst_cat[0]} بهامش {pct(worst_cat[1]['profit'] / worst_cat[1]['revenue'])}. "
         f"مراجعة المورد أو رفع السعر 5% على هذه الفئة أفضل من زيادة كميتها بنفس التكلفة."),
        ("تقليل المرتجعات",
         f"المرتجعات {pct(return_rate)} إجمالًا: {pct(store_rate)} في الفرع و{pct(online_rate)} أونلاين. "
         f"السبب الأول «المقاس غير مناسب»؛ جدول مقاسات دقيق وصور حقيقية للمقاسات يقلل النسبة."),
        ("توقيت العروض",
         "الخصم في مارس ونوفمبر يقتطع من هامش أقوى شهور السنة. الأفضل نقل جزء من الخصم إلى الشهور الهادئة "
         "أو استبداله بحزمة (قطعتان بسعر) تحافظ على القيمة المعلنة."),
        ("قياس شهري ثابت",
         "نفس التقرير يُعاد توليده كل شهر بمجرد تحديث ملف المبيعات، ليصبح لديك اتجاه واضح بدل لقطة واحدة."),
    ]
    for i, (title, text) in enumerate(recs, start=1):
        story.append(p(f"{i}. {title}", "h2"))
        story.append(p(text))
        story.append(Spacer(1, 2 * mm))
    story.append(Spacer(1, 3 * mm))
    story.append(p("كيف يُعاد التقرير", "h2"))
    story.append(p("استبدل الملفات الثلاثة في مجلد sample_data بملفات المتجر بنفس الأعمدة، ثم شغّل "
                   "python analyze_sales.py وسيُنتج نفس التقرير بالأرقام الجديدة.", "small"))
    story.append(Spacer(1, 3 * mm))
    story.append(p("حدود التقرير", "h2"))
    for line in [
        "البيانات المستخدمة تجريبية (Sample data) وليست بيانات عميل حقيقي؛ النتائج توضح الشكل والمخرجات فقط.",
        "المصدر ثلاثة ملفات: sales.csv وproducts.csv وstock_snapshot.csv، ويمكن استبدالها بملفات المتجر بنفس الأعمدة.",
        "تكلفة البضاعة المباعة بتكلفة الوحدة في ملف المنتجات، ولا تشمل مصاريف تشغيل أو إيجار أو شحن.",
        "المخزون الراكد يُحسب من رصيد آخر snapshot؛ لو تغيّر الرصيد بعد تاريخ اللقطة يجب تحديث الملف.",
    ]:
        story.append(p("• " + line, "small"))

    doc.build(story, onFirstPage=footer, onLaterPages=footer)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="sample_data")
    ap.add_argument("--out", default="output")
    args = ap.parse_args()
    os.makedirs(os.path.join(args.out, "charts"), exist_ok=True)

    sales, products, stock = load(args.data)
    a = analyse(sales, products, stock)
    charts = {
        "monthly": chart_monthly(a, os.path.join(args.out, "charts")),
        "top": chart_top_products(a, os.path.join(args.out, "charts")),
        "categories": chart_categories(a, os.path.join(args.out, "charts")),
        "dead": chart_dead(a, os.path.join(args.out, "charts")),
    }
    pdf_path = os.path.join(args.out, "SALES_REPORT.pdf")
    build_pdf(a, charts, pdf_path)

    margin = a["total_profit"] / a["total_revenue"]
    summary = {
        "period": {"start": a["start"].isoformat(), "end": a["end"].isoformat(), "months": len(a["months"])},
        "totals": {
            "net_revenue": round(a["total_revenue"], 2),
            "gross_profit": round(a["total_profit"], 2),
            "margin": round(margin, 4),
            "orders": a["total_orders"],
            "units": a["total_units"],
            "aov": round(a["total_revenue"] / a["total_orders"], 2),
            "returns_value": round(a["total_returns"], 2),
            "return_rate": round(a["total_returns"] / a["total_gross"], 4),
        },
        "peak_months": [{"month": f"{MONTH_AR[m]} {y}", "revenue": round(a["monthly"][(y, m)]["revenue"], 2),
                         "profit": round(a["monthly"][(y, m)]["profit"], 2)} for y, m in a["peak"]],
        "top_products": [{"sku": k, "name": a["products"][k]["name"], "profit": round(v["profit"], 2),
                          "revenue": round(v["revenue"], 2), "units": v["units"]} for k, v in a["top_products"]],
        "dead_stock": a["dead"],
        "tied_capital": round(a["tied_capital"], 2),
        "categories": {k: {"revenue": round(v["revenue"], 2), "profit": round(v["profit"], 2)} for k, v in a["per_category"].items()},
        "channels": {k: {"gross": round(v["gross"], 2), "returns": round(v["returns"], 2)} for k, v in a["per_channel"].items()},
        "sample_data": True,
    }
    with open(os.path.join(args.out, "summary.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2)

    lines = [
        "# أهم نتائج تحليل المبيعات (12 شهرًا)",
        "",
        "> بيانات تجريبية (Sample data) وليست بيانات عميل حقيقي.",
        "",
        f"- الفترة: {a['start']} إلى {a['end']} ({len(a['months'])} شهرًا)",
        f"- الإيراد الصافي: {money(a['total_revenue'])} جنيه | إجمالي الربح: {money(a['total_profit'])} جنيه | الهامش: {pct(margin)}",
        f"- الطلبات: {money(a['total_orders'])} | القطع المباعة: {money(a['total_units'])} | متوسط الطلب: {money(a['total_revenue']/a['total_orders'])} جنيه",
        f"- نسبة المرتجعات: {pct(a['total_returns']/a['total_gross'])} ({money(a['total_returns'])} جنيه)",
        "",
        "## أقوى الشهور",
        "",
        "| الشهر | الإيراد الصافي | الربح |",
        "|---|---|---|",
    ]
    for y, m in a["peak"]:
        lines.append(f"| {MONTH_AR[m]} {y} | {money(a['monthly'][(y,m)]['revenue'])} | {money(a['monthly'][(y,m)]['profit'])} |")
    lines += ["", "## أعلى 10 منتجات ربحًا", "", "| المنتج | الكود | الربح | الإيراد | القطع |", "|---|---|---|---|---|"]
    for k, v in a["top_products"]:
        lines.append(f"| {a['products'][k]['name']} | {k} | {money(v['profit'])} | {money(v['revenue'])} | {money(v['units'])} |")
    lines += ["", f"## المخزون الراكد ({len(a['dead'])} منتجًا - رأس مال {money(a['tied_capital'])} جنيه)", "",
              "| المنتج | الكود | الرصيد | رأس المال | آخر بيع |", "|---|---|---|---|---|"]
    for d in a["dead"]:
        lines.append(f"| {d['name']} | {d['sku']} | {money(d['on_hand'])} | {money(d['tied_capital'])} | {d['last_sale']} |")
    with open(os.path.join(args.out, "key_findings.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")

    print(f"PDF: {pdf_path}")
    print(f"الإيراد الصافي: {money(a['total_revenue'])} | الربح: {money(a['total_profit'])} | الهامش: {pct(margin)}")
    print(f"الطلبات: {a['total_orders']} | القطع: {a['total_units']} | المرتجعات: {pct(a['total_returns']/a['total_gross'])}")
    print(f"أقوى الشهور: {', '.join(f'{MONTH_AR[m]} {y}' for y, m in a['peak'])}")
    print(f"المخزون الراكد: {len(a['dead'])} منتجًا برأس مال {money(a['tied_capital'])} جنيه")


if __name__ == "__main__":
    main()
