#!/usr/bin/env python3
"""اختبارات الدفعة 4.7 (تصدير الخطة والمسارات المحفوظة) على الواجهة: تنزيل CSV فعلي وتحليله بمحلل مستقل (csv في بايثون)،
الطباعة (window.print مُستبدلة)، المسافات (haversine مستقل × 1.3)، عدم تغيير البيانات، 1000 عميل. منطق التصدير في run_batch7_engine_tests.js."""
import asyncio,csv,io,json,math,re,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import run_map_tests as M
import run_tests as R
from run_tests import *
from run_batch3_tests import U,hav
from run_batch4_tests import plan_page,show_plan,snap,planjson,exec_visits
from run_batch6_tests import mk_plan,save_route,click,goto_date,routes,settle,toast,modal
check=R.check
F=1.3
async def fix(pg,on=True):
    await pg.evaluate("on=>{MYLOC=on?{lat:24.71,lng:46.71,acc:10,t:Date.now(),ft:Date.now()}:null;SGPS=null;0}",on)
async def get_csv(pg,act='xpcsv'):
    async with pg.expect_download() as di:await pg.click(f'[data-act={act}]')
    d=await di.value;raw=Path(await d.path()).read_bytes();return d.suggested_filename,raw
def parse(raw):
    t=raw.decode('utf-8-sig');rows=list(csv.reader(io.StringIO(t,newline='')))
    i=rows.index([]) if [] in rows else len(rows)
    return rows[0],rows[1:i],[r for r in rows[i+1:] if r]
async def cust(pg,ids):
    return await pg.evaluate("async ids=>{const l=await core.list('customers'),m=new Map(l.map(c=>[c.id,c]));return ids.map(i=>m.get(i))}",ids)
def ll(c):return (float(c['lat']),float(c['lng']))
async def open_plan(pg):
    await show_plan(pg);await click(pg,'xpplan')
def summ(S,k):
    for r in S:
        if r[0].startswith(k):return r[1]

