import csv, hashlib, os, random, shutil
from collections import defaultdict
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.utils import get_column_letter

BASE=os.path.expanduser("~/workspace/daraz-electronics-reviews/dynamic-aspect-experiment")
OUT=os.path.join(BASE,"human-annotation"); os.makedirs(OUT,exist_ok=True)
AI=os.path.join(OUT,"ai-reference-DO-NOT-SHARE"); os.makedirs(AI,exist_ok=True)
for f in ["annotations_100.csv","annotations_100.json"]:
    shutil.copy2(os.path.join(BASE,f),os.path.join(AI,f))

sample=list(csv.DictReader(open(os.path.join(BASE,"sample_100.csv"),encoding="utf-8")))
assert len(sample)==100
# dataset text exact
want={r["review_id"] for r in sample}
ds={}
with open(os.path.expanduser("~/workspace/daraz-electronics-reviews/v2.4/reviews_cleaned_v2.4.csv"),encoding="utf-8",newline="") as f:
    for row in csv.DictReader(f):
        if row["review_id"] in want:
            ds[row["review_id"]]=row["review_text_cleaned"]
            if len(ds)==100: break
assert len(ds)==100, len(ds)
for r in sample:
    assert ds[r["review_id"]]==r["review_text_cleaned"], r["review_id"]

# stratified deterministic assignment
rng=random.Random(42)
by_lang=defaultdict(list)
for r in sample: by_lang[r["lang_group"]].append(r)
for v in by_lang.values(): rng.shuffle(v)
# overlap 20 stratified proportional-ish: pick round-robin by lang
overlap=[]
langs=sorted(by_lang)
i=0
pools={k:list(v) for k,v in by_lang.items()}
while len(overlap)<20:
    k=langs[i%len(langs)]
    if pools[k]: overlap.append(pools[k].pop())
    i+=1
overlap_ids={r["review_id"] for r in overlap}
rest=[r for r in sample if r["review_id"] not in overlap_ids]
assert len(rest)==80
# assign rest round-robin stratified
assign=defaultdict(list)  # annotator 1..6 -> reviews
rest_sorted=[]
pools2=defaultdict(list)
for r in rest: pools2[r["lang_group"]].append(r)
for v in pools2.values(): rng.shuffle(v)
while any(pools2.values()):
    for k in sorted(pools2):
        if pools2[k]: rest_sorted.append(pools2[k].pop())
for idx,r in enumerate(rest_sorted):
    assign[idx%6+1].append(r)
# overlap: each to 2 members, pairs rotating
pairs=[(1,2),(3,4),(5,6),(1,3),(2,5),(4,6),(1,4),(2,6),(3,5),(1,6)]
for idx,r in enumerate(sorted(overlap,key=lambda x:x["lang_group"])):
    a,b=pairs[idx%len(pairs)]
    assign[a].append(r); assign[b].append(r)
for a in assign: assign[a].sort(key=lambda r:int(r["sample_no"]))
counts={a:len(v) for a,v in assign.items()}
print("counts",counts,"total",sum(counts.values()))

# assignment map
amap={}
for a,rs in assign.items():
    for r in rs: amap.setdefault(r["review_id"],[]).append(a)
with open(os.path.join(OUT,"assignment_map.csv"),"w",newline="",encoding="utf-8") as f:
    w=csv.writer(f); w.writerow(["review_id","sample_no","language","annotators","is_overlap"])
    for r in sorted(sample,key=lambda x:int(x["sample_no"])):
        ann=sorted(amap[r["review_id"]])
        w.writerow([r["review_id"],r["sample_no"],r["lang_group"],";".join(map(str,ann)),len(ann)==2])

GUIDELINE=[
("Annotation Guideline (অ্যানোটেশন গাইডলাইন)",""),
("",""),
("কাজটা কী?","প্রতিটা review পড়ে বের করুন: কোন জিনিসটা (aspect) নিয়ে মতামত দেওয়া হয়েছে, মতামতের শব্দটা (opinion) কী, আর sentiment positive/negative/neutral কিনা। আগে থেকে ঠিক করা কোনো category নেই — review-তে যা আছে তাই লিখুন।"),
("কলামগুলো","Review ID ও Review Text দেওয়া আছে, বদলাবেন না। Aspect Term, Opinion Term, Sentiment, Aspect Type, Annotation Status, Notes — এগুলো আপনি পূরণ করবেন।"),
("এক review-এ একাধিক aspect","প্রতিটা aspect-এর জন্য আলাদা row। প্রতি review-এর জন্য ৫টা blank row দেওয়া আছে; বেশি লাগলে row insert করুন।"),
("Explicit aspect","Aspect-এর নাম review-তে সরাসরি লেখা আছে। উদাহরণ: “ব্যাটারি ব্যাকআপ খুব খারাপ” → Aspect: ব্যাটারি ব্যাকআপ, Opinion: খুব খারাপ, Sentiment: Negative, Type: Explicit।"),
("Implicit aspect","Aspect-এর নাম সরাসরি নেই, কিন্তু মতামত থেকে বোঝা যায়। উদাহরণ: “দাম অনুযায়ী একদম ঠিক আছে” → Aspect: দাম (value for money), Opinion: ঠিক আছে, Sentiment: Positive, Type: Implicit। আরেকটা: “তিন দিনেও পৌঁছায়নি” → Aspect: ডেলিভারি, Opinion: পৌঁছায়নি, Negative, Implicit।"),
("Opinion Term","যে শব্দ/বাক্যাংশ দিয়ে মতামত বোঝা যাচ্ছে, review থেকে হুবহু তুলে লিখুন। যেমন: ভালো, খারাপ, মোটামুটি, কাজ করে না।"),
("Sentiment","Positive = ভালো বলেছে। Negative = খারাপ বলেছে। Neutral = ভালোও না খারাপও না / মাঝামাঝি। Uncertain = বুঝতে পারছেন না।"),
("No identifiable aspect","Review-তে কোনো নির্দিষ্ট জিনিস নিয়ে মতামত না থাকলে (যেমন শুধু “ভালো” / “nice”) aspect row ফাঁকা রেখে প্রথম row-তে Annotation Status = “No identifiable aspect” দিন।"),
("Annotation Status","কাজ শেষ হলে “Done”, চলমান হলে “In progress”, সন্দেহ থাকলে “Uncertain”।"),
("⚠️ Star rating দেখবেন না","অনেক review-তে star আর লেখা মেলে না (5 star কিন্তু লেখা negative)। শুধু লেখা পড়ে বিচার করুন।"),
("করবেন / করবেন না","করুন: নিজের বিচারে লিখুন, সন্দেহ হলে Notes-এ লিখুন। করবেন না: অন্যের file দেখা, Review Text বদলানো, অনুমান করে aspect বানানো।"),
("উদাহরণ (একাধিক aspect)","“সাউন্ড ভালো কিন্তু ব্যাটারি তাড়াতাড়ি শেষ হয়ে যায়” → Row1: সাউন্ড / ভালো / Positive / Explicit। Row2: ব্যাটারি / তাড়াতাড়ি শেষ হয়ে যায় / Negative / Explicit।"),
]

