#!/usr/bin/env python3
"""Independent checks on clean_customers.py output.

Two oracles:
  1. an independent re-implementation of the rules, applied to the raw input files
  2. the generator's truth file (known duplicates and known defects)

Run:  python verify_demo3.py
"""
import csv
import os
import re
import sys
from collections import Counter, defaultdict

from openpyxl import load_workbook

AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
PHONE_RE = re.compile(r"^01[0125]\d{8}$")
failures = []


def check(ok, message):
    print(("PASS  " if ok else "FAIL  ") + message)
    if not ok:
        failures.append(message)


def sheet_records(path, title):
    wb = load_workbook(path, read_only=True, data_only=True)
    ws = wb[title]
    rows = list(ws.iter_rows(values_only=True))
    wb.close()
    heads = [str(h) for h in rows[0]]
    return [dict(zip(heads, r)) for r in rows[1:] if any(c not in (None, "") for c in r)]


def norm_text(v):
    s = str(v or "").translate(AR_DIGITS).replace("\u0640", "")
    s = re.sub(r"[\u064B-\u0652]", "", s)
    for a, b in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ٱ", "ا"), ("ة", "ه"), ("ى", "ي")):
        s = s.replace(a, b)
    return re.sub(r"\s+", " ", s).strip()


def valid_phone(raw):
    d = re.sub(r"\D", "", str(raw or "").translate(AR_DIGITS))
    if not d:
        return None
    if d.startswith("00"):
        d = d[2:]
    if d.startswith("20") and len(d) >= 12:
        d = "0" + d[2:]
    if len(d) == 10 and d.startswith("1"):
        d = "0" + d
    return d if len(d) == 11 and d[:3] in ("010", "011", "012", "015") else None


def read_inputs(folder):
    rows = []
    for fname in sorted(f for f in os.listdir(folder) if os.path.splitext(f)[1].lower() in (".xlsx", ".csv")):
        path = os.path.join(folder, fname)
        if fname.endswith(".csv"):
            with open(path, encoding="utf-8-sig", newline="") as fh:
                data = list(csv.reader(fh))
        else:
            wb = load_workbook(path, read_only=True, data_only=True)
            data = [list(r) for r in wb[wb.sheetnames[0]].iter_rows(values_only=True)]
            wb.close()
        heads = [str(h).strip() for h in data[0]]
        for i, r in enumerate(data[1:], start=2):
            if not any(str(c or "").strip() for c in r):
                continue
            rec = dict(zip(heads, ["" if c is None else str(c) for c in r]))
            rows.append({"file": fname, "row": i,
                         "name": rec.get("اسم العميل", ""), "phone": rec.get("رقم الموبايل", ""),
                         "city": rec.get("المدينة", ""), "email": rec.get("البريد الإلكتروني", "")})
    return rows