async def t7_basic(b,base):
    c,pg=await plan_page(b,base,geo=True)
    await show_plan(pg);check('V1 يوم بلا خطة: لا زر تصدير',await pg.locator('[data-act=xpplan]').count()==0)
    ids=await mk_plan(pg,6);await fix(pg)
    check('V2 يوم بخطة: زر «تصدير» واحد بجانب الأزرار الحالية دون إزالة أي زر',await pg.locator('[data-act=xpplan]').count()==1 and all([await pg.locator(f'[data-act={a}]').count()>=1 for a in ['padd','pgen','popt','pmap','srsave','srlist']]))
    # ترتيب «سيئ»: نعكس الخطة ونحفظها كما هي
    rev=ids[::-1];await pg.evaluate("async r=>{const p=await core.getPlan(today());const m=new Map(p.items.map(i=>[i.customerId,i]));await core.savePlan(today(),r.map(i=>m.get(i)),p.cap)}",rev)
    await show_plan(pg);pj0=await planjson(pg);s0=await snap(pg);scr=await pg.inner_text('#app')
    await click(pg,'xpplan');mt=await modal(pg)
    check('V3 نافذة التصدير: خيار CSV وخيار الطباعة/PDF والمعاينة والملخص',await pg.locator('[data-act=xpcsv]').count()==1 and await pg.locator('[data-act=xpprint]').count()==1 and 'الترتيب كما هو' in mt and 'إجمالي المسافة' in mt,mt[:160])
    name,raw=await get_csv(pg);H,rows,S=parse(raw)
    from datetime import date
    check('V4 اسم الملف route-plan-التاريخ.csv وBOM UTF-8 في أول بايتات',name.startswith('route-plan-') and name.endswith('.csv') and raw[:3]==b'\xef\xbb\xbf',[name,raw[:3]])
    cs=await cust(pg,rev);names=[x['name'] for x in cs]
    check('V5 ترتيب الصفوف = ترتيب الخطة الفعلي المحفوظ (المعكوس) دون إعادة تحسين',[r[1] for r in rows]==names and [r[0] for r in rows]==[str(i+1) for i in range(len(rows))],[r[1] for r in rows])
    pts=[ll(x) for x in cs];start=(24.71,46.71);prev=start;cum=0;okd=True;det=[]
    for i,r in enumerate(rows):
        d=hav(prev,pts[i])/1000*F;cum+=d;prev=pts[i];det.append((r[10],round(d,2),r[11],round(cum,2)))
        okd&=abs(float(r[10])-d)<0.006 and abs(float(r[11])-cum)<0.006
    check('V6 المسافة من السابقة والتراكمية = haversine مستقل × 1.3 من موقعي (±0.006) لكل صف',okd and rows[0][9]=='موقعي الحالي',det[:2])
    tot=float(summ(S,'إجمالي مسافة'))
    mm=re.search(r'مسافة تقديرية[^:]*: ([0-9.]+) كم',scr)
    check('V7 إجمالي المسافة في الملخص = آخر تراكمي = ما تعرضه شاشة الخطة (±0.06)',abs(tot-cum)<0.011 and mm and abs(float(mm.group(1))-tot)<0.06,[tot,cum,mm.group(1) if mm else None])
    drv=int(summ(S,'زمن القيادة'));mv=re.search(r'زمن قيادة تقديري: (?:(\d+) س ?)?(?:(\d+) د)?',scr)
    check('V8 الزمن التقديري في الملف = زمن القيادة المحسوب من الإعدادات (40 كم/س) ومدة الزيارات 6×20',drv==round(tot/40*60) and int(summ(S,'مدة الزيارات'))==120,[drv,tot])
    check('V9 كل الأعمدة المطلوبة موجودة وحالة العميل/الزيارة صحيحة',all(h in H for h in ['الترتيب','اسم العميل','رقم العميل','القطاع','الحي','التصنيف','حالة العميل','حالة الزيارة','المسافة من المحطة السابقة (كم)','المسافة التراكمية (كم)']) and all(r[7]=='غير منفذة' and r[6]=='نشط' for r in rows))
    check('V10 التصدير لا يغيّر شيئاً: النسخة الكاملة وخطة اليوم متطابقتان',await snap(pg)==s0 and await planjson(pg)==pj0)

async def t7_closed(b,base):
    c,pg=await plan_page(b,base,geo=True);ids=await mk_plan(pg,5);await fix(pg)
    await pg.evaluate("core.setS('routeReturn',true)");await show_plan(pg);scr=await pg.inner_text('#app');s0=await snap(pg)
    await click(pg,'xpplan');name,raw=await get_csv(pg);H,rows,S=parse(raw);cs=await cust(pg,ids)
    n=len(cs);ret=rows[-1]
    back=hav(ll(cs[-1]),(24.71,46.71))/1000*F
    check('V11 مغلق: صف عودة منفصل في آخر الجدول بلا رقم ترتيب ومسافته = haversine إلى نقطة الانطلاق × 1.3',len(rows)==n+1 and ret[0]=='' and 'العودة' in ret[1] and ret[9]==cs[-1]['name'] and abs(float(ret[10])-back)<0.006,ret)
    tot=float(summ(S,'إجمالي مسافة'));m=re.search(r'يشمل العودة إلى نقطة الانطلاق \(([0-9.]+) كم\)',scr);m2=re.search(r'مسافة تقديرية[^:]*: ([0-9.]+) كم',scr)
    check('V12 الإجمالي يشمل العودة ويطابق الشاشة، وضلع العودة في الملخص يطابق الشاشة (±0.06)',abs(float(ret[11])-tot)<0.011 and m and abs(float(m.group(1))-float(summ(S,'منها ضلع العودة')))<0.06 and abs(float(m2.group(1))-tot)<0.06 and 'مغلق' in summ(S,'نوع المسار'),[tot,m.group(1) if m else None])
    # العودة مفعّلة والانطلاق غير صالح ⇒ مفتوح مع ملاحظة، لا نقطة بديلة
    await click(pg,'close');await fix(pg,False);await show_plan(pg);await click(pg,'xpplan');name,raw=await get_csv(pg);H,rows,S=parse(raw)
    check('V13 العودة مفعّلة وبلا موقع صالح: تصدير مفتوح مع ملاحظة «لم تُحسب» (دون تغيير الإعداد)',len(rows)==n and 'لم تُحسب' in ' '.join(r[0] for r in S) and 'مفتوح' in summ(S,'نوع المسار') and await pg.evaluate("core.getS('routeReturn')") is True)
    check('V14 لا كتابة في أي حال',await snap(pg)==s0)