HEADERS=["Review ID","Review Text","Aspect Term","Opinion Term","Sentiment","Aspect Type","Annotation Status","Notes"]
WIDTHS=[18,70,24,24,14,14,20,30]
hdr_fill=PatternFill("solid",fgColor="D9E2F3"); hdr_font=Font(bold=True)
thin=Side(style="thin",color="B0B0B0"); border=Border(left=thin,right=thin,top=thin,bottom=thin)

for a in range(1,7):
    wb=Workbook()
    g=wb.active; g.title="Guideline"
    g.column_dimensions["A"].width=32; g.column_dimensions["B"].width=110
    for i,(x,y) in enumerate(GUIDELINE,1):
        g.cell(i,1,x).font=Font(bold=True,size=13 if i==1 else 11)
        c=g.cell(i,2,y); c.alignment=Alignment(wrap_text=True,vertical="top")
        g.row_dimensions[i].height=30 if y else 18
    ws=wb.create_sheet("Annotation")
    for j,h in enumerate(HEADERS,1):
        c=ws.cell(1,j,h); c.font=hdr_font; c.fill=hdr_fill; c.alignment=Alignment(horizontal="center",wrap_text=True)
        ws.column_dimensions[get_column_letter(j)].width=WIDTHS[j-1]
    ws.freeze_panes="A2"; ws.auto_filter.ref=f"A1:H1"
    row=2
    for r in assign[a]:
        for k in range(5):
            ws.cell(row,1,r["review_id"])
            c=ws.cell(row,2,ds[r["review_id"]]); c.alignment=Alignment(wrap_text=True,vertical="top")
            for j in range(1,9): ws.cell(row,j).border=border
            ws.row_dimensions[row].height=45 if k==0 else 18
            row+=1
    last=row-1
    for dv,formula,col in [
        (DataValidation(type="list",formula1='"Positive,Negative,Neutral,Uncertain"',allow_blank=True),"", "E"),
        (DataValidation(type="list",formula1='"Explicit,Implicit"',allow_blank=True),"","F"),
        (DataValidation(type="list",formula1='"Done,In progress,No identifiable aspect,Uncertain"',allow_blank=True),"","G"),
    ]:
        dv.error="তালিকা থেকে বেছে নিন"; dv.prompt="তালিকা থেকে বেছে নিন"; dv.showDropDown=False
        ws.add_data_validation(dv); dv.add(f"{col}2:{col}{last}")
    ws.sheet_properties.pageSetUpPr.fitToPage=True
    wb.save(os.path.join(OUT,f"Annotator_{a}.xlsx"))

# guideline PDF
try:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    import glob
    fonts=glob.glob("/usr/share/fonts/**/NotoSansBengali*.ttf",recursive=True)+glob.glob("/usr/share/fonts/**/*Bengali*.ttf",recursive=True)
    print("bengali fonts",fonts[:3])
    if fonts:
        pdfmetrics.registerFont(TTFont("BN",fonts[0]))
        # bold variant
        bold=[f for f in fonts if "Bold" in f]
        if bold: pdfmetrics.registerFont(TTFont("BNB",bold[0]))
        else: pdfmetrics.registerFont(TTFont("BNB",fonts[0]))
        from reportlab.lib.utils import simpleSplit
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
        c.save(); print("pdf done")
except Exception as e:
    print("PDF failed",e)

# verify
for a in range(1,7):
    wb=load_workbook(os.path.join(OUT,f"Annotator_{a}.xlsx"))
    ws=wb["Annotation"]
    ids=[]; texts={}
    for r in ws.iter_rows(min_row=2,values_only=True):
        if r[0] and r[0] not in texts: ids.append(r[0]); texts[r[0]]=r[1]
        assert all(v is None for v in r[2:]), (a,r)
    for rid,t in texts.items():
        assert hashlib.sha256(t.encode()).hexdigest()==hashlib.sha256(ds[rid].encode()).hexdigest()
    dvs=[str(dv.sqref)+":"+str(dv.formula1) for dv in ws.data_validations.dataValidation]
    print(f"Annotator_{a}: reviews={len(ids)} rows={ws.max_row-1} sheets={wb.sheetnames} validations={dvs}")
ov=[k for k,v in amap.items() if len(v)==2]
print("unique",len(amap),"overlap",len(ov),"assignments",sum(len(v) for v in amap.values()))
