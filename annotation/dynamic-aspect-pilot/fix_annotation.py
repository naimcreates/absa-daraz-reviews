import csv, hashlib, os
from collections import defaultdict, Counter
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.utils import get_column_letter

BASE=os.path.expanduser("~/workspace/daraz-electronics-reviews/dynamic-aspect-experiment")
OUT=os.path.join(BASE,"human-annotation")

sample=list(csv.DictReader(open(os.path.join(BASE,"sample_100.csv"),encoding="utf-8")))
assert len(sample)==100
sample_ids=[r["review_id"] for r in sample]
assert len(set(sample_ids))==100
by_id={r["review_id"]:r for r in sample}

# exact text from V2.4
want=set(sample_ids); ds={}
with open(os.path.expanduser("~/workspace/daraz-electronics-reviews/v2.4/reviews_cleaned_v2.4.csv"),encoding="utf-8",newline="") as f:
    for row in csv.DictReader(f):
        if row["review_id"] in want:
            ds[row["review_id"]]=row["review_text_cleaned"]
            if len(ds)==100: break
assert len(ds)==100

# keep existing assignment distribution
amap_rows=list(csv.DictReader(open(os.path.join(OUT,"assignment_map.csv"),encoding="utf-8")))
assign=defaultdict(list)
for r in amap_rows:
    for a in r["annotators"].split(";"):
        assign[int(a)].append(r["review_id"])
# verify distribution before building
all_ids=[i for v in assign.values() for i in v]
cnt=Counter(all_ids)
assert set(cnt)==set(sample_ids), "map ids != sample ids"
assert len(cnt)==100
assert sum(1 for v in cnt.values() if v==2)==20, Counter(cnt.values())
assert sum(1 for v in cnt.values() if v==1)==80
assert len(all_ids)==120
for a in assign:
    assign[a].sort(key=lambda rid:int(by_id[rid]["sample_no"]))
print("counts",{a:len(assign[a]) for a in sorted(assign)})

GUIDELINE=[
("Annotation Guideline (অ্যানোটেশন গাইডলাইন)",""),
("",""),
("কাজটা কী?","প্রতিটা review পড়ে বের করুন: কোন জিনিসটা (aspect) নিয়ে মতামত দেওয়া হয়েছে, মতামতের শব্দটা (opinion) কী, আর sentiment positive/negative/neutral কিনা। আগে থেকে ঠিক করা কোনো category নেই — review-তে যা আছে তাই লিখুন।"),
("দুটি sheet কীভাবে ব্যবহার করবেন","Reviews sheet-এ আপনার প্রতিটা review একবারই আছে — সেখানে শুধু Annotation Status আর Notes পূরণ করুন। Aspects sheet-এ প্রতিটা aspect-এর জন্য আলাদা একটা row লিখুন এবং Review ID dropdown থেকে সেই review-টা বেছে নিন।"),
("Reviews sheet","Review ID ও Review Text দেওয়া আছে, বদলাবেন না। কাজ শেষ হলে Annotation Status = “Done”, চলমান হলে “In progress”, সন্দেহ থাকলে “Uncertain” দিন।"),
("Aspects sheet","কলাম: Review ID (dropdown), Aspect Term, Opinion Term, Sentiment, Aspect Type, Notes। এক review-এ যতগুলো aspect, ততগুলো row। ৬০টা blank row দেওয়া আছে; বেশি লাগলে row insert করুন (dropdown কপি হয়ে আসবে)।"),
("Explicit aspect","Aspect-এর নাম review-তে সরাসরি লেখা আছে। উদাহরণ: “ব্যাটারি ব্যাকআপ খুব খারাপ” → Aspect: ব্যাটারি ব্যাকআপ, Opinion: খুব খারাপ, Sentiment: Negative, Type: Explicit।"),
("Implicit aspect","Aspect-এর নাম সরাসরি নেই, কিন্তু মতামত থেকে বোঝা যায়। উদাহরণ: “দাম অনুযায়ী একদম ঠিক আছে” → Aspect: দাম (value for money), Opinion: ঠিক আছে, Sentiment: Positive, Type: Implicit। আরেকটা: “তিন দিনেও পৌঁছায়নি” → Aspect: ডেলিভারি, Opinion: পৌঁছায়নি, Negative, Implicit।"),
("Opinion Term","যে শব্দ/বাক্যাংশ দিয়ে মতামত বোঝা যাচ্ছে, review থেকে হুবহু তুলে লিখুন। যেমন: ভালো, খারাপ, মোটামুটি, কাজ করে না।"),
("Sentiment","Positive = ভালো বলেছে। Negative = খারাপ বলেছে। Neutral = ভালোও না খারাপও না / মাঝামাঝি। Uncertain = বুঝতে পারছেন না।"),
("No identifiable aspect","Review-তে কোনো নির্দিষ্ট জিনিস নিয়ে মতামত না থাকলে (যেমন শুধু “ভালো” / “nice”) Aspects sheet-এ ওই review-এর কোনো row লিখবেন না; Reviews sheet-এ ওই review-এর Annotation Status = “No identifiable aspect” দিন।"),
("⚠️ Star rating দেখবেন না","অনেক review-তে star আর লেখা মেলে না (5 star কিন্তু লেখা negative)। শুধু লেখা পড়ে বিচার করুন।"),
("করবেন / করবেন না","করুন: নিজের বিচারে লিখুন, সন্দেহ হলে Notes-এ লিখুন। করবেন না: অন্যের file দেখা, Review Text বদলানো, অনুমান করে aspect বানানো।"),
("উদাহরণ (একাধিক aspect)","“সাউন্ড ভালো কিন্তু ব্যাটারি তাড়াতাড়ি শেষ হয়ে যায়” → Aspects sheet-এ দুটি row, দুটোতেই একই Review ID: Row1: সাউন্ড / ভালো / Positive / Explicit। Row2: ব্যাটারি / তাড়াতাড়ি শেষ হয়ে যায় / Negative / Explicit। তারপর Reviews sheet-এ status = Done।"),
]