async def t7_noloc(b,base):
    c,pg=await plan_page(b,base,geo=True);ids=await mk_plan(pg,4)
    allc=await pg.evaluate("core.list('customers').then(l=>l.map(c=>({id:c.id,name:c.name,lat:c.lat,lng:c.lng})))")
    noloc=[x for x in allc if x['lat'] in (None,'') or x['name'] in('N-none',)][:2]
    mix=[ids[0],noloc[0]['id'],ids[1],ids[2]]
    await pg.evaluate("async m=>{const p=await core.getPlan(today());await core.savePlan(today(),m.map(i=>({customerId:i,reason:'x',source:'manual'})),p.cap)}",mix)
    r=await exec_visits(pg,mix,[2]);await show_plan(pg);await fix(pg);s0=await snap(pg)
    await click(pg,'xpplan');mt=await modal(pg);name,raw=await get_csv(pg);H,rows,S=parse(raw);cs=await cust(pg,mix)
    check('V15 العميل بلا موقع يبقى في التصدير بترتيبه ويُوسم «بلا موقع جغرافي» بلا مسافة',len(rows)==4 and rows[1][1]==cs[1]['name'] and rows[1][8]=='بلا موقع جغرافي' and rows[1][10]=='' and rows[1][11]=='',rows[1])
    check('V16 الضلع بعده من آخر محطة بموقع (لا من العميل بلا موقع)',rows[2][9]==cs[0]['name'] and abs(float(rows[2][10])-hav(ll(cs[0]),ll(cs[2]))/1000*F)<0.006,rows[2])
    check('V17 الزيارة المنفذة تُوسم «منفذة» وغيرها «غير منفذة» وملخص الأعداد صحيح',[r[7] for r in rows]==['غير منفذة','غير منفذة','منفذة','غير منفذة'] and summ(S,'منفذة')=='1' and summ(S,'غير منفذة')=='3')
    check('V18 الملخص يعدّ من بلا موقع والمعاينة تنبّه إليهم',summ(S,'عملاء بلا موقع')=='1' and 'بلا موقع جغرافي' in mt)
    check('V19 المنفذ لم يتغير ولا شيء كُتب',await snap(pg)==s0)

