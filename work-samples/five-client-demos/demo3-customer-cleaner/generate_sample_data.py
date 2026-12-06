#!/usr/bin/env python3
"""Generate SAMPLE customer data for the demo (not real client data).

Creates three messy files (two .xlsx, one .csv) with 6,000 rows in total:
  - Egyptian mobile numbers written in many formats (+20, 0020, 20, 0, spaces, dashes,
    Arabic-Indic digits, some invalid)
  - City names written in Arabic/English variants and misspellings
  - Missing and invalid fields, plus duplicated customers across files

Usage:  python generate_sample_data.py [--rows 6000] [--out sample_input] [--seed 20261206]
"""
import argparse
import csv
import os
import random
from openpyxl import Workbook

FIRST_M = ["أحمد","محمد","محمود","مصطفى","كريم","عمر","يوسف","حسن","حسين","علي","إبراهيم","خالد","طارق","شريف","وليد","سامي","عمرو","عادل","مجدي","رضا","إسلام","أيمن","هاني","نادر","باسم","تامر","زياد","فادي","مينا","بيتر"]
FIRST_M_LAT = ["ahmed","mohamed","mahmoud","mostafa","karim","omar","youssef","hassan","hussein","ali","ibrahim","khaled","tarek","sherif","walid","samy","amr","adel","magdy","reda","islam","ayman","hany","nader","bassem","tamer","ziad","fady","mina","peter"]
FIRST_F = ["مريم","فاطمة","عائشة","هدى","سارة","نورهان","دعاء","إيمان","منى","رانيا","ياسمين","هبة","شيماء","أميرة","سلمى","نادية","بسمة","آية","دينا","مروة","نرمين","سوزان","مارينا","جنة","ملك","رقية","زينب","صفاء","لبنى","غادة"]
FIRST_F_LAT = ["mariam","fatma","aisha","hoda","sara","nourhan","doaa","eman","mona","rania","yasmin","heba","shaimaa","amira","salma","nadia","basma","aya","dina","marwa","nermin","suzan","marina","ganna","malak","rokaya","zeinab","safaa","lobna","ghada"]
FAMILY = ["زبير","عبد الرحمن","السيد","حسنين","الشريف","النجار","الحداد","سليمان","فؤاد","منصور","عبده","الجندي","الشامي","البدري","عوض","صقر","الطحاوي","مرسي","القاضي","العمري","سالم","شعبان","رزق","الديب","حجازي","فهمي","كامل","لطفي","سعيد","غانم"]
FAMILY_LAT = ["zopair","abdelrahman","elsayed","hassanin","elsherif","elnaggar","elhadad","soliman","fouad","mansour","abdo","elgendy","elshamy","elbadry","awad","sakr","eltahawy","morsi","elkady","elomary","salem","shaban","rezq","eldeeb","hegazy","fahmy","kamel","lotfy","saeed","ghanem"]
PROVIDERS = ["gmail.com","yahoo.com","hotmail.com","outlook.com","icloud.com"]

CITY_VARIANTS = [
    ("القاهرة", ["القاهرة","القاهره","Cairo","cairo","CAIRO","القاهرة ","القاهره "]),
    ("الجيزة", ["الجيزة","الجيزه","Giza","giza","الهرم"]),
    ("الإسكندرية", ["الإسكندرية","الاسكندرية","الاسكندريه","اسكندرية","Alexandria","alexandria","ALEX"]),
    ("المنصورة", ["المنصورة","المنصوره","المنصورا","Mansoura","mansoura"]),
    ("طنطا", ["طنطا","طنطه","Tanta","tanta"]),
    ("أسيوط", ["أسيوط","اسيوط","Assiut","assiut","asyut"]),
    ("الإسماعيلية", ["الإسماعيلية","الاسماعيلية","الاسماعيليه","اسماعيلية","Ismailia","ismailia"]),
    ("بورسعيد", ["بورسعيد","بور سعيد","Port Said","port said"]),
    ("السويس", ["السويس","سويس","Suez","suez"]),
    ("الأقصر", ["الأقصر","الاقصر","Luxor","luxor"]),
    ("أسوان", ["أسوان","اسوان","Aswan","aswan"]),
    ("دمياط", ["دمياط","دمياطه","Damietta","damietta"]),
    ("الزقازيق", ["الزقازيق","زقازيق","Zagazig","zagazig"]),
    ("السادس من أكتوبر", ["السادس من أكتوبر","6 اكتوبر","مدينة 6 اكتوبر","6th of October","6 october"]),
    ("الشيخ زايد", ["الشيخ زايد","شيخ زايد","Sheikh Zayed","sheikh zayed"]),
    ("شبرا الخيمة", ["شبرا الخيمة","شبرا الخيمه","Shubra","shubra el kheima"]),
    ("بنها", ["بنها","Banha","banha"]),
    ("دمنهور", ["دمنهور","Damanhour","damanhour"]),
    ("كفر الشيخ", ["كفر الشيخ","كفرالشيخ","Kafr El Sheikh"]),
    ("المنيا", ["المنيا","Minya","minya"]),
    ("سوهاج", ["سوهاج","Sohag","sohag"]),
    ("قنا", ["قنا","Qena","qena"]),
    ("الغردقة", ["الغردقة","الغردقه","Hurghada","hurghada"]),
    ("شرم الشيخ", ["شرم الشيخ","Sharm El Sheikh","sharm el sheikh"]),
    ("العريش", ["العريش","Arish","arish"]),
    ("المحلة الكبرى", ["المحلة الكبرى","المحله الكبرى","Mahalla","el mahalla"]),
    ("العاشر من رمضان", ["العاشر من رمضان","10 رمضان","10th of Ramadan"]),
    ("العبور", ["العبور","Obour","obour"]),
    ("حلوان", ["حلوان","Helwan","helwan"]),
    ("الفيوم", ["الفيوم","Fayoum","faiyum"]),
    ("بني سويف", ["بني سويف","بنى سويف","Beni Suef"]),
    ("مرسى مطروح", ["مرسى مطروح","مرسي مطروح","Marsa Matruh"]),
]
UNKNOWN_CITIES = ["قرية النور","كفر العرب","عزبة الصفيح","الوادي الجديد","مدينة السلام","قرية الأمل","حي الزهور"]
PREFIXES = ["010","011","012","015"]