def main():
    clean = sheet_records("output/customers_clean.xlsx", "البيانات النظيفة")
    incomplete = sheet_records("output/customers_clean.xlsx", "سجلات ناقصة")
    duplicates = sheet_records("output/customers_clean.xlsx", "مكررات محذوفة")

    city_table = {}
    for row in csv.DictReader(open("cities_egypt.csv", encoding="utf-8")):
        for name in [row["canonical_ar"], row["canonical_en"]] + row["aliases_ar"].split("|") + row["aliases_en"].split("|"):
            k = norm_text(name).replace(" ", "").lower()
            if k:
                city_table[k] = row["canonical_ar"]

    # ---------- 1. every input row lands in exactly one sheet ----------
    placement = {}
    for sheet_name, records in (("clean", clean), ("incomplete", incomplete), ("duplicates", duplicates)):
        for r in records:
            key = (r["الملف المصدر"], int(r["رقم الصف في الملف"]))
            if key in placement:
                check(False, f"صف مكرر في الإخراج: {key}")
            placement[key] = sheet_name
    inputs = read_inputs("sample_input")
    missing_rows = [r for r in inputs if (r["file"], r["row"]) not in placement]
    check(len(placement) == len(inputs) and not missing_rows,
          f"كل صف من الملفات (6000) ظهر مرة واحدة بالضبط في الإخراج: إدخال {len(inputs)} / إخراج {len(placement)} / مفقود {len(missing_rows)}")

    # ---------- 2. re-implement the rules and compare sheet by sheet ----------
    expected = {}
    seen = {}
    for r in inputs:
        name = re.sub(r"\s+", " ", r["name"]).strip()
        phone = valid_phone(r["phone"])
        email = r["email"].strip().lower()
        city = city_table.get(norm_text(r["city"]).replace(" ", "").lower())
        problems = []
        if not name:
            problems.append("الاسم")
        if not phone:
            problems.append("الموبايل")
        if not city:
            problems.append("المدينة")
        if not EMAIL_RE.match(email):
            problems.append("الإيميل")
        key = phone or (("n:" + norm_text(name).replace(" ", "") + "|" + (city or norm_text(r["city"])) + "|" + email)
                        if name and EMAIL_RE.match(email) else None)
        if key and key in seen:
            expected[(r["file"], r["row"])] = "duplicates"
        else:
            if key:
                seen[key] = True
            expected[(r["file"], r["row"])] = "incomplete" if problems else "clean"

    mismatches = [(k, expected[k], placement.get(k)) for k in expected if expected[k] != placement.get(k)]
    check(not mismatches, f"قرار كل صف مطابق لإعادة تنفيذ القواعد بشكل مستقل (اختلافات: {len(mismatches)})")
    if mismatches:
        print("   أمثلة:", mismatches[:5])

    # ---------- 3. output contents are genuinely valid ----------
    bad = [r for r in clean if not PHONE_RE.match(str(r["الموبايل"]))]
    check(not bad, f"كل موبايل في ورقة البيانات النظيفة صحيح (أخطاء: {len(bad)})")
    phones = [r["الموبايل"] for r in clean]
    check(len(phones) == len(set(phones)), f"لا يوجد موبايل مكرر في ورقة البيانات النظيفة (تكرار: {len(phones) - len(set(phones))})")
    bad_email = [r for r in clean if not EMAIL_RE.match(str(r["الإيميل"]))]
    check(not bad_email, f"كل إيميل نظيف صحيح الصيغة (أخطاء: {len(bad_email)})")
    bad_city = [r for r in clean if r["المدينة"] not in set(city_table.values())]
    check(not bad_city, f"كل مدينة نظيفة من جدول المدن (غير معروف: {len(bad_city)})")
    no_reason = [r for r in incomplete if not str(r.get("الحقول الناقصة أو غير الصحيحة") or "").strip()]
    check(not no_reason, f"كل سجل ناقص مكتوب فيه الحقل الناقص (بدون سبب: {len(no_reason)})")
    check(all(str(r.get("سبب الحذف") or "").strip() for r in duplicates), "كل مكرر مكتوب سبب حذفه")

    # ---------- 4. truth file ----------
    truth = list(csv.DictReader(open("sample_truth/truth.csv", encoding="utf-8-sig")))
    expected_dups = sum(int(t["copies_in_input"]) - 1 for t in truth)
    check(len(duplicates) == expected_dups, f"عدد المكررات المكتشفة {len(duplicates)} = الحقيقة {expected_dups}")
    clean_phones = set(phones)
    complete = [t for t in truth if not t["defects"]]
    not_clean = [t for t in complete if t["phone"] not in clean_phones]
    check(not not_clean, f"كل عميل مكتمل في الحقيقة موجود في ورقة البيانات النظيفة (مفقود: {len(not_clean)} من {len(complete)})")
    if not_clean:
        print("   أمثلة:", [(t["name"], t["phone"], t["city"], t["email"]) for t in not_clean[:5]])

    # every defective truth person is in the incomplete sheet (match by phone when usable, else by name)
    inc_names = {re.sub(r"\s+", " ", str(r["الاسم"] or "")).strip() for r in incomplete}
    inc_phones = {str(r.get("الموبايل") or "") for r in incomplete} | {str(r.get("الموبايل الأصلي") or "") for r in incomplete}
    defective = [t for t in truth if t["defects"]]
    lost = [t for t in defective if t["phone"] not in inc_phones and t["name"] not in inc_names]
    check(not lost, f"كل عميل ناقص في الحقيقة موجود في ورقة السجلات الناقصة (مفقود: {len(lost)} من {len(defective)})")

    # flagged field names match the real defect
    field_of = {"موبايل فارغ": "الموبايل", "موبايل غير صحيح": "الموبايل", "اسم فارغ": "الاسم",
                "مدينة فارغة": "المدينة", "مدينة غير معروفة": "المدينة", "ايميل فارغ": "الإيميل", "ايميل غير صحيح": "الإيميل"}
    truth_by_phone = {t["phone"]: t for t in truth}
    wrong_label = []
    for r in incomplete:
        t = truth_by_phone.get(str(r.get("الموبايل") or "")) or truth_by_phone.get(str(r.get("الموبايل الأصلي") or ""))
        if not t:
            continue
        for defect in [d for d in t["defects"].split("|") if d]:
            if field_of[defect] not in str(r["الحقول الناقصة أو غير الصحيحة"]):
                wrong_label.append((r.get("رقم الصف في الملف"), defect, r["الحقول الناقصة أو غير الصحيحة"]))
    check(not wrong_label, f"اسم الحقل الموسوم مطابق للعيب الحقيقي (أخطاء: {len(wrong_label)})")

    print()
    print("إحصاء: نظيف", len(clean), "| ناقص", len(incomplete), "| مكرر", len(duplicates))
    dist = Counter(str(r["الحقول الناقصة أو غير الصحيحة"]) for r in incomplete)
    for k, v in dist.most_common():
        print(f"   {k}: {v}")
    print()
    if failures:
        print(f"النتيجة: {len(failures)} اختبار فشل")
        sys.exit(1)
    print("النتيجة: كل الاختبارات نجحت")


if __name__ == "__main__":
    main()