async def t7_special(b,base):
    c,pg=await plan_page(b,base,geo=True)
    nm=['شركة "النور", للتجارة','محل\nالأمل','=SUM(A1)','محل ثابت']
    ids=await pg.evaluate("""async nm=>{const o=[];let i=0;for(const n of nm){const x=await core.create('customers',{name:n,code:i===0?'000123':'0045'+i,phone:'0500'+String(100000+i),sector:'شمال, الرياض',district:'حي "الورود"',class:'A',status:'نشط',lat:24.71+i*0.01,lng:46.71+i*0.01});if(x.err)return x;o.push(x.ok.id);i++}return o}""",nm)
    check('V20 تجهيز: عملاء بأسماء فيها فاصلة واقتباس وسطر جديد وصيغة ورقم عميل بأصفار',isinstance(ids,list) and all(ids),ids)
    ids=[x for x in ids if x]
    await pg.evaluate("async m=>{await core.savePlan(today(),m.map(i=>({customerId:i,reason:'x',source:'manual'})),12)}",ids);await show_plan(pg);await fix(pg)
    await click(pg,'xpplan');name,raw=await get_csv(pg);H,rows,S=parse(raw);txt=raw.decode('utf-8-sig')
    stored=await cust(pg,ids)
    check('V21 الأسماء تعود حرفياً بعد التحليل المستقل (فاصلة/اقتباس/سطر جديد)، والصيغة مُعطَّلة بفاصلة عليا',rows[0][1]==nm[0] and rows[1][1]==nm[1] and rows[2][1]=="'=SUM(A1)" and rows[0][4]=='حي "الورود"' and rows[0][3]=='شمال, الرياض',[r[1] for r in rows])
    check('V22 رقم العميل بأصفار بادئة يُكتب كنص ="000123" و="00451" (لا يفقد الأصفار)',rows[0][2]=='="000123"' and rows[1][2]=='="00451"' and '"=""000123"""' in txt,[r[2] for r in rows])
    check('V23 العربية سليمة UTF-8 ولا حروف تالفة',all(any(ch>'؀' for ch in r[1]) for r in rows if r[1][0] not in "='"))
    # المسار المحفوظ نفسه + طباعة
    await click(pg,'close');await save_route(pg,'مسار "خاص", جرب')
    await click(pg,'srlist');await click(pg,'xproute');mt=await modal(pg)
    name,raw=await get_csv(pg);H,rows,S=parse(raw)
    check('V24 تصدير مسار محفوظ منفرداً: اسمه في الملخص وفي اسم الملف، بلا عمود حالة زيارة، وبترتيب عملائه',name.startswith('route-') and 'plan' not in name and name.endswith('.csv') and 'حالة الزيارة' not in H and summ(S,'اسم المسار')=='مسار "خاص", جرب' and [r[1] for r in rows]==[nm[0],nm[1],"'=SUM(A1)",nm[3]] and len(H)==11,[name,H])
    check('V25 المسار المحفوظ: بلا نقطة انطلاق (أول صف بلا مسافة) ونوعه مفتوح ومسافاته تراكمية',rows[0][9]=='' and rows[0][10]=='0.00' and 'مفتوح' in summ(S,'نوع المسار') and abs(float(rows[1][9])-hav(ll(stored[0]),ll(stored[1]))/1000*F)<0.006,[rows[0][9:],rows[1][9:]])
    await pg.evaluate('closeModal();0')

async def t7_print(b,base):
    c,pg=await plan_page(b,base,geo=True);ids=await mk_plan(pg,5);await fix(pg);await show_plan(pg);s0=await snap(pg);rs0=await routes(pg)
    await pg.evaluate("window.__p=0;window.print=()=>{window.__p++;const r=document.querySelector('#printroot');window.__root=r?r.textContent:null};0")
    await click(pg,'xpplan');await click(pg,'xpprint');await settle(pg,300)
    n=await pg.evaluate("window.__p");r=await pg.evaluate("window.__root")
    cs=await cust(pg,ids)
    check('V26 «طباعة / حفظ PDF» تستدعي window.print مرة واحدة والجذر يحوي الجدول والملخص بأسماء الخطة بالترتيب',n==1 and r and all(x['name'] in r for x in cs) and 'إجمالي مسافة المسار' in r and r.index(cs[0]['name'])<r.index(cs[1]['name']),[n,(r or '')[:80]])
    await pg.evaluate("window.dispatchEvent(new Event('afterprint'))");await settle(pg,100)
    check('V27 بعد الطباعة يُزال جذر الطباعة ولا يبقى أثر في الصفحة',await pg.locator('#printroot').count()==0)
    await pg.evaluate("(()=>{const r=document.createElement('div');r.id='printroot';r.innerHTML=routeExportHTML(XP.m,XP.o.title);document.body.append(r);0})()")
    await pg.emulate_media(media='print')
    v=await pg.evaluate("({app:getComputedStyle(document.querySelector('#app')).display,root:getComputedStyle(document.querySelector('#printroot')).display,modal:getComputedStyle(document.querySelector('#modal')).display,rows:document.querySelectorAll('#printroot table:first-of-type tbody tr').length})")
    check('V28 وضع الطباعة: يُخفى كل شيء عدا جذر الطباعة (المعاينة المنسقة بأسطرها كاملة)',v['app']=='none' and v['root']=='block' and v['modal']=='none' and v['rows']==5,v)
    await pg.emulate_media(media='screen');await pg.evaluate("document.querySelector('#printroot').remove()")
    check('V29 الطباعة لا تكتب شيئاً ولا تغيّر المسارات المحفوظة',await snap(pg)==s0 and await routes(pg)==rs0)