AR_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


def fmt_phone(local11, rnd):
    """Return one of many written forms of the same Egyptian mobile number."""
    body = local11[1:]           # 10 digits after the leading 0
    intl = "20" + body           # 20 + 10 digits
    style = rnd.randrange(9)
    if style == 0:
        return local11
    if style == 1:
        return "+20" + body
    if style == 2:
        return "0020" + body
    if style == 3:
        return intl
    if style == 4:
        return " ".join([local11[:3], local11[3:7], local11[7:]])
    if style == 5:
        return local11[:3] + "-" + local11[3:7] + "-" + local11[7:]
    if style == 6:
        return "+20 " + body[:3] + " " + body[3:6] + " " + body[6:]
    if style == 7:
        return local11.translate(AR_DIGITS)          # Arabic-Indic digits
    return "  " + local11 + " "


def broken_phone(local11, rnd):
    style = rnd.randrange(4)
    if style == 0:
        return local11[:-1]                            # one digit short
    if style == 1:
        return "022" + local11[3:]                     # landline prefix
    if style == 2:
        return "013" + local11[3:]                     # not a mobile prefix
    return local11 + "9"                               # one digit too long


def make_email(first_lat, fam_lat, rnd):
    style = rnd.randrange(5)
    num = rnd.choice(["", str(rnd.randrange(1, 99)), str(rnd.randrange(1970, 2006))])
    sep = rnd.choice([".", "_", ""])
    local = f"{first_lat}{sep}{fam_lat}{num}"
    return f"{local}@{rnd.choice(PROVIDERS)}"


def broken_email(first_lat, fam_lat, rnd):
    style = rnd.randrange(4)
    if style == 0:
        return f"{first_lat}.{fam_lat}gmail.com"        # missing @
    if style == 1:
        return f"{first_lat}@@{rnd.choice(PROVIDERS)}"  # double @
    if style == 2:
        return f"{first_lat} {fam_lat}@{rnd.choice(PROVIDERS)}"  # space inside
    return f"{first_lat}.{fam_lat}@{rnd.choice(['gmail','yahoo','hotmail'])}"  # no TLD


def build_person(rnd, used_phones):
    female = rnd.random() < 0.5
    if female:
        i = rnd.randrange(len(FIRST_F))
        first, first_lat = FIRST_F[i], FIRST_F_LAT[i]
    else:
        i = rnd.randrange(len(FIRST_M))
        first, first_lat = FIRST_M[i], FIRST_M_LAT[i]
    j = rnd.randrange(len(FAMILY))
    name = f"{first} {FAMILY[j]}"
    if rnd.random() < 0.18:
        name += " " + rnd.choice(FAMILY)
    name = rnd.choice([name, name, name, " " + name, name + "  "])

    while True:
        phone = rnd.choice(PREFIXES) + "".join(str(rnd.randrange(10)) for _ in range(8))
        if phone not in used_phones:
            used_phones.add(phone)
            break

    city, variants = rnd.choice(CITY_VARIANTS)
    city_raw = rnd.choice(variants)
    email = make_email(first_lat, FAMILY_LAT[j], rnd)
    return {"name": name, "phone": phone, "city": city, "city_raw": city_raw, "email": email}


