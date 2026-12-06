#!/usr/bin/env python3
"""Customer data cleaner: merge -> normalise -> de-duplicate -> split -> one Excel file.

Input : a folder of .xlsx / .csv files with customer records (Arabic or English headers)
Output: output/customers_clean.xlsx with four sheets
          ملخص            summary of what happened
          البيانات النظيفة  complete, de-duplicated, ready for email
          سجلات ناقصة      incomplete/invalid records + the exact fields that are wrong
          مكررات محذوفة    duplicates removed, kept for review
        output/summary.json and output/summary.html (instant preview)

Usage:
  python clean_customers.py --input sample_input --output output
"""
import argparse
import csv
import json
import os
import re
import sys
import time
from datetime import datetime
from collections import OrderedDict

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.properties import PageSetupProperties

AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
MOBILE_PREFIXES = ("010", "011", "012", "015")
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")

FIELD_ALIASES = {
    "name": ["name", "full name", "customer name", "اسم العميل", "الاسم", "اسم", "اسم بالكامل", "الاسم بالكامل"],
    "phone": ["phone", "mobile", "phone number", "mobile number", "رقم الموبايل", "الموبايل", "موبايل",
              "رقم الهاتف", "الهاتف", "تليفون", "رقم التليفون", "الموبايل / الواتساب"],
    "city": ["city", "governorate", "town", "المدينة", "المحافظه", "المحافظة", "البلد", "المدينه"],
    "email": ["email", "e-mail", "mail", "البريد الإلكتروني", "البريد الالكتروني", "الايميل", "الايميل",
              "البريد", "ايميل"],
}


def norm_text(value):
    """Normalise Arabic/Latin text for matching (not for display)."""
    if value is None:
        return ""
    s = str(value).translate(AR_DIGITS)
    s = s.replace("\u0640", "")                       # tatweel
    s = re.sub(r"[\u064B-\u0652]", "", s)             # Arabic diacritics
    for a, b in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ٱ", "ا"), ("ة", "ه"), ("ى", "ي")):
        s = s.replace(a, b)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def clean_display(value):
    """Trim and collapse spaces but keep the original wording for display."""
    if value is None:
        return ""
    s = str(value).translate(AR_DIGITS)
    return re.sub(r"\s+", " ", s).strip()


def norm_phone(raw):
    """Return (local11, None) for a valid Egyptian mobile, else (None, reason)."""
    if raw is None or str(raw).strip() == "":
        return None, "رقم الموبايل فارغ"
    digits = re.sub(r"\D", "", str(raw).translate(AR_DIGITS))
    if not digits:
        return None, "رقم الموبايل لا يحتوي أرقام"
    d = digits
    if d.startswith("00"):
        d = d[2:]
    if d.startswith("20") and len(d) >= 12:
        d = "0" + d[2:]
    if len(d) == 10 and d.startswith("1"):
        d = "0" + d
    if len(d) != 11:
        return None, f"طول الرقم غير صحيح ({len(d)} رقم بدل 11)"
    if d[:3] not in MOBILE_PREFIXES:
        return None, f"كود غير صحيح ({d[:3]}) - المسموح 010/011/012/015"
    return d, None


def e164(local11):
    return "+20" + local11[1:]