async def t7_intact(b,base):
    c,pg=await plan_page(b,base,geo=True,vp={'width':390,'height':844});ids=await mk_plan(pg,6);await fix(pg);await show_plan(pg)
    await click(pg,'xpplan');ov=await pg.evaluate("[document.documentElement.scrollWidth,innerWidth,document.querySelector('#modal>div').scrollWidth,document.querySelector('#modal>div').clientWidth]")
    await pg.screenshot(path=str(HERE/'screens'/'b7_export_mobile.png'))
    check('V30 عرض الجوال (390px): لا فيضان أفقي للصفحة ولا للنافذة',ov[0]<=ov[1] and ov[2]<=ov[3]+1,ov)
    await click(pg,'close')
    await click(pg,'popt');m=await modal(pg);check('V31 «حسّن المسار» ما زال يعمل بجانب «تصدير»',await pg.locator('#poend').count()==1)
    await pg.evaluate('closeModal();0');await save_route(pg,'م');await click(pg,'srlist')
    check('V32 قائمة المسارات المحفوظة: «تصدير» بجانب استخدام/إعادة تسمية/حذف',all([await pg.locator(f'[data-act={a}]').count()==1 for a in ['srprev','xproute','srren','srdel']]))
    await click(pg,'xproute');await pg.click('#modal [data-act=srlist]');await settle(pg,350);check('V33 «رجوع» من نافذة تصدير المسار يعيد القائمة',await pg.locator('[data-act=srprev]').count()==1)

async def t7_1000(b,base):
    c,pg=await plan_page(b,base,geo=True)
    n=await pg.evaluate("""async()=>{let k=0;const j=()=>(Math.random()-.5);for(let i=0;i<1000;i++){const x=await core.create('customers',{name:'K'+i,code:'00'+String(1000+i),phone:'0599'+String(100000+i),sector:'ق',district:'ح'+(i%20),class:'B',status:'نشط',lat:i%97===0?'':24.7+j()*0.3,lng:i%97===0?'':46.7+j()*0.3});if(!x.err)k++}return k}""")
    check('V34 قاعدة 1000 عميل إضافية جاهزة',n==1000,n)
    ids=await pg.evaluate("core.list('customers').then(l=>l.filter(c=>c.name[0]==='K').slice(0,120).map(c=>c.id))")
    await pg.evaluate("async ids=>{await core.savePlan(today(),ids.map(i=>({customerId:i,reason:'x',source:'auto'})),120)}",ids);await show_plan(pg);await fix(pg);s0=await snap(pg)
    t0=time.time();await click(pg,'xpplan');topen=time.time()-t0
    t0=time.time();name,raw=await get_csv(pg);tcsv=time.time()-t0;H,rows,S=parse(raw);cs=await cust(pg,ids)
    nl=sum(1 for x in cs if x['lat'] in ('',None))
    check('V35 120 محطة من 1000 عميل: كلها مُصدَّرة بترتيبها، والمسافات تطابق المرجع المستقل، والمعاينة < 3 ث',len(rows)==120 and [r[1] for r in rows]==[x['name'] for x in cs] and topen<3,[len(rows),round(topen,2),round(tcsv,2)])
    prev=(24.71,46.71);cum=0;ok=True
    for i,x in enumerate(cs):
        if x['lat'] in ('',None):ok&=rows[i][10]=='' and rows[i][8]=='بلا موقع جغرافي';continue
        d=hav(prev,ll(x))/1000*F;cum+=d;prev=ll(x);ok&=abs(float(rows[i][10])-d)<0.006 and abs(float(rows[i][11])-cum)<0.006
    check('V36 كل الصفوف الـ120 (بما فيها بلا موقع) تطابق المرجع المستقل',ok and summ(S,'عملاء بلا موقع')==str(nl),nl)
    check('V37 أرقام العميل 001xxx كلها بصيغة النص المحمية',all(re.fullmatch(r'="00\d{4}"',r[2]) for r in rows))
    check('V38 لا كتابة بعد التصدير على قاعدة 1000 عميل',await snap(pg)==s0)