hdr_fill=PatternFill("solid",fgColor="D9E2F3"); hdr_font=Font(bold=True)
thin=Side(style="thin",color="B0B0B0"); border=Border(left=thin,right=thin,top=thin,bottom=thin)

def header(ws,headers,widths):
    for j,h in enumerate(headers,1):
        c=ws.cell(1,j,h); c.font=hdr_font; c.fill=hdr_fill
        c.alignment=Alignment(horizontal="center",wrap_text=True,vertical="center")
        ws.column_dimensions[get_column_letter(j)].width=widths[j-1]
    ws.freeze_panes="A2"
    ws.auto_filter.ref=f"A1:{get_column_letter(len(headers))}1"
    ws.row_dimensions[1].height=30

def add_dv(ws,formula,ref):
    dv=DataValidation(type="list",formula1=formula,allow_blank=True)
    dv.error="তালিকা থেকে বেছে নিন"; dv.prompt="তালিকা থেকে বেছে নিন"; dv.showDropDown=False
    ws.add_data_validation(dv); dv.add(ref)
    return dv

ASPECT_ROWS=60
for a in range(1,7):
    ids=assign[a]
    wb=Workbook()
    g=wb.active; g.title="Guideline"
    g.column_dimensions["A"].width=32; g.column_dimensions["B"].width=110
    for i,(x,y) in enumerate(GUIDELINE,1):
        g.cell(i,1,x).font=Font(bold=True,size=13 if i==1 else 11)
        c=g.cell(i,2,y); c.alignment=Alignment(wrap_text=True,vertical="top")
        g.row_dimensions[i].height=42 if y else 18

    ws=wb.create_sheet("Reviews")
    header(ws,["Review ID","Review Text","Annotation Status","Notes"],[20,85,24,34])
    for i,rid in enumerate(ids,2):
        c=ws.cell(i,1,rid); c.number_format="@"
        c2=ws.cell(i,2,ds[rid]); c2.alignment=Alignment(wrap_text=True,vertical="top")
        for j in range(1,5): ws.cell(i,j).border=border
        ws.row_dimensions[i].height=52
    add_dv(ws,'"Done,In progress,No identifiable aspect,Uncertain"',f"C2:C{1+len(ids)}")

    asp=wb.create_sheet("Aspects")
    header(asp,["Review ID","Aspect Term","Opinion Term","Sentiment","Aspect Type","Notes"],
           [20,28,28,16,16,34])
    for i in range(2,2+ASPECT_ROWS):
        asp.cell(i,1).number_format="@"
        for j in range(1,7): asp.cell(i,j).border=border
    last=1+ASPECT_ROWS
    # hidden ID list sheet for Review ID dropdown (only this annotator's IDs)
    idws=wb.create_sheet("IDs")
    idws.cell(1,1,"Review ID")
    for i,rid in enumerate(ids,2):
        c=idws.cell(i,1,rid); c.number_format="@"
    idws.sheet_state="veryHidden"
    add_dv(asp,f"IDs!$A$2:$A${1+len(ids)}",f"A2:A{last}")
    add_dv(asp,'"Positive,Negative,Neutral,Uncertain"',f"D2:D{last}")
    add_dv(asp,'"Explicit,Implicit"',f"E2:E{last}")

    for s in (ws,asp):
        s.sheet_properties.pageSetUpPr.fitToPage=True
    wb.active=wb["Reviews"]
    wb.save(os.path.join(OUT,f"Annotator_{a}.xlsx"))
    print(f"wrote Annotator_{a}.xlsx reviews={len(ids)}")