def load_city_table(path):
    table = {}
    canonical = []
    with open(path, encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            canon = row["canonical_ar"].strip()
            canonical.append((canon, row.get("canonical_en", "").strip()))
            names = [row["canonical_ar"], row.get("canonical_en", "")]
            names += row.get("aliases_ar", "").split("|")
            names += row.get("aliases_en", "").split("|")
            for name in names:
                key = norm_text(name).replace(" ", "").lower()
                if key:
                    table[key] = canon
    return table, canonical


def read_table(path):
    """Read .xlsx or .csv into (headers, rows)."""
    ext = os.path.splitext(path)[1].lower()
    if ext in (".xlsx", ".xlsm"):
        wb = load_workbook(path, read_only=True, data_only=True)
        ws = wb[wb.sheetnames[0]]
        rows = list(ws.iter_rows(values_only=True))
        wb.close()
        if not rows:
            return [], []
        headers = [str(h).strip() if h is not None else "" for h in rows[0]]
        return headers, [(i, r) for i, r in enumerate(rows[1:], start=2)
                         if any(c not in (None, "") for c in r)]
    with open(path, encoding="utf-8-sig", newline="") as fh:
        sample = fh.read(4096)
        fh.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        except csv.Error:
            dialect = csv.excel
        reader = csv.reader(fh, dialect)
        rows = [r for r in reader if any(c.strip() for c in r)]
    if not rows:
        return [], []
    return [h.strip() for h in rows[0]], [(i, r) for i, r in enumerate(rows[1:], start=2)]


def map_columns(headers):
    """Map each header to a known field, using the alias table."""
    mapping = {}
    for idx, header in enumerate(headers):
        key = norm_text(header).lower()
        for field, aliases in FIELD_ALIASES.items():
            if field in mapping.values():
                continue
            if key in [norm_text(a).lower() for a in aliases]:
                mapping[idx] = field
                break
    return mapping


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="sample_input", help="folder with .xlsx/.csv files")
    ap.add_argument("--output", default="output", help="output folder")
    ap.add_argument("--cities", default="cities_egypt.csv", help="city normalisation table")
    args = ap.parse_args()

    t0 = time.time()
    os.makedirs(args.output, exist_ok=True)
    city_table, canonical_cities = load_city_table(args.cities)

    files = sorted(
        f for f in os.listdir(args.input)
        if os.path.splitext(f)[1].lower() in (".xlsx", ".xlsm", ".csv")
        and not f.startswith("~$")
    )
    if not files:
        sys.exit(f"لا توجد ملفات xlsx أو csv في المجلد: {args.input}")

    print(f"الملفات المكتشفة: {len(files)}")
    all_rows = []
    per_file = {}
    for fname in files:
        headers, rows = read_table(os.path.join(args.input, fname))
        mapping = map_columns(headers)
        missing = [f for f in FIELD_ALIASES if f not in mapping.values()]
        print(f"  {fname}: {len(rows)} صف - الأعمدة المطابقة: {sorted(mapping.values())}"
              + (f" - أعمدة غير موجودة: {missing}" if missing else ""))
        per_file[fname] = {"rows": len(rows), "columns": sorted(mapping.values())}
        for rownum, r in rows:
            rec = {field: "" for field in FIELD_ALIASES}
            for idx, field in mapping.items():
                if idx < len(r):
                    rec[field] = "" if r[idx] is None else str(r[idx])
            rec["_file"] = fname
            rec["_row"] = rownum
            all_rows.append(rec)

    total = len(all_rows)
    print(f"إجمالي الصفوف المقروءة: {total}")

    clean, incomplete, duplicates = [], [], []
    seen = {}
    for row in all_rows:
        name = clean_display(row["name"])
        phone_raw = clean_display(row["phone"])
        city_raw = clean_display(row["city"])
        email_raw = clean_display(row["email"]).lower()   # spaces inside an address make it invalid, not fixed

        phone, phone_error = norm_phone(row["phone"])
        city = city_table.get(norm_text(city_raw).replace(" ", "").lower()) if city_raw else None
        email_ok = bool(EMAIL_RE.match(email_raw)) if email_raw else False

        problems = []
        if not name:
            problems.append("الاسم")
        if phone_error:
            problems.append("الموبايل" if "فارغ" in phone_error else "الموبايل")
        if not city_raw:
            problems.append("المدينة")
        elif not city:
            problems.append("المدينة")
        if not email_raw:
            problems.append("الإيميل")
        elif not email_ok:
            problems.append("الإيميل")

        record = OrderedDict()
        record["الاسم"] = name
        record["الموبايل"] = phone or ""
        record["الموبايل الأصلي"] = phone_raw
        record["المدينة"] = city or ""
        record["المدينة الأصلية"] = city_raw
        record["الإيميل"] = email_raw
        record["الملف المصدر"] = row["_file"]
        record["رقم الصف في الملف"] = row["_row"]

        # identity key: normalised mobile, else name + city
        # A record is only de-duplicated when we can identify the person reliably:
        # by normalised mobile, or - if the mobile is missing - by name + city + email together.
        if phone:
            key = phone
        elif name and email_ok:
            key = "n:" + norm_text(name).replace(" ", "") + "|" + (city or norm_text(city_raw)) + "|" + email_raw
        else:
            key = None          # not enough to identify the person: never drop it
        if key and key in seen:
            dup = OrderedDict(record)
            dup["سبب الحذف"] = "نفس الموبايل مكرر" if phone else "نفس الاسم والمدينة"
            dup["السجل المحتفظ به"] = seen[key]
            duplicates.append(dup)
            continue
        if key:
            seen[key] = f"{row['_file']} / {name}"

        if problems:
            inc = OrderedDict(record)
            inc["الحقول الناقصة أو غير الصحيحة"] = "، ".join(dict.fromkeys(problems))
            inc["تفاصيل"] = "؛ ".join(filter(None, [phone_error,
                                                     "المدينة غير موجودة في جدول المدن" if city_raw and not city else "",
                                                     "صيغة الإيميل غير صحيحة" if email_raw and not email_ok else ""]))
            incomplete.append(inc)
        else:
            out = OrderedDict()
            out["الاسم"] = name
            out["الموبايل"] = phone
            out["الموبايل بالصيغة الدولية"] = e164(phone)
            out["المدينة"] = city
            out["الإيميل"] = email_raw
            out["الملف المصدر"] = row["_file"]
            out["رقم الصف في الملف"] = row["_row"]
            clean.append(out)

    print(f"بعد التنظيف: نظيف {len(clean)} | ناقص {len(incomplete)} | مكرر {len(duplicates)}")

    # ---------- Excel ----------
    wb = Workbook()
    ws = wb.active
    ws.title = "ملخص"
    header_fill = PatternFill("solid", fgColor="1F4E79")
    header_font = Font(bold=True, color="FFFFFF", size=11)
    thin = Side(style="thin", color="D9D9D9")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    ws.sheet_view.rightToLeft = True
    ws["A1"] = "تقرير تنظيف بيانات العملاء"
    ws["A1"].font = Font(bold=True, size=16, color="1F4E79")
    ws["A2"] = f"تاريخ التشغيل: {datetime.now().strftime('%Y-%m-%d %H:%M')}"
    ws["A3"] = "بيانات تجريبية (Sample data) - ليست بيانات عميل حقيقية" 
    ws["A3"].font = Font(bold=True, color="C00000")

    summary_rows = [
        ("إجمالي الصفوف المقروءة", total),
        ("الملفات المدمجة", len(files)),
        ("سجلات جاهزة للإرسال (نظيفة)", len(clean)),
        ("سجلات ناقصة تحتاج مراجعة", len(incomplete)),
        ("مكررات محذوفة (محفوظة للمراجعة)", len(duplicates)),
        ("نسبة التكرار", f"{len(duplicates) / total:.1%}" if total else "0%"),
        ("نسبة السجلات الناقصة", f"{len(incomplete) / total:.1%}" if total else "0%"),
    ]
    r = 5
    for label, value in summary_rows:
        ws.cell(row=r, column=1, value=label).font = Font(bold=True)
        ws.cell(row=r, column=2, value=value)
        r += 1
    r += 1
    ws.cell(row=r, column=1, value="الملفات المصدر").font = Font(bold=True, size=12)
    r += 1
    for fname in files:
        ws.cell(row=r, column=1, value=fname)
        ws.cell(row=r, column=2, value=per_file[fname]["rows"])
        r += 1
    r += 1
    ws.cell(row=r, column=1, value="قواعد التنظيف المطبقة").font = Font(bold=True, size=12)
    rules = [
        "توحيد الموبايل: إزالة المسافات والشرطات والأرقام العربية، وقبول ‎+20 / 0020 / 20 / 0، ثم التحقق من 11 رقم وكود 010/011/012/015.",
        "توحيد المدينة من جدول مدن معتمد (cities_egypt.csv) يشمل الأسماء العربية والإنجليزية والأخطاء الشائعة.",
        "التحقق من صيغة الإيميل وحذف المسافات وتحويله لحروف صغيرة.",
        "حذف التكرار على أساس رقم الموبايل الموحّد، وإذا لم يوجد موبايل على أساس الاسم + المدينة.",
        "السجلات الناقصة لم تُحذف: موضوعة في ورقة منفصلة مع اسم الحقل الناقص.",
        "السجلات المكررة لم تُحذف نهائيًا: موضوعة في ورقة منفصلة للمراجعة.",
    ]
    for rule in rules:
        r += 1
        cell = ws.cell(row=r, column=1, value="• " + rule)
        cell.alignment = Alignment(wrap_text=True, vertical="top")
        ws.row_dimensions[r].height = 32
    ws.column_dimensions["A"].width = 52
    ws.column_dimensions["B"].width = 18
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0

    def write_sheet(title, records, widths):
        sheet = wb.create_sheet(title)
        sheet.sheet_view.rightToLeft = True
        if not records:
            sheet["A1"] = "لا توجد سجلات"
            return
        headers = list(records[0].keys())
        for c, h in enumerate(headers, start=1):
            cell = sheet.cell(row=1, column=c, value=h)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = border
        for r_i, rec in enumerate(records, start=2):
            for c_i, h in enumerate(headers, start=1):
                cell = sheet.cell(row=r_i, column=c_i, value=rec.get(h, ""))
                cell.border = border
                cell.alignment = Alignment(horizontal="right", vertical="center")
        for i, w in enumerate(widths, start=1):
            sheet.column_dimensions[get_column_letter(i)].width = w
        sheet.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
        sheet.page_setup.fitToWidth = 1
        sheet.page_setup.fitToHeight = 0
        sheet.page_setup.orientation = "landscape"
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{len(records) + 1}"

    write_sheet("البيانات النظيفة", clean, [24, 16, 25, 16, 32, 22, 14])
    write_sheet("سجلات ناقصة", incomplete, [22, 14, 20, 14, 18, 26, 20, 14, 26, 40, 34])
    write_sheet("مكررات محذوفة", duplicates, [22, 14, 20, 14, 18, 26, 20, 14, 22, 30, 26])

    xlsx_path = os.path.join(args.output, "customers_clean.xlsx")
    wb.save(xlsx_path)
    print(f"تم إنشاء الملف: {xlsx_path}")

    summary = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "files": per_file,
        "totals": {"rows_read": total, "clean": len(clean), "incomplete": len(incomplete), "duplicates": len(duplicates)},
        "sample_data": True,
        "seconds": round(time.time() - t0, 2),
    }
    with open(os.path.join(args.output, "summary.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2)

    # instant HTML preview
    def table(records, limit=8):
        if not records:
            return "<p>لا توجد سجلات</p>"
        heads = list(records[0].keys())
        ltr = {"الموبايل", "الموبايل بالصيغة الدولية", "الموبايل الأصلي", "الإيميل"}
        html = "<table><tr>" + "".join(f"<th>{h}</th>" for h in heads) + "</tr>"
        for rec in records[:limit]:
            cells = []
            for h in heads:
                attr = ' dir="ltr" style="text-align:left"' if h in ltr else ""
                cells.append(f"<td{attr}>{rec.get(h, '')}</td>")
            html += "<tr>" + "".join(cells) + "</tr>"
        return html + "</table>"

    html = f"""<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">
<title>نتيجة تنظيف بيانات العملاء</title>
<style>
body{{font-family:"Noto Naskh Arabic",Tahoma,Arial,sans-serif;background:#f4f6f9;margin:0;padding:24px;color:#1b2430}}
.wrap{{max-width:1100px;margin:auto}}
h1{{color:#1f4e79;margin:0 0 4px}}
.badge{{display:inline-block;background:#ffe6e6;color:#c00;padding:4px 10px;border-radius:6px;font-weight:700;margin-bottom:18px}}
.cards{{display:flex;gap:14px;flex-wrap:wrap;margin-bottom:22px}}
.card{{background:#fff;border-radius:10px;padding:16px 20px;flex:1 1 180px;box-shadow:0 1px 3px rgba(0,0,0,.08)}}
.card b{{display:block;font-size:28px;color:#1f4e79}}
.card span{{color:#5b6b7f}}
h2{{font-size:18px;margin:26px 0 10px;color:#1f4e79}}
table{{width:100%;border-collapse:collapse;background:#fff;font-size:13px;box-shadow:0 1px 3px rgba(0,0,0,.08)}}
th{{background:#1f4e79;color:#fff;padding:8px;text-align:right}}
td{{padding:7px 8px;border-bottom:1px solid #eef1f5;text-align:right}}
tr:nth-child(even) td{{background:#fafbfc}}
.note{{color:#5b6b7f;font-size:13px;margin-top:8px}}
</style></head><body><div class="wrap">
<h1>نتيجة تنظيف بيانات العملاء</h1>
<div class="badge">بيانات تجريبية (Sample data) - ليست بيانات عميل حقيقية</div>
<div class="cards">
  <div class="card"><b>{total}</b><span>صف تم قراءته</span></div>
  <div class="card"><b>{len(clean)}</b><span>سجل جاهز للإرسال</span></div>
  <div class="card"><b>{len(incomplete)}</b><span>سجل ناقص يحتاج مراجعة</span></div>
  <div class="card"><b>{len(duplicates)}</b><span>مكرر محذوف ومحفوظ</span></div>
</div>
<p class="note">الملف الكامل: <b>customers_clean.xlsx</b> - أربع أوراق: ملخص، البيانات النظيفة، سجلات ناقصة، مكررات محذوفة. زمن التشغيل {summary['seconds']} ثانية.</p>
<h2>عينة من البيانات النظيفة</h2>{table(clean)}
<h2>عينة من السجلات الناقصة</h2>{table(incomplete, 5)}
<h2>عينة من المكررات المحذوفة</h2>{table(duplicates, 5)}
</div></body></html>"""
    with open(os.path.join(args.output, "summary.html"), "w", encoding="utf-8") as fh:
        fh.write(html)

    print(f"تم إنشاء المعاينة: {os.path.join(args.output, 'summary.html')}")
    print(f"الزمن: {summary['seconds']} ثانية")


if __name__ == "__main__":
    main()