LEAD=re.compile('^[\\x00-\\x20\\x7f\\xa0\\u2000-\\u200f\\u2028-\\u202f\\ufeff]*[=+\\-@]')
def unwrap(cell):
    m=re.fullmatch(r'="((?:[^"]|"")*)"',cell);return m.group(1).replace('""','"') if m else None
async def mkcust(pg,rows,base_lat=24.71):
    return await pg.evaluate("""async rows=>{const o=[];let i=0;for(const r of rows){const x=await core.create('customers',{name:r[0],code:r[1],phone:'0560'+String(200000+i+Math.floor(Math.random()*99999)),sector:'ق',district:'ح',class:'A',status:'نشط',lat:r[2],lng:r[3]});if(x.err)return {err:x.err,at:i};o.push(x.ok.id);i++}return o}""",rows)
async def t7_fix(b,base):
    c,pg=await plan_page(b,base,geo=True)
    codes=['000123','\u0660\u0660\u0661\u0662\u0663','10-20','1/2','1.0',' 0123','A-1','B,2']
    nms=['=1+1','+cmd','-1+1','@SUM(A1)',' =1+1','\n=1+1','شركة "النور", للتجارة','محل\nالأمل']
    ids=await mkcust(pg,[[nms[i],codes[i],24.71+i*0.01,46.71+i*0.01] for i in range(8)])
    check('V39 تجهيز: عملاء بأرقام ({0}) وأسماء خطرة'.format('أصفار/عربية-هندية/10-20/1/2/1.0/مسافة'),isinstance(ids,list) and len(ids)==8,ids)
    await pg.evaluate("async m=>{await core.savePlan(today(),m.map(i=>({customerId:i,reason:'x',source:'manual'})),12)}",ids);await show_plan(pg);await fix(pg)
    s0=await snap(pg);pj0=await planjson(pg);rs0=await routes(pg)
    await click(pg,'xpplan');name,raw=await get_csv(pg);H,rows,S=parse(raw);st=await cust(pg,ids);ci=H.index('رقم العميل')
    bad=[(st[i]['code'],rows[i][ci]) for i in range(8) if not (unwrap(rows[i][ci])==st[i]['code'] or rows[i][ci]==st[i]['code'])]
    check('V40 أرقام العملاء المخزنة تعود حرفياً من الملف الفعلي (000123 / ٠٠١٢٣ / 10-20 / 1/2 / 1.0 / " 0123")',not bad and all(unwrap(rows[i][ci])==st[i]['code'] for i in range(6)),bad or [rows[i][ci] for i in range(8)])
    check('V41 الرقم الآمن (A-1) والرقم بفاصلة B,2 يبقيان بلا لفّ والثاني مقتبس CSV سليم',rows[6][ci]=='A-1' and rows[7][ci]=='B,2',[rows[6][ci],rows[7][ci]])
    ok=True;det=[]
    for i in range(8):
        nmv=st[i]['name'];cell=rows[i][1];exp=("'"+nmv) if LEAD.match(nmv) else nmv
        det.append((nmv,cell));ok&=cell==exp and not LEAD.match(cell)
    check('V42 الأسماء المبدوءة (حتى بعد مسافة/سطر جديد) برمز صيغة مُعطَّلة بفاصلة عليا والنص الأصلي كامل، والعادية (اقتباس/فاصلة/سطر جديد) تعود حرفياً',ok,det)
    check('V43 كل الصفوف 12 عموداً (لا كسر للأعمدة)',all(len(r)==12 for r in rows),[len(r) for r in rows])
    check('V44 لا كتابة بعد التصدير (النسخة الكاملة والخطة والمسارات)',await snap(pg)==s0 and await planjson(pg)==pj0 and await routes(pg)==rs0)
    await pg.evaluate('closeModal();0')