# guideline PDF
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import simpleSplit
import glob
fonts=sorted(glob.glob("/usr/share/fonts/**/NotoSansBengali*.ttf",recursive=True))
assert fonts, "no Bengali font"
pdfmetrics.registerFont(TTFont("BN",fonts[0]))
bold=[f for f in fonts if "Bold" in f]
pdfmetrics.registerFont(TTFont("BNB",bold[0] if bold else fonts[0]))
c=canvas.Canvas(os.path.join(OUT,"Annotation_Guideline_BN.pdf"),pagesize=A4)
W,H=A4; y=H-50
for title,body in GUIDELINE:
    if y<90: c.showPage(); y=H-50
    c.setFont("BNB",13 if not body else 11); c.drawString(40,y,title); y-=16
    if body:
        c.setFont("BN",10.5)
        for line in simpleSplit(body,"BN",10.5,W-80):
            if y<50: c.showPage(); y=H-50; c.setFont("BN",10.5)
            c.drawString(40,y,line); y-=14
    y-=8
c.save(); print("pdf rebuilt")

# ---- verification (read back) ----
per_file={}
for a in range(1,7):
    wb=load_workbook(os.path.join(OUT,f"Annotator_{a}.xlsx"))
    assert wb.sheetnames==["Guideline","Reviews","Aspects","IDs"], wb.sheetnames
    ws=wb["Reviews"]; asp=wb["Aspects"]
    assert [c.value for c in ws[1]]==["Review ID","Review Text","Annotation Status","Notes"]
    assert [c.value for c in asp[1]]==["Review ID","Aspect Term","Opinion Term","Sentiment","Aspect Type","Notes"]
    rows=list(ws.iter_rows(min_row=2,values_only=True))
    ids=[str(r[0]) for r in rows]
    assert len(ids)==len(set(ids)), f"dup in file {a}"
    assert ids==assign[a]
    for r in rows:
        assert r[2] is None and r[3] is None, ("annotation not blank",a,r)
        assert hashlib.sha256(r[1].encode()).hexdigest()==hashlib.sha256(ds[str(r[0])].encode()).hexdigest()
    arows=list(asp.iter_rows(min_row=2,values_only=True))
    assert len(arows)==ASPECT_ROWS and all(all(v is None for v in r) for r in arows)
    # no rating / AI anywhere in visible sheets
    for sh in ("Guideline","Reviews","Aspects"):
        for row in wb[sh].iter_rows(values_only=True):
            for v in row:
                if isinstance(v,str):
                    low=v.lower()
                    assert "rating" not in low or "star rating" in low, (a,sh,v)
    dvs_r=[(str(d.sqref),d.formula1) for d in ws.data_validations.dataValidation]
    dvs_a=[(str(d.sqref),d.formula1) for d in asp.data_validations.dataValidation]
    assert any("No identifiable aspect" in str(f) for _,f in dvs_r), dvs_r
    assert any(str(f).startswith("IDs!") for _,f in dvs_a), dvs_a
    assert any("Positive,Negative,Neutral,Uncertain" in str(f) for _,f in dvs_a)
    assert any("Explicit,Implicit" in str(f) for _,f in dvs_a)
    # dropdown ID list == assigned
    idlist=[str(r[0]) for r in wb["IDs"].iter_rows(min_row=2,values_only=True)]
    assert idlist==ids
    per_file[a]=ids
    print(f"Annotator_{a}: reviews_once={len(ids)} aspect_blank_rows={len(arows)} "
          f"ReviewsDV={dvs_r} AspectsDV={dvs_a}")

allc=Counter(i for v in per_file.values() for i in v)
print("unique",len(allc),"overlap_x2",sum(1 for v in allc.values() if v==2),
      "single",sum(1 for v in allc.values() if v==1),"assignments",sum(allc.values()),
      "same_as_sample",set(allc)==set(sample_ids))
assert len(allc)==100 and sum(allc.values())==120
print("ALL CHECKS PASSED")