def clean_display_name(value):
    import re as _re
    return _re.sub(r"\s+", " ", str(value)).strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", type=int, default=6000)
    ap.add_argument("--out", default="sample_input")
    ap.add_argument("--seed", type=int, default=20261206)
    args = ap.parse_args()
    rnd = random.Random(args.seed)
    os.makedirs(args.out, exist_ok=True)

    total = args.rows
    dup_count = int(total * 0.10)          # 10% duplicates across files
    unique = total - dup_count

    used = set()
    persons = []
    for _ in range(unique):
        p = build_person(rnd, used)
        p["phone_raw"] = fmt_phone(p["phone"], rnd)
        persons.append(p)

    # Introduce defects in unique records (missing / invalid fields).
    # Each person gets at most one defect type so the truth file stays unambiguous.
    n = len(persons)
    for p in persons:
        p["defects"] = []
    free = list(range(n))
    rnd.shuffle(free)

    def take(share):
        k = int(n * share)
        chosen = free[:k]
        del free[:k]
        return chosen

    for idx in take(0.025):
        persons[idx]["phone_raw"] = ""
        persons[idx]["defects"].append("موبايل فارغ")
    for idx in take(0.017):
        persons[idx]["phone_raw"] = broken_phone(persons[idx]["phone"], rnd)
        persons[idx]["defects"].append("موبايل غير صحيح")
    for idx in take(0.015):
        persons[idx]["name"] = ""
        persons[idx]["defects"].append("اسم فارغ")
    for idx in take(0.013):
        persons[idx]["city_raw"] = ""
        persons[idx]["defects"].append("مدينة فارغة")
    for idx in take(0.010):
        persons[idx]["city_raw"] = rnd.choice(UNKNOWN_CITIES)
        persons[idx]["defects"].append("مدينة غير معروفة")
    for idx in take(0.012):
        persons[idx]["email"] = ""
        persons[idx]["defects"].append("ايميل فارغ")
    for idx in take(0.010):
        persons[idx]["email"] = broken_email("user", "mail", rnd)
        persons[idx]["defects"].append("ايميل غير صحيح")

    files = ["customers_jan.xlsx", "customers_feb.csv", "customers_mar.xlsx"]
    rows = []
    for p in persons:
        rows.append((rnd.choice(files), p))

    # duplicates: the same complete customer again, written differently, in another file
    dup_pool = [p for p in persons if not p["defects"]]
    dup_sources = rnd.sample(dup_pool, dup_count)
    for p in dup_sources:
        d = dict(p)
        d["phone_raw"] = fmt_phone(p["phone"], rnd)
        d["name"] = rnd.choice([p["name"].strip(), p["name"].strip().replace("  ", " ")])
        d["city_raw"] = rnd.choice([v for c, vs in CITY_VARIANTS if c == p["city"] for v in vs])
        d["email"] = p["email"].upper() if rnd.random() < 0.15 else p["email"]
        d["is_duplicate_of"] = p["phone"]
        rows.append((rnd.choice(files), d))
        p["has_duplicate"] = True

    rnd.shuffle(rows)
    per_file = {f: [] for f in files}
    for f, p in rows:
        per_file[f].append(p)

    headers = ["اسم العميل", "رقم الموبايل", "المدينة", "البريد الإلكتروني"]
    for fname in files:
        data = per_file[fname]
        path = os.path.join(args.out, fname)
        if fname.endswith(".csv"):
            with open(path, "w", encoding="utf-8-sig", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(headers)
                for p in data:
                    w.writerow([p["name"], p["phone_raw"], p["city_raw"], p["email"]])
        else:
            wb = Workbook()
            ws = wb.active
            ws.title = "Customers"
            ws.append(headers)
            for p in data:
                ws.append([p["name"], p["phone_raw"], p["city_raw"], p["email"]])
            wb.save(path)
        print(f"{path}: {len(data)} rows")

    # ground truth for the verification script (not part of the cleaner input)
    truth_dir = "sample_truth"
    os.makedirs(truth_dir, exist_ok=True)
    with open(os.path.join(truth_dir, "truth.csv"), "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["name", "phone", "city", "email", "defects", "copies_in_input"])
        for p in persons:
            w.writerow([clean_display_name(p["name"]), p["phone"], p["city"], p["email"],
                        "|".join(p["defects"]), 2 if p.get("has_duplicate") else 1])

    print(f"total rows: {sum(len(v) for v in per_file.values())}  (unique customers: {unique}, duplicates: {dup_count})")
    print(f"truth file: {os.path.join(truth_dir, 'truth.csv')}")


if __name__ == "__main__":
    main()