async def t7_dest(b,base):
    c,pg=await plan_page(b,base,geo=True);ids=await mk_plan(pg,5);await fix(pg)
    await pg.evaluate("core.setS('routeReturn',true)");await show_plan(pg);s0=await snap(pg);cs=await cust(pg,ids)
    await click(pg,'xpplan');name,raw=await get_csv(pg);H,rows,S=parse(raw)
    check('V45 عودة بـ GPS: وجهة «موقعي الحالي (نقطة الانطلاق)»',rows[-1][1]=='↩ العودة إلى موقعي الحالي (نقطة الانطلاق)' and rows[-1][0]=='',rows[-1][:2])
    await pg.evaluate('closeModal();0')
    await pg.evaluate("SRC='first';0");await show_plan(pg);await click(pg,'xpplan');name,raw=await get_csv(pg);H,rows,S=parse(raw)
    back=hav(ll(cs[-1]),ll(cs[0]))/1000*F
    check('V46 عودة بأول عميل: الوجهة اسم أول عميل (أول عميل) والمسافة إليه (haversine × 1.3)',rows[-1][1]=='↩ العودة إلى '+cs[0]['name']+' (أول عميل)' and abs(float(rows[-1][10])-back)<0.006,[rows[-1][1],rows[-1][10],round(back,2)])
    check('V47 الإجمالي في الملخص = آخر تراكمي في وضع أول عميل أيضاً',abs(float(summ(S,'إجمالي مسافة'))-float(rows[-1][11]))<0.011)
    await pg.evaluate('closeModal();0')
    await save_route(pg,'مسار');await click(pg,'srlist');await click(pg,'xproute');s1=await snap(pg);name,raw=await get_csv(pg);H,rows,S=parse(raw)
    check('V48 ملخص المسار المحفوظ: «نقطة الانطلاق: بلا نقطة انطلاق» ولا صف عودة (حتى والعودة مفعّلة في الإعدادات)',summ(S,'نقطة الانطلاق')=='بلا نقطة انطلاق' and not any('العودة' in r[1] for r in rows) and 'أول عميل بموقع' not in ' '.join(x for r in S for x in r),[summ(S,'نقطة الانطلاق'),len(rows)])
    check('V49 تصدير المسار المحفوظ لا يغيّر شيئاً (النسخة الكاملة قبل/بعد)',await snap(pg)==s1)
    await pg.evaluate("SRC='gps';0")

async def t7_print2(b,base):
    c,pg=await plan_page(b,base,geo=True);ids=await mk_plan(pg,4);await fix(pg);await show_plan(pg);s0=await snap(pg);rs0=await routes(pg)
    await pg.evaluate("window.__p=0;window.print=()=>{window.__p++};0")
    await click(pg,'xpplan')
    await pg.evaluate("(()=>{const d=document.createElement('div');d.id='printroot';d.textContent='STALE';document.body.append(d);0})()")
    await pg.evaluate("(()=>{const b=document.querySelector('[data-act=xpprint]');b.click();b.click();b.click();0})()");await settle(pg,400)
    n=await pg.evaluate("window.__p");roots=await pg.evaluate("[...document.querySelectorAll('#printroot')].map(e=>e.textContent.includes('STALE'))")
    check('V50 نقرات متكررة على «طباعة / حفظ PDF»: طباعة واحدة وجذر واحد فقط، والجذر القديم (STALE) أُزيل',n==1 and roots==[False],[n,roots])
    await pg.evaluate("window.dispatchEvent(new Event('afterprint'))");await settle(pg,150)
    check('V51 بعد afterprint لا جذر باقٍ',await pg.locator('#printroot').count()==0)
    await click(pg,'xpprint');await settle(pg,300);n2=await pg.evaluate("window.__p");r2=await pg.locator('#printroot').count()
    check('V52 طباعة لاحقة مستقلة تعمل (طباعة ثانية وجذر واحد)',n2==2 and r2==1,[n2,r2])
    await pg.evaluate("window.dispatchEvent(new Event('afterprint'))");await settle(pg,100)
    check('V53 لا كتابة من الطباعة المتكررة',await snap(pg)==s0 and await routes(pg)==rs0)

