"""Generates the two sample CSVs. All numbers are synthetic (seeded random), NOT real sales."""
import csv, random
random.seed(7)
prods = ['قميص','بنطال','حذاء','جاكيت','حقيبة','ساعة','نظارة','وشاح','حزام','قبعة','شنطة سفر']
cities = ['القاهرة','الإسكندرية','الجيزة','الإسماعيلية','المنصورة','أسوان']
rows=[]
for i in range(900):
    m=random.randint(1,12); d=random.randint(1,28)
    p=random.choices(prods,weights=[9,8,7,5,5,4,3,3,2,2,1])[0]
    rows.append((f'2026-{m:02d}-{d:02d}',p,random.choice(cities),round(random.uniform(150,1800),2),random.random()<0.08))
rows.sort()
with open('sample-sales.csv','w',newline='',encoding='utf-8') as f:
    w=csv.writer(f);w.writerow(['date','product','city','amount','returned'])
    for r in rows:w.writerow([r[0],r[1],r[2],r[3],'true' if r[4] else 'false'])
# messy: dd/mm/yyyy, dashes, excel serial, Arabic digits, yes/no/نعم, thousand separators, Arabic headers, semicolon delimiter
with open('sample-messy.csv','w',newline='',encoding='utf-8-sig') as f:
    f.write('التاريخ;المنتج;المدينة;المبلغ;مرتجع\n')
    f.write('05/01/2026;قميص;القاهرة;1,250.50;لا\n')
    f.write('17-02-2026;حذاء;الجيزة;٩٨٠;نعم\n')
    f.write('46100;بنطال;أسوان;640 ج.م;no\n')
    f.write('2026/04/09;قميص;القاهرة;300;Y\n')
    f.write('31/13/2026;جاكيت;القاهرة;500;لا\n')
    f.write('12/05/2026;حقيبة;;700;0\n')
    f.write('12/05/2026;حقيبة;المنصورة;abc;0\n')