async def t7_1000fix(b,base):
    c,pg=await plan_page(b,base,geo=True)
    CODES=['000123','\u0660\u0660\u0661\u0662\u0663','10-20','1/2','1.0',' 0123','0123 ','1E5','A001','1045']
    NAMES=['=1+1','+cmd','-1+1','@SUM(A1)',' =1+1','\n=1+1','شركة "س", ص']
    n=await pg.evaluate("""async(a)=>{let k=0;const j=()=>(Math.random()-.5);for(let i=0;i<1000;i++){const x=await core.create('customers',{name:a[1][i%a[1].length]+' ع'+i,code:a[0][i%a[0].length],phone:'0598'+String(100000+i),sector:'ق',district:'ح',class:'B',status:'نشط',lat:24.7+j()*0.3,lng:46.7+j()*0.3});if(!x.err)k++}return k}""",[CODES,NAMES])
    check('V54 قاعدة 1000 عميل بأرقام وأسماء خطرة جاهزة',n==1000,n)
    ids=await pg.evaluate("core.list('customers').then(l=>l.filter(c=>/ ع\\d+$/.test(c.name)).slice(0,120).map(c=>c.id))")
    await pg.evaluate("async ids=>{await core.savePlan(today(),ids.map(i=>({customerId:i,reason:'x',source:'auto'})),120)}",ids);await show_plan(pg);await fix(pg);s0=await snap(pg)
    t0=time.time();await click(pg,'xpplan');name,raw=await get_csv(pg);dt=time.time()-t0;H,rows,S=parse(raw);st=await cust(pg,ids);ci=H.index('رقم العميل')
    okc=all(unwrap(rows[i][ci])==st[i]['code'] or rows[i][ci]==st[i]['code'] for i in range(120))
    okn=all(not LEAD.match(rows[i][1]) and rows[i][1] in (st[i]['name'],"'"+st[i]['name']) for i in range(120))
    check('V55 120 محطة من 1000: كل رقم عميل حرفي، كل اسم مُعطَّل أو مطابق، 12 عموداً لكل صف، وأقل من 8 ث',len(rows)==120 and okc and okn and all(len(r)==12 for r in rows) and dt<8,[len(rows),okc,okn,round(dt,2)])
    check('V56 لا كتابة على قاعدة 1000 عميل',await snap(pg)==s0)

async def main():
    srv,port,root=serve();base=f'http://127.0.0.1:{port}'
    G=[t7_basic,t7_closed,t7_noloc,t7_special,t7_print,t7_intact,t7_1000,t7_fix,t7_dest,t7_print2,t7_1000fix]
    async with async_playwright() as p:
        b=await p.chromium.launch()
        for t in G if len(sys.argv)<2 else[globals()[a] for a in sys.argv[1:]]:
            try:await t(b,base)
            except Exception as e:
                import traceback;traceback.print_exc();check(t.__name__+' (استثناء)',False,repr(e)[:500])
        await b.close()
    out={'total':len(RES),'passed':sum(r['ok'] for r in RES),'failed':sum(not r['ok'] for r in RES),'results':RES}
    (HERE/'results_batch7.json').write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf8')
    print(f"\n{out['passed']}/{out['total']} passed");sys.exit(1 if out['failed'] else 0)
if __name__=='__main__':asyncio.run(main())
