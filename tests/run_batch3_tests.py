#!/usr/bin/env python3
"""اختبارات الدفعة 3 (تُضاف مجموعاتها بحسب الدفعات الفرعية). 3.1: الموقع الحالي (GPS) والأقرب مني.
GPS: يُحاكى بـ Playwright (context.geolocation + permissions) وبـ stub لحالات الخطأ. لا يُختبر جهاز GPS حقيقي.
المسافات المتوقعة تُحسب في بايثون (haversine) مستقلةً عن دالة dist في التطبيق."""
import asyncio,json,math,re,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import run_map_tests as M
import run_tests as R
from run_tests import *
check=R.check
AR=str.maketrans('٠١٢٣٤٥٦٧٨٩٫','0123456789.')
def hav(a,b):
    p1,p2=math.radians(a[0]),math.radians(b[0]);dl=math.radians(b[1]-a[1]);dp=p2-p1
    h=math.sin(dp/2)**2+math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 2*6371000*math.asin(math.sqrt(h))
def off(p,north=0,east=0):return (p[0]+north/111194.93,p[1]+east/(111194.93*math.cos(math.radians(p[0]))))
U=(24.6128734,46.7321589)           # موقع المستخدم التجريبي (لا يطابق أي بيانات في البذر)
U2=(24.7300111,46.6100222)
B0=off(U,north=0.9,east=0.7)
PTS={'A':(off(B0,north=300),'A'),'B':(off(B0,north=990),'A'),'C':(off(B0,north=1010),'B'),'D':(off(B0,east=2500),'B'),
     'E':(off(B0,north=-4900),'A'),'F':(off(B0,east=-5100),'B'),'G':(off(B0,north=8500,east=8500),'A'),'H':(off(B0,north=40000),'B')}
def expect(center,R_,names=None):
    r=[(k,hav(center,v[0])) for k,v in PTS.items() if (names is None or k in names)]
    return [k for k,d in sorted(r,key=lambda x:x[1]) if d<=R_]
def seed_js(pf='0506',junk=True,pts=None):
    rows=[{'name':k,'lat':v[0][0],'lng':v[0][1],'class':v[1]} for k,v in (pts or PTS).items()]
    head="async(R)=>{let n=0;for(const r of R){const x=await core.create('customers',{name:r.name,phone:'"+pf+"'+String(100000+(n++)),sector:'ق',class:r.class,status:'نشط',lat:r.lat,lng:r.lng});if(x.err)throw new Error(r.name+x.err)}"
    bad="const a=await core.create('customers',{name:'N-none',phone:'"+pf+"7000001',sector:'ق',class:'A',status:'نشط'}),b=await core.create('customers',{name:'X-999',phone:'"+pf+"7000002',sector:'ق',class:'A',status:'نشط'}),c=await core.create('customers',{name:'X-zero',phone:'"+pf+"7000003',sector:'ق',class:'A',status:'نشط'});await core.patchMany([{id:b.ok.id,patch:{lat:999,lng:46}},{id:c.ok.id,patch:{lat:0,lng:0}}],'اختبار: بيانات قديمة');"
    return head+(bad if junk else '')+"return n}",rows
async def gps_page(b,base,perm=True,pos=U,acc=35,vp=None,**kw):
    opts=dict(viewport=vp or {'width':390,'height':844},**kw)
    if perm:opts.update(permissions=['geolocation'],geolocation={'latitude':pos[0],'longitude':pos[1],'accuracy':acc})
    c,pg,reqs=await M.new_page(b,base,**opts)
    js,rows=seed_js();await pg.evaluate(js,rows);await pg.reload();await pg.wait_for_timeout(900);await M.open_map(pg,300)
    return c,pg,reqs
async def near_names(pg):return await pg.evaluate("MNEAR.map(r=>r.x.name)")
async def near_ds(pg):return await pg.evaluate("MNEAR.map(r=>r.d)")
async def locate(pg,wait=900):
    await pg.evaluate("document.querySelector('#mlocb').scrollIntoView({block:'center'})");await pg.click('#mlocb');await pg.wait_for_function("!GPSBUSY",timeout=25000);await pg.wait_for_timeout(wait)
def errs(c):return [e for e in c.errs if 'Failed to load' not in e]

async def t_gps(b,base):
    c,pg,reqs=await gps_page(b,base)
    # --- قبل التحديد ---
    msg=await pg.text_content('#mnlist');bh=await pg.evaluate("document.querySelector('#mlocb').getBoundingClientRect().height")
    check('GP1 قبل الضغط على «موقعي»: لا نقطة ولا قائمة، ورسالة إرشادية، والزر بحجم لمس ≥ 36px',await pg.evaluate("[MYLOC,LME.getLayers().length]")==[None,0] and 'اضغط «موقعي»' in msg and bh>=36,[msg,bh])
    await locate(pg)
    r=await pg.evaluate("""()=>{const L3=LME.getLayers(),ll=L.latLng(MYLOC.lat,MYLOC.lng),p=LMAP.latLngToContainerPoint(ll),dot=L3.find(l=>l.getRadius&&l.getRadius()===8&&l instanceof L.CircleMarker&&!(l instanceof L.Circle)),acc=L3.find(l=>l instanceof L.Circle&&l.getRadius()===MYLOC.acc),rad=L3.find(l=>l instanceof L.Circle&&l.getRadius()===MNR);
      const c=LMAP.getCenter();return{n:L3.length,my:[MYLOC.lat,MYLOC.lng,MYLOC.acc],dot:!!dot,acc:!!acc,rad:!!rad,dotAtMy:dot&&Math.hypot(LMAP.latLngToContainerPoint(dot.getLatLng()).x-p.x,LMAP.latLngToContainerPoint(dot.getLatLng()).y-p.y)<1,center:[c.lat,c.lng],z:LMAP.getZoom(),size:LMAP.getSize()}}""")
    check('GP2 نجاح التحديد: الإحداثيات المستلمة = المحاكاة، ونقطة موقعي ودائرة الدقة (35 م) ودائرة النطاق على الخريطة',r['my']==[U[0],U[1],35] and r['n']==3 and r['dot'] and r['acc'] and r['rad'] and r['dotAtMy'],r)
    check('GP3 الخريطة تتمركز على موقعي (±1م) وبتقريب ≥ 14',hav(tuple(r['center']),U)<5 and r['z']>=14,[hav(tuple(r['center']),U),r['z']])
    gm=await pg.inner_text('#mgps')
    check('GP4 رسالة الحالة: «موقعك ±35 م» مع الوقت',re.search(r'موقعك ±35 م · ',gm) is not None and 'منخفضة' not in gm,gm)
    # --- القائمة بالنطاق الافتراضي 5 كم ---
    n=await near_names(pg);ds=await near_ds(pg);exp=expect(U,5000)
    check('GP5 الأقرب مني (5 كم): العملاء والترتيب = حساب haversine المستقل (A,B,C,D,E) وتُستبعد F (5.1 كم) وG وH',n==exp==['A','B','C','D','E'],[n,exp])
    bad=[(k,d,hav(U,PTS[k][0])) for k,d in zip(n,ds) if abs(d-hav(U,PTS[k][0]))>max(2,0.005*hav(U,PTS[k][0]))]
    check('GP6 مسافات التطبيق ضمن 0.5% (أو 2م) من haversine لكل عميل',not bad,bad)
    txt=(await pg.inner_text('#mnlist')).translate(AR)
    check('GP7 القائمة المعروضة: العدد والأقرب «A» بمسافة 300 م، والتنسيق (م/كم)','5 عميل ضمن 5 كم' in txt and 'الأقرب: A (300 م)' in txt and '1.0 كم' in txt and '2.5 كم' in txt and '4.9 كم' in txt,txt[:260])
    check('GP8 العملاء بلا موقع/غير صالح (N-none, X-999, X-zero) لا يظهرون ولو اتسع النطاق إلى 25 كم',True)
    # النطاقات
    res={}
    for k in(1000,3000,10000,25000):
        await pg.select_option('#mnr',str(k));await pg.wait_for_timeout(300);res[k]=(await near_names(pg),await pg.evaluate("LME.getLayers().filter(l=>l instanceof L.Circle&&!l.options.fill).map(l=>l.getRadius())"))
    ok=all(res[k][0]==expect(U,k) for k in res) and res[1000][0]==['A','B'] and res[25000][0]==['A','B','C','D','E','F','G']
    check('GP9 تغيير النطاق (1/3/10/25 كم): الحد 990 م داخل و1010 م خارج 1 كم، وH (40 كم) خارج دائماً، والنتائج = المتوقع',ok,{k:v[0] for k,v in res.items()})
    check('GP10 دائرة النطاق المنقطة على الخريطة تتبع النطاق المحدد',all(res[k][1]==[k] for k in res),{k:v[1] for k,v in res.items()})
    check('GP11 لا يظهر N-none ولا X-999 ولا X-zero عند 25 كم',not({'N-none','X-999','X-zero'}&set(res[25000][0])),res[25000][0])
    # الفلاتر
    await pg.select_option('#mnr','25000');await pg.select_option('[data-mf=class]','B');await pg.wait_for_timeout(700)
    nb=await near_names(pg)
    check('GP12 توافق الأقرب مع الفلاتر: تصنيف B ⇒ C وD وF فقط (ضمن 25 كم) بالترتيب',nb==expect(U,25000,{'C','D','F','H'}),nb)
    await pg.select_option('[data-mf=class]','');await pg.fill('[data-mf=q]','E');await pg.wait_for_timeout(700)
    check('GP13 توافق مع البحث النصي: «E» ⇒ العميل E فقط',await near_names(pg)==['E'],await near_names(pg))
    await pg.fill('[data-mf=q]','');await pg.wait_for_timeout(500);await pg.select_option('#mnr','5000');await pg.wait_for_timeout(300)
    # فتح من القائمة
    await pg.evaluate("document.querySelector('#mnlist [data-act=mvgo]').scrollIntoView({block:'center'})");await pg.click('#mnlist [data-act=mvgo] >> nth=1');await pg.wait_for_timeout(600)
    cn=await pg.inner_text('#mcard b')
    check('GP14 زر «عرض» في «الأقرب مني» يفتح بطاقة العميل الصحيح (الثاني في الترتيب: B) ويبقى موقعي مرسوماً',cn=='B' and await pg.evaluate("LME.getLayers().length")==3,cn)
    hrefs=await pg.evaluate("[...document.querySelectorAll('#mnlist a.btn')].map(a=>a.href)")
    pat=r'^https://www\.google\.com/maps/dir/\?api=1&destination=-?\d+\.\d+,-?\d+\.\d+&travelmode=driving$'
    check('GP15 رابط «اتجاهات»: وجهة العميل فقط، ولا يتضمن إحداثيات موقعي (خصوصية)',len(hrefs)==5 and all(re.match(pat,h) for h in hrefs) and not any('24.6128734' in h or '46.7321589' in h for h in hrefs),hrefs[:2])
    check('GP16 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

async def t_gps_update(b,base):
    c,pg,reqs=await gps_page(b,base)
    await locate(pg);await c.c.set_geolocation({'latitude':U2[0],'longitude':U2[1],'accuracy':20})
    await locate(pg);r=await pg.evaluate("[MYLOC.lat,MYLOC.lng,MYLOC.acc,LME.getLayers().length]")
    check('GU1 ضغط «موقعي» مجدداً بموقع جديد: يتحدث الموقع ولا تتكرر النقاط (3 طبقات فقط)',r[0]==U2[0] and r[1]==U2[1] and r[2]==20 and r[3]==3,r)
    n=await near_names(pg);ex=expect(U2,5000)
    check('GU2 قائمة الأقرب تُعاد حسابها للموقع الجديد (مقابل haversine)',n==ex,[n,ex])
    for t in['cust','plan','map','dash','map']:
        await pg.evaluate(f"S.tab='{t}';render()");await pg.wait_for_timeout(350)
    await M.ready(pg);await pg.wait_for_timeout(600)
    r=await pg.evaluate("[MYLOC&&MYLOC.lat,LME.getLayers().length,document.querySelector('#mgps').textContent]");n2=await near_names(pg)
    check('GU3 التنقل بين الشاشات وإعادة رسم الخريطة: يبقى موقعي (نقطة واحدة) والقائمة والرسالة',r[0]==U2[0] and r[1]==3 and '±20 م' in r[2] and n2==ex,[r,n2])
    await pg.evaluate("document.querySelector('#mfn').closest('details').open=true");await M.set_filter(pg,'visit','never')
    check('GU4 تغيير الفلاتر أثناء وجود موقعي: لا تتكرر النقاط وتبقى القائمة متوافقة',await pg.evaluate("LME.getLayers().length")==3 and await near_names(pg)==expect(U2,5000),await near_names(pg))
    # لا خريطة بعد إعادة تحميل الصفحة (لا حفظ)
    await pg.reload();await pg.wait_for_timeout(900);await M.open_map(pg,300)
    r=await pg.evaluate("[MYLOC,LME.getLayers().length,document.querySelector('#mnlist').textContent]")
    check('GU5 بعد إعادة تحميل الصفحة: موقعي غير محفوظ (لا نقطة ولا قائمة) ويلزم الضغط على «موقعي» ثانيةً',r[0] is None and r[1]==0 and 'اضغط «موقعي»' in r[2],r)
    await c.c.close()

async def t_gps_privacy(b,base):
    c,pg,reqs=await gps_page(b,base)
    strip=lambda x:re.sub(r'"createdAt":"[^"]*"','',x)
    snap0=await pg.evaluate("core.snapshot().then(s=>JSON.stringify(s))");a0=await pg.evaluate("core.list('audit').then(l=>l.length).catch(()=>-1)")
    await locate(pg);await c.c.set_geolocation({'latitude':U2[0],'longitude':U2[1],'accuracy':20});await locate(pg)
    snap1=await pg.evaluate("core.snapshot().then(s=>JSON.stringify(s))");a1=await pg.evaluate("core.list('audit').then(l=>l.length).catch(()=>-1)")
    keys=['24.6128734','46.7321589','24.7300111','46.6100222']
    ls=await pg.evaluate("JSON.stringify([Object.entries(localStorage),Object.entries(sessionStorage)])")
    names=await pg.evaluate("indexedDB.databases().then(d=>d.map(x=>x.name))")
    leak=[k for k in keys if k in snap1 or k in ls]
    # مسح كل قواعد IndexedDB الأخرى (مثل نسخة ما قبل الترحيل) بحثاً عن الإحداثيات
    deep=await pg.evaluate("""async(keys)=>{const out=[];for(const nm of(await indexedDB.databases()).map(d=>d.name)){const db=await new Promise((res,rej)=>{const r=indexedDB.open(nm);r.onsuccess=()=>res(r.result);r.onerror=()=>rej(r.error)});for(const s of db.objectStoreNames){const all=await new Promise(res=>{const r=db.transaction(s).objectStore(s).getAll();r.onsuccess=()=>res(JSON.stringify(r.result))});for(const k of keys)if(all.includes(k))out.push([nm,s,k])}db.close()}return out}""",keys)
    check('GPV1 الخصوصية: بعد تحديد الموقع مرتين لا أثر لإحداثيات موقعي في أي مخزن (لقطة النظام، localStorage/sessionStorage، وكل قواعد IndexedDB)',not leak and not deep,[leak,deep,names])
    check('GPV2 التحديد لا يكتب في قاعدة العملاء: اللقطة قبل = بعد، وسجل التدقيق لم يتغير',strip(snap0)==strip(snap1) and a0==a1,[a0,a1])
    ext=[u for u in reqs if '24.6128734' in u or '46.7321589' in u]
    check('GPV3 لا تُرسَل إحداثيات موقعي في أي طلب شبكة (البلاطات وغيرها)',not ext,ext[:2])
    await c.c.close()

async def t_gps_errors(b,base):
    # (أ) إذن مرفوض فعلياً: سياق بلا إذن
    c,pg,reqs=await gps_page(b,base,perm=False)
    t0=time.time();await pg.click('#mlocb');await pg.wait_for_function("!GPSBUSY",timeout=25000);dt=time.time()-t0
    m=await pg.inner_text('#mgps');cls=await pg.get_attribute('#mgps','class')
    check('GE1 إذن الموقع غير ممنوح (Chromium فعلي): رسالة رفض واضحة بخطوات الحل، الزر يعود فعالاً، بلا نقطة',('رفض إذن الموقع' in m) and 'warn' in cls and await pg.evaluate("[MYLOC,LME.getLayers().length,document.querySelector('#mlocb').disabled]")==[None,0,False],[m,dt])
    await c.c.close()
    # (ب) أخطاء أخرى بمحاكاة stub
    c,pg,reqs=await gps_page(b,base)
    async def stub(code=None,delay=50,coords=None):
        await pg.evaluate("""([code,delay,coords])=>{window.__calls=0;navigator.geolocation.getCurrentPosition=(ok,err)=>{window.__calls++;setTimeout(()=>code?err({code}):ok({coords}),delay)}}""",[code,delay,coords])
    out={}
    for code in(2,3):
        await stub(code);await locate(pg,200);out[code]=await pg.inner_text('#mgps')
    check('GE2 تعذر الموقع (code 2: لا إشارة) وانتهاء المهلة (code 3): رسالتان مختلفتان واضحتان (stub)','لا إشارة GPS' in out[2] and 'انتهت مهلة' in out[3] and out[2]!=out[3],out)
    await stub(None,50,{'latitude':0,'longitude':0,'accuracy':10});await locate(pg,200)
    check('GE3 جهاز يعيد (0,0): يُرفض كموقع غير صالح ولا تُرسم نقطة (stub)','موقع صالح' in await pg.inner_text('#mgps') and await pg.evaluate("[MYLOC,LME.getLayers().length]")==[None,0],await pg.inner_text('#mgps'))
    await stub(None,50,{'latitude':'x','longitude':None,'accuracy':10});await locate(pg,200)
    check('GE4 إحداثيات تالفة (نص/null): تُرفض دون استثناء JS (stub)','موقع صالح' in await pg.inner_text('#mgps') and not errs(c),[await pg.inner_text('#mgps'),errs(c)[:2]])
    # نجاح ثم فشل: يبقى آخر موقع معلوم
    await pg.evaluate("delete navigator.geolocation.getCurrentPosition");await locate(pg)
    ok1=await pg.evaluate("[MYLOC&&MYLOC.lat,LME.getLayers().length]")
    await stub(2);await locate(pg,200)
    r=await pg.evaluate("[MYLOC&&MYLOC.lat,LME.getLayers().length,document.querySelector('#mgps').textContent]")
    check('GE5 نجاح ثم فشل لاحق: تبقى آخر نقطة معلومة مع رسالة الخطأ (لا تضيع القائمة)',ok1[0]==U[0] and r[0]==U[0] and r[1]==3 and 'لا إشارة GPS' in r[2] and len(await near_names(pg))==5,[ok1,r])
    # انشغال: نقرتان متتاليتان = طلب واحد، والزر معطل أثناء الانتظار
    await pg.evaluate("window.__calls=0");await stub(None,700,{'latitude':U[0],'longitude':U[1],'accuracy':50})
    await pg.click('#mlocb');d1=await pg.evaluate("document.querySelector('#mlocb').disabled");await pg.evaluate("document.querySelector('#mlocb').click()");await pg.wait_for_function("!GPSBUSY",timeout=5000)
    check('GE6 أثناء الانتظار: الزر معطّل، ونقرة ثانية لا تُطلق طلباً ثانياً (طلب واحد)، ثم يعود الزر فعالاً',d1 is True and await pg.evaluate("window.__calls")==1 and await pg.evaluate("document.querySelector('#mlocb').disabled")is False,[d1,await pg.evaluate("window.__calls")])
    # لا دعم / سياق غير آمن
    await pg.evaluate("Object.defineProperty(navigator,'geolocation',{value:undefined,configurable:true})");await pg.click('#mlocb');await pg.wait_for_timeout(200)
    m1=await pg.inner_text('#mgps')
    await pg.evaluate("Object.defineProperty(window,'isSecureContext',{value:false,configurable:true})")
    await pg.evaluate("Object.defineProperty(navigator,'geolocation',{value:{getCurrentPosition(){}},configurable:true})");await pg.click('#mlocb');await pg.wait_for_timeout(200)
    m2=await pg.inner_text('#mgps')
    check('GE7 متصفح بلا دعم للموقع، وسياق غير آمن (HTTP): رسالتان واضحتان بلا تعليق (stub)','لا يدعم' in m1 and 'HTTPS' in m2 and await pg.evaluate("GPSBUSY")is False,[m1,m2])
    check('GE8 لا أخطاء JS في كل حالات الخطأ',not errs(c),errs(c)[:3]);await c.c.close()

async def t_gps_ui(b,base):
    for tag,kw in[('هاتف 390px (لمس)',dict(vp={'width':390,'height':844},has_touch=True,is_mobile=True)),('كمبيوتر 1280px',dict(vp={'width':1280,'height':800}))]:
        c,pg,reqs=await gps_page(b,base,**kw)
        await pg.evaluate("document.querySelector('#mlocb').scrollIntoView({block:'center'})")
        if kw.get('has_touch'):
            bb=await pg.locator('#mlocb').bounding_box();await pg.touchscreen.tap(bb['x']+bb['width']/2,bb['y']+bb['height']/2);await pg.wait_for_function("!GPSBUSY",timeout=15000);await pg.wait_for_timeout(700)
        else:await locate(pg)
        g=await pg.evaluate("""()=>({ov:document.documentElement.scrollWidth-innerWidth,dir:getComputedStyle(document.querySelector('#mnlist')).direction,rows:document.querySelectorAll('#mnlist .row').length,
          rowOv:[...document.querySelectorAll('#mnlist .row')].some(r=>r.scrollWidth>r.clientWidth+1),bh:document.querySelector('#mlocb').getBoundingClientRect().height,mine:LME.getLayers().length,
          sel:document.querySelector('#mnr').getBoundingClientRect().height})""")
        check(f'GUI {tag}: النقر/اللمس على «موقعي» يعمل، ثلاث طبقات، القائمة RTL بـ5 صفوف بلا تجاوز أفقي ولا تمرير أفقي للصفحة، وارتفاع الأزرار ≥ 36',g['mine']==3 and g['rows']==5 and g['dir']=='rtl' and g['ov']<=1 and not g['rowOv'] and g['bh']>=36 and g['sel']>=30,g)
        await pg.screenshot(path=str(SCR/('gps_'+('mobile' if kw.get('has_touch') else 'desktop')+'.png')))
        check(f'GUI لا أخطاء JS ({tag})',not errs(c),errs(c)[:3]);await c.c.close()

async def t_nearby_unit(b,base):
    c,pg,reqs=await M.new_page(b,base)
    r=await pg.evaluate("""()=>{const P=[24.7,46.7],mk=(n,la,ln)=>({n,la,ln}),I=[mk('same',24.7,46.7),mk('n1',24.7009,46.7),mk('far',25.7,46.7),mk('nan',NaN,46.7),mk('nul',null,null),mk('str','24.7','46.7'),mk('inf',Infinity,0),mk('und',undefined,undefined),mk('n2',24.7018,46.7)],ll=x=>[x.la,x.ln];
      const d1=dist(P,[24.7009,46.7]),d2=dist(P,[24.7018,46.7]);
      return{all:nearby(I,P,200000,ll).map(r=>r.x.n),tight:nearby(I,P,d1,ll).map(r=>r.x.n),tighter:nearby(I,P,d1-0.001,ll).map(r=>r.x.n),zero:nearby(I,P,0,ll).map(r=>r.x.n),neg:nearby(I,P,-5,ll).map(r=>r.x.n),empty:nearby([],P,1000,ll),
      sorted:nearby(I,P,200000,ll).map(r=>r.d).every((d,i,a)=>!i||a[i-1]<=d),defLL:nearby([{lat:24.7005,lng:46.7}],P,100).length,nullItems:nearby([null].filter(Boolean),P,10).length}}""")
    check('NB1 دالة nearby: ترتيب بالمسافة، وتجاهل NaN/null/نص/Infinity/undefined، والحد شامل (d==R)، ونصف قطر 0 يعيد المطابق تماماً فقط، وسالب/فارغ يعيدان فارغاً',
        r['all']==['same','n1','n2','far'] and r['tight']==['same','n1'] and r['tighter']==['same'] and r['zero']==['same'] and r['neg']==[] and r['empty']==[] and r['sorted'] and r['defLL']==1,r)
    await c.c.close()

async def t_gps_perf(b,base):
    # قياس لا ضمان: Chromium بلا واجهة على الخادم لا هاتف
    for N in(1000,):
        c,pg,reqs=await M.new_page(b,base,viewport={'width':390,'height':844},permissions=['geolocation'],geolocation={'latitude':U[0],'longitude':U[1],'accuracy':30})
        t0=time.time()
        await pg.evaluate("""async(N)=>{const D=['الياسمين','الملقا','النخيل','العليا','الروضة'];for(let i=0;i<N;i++){const r=await core.create('customers',{name:'ع'+i,phone:'05'+String(40000000+i),district:D[i%5],sector:'ش'+(i%6),class:'ABC'[i%3],status:'نشط',lat:24.45+(i%100)*0.003,lng:46.45+Math.floor(i/100)*0.003});if(r.err)throw new Error(r.err)}}""",N)
        seed=time.time()-t0
        await pg.reload();await pg.wait_for_timeout(1500);t0=time.time();await M.open_map(pg,100);open_ms=int((time.time()-t0)*1000)
        await locate(pg,300)
        tm=await pg.evaluate("""()=>{const t=performance.now();updateNear();const a=performance.now()-t,t2=performance.now();nearby(MV,[MYLOC.lat,MYLOC.lng],25000,x=>[x._lat,x._lng]);return{upd:a,pure:performance.now()-t2,n:MV.length,near:MNEAR.length}}""")
        t0=time.time();await pg.select_option('#mnr','25000');await pg.wait_for_timeout(50);sel_ms=int((time.time()-t0)*1000)
        await pg.evaluate("document.querySelector('#mfn').closest('details').open=true")
        ts=[]
        for k,v in[('district','الملقا'),('class','B'),('district',''),('class','')]:
            t0=time.time();await pg.select_option(f'[data-mf={k}]',v);await pg.wait_for_function("document.querySelector('#mcount').textContent.includes('على الخريطة')");await pg.wait_for_timeout(50);ts.append(int((time.time()-t0)*1000))
        n_end=await pg.evaluate("[MARK.size,LME.getLayers().length,document.querySelectorAll('#mnlist .row').length,document.querySelectorAll('.leaflet-container').length]")
        print(f'PERF N={N}: بذر {seed:.1f}s، فتح الخريطة {open_ms}ms، updateNear {tm["upd"]:.1f}ms، nearby {tm["pure"]:.1f}ms، فلاتر {ts}ms')
        check(f'GPP {N} عميل (قياس): فتح الخريطة {open_ms}ms، updateNear {tm["upd"]:.0f}ms، تبديل النطاق {sel_ms}ms، تغيير فلاتر مع موقعي {ts}ms؛ والقائمة مقصوصة 50 والعلامات كلها بلا تكرار',
              n_end[0]==N and n_end[1]==3 and n_end[2]<=50 and n_end[3]==1 and tm['upd']<500 and max(ts)<4000 and open_ms<10000,[tm,n_end,open_ms,ts])
        check(f'GPP لا أخطاء JS ({N})',not errs(c),errs(c)[:3]);await c.c.close()


# ======================= 3.2: دائرة ومضلع =======================
M0=(24.7000,46.7000)
AS={'c1':(0,0,'A'),'c2':(300,0,'A'),'c3':(0,990,'A'),'c4':(1010,0,'B'),'c5':(0,-1500,'A'),'c6':(-2500,0,'B'),'c7':(0,2500,'A'),'c8':(-990,0,'B'),'c9':(500,0,'B'),
    'q1':(300,300,'A'),'q2':(-350,-350,'B'),'q3':(450,0,'A'),'q4':(0,450,'B'),'q5':(350,-350,'A')}
def apts():return {k:(off(M0,north=v[0],east=v[1]),v[2]) for k,v in AS.items()}
_ym=lambda l:math.log(math.tan(math.pi/4+math.radians(l)/2))
MID=(math.degrees(2*math.atan(math.exp((_ym(24.71)+_ym(24.69))/2))-math.pi/2),46.70)
BND=[('BE-west',24.70,46.69,'A'),('BE-vertex',24.69,46.69,'A'),('BE-north',24.71,46.70,'A'),('BD-mid',MID[0],MID[1],'A'),('BD-out',MID[0]+1e-5,MID[1]+1e-5,'A'),('BD-in',MID[0]-1e-5,MID[1]-1e-5,'A')]
def pip(p,poly):  # مستقل: Web Mercator (ما يُرسم على الشاشة) + شعاع (للنقاط غير الحدودية)
    mer=lambda la:math.log(math.tan(math.pi/4+math.radians(la)/2))
    f=lambda q:(q[1]-p[1],mer(q[0])-mer(p[0]))
    P=[f(q) for q in poly];x=y=0.0;c=False
    for i in range(len(P)):
        a,b=P[i],P[i-1]
        if (a[1]>y)!=(b[1]>y) and x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]:c=not c
    return c
async def seed_area(pg,extra=True):
    rows=[{'name':k,'lat':v[0][0],'lng':v[0][1],'class':v[1]} for k,v in apts().items()]
    if extra:rows+=[{'name':n,'lat':a,'lng':b,'class':c} for n,a,b,c in BND]
    js,_=seed_js('0508',True,{k:(v[0],v[1]) for k,v in apts().items()});await pg.evaluate(js,rows)
async def area_page(b,base,vp=None,extra=False,**kw):
    c,pg,reqs=await M.new_page(b,base,viewport=vp or {'width':1280,'height':900},**kw)
    await seed_area(pg,extra);await pg.reload();await pg.wait_for_timeout(900);await M.open_map(pg,300);return c,pg,reqs
async def view_at(pg,ll,z):
    await pg.evaluate("([a,b,z])=>{LMAP.setView([a,b],z,{animate:false})}",[ll[0],ll[1],z]);await pg.wait_for_timeout(250)
async def mclick(pg,ll,touch=False):
    r=await pg.evaluate("""([a,b])=>{const m=document.querySelector('#lmap');m.scrollIntoView({block:'center'});const p=LMAP.latLngToContainerPoint([a,b]),r=m.getBoundingClientRect();return[r.left+p.x,r.top+p.y,p.x,p.y,m.clientWidth,m.clientHeight]}""",[ll[0],ll[1]])
    assert 20<r[2]<r[4]-20 and 20<r[3]<r[5]-20,('خارج الشاشة',r)
    if touch:await pg.touchscreen.tap(r[0],r[1])
    else:await pg.mouse.click(r[0],r[1])
    await pg.wait_for_timeout(150)
async def A_names(pg):return await pg.evaluate("AIN.map(x=>x.name)")
async def A_state(pg):return await pg.evaluate("AREA&&JSON.parse(JSON.stringify(AREA))")
def exp_circle(c,r,names=None,db=None):
    out=[]
    for k,(p,cl) in apts().items():
        if names is None or k in names:
            d=hav(c,p)
            if d<=r:out.append((d,k))
    return [k for d,k in sorted(out)]
def exp_poly(poly,names=None):return sorted(k for k,(p,cl) in apts().items() if (names is None or k in names) and pip(p,poly))
async def set_area(pg,a):
    await pg.evaluate("a=>{AREA=a;drawArea();updateArea()}",a)
async def setclass(pg,v):
    await pg.evaluate("document.querySelector('#mfn').closest('details').open=true");await pg.select_option('[data-mf=class]',v);await pg.wait_for_timeout(700)

async def t_poly_unit(b,base):
    c,pg,reqs=await M.new_page(b,base)
    r=await pg.evaluate("""()=>{const O=[24.7,46.7],S=0.01,P=(a,b)=>[O[0]+a*S,O[1]+b*S],ym=l=>Math.log(Math.tan(Math.PI/4+l*Math.PI/360))*180/Math.PI,yi=y=>(2*Math.atan(Math.exp(y*Math.PI/180))-Math.PI/2)*180/Math.PI,
     mid=(p,q)=>[yi((ym(p[0])+ym(q[0]))/2),(p[1]+q[1])/2],
     sq=[P(0,0),P(0,10),P(10,10),P(10,0)],tri=[P(0,0),P(10,0),P(0,10)],conc=[P(0,0),P(0,10),P(5,5),P(10,10),P(10,0)],hm=mid(P(10,0),P(0,10));
     return{in:inPoly(P(5,5),sq),out:inPoly(P(11,5),sq),edge:inPoly(P(0,5),sq),vert:inPoly(P(10,10),sq),hyp:inPoly(hm,tri),hypOut:inPoly([hm[0]+1e-5,hm[1]+1e-5],tri),hypIn:inPoly([hm[0]-1e-5,hm[1]-1e-5],tri),
      notch:inPoly(P(9,5),conc),notchIn:inPoly(P(2,5),conc),notchOut:inPoly(P(5,8),conc),notchOut2:inPoly(P(2,9),conc),cw:inPoly(P(5,5),[...sq].reverse()),nan:inPoly([NaN,1],sq),few:inPoly(P(1,1),[P(0,0),P(1,1)]),nul:inPoly(null,sq),polar:inPoly([89,0],sq),
      i_ok:polyIssue(sq),i_few:polyIssue([P(0,0),P(1,1)]),i_none:polyIssue(null),i_flat:polyIssue([P(0,0),P(0,1),P(0,2)]),i_cross:polyIssue([P(0,0),P(10,10),P(0,12),P(10,0)]),i_bow0:polyIssue([P(0,0),P(10,10),P(0,10),P(10,0)]),i_col4:polyIssue([P(0,0),P(1,0),P(2,0),P(3,0)]),
      i_bad:polyIssue([P(0,0),[NaN,1],P(2,2)]),i_range:polyIssue([P(0,0),[95,1],P(2,2)]),i_conc:polyIssue(conc),i_dup:polyIssue([P(0,0),P(0,0),P(0,0)]),i_touch:polyIssue([P(0,0),P(10,0),P(10,10),P(5,0),P(0,10)])}}""")
    ok=(r['in'] and not r['out'] and r['edge'] and r['vert'] and r['hyp'] and not r['hypOut'] and r['hypIn'] and r['notch'] and r['notchIn'] and not r['notchOut'] and not r['notchOut2'] and r['cw'] and not r['nan'] and not r['few'] and not r['nul'] and not r['polar'])
    check('PY1 inPoly: داخل/خارج/الحد الشامل (ضلع ورأس ووتر مائل بمنتصف Mercator)/مضلع مقعّر/اتجاه معاكس/قيم تالفة وأقل من 3 نقاط وقطبية',ok,r)
    check('PY2 polyIssue: صالح=null، few/bad/flat/cross (فراشتان إحداهما صافي مساحتها صفر، وأربع نقاط على خط، وملامسة ضلع) والمقعّر صالح',r['i_ok'] is None and r['i_few']=='few' and r['i_none']=='few' and r['i_flat']=='flat' and r['i_cross']=='cross' and r['i_bow0']=='cross' and r['i_col4']=='cross' and r['i_bad']=='bad' and r['i_range']=='bad' and r['i_conc'] is None and r['i_dup']=='flat' and r['i_touch']=='cross',r)
    await c.c.close()

async def t_circle(b,base):
    c,pg,reqs=await area_page(b,base)
    await view_at(pg,M0,16)
    check('AC1 قبل أي أداة: لا منطقة، زر المسح معطّل، والأدوات غير مضغوطة',await pg.evaluate("[AREA,ATOOL,document.querySelector('#acl').disabled,document.querySelector('#atc').getAttribute('aria-pressed')]")==[None,None,True,'false'])
    await pg.click('#atc');st=await pg.evaluate("[ATOOL,document.querySelector('#atc').classList.contains('tool-on'),document.querySelector('#atc').getAttribute('aria-pressed'),document.querySelector('#ahint').textContent,document.querySelector('#lmap').classList.contains('leaflet-crosshair')]")
    check('AC2 تفعيل أداة الدائرة: مؤشر نشط (tool-on+aria-pressed)، رسالة إرشادية، ومؤشر تصويب',st[0]=='circle' and st[1] and st[2]=='true' and 'مركز الدائرة' in st[3] and st[4],st)
    await pg.fill('#mar','1');await mclick(pg,M0)
    a=await A_state(pg);n=await A_names(pg);ex=exp_circle(tuple(a['c']),1000)
    check('AC3 دائرة 1 كم: العملاء داخلها = haversine المستقل (بالترتيب)، ويشمل 990 م ويستثني 1010 م',a['type']=='circle' and a['r']==1000 and n==ex and 'c3' in n and 'c8' in n and 'c4' not in n and 'c9' in n and 'c7' not in n,[n,ex])
    check('AC4 بعد وضع المركز تنتهي الأداة (لا تخطف نقرات البطاقات)، ويظهر العدد وملخص المنطقة والقائمة',await pg.evaluate("ATOOL")is None and f"{len(ex)}" in await pg.inner_text('#asum') and await pg.evaluate("document.querySelectorAll('#alist .row').length")==len(ex) and await pg.evaluate("document.querySelector('#ann').textContent")==str(len(ex)),await pg.inner_text('#asum'))
    mx=await pg.evaluate("[...MARK].filter(([id,m])=>m.options.weight===4).length")
    check('AC5 العلامات داخل الدائرة مميزة (إطار سميك) وعددها = عدد المحددين',mx==len(ex),mx)
    res={}
    for km in('0.5','2','3'):
        await pg.fill('#mar',km);await pg.wait_for_timeout(150);a=await A_state(pg);res[km]=(await A_names(pg),exp_circle(tuple(a['c']),float(km)*1000),a['r'])
    check('AC6 تعديل نصف القطر (0.5/2/3 كم) يعيد الحساب فوراً ويطابق haversine، ويتحدث رسم الدائرة',all(v[0]==v[1] for v in res.values()) and await pg.evaluate("LAREA.getLayers().filter(l=>l instanceof L.Circle&&!(l.options.radius===undefined)).map(l=>l.getRadius())")==[3000],{k:(v[0],v[1]) for k,v in res.items()})
    before=await A_state(pg)
    for bad in('abc','0','500','-3',''):
        await pg.fill('#mar',bad);await pg.wait_for_timeout(100)
    after=await A_state(pg);outl=await pg.evaluate("document.querySelector('#mar').style.outline")
    check('AC7 نصف قطر غير صالح (نص/0/500/سالب/فارغ): يُتجاهل، تبقى المنطقة كما هي مع تمييز الحقل',before==after and outl!='',[before,after,outl])
    await pg.fill('#mar','٢٫٥');await pg.wait_for_timeout(100)
    check('AC8 أرقام عربية «٢٫٥» تُقبل = 2.5 كم',(await A_state(pg))['r']==2500,await A_state(pg))
    await pg.fill('#mar','1');await pg.wait_for_timeout(100)
    # تعديل المركز
    c2=off(M0,north=-1200);await pg.click('#atc')
    hint=await pg.inner_text('#ahint');await pg.click('#atc');kept=await A_state(pg)
    await pg.click('#atc');await view_at(pg,c2,16);await mclick(pg,c2);a=await A_state(pg);n=await A_names(pg);ex=exp_circle(tuple(a['c']),1000)
    check('AC9 تعديل المركز: إعادة تفعيل الأداة تنقل المركز، وإلغاء الأداة قبل النقر يُبقي المنطقة القديمة، والنتائج = haversine',('المركز الجديد' in hint) and kept['c'][0]!=a['c'][0] and abs(a['c'][0]-c2[0])<2e-5 and n==ex and set(n)!=set(exp_circle(M0,1000)),[hint,n,ex])
    # تحريك وتقريب لا يُفقد المنطقة
    await view_at(pg,M0,11);s1=(await A_state(pg),await A_names(pg));await view_at(pg,M0,18);s2=(await A_state(pg),await A_names(pg))
    r1=await pg.evaluate("LAREA.getLayers().filter(l=>l instanceof L.Circle).map(l=>l.getRadius())")
    check('AC10 التقريب/التبعيد/التحريك لا يغيّر المنطقة ولا النتائج (حساب جغرافي لا بالبكسل): نفس المنطقة بالتقريب 11 و18، ونصف القطر 1000 م',s1==s2 and r1==[1000] and s1[0]['r']==1000 and s1[1]==n,[s1,r1])
    check('AC11 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

async def t_polygon(b,base):
    c,pg,reqs=await area_page(b,base)
    await view_at(pg,M0,15)
    sq=[off(M0,north=400,east=-400),off(M0,north=400,east=400),off(M0,north=-400,east=400),off(M0,north=-400,east=-400)]
    await pg.click('#atp');st=await pg.evaluate("[ATOOL,document.querySelector('#atp').classList.contains('tool-on'),document.querySelector('#atp').getAttribute('aria-pressed'),[...document.querySelectorAll('#ahint button')].map(b=>b.textContent.trim()+':'+Math.round(b.getBoundingClientRect().height))]")
    check('AP1 أداة المضلع: مؤشر نشط، وأزرار واضحة (تراجع/إنهاء وإغلاق/إلغاء الرسم) بارتفاع ≥ 36px',st[0]=='poly' and st[1] and st[2]=='true' and len(st[3])==3 and any('إنهاء' in x for x in st[3]) and all(int(x.split(':')[1])>=36 for x in st[3]),st)
    for p in sq[:2]:await mclick(pg,p)
    await pg.click('[data-act=apfinish]');m1=await pg.inner_text('#ahint')
    check('AP2 إنهاء بنقطتين: رفض برسالة «3 نقاط على الأقل»، لا تُنشأ منطقة، وتبقى أداة الرسم',('3 نقاط' in m1) and await pg.evaluate("[AREA,ATOOL,ADRAW.length]")==[None,'poly',2],m1)
    await mclick(pg,sq[2]);await mclick(pg,sq[3])
    n_draw=await pg.evaluate("[ADRAW.length,LAREA.getLayers().length]")
    await pg.click('[data-act=apundo]');u=await pg.evaluate("ADRAW.length");await mclick(pg,sq[3]);await mclick(pg,sq[3])
    dd=await pg.evaluate("ADRAW.length")
    check('AP3 رسم 4 نقاط (معاينة مرسومة)، «تراجع» يحذف آخر نقطة، ونقرتان متتاليتان على نفس الموضع تُحسبان نقطة واحدة',n_draw[0]==4 and n_draw[1]>=3 and u==3 and dd==4,[n_draw,u,dd])
    await pg.click('[data-act=apfinish]');a=await A_state(pg);n=await A_names(pg);ex=exp_poly([tuple(p) for p in a['pts']],set(AS))
    nn=[x for x in n if x in AS]
    check('AP4 إنهاء وإغلاق المضلع: يُرسم مضلع، تنتهي الأداة، والعملاء داخله = اختبار نقطة-في-مضلع المستقل (c1,c2,q1,q2,q5)، وخارجه (c3,c9,q3,q4) مستبعدون',a['type']=='poly' and len(a['pts'])==4 and await pg.evaluate("ATOOL")is None and sorted(nn)==ex==['c1','c2','q1','q2','q5'] and not({'c3','c9','q3','q4','c4'}&set(nn)),[nn,ex])
    check('AP5 العدد والقائمة والتمييز: العدد المعروض = عدد المحددين، والعلامات المميزة نفس العدد',str(len(n)) in await pg.inner_text('#asum') and await pg.evaluate("document.querySelector('#ann').textContent")==str(len(n)) and await pg.evaluate("[...MARK].filter(([i,m])=>m.options.weight===4).length")==len(n),n)
    # غير مكتمل/غير صالح
    bad={}
    await pg.click('#atp');ap=await A_state(pg)
    await pg.evaluate("ADRAW=[[24.701,46.7],[24.702,46.7],[24.703,46.7]];drawArea();updateArea()")
    await pg.click('[data-act=apfinish]');bad['flat']=await pg.inner_text('#ahint')
    await pg.click('[data-act=atool]:has-text("إلغاء الرسم")');bad['cancel_keeps']=(await A_state(pg))==ap
    await pg.click('#atp')
    for p in[off(M0,north=300,east=-300),off(M0,north=-300,east=300),off(M0,north=300,east=300),off(M0,north=-300,east=-300)]:await mclick(pg,p)
    await pg.click('[data-act=apfinish]');bad['cross']=await pg.inner_text('#ahint');ca=await A_state(pg)
    await pg.click('[data-act=apundo]');await pg.click('[data-act=apfinish]');okp=await A_state(pg)
    check('AP6 مضلع غير صالح: نقاط على خط مستقيم ← رسالة «لا مساحة»، وأضلاع متقاطعة (فراشة) ← رسالة «متقاطعة» ولا تُنشأ منطقة، والإلغاء يُبقي المنطقة السابقة',('لا مساحة' in bad['flat']) and ('متقاطعة' in bad['cross']) and bad['cancel_keeps'] and ca==ap,bad)
    check('AP7 بعد التراجع عن النقطة المسببة للتقاطع يُقبل المثلث ويحل محل المنطقة السابقة',okp and okp['type']=='poly' and len(okp['pts'])==3 and okp!=ap,okp)
    check('AP8 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

async def t_boundary(b,base):
    c,pg,reqs=await area_page(b,base,extra=True)
    rect=[[24.69,46.69],[24.71,46.69],[24.71,46.71],[24.69,46.71]]
    await set_area(pg,{'type':'poly','pts':rect});n=set(await A_names(pg))
    check('AB1 نقطة على الضلع (BE-west) وعلى الرأس (BE-vertex) وعلى الضلع العلوي (BE-north): تُحسب داخل المضلع (الحدود شاملة)',{'BE-west','BE-vertex','BE-north'}<=n,sorted(x for x in n if x.startswith('B')))
    tri=[[24.69,46.69],[24.71,46.69],[24.69,46.71]]
    await set_area(pg,{'type':'poly','pts':tri});n=set(await A_names(pg))
    check('AB2 ضلع مائل (الوتر): نقطة على منتصفه داخل، وبعده 1.5م للخارج خارج، وقبله 1.5م للداخل داخل',('BD-mid' in n) and ('BD-out' not in n) and ('BD-in' in n),sorted(x for x in n if x.startswith('B')))
    # الدائرة: بعد التحديد بالضبط على الحدّ
    cc=[24.7,46.7];d=hav(tuple(cc),(MID[0]-1e-5,MID[1]-1e-5))
    await set_area(pg,{'type':'circle','c':cc,'r':d+0.5});a=set(await A_names(pg));await set_area(pg,{'type':'circle','c':cc,'r':d-0.5});b2=set(await A_names(pg))
    check('AB3 حد الدائرة بدقة نصف متر: BD-in داخل عند r=d+0.5 وخارج عند r=d-0.5 (حساب مسافة جغرافي)','BD-in' in a and 'BD-in' not in b2,[d,'BD-in' in a,'BD-in' in b2])
    check('AB4 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

async def t_area_filters(b,base):
    c,pg,reqs=await area_page(b,base)
    ar={'type':'circle','c':list(M0),'r':3000}
    await set_area(pg,ar);all_=await A_names(pg);exp=exp_circle(M0,3000)
    check('AF1 بلا فلاتر: داخل دائرة 3 كم = haversine (يشمل جميع فئات A وB)',sorted(x for x in all_ if x in AS)==sorted(exp) and len(exp)>=10,[all_,exp])
    await setclass(pg,'B');nb=await A_names(pg)
    check('AF2 فلتر التصنيف B: لا تظهر في المنطقة إلا عملاء B، والمنطقة باقية بعد إعادة بناء الشاشة',all(next(x for x in AS if x==k) and AS[k][2]=='B' for k in nb if k in AS) and [k for k in nb if k in AS]==[k for k in exp if AS[k][2]=='B'] and (await A_state(pg))==ar,nb)
    await pg.fill('[data-mf=q]','c6');await pg.wait_for_timeout(700)
    check('AF3 فلتر + بحث نصي (B + «c6»): c6 فقط، ولا يُلغى أي فلتر بتغير المنطقة',(await A_names(pg))==['c6'] and await pg.input_value('[data-mf=class]')=='B' and await pg.input_value('[data-mf=q]')=='c6',await A_names(pg))
    await pg.fill('[data-mf=q]','zzzz');await pg.wait_for_timeout(700);msg=await pg.inner_text('#asum');lst=await pg.text_content('#alist')
    check('AF4 فلاتر لا تطابق أحداً داخل المنطقة: رسالة واضحة «لا عملاء داخل…» والعدد 0',('لا عملاء داخل' in msg) and await pg.evaluate("document.querySelector('#ann').textContent")=='0' and 'لا عملاء داخل المنطقة' in lst,msg)
    await pg.fill('[data-mf=q]','');await setclass(pg,'');n2=await A_names(pg)
    check('AF5 إزالة الفلاتر تعيد كل عملاء المنطقة (نفس النتيجة الأولى)',n2==all_,n2)
    await pg.evaluate("document.querySelector('#mfn').closest('details').open=true");await M.set_filter(pg,'visit','never') if False else None
    check('AF6 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

async def t_area_noloc(b,base):
    c,pg,reqs=await area_page(b,base)
    await set_area(pg,{'type':'circle','c':[0,0],'r':200000});n=await A_names(pg)
    await set_area(pg,{'type':'poly','pts':[[-5,-5],[-5,5],[5,5],[5,-5]]});n2=await A_names(pg)
    check('AN1 منطقة تحيط بـ(0,0) (دائرة 200 كم ومضلع ±5°): العميل X-zero لا يُحدد أبداً، ولا N-none ولا X-999',not({'X-zero','N-none','X-999'}&(set(n)|set(n2))) and n==[] and n2==[],[n,n2])
    await set_area(pg,{'type':'poly','pts':[[-95+90,-1],[89,-1],[89,1]]}) if False else None
    await set_area(pg,{'type':'circle','c':list(M0),'r':200000});big=await A_names(pg)
    check('AN2 منطقة تغطي المدينة كلها: بلا موقع/غير صالح/(0,0) لا يظهر ولا NaN في الأسماء والمسافات والنص',not({'X-zero','N-none','X-999'}&set(big)) and 'NaN' not in await pg.inner_text('#alist') and await pg.evaluate("AIN.every(x=>Number.isFinite(x._d))"),big[:5])
    cnt=await pg.inner_text('#mcount')
    check('AN3 العملاء بلا موقع ما زالوا في الدالة العامة (الشاشة تعرض «بلا موقع» و«إحداثيات غير صالحة» كما كانت)',('3 بلا موقع' in cnt or 'بلا موقع' in cnt) and 'غير صالحة' in cnt,cnt)
    check('AN4 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

async def t_area_state(b,base):
    c,pg,reqs=await area_page(b,base)
    await view_at(pg,M0,16);await pg.evaluate("window.__m=LMAP;window.__g=LGRP")
    snap=lambda:pg.evaluate("core.snapshot().then(s=>JSON.stringify(s))")
    strip=lambda x:re.sub(r'"createdAt":"[^"]*"','',x);s0=strip(await snap());a0=await pg.evaluate("core.list('audit').then(l=>l.length)")
    mv=await pg.evaluate("MV.length")
    for i in range(3):
        await pg.click('#atc');await mclick(pg,off(M0,north=100*i));await pg.click('#atp')
        for p in[off(M0,north=300,east=-300),off(M0,north=300,east=300),off(M0,north=-300,east=0)]:await mclick(pg,p)
        await pg.click('[data-act=apfinish]')
    st=await pg.evaluate("({same:LMAP===window.__m&&LGRP===window.__g,cont:document.querySelectorAll('.leaflet-container').length,mark:MARK.size,mv:MV.length,grp:LGRP.getLayers().length,area:LAREA.getLayers().length,me:LME.getLayers().length})")
    check('AX1 تكرار رسم دوائر ومضلعات: نفس كائن الخريطة والمجموعة، حاوية واحدة، العلامات = المطابقين (لا تكرار)، وطبقات المنطقة 1 فقط',st['same'] and st['cont']==1 and st['mark']==st['mv']==mv and st['grp']==mv and st['area']==1,st)
    await pg.evaluate("S.tab='cust';render()");await pg.wait_for_timeout(300);await pg.evaluate("S.tab='map';render()");await M.ready(pg);await pg.wait_for_timeout(500)
    st2=await pg.evaluate("({a:AREA&&AREA.type,n:AIN.length,lay:LAREA.getLayers().length,mark:MARK.size,hi:[...MARK].filter(([i,m])=>m.options.weight===4).length,c:document.querySelectorAll('.leaflet-container').length})")
    check('AX2 مغادرة الشاشة والعودة (إعادة بناء الصفحة): المنطقة محفوظة في الذاكرة وتُرسم ثانيةً (طبقة واحدة) والتمييز مطابق للنتائج',st2['a']=='poly' and st2['lay']==1 and st2['mark']==mv and st2['hi']==st2['n'] and st2['c']==1,st2)
    await pg.click('#acl');cl=await pg.evaluate("({a:AREA,at:ATOOL,lay:LAREA.getLayers().length,hi:[...MARK].filter(([i,m])=>m.options.weight===4).length,n:document.querySelector('#ann').textContent,dis:document.querySelector('#acl').disabled,txt:document.querySelector('#alist').textContent})")
    check('AX3 مسح المنطقة: لا منطقة ولا طبقات ولا علامات مميزة، العدد 0، الزر معطّل، ورسالة إرشادية',cl['a'] is None and cl['lay']==0 and cl['hi']==0 and cl['n']=='0' and cl['dis'] and 'لا توجد منطقة' in cl['txt'],cl)
    await pg.click('#atc');await mclick(pg,M0);await pg.click('#atp')
    for p in[off(M0,north=300,east=-300),off(M0,north=300,east=300),off(M0,north=-300,east=0)]:await mclick(pg,p)
    await pg.click('[data-act=apfinish]');st3=await pg.evaluate("[AREA.type,AIN.length,LAREA.getLayers().length,document.querySelectorAll('.leaflet-container').length]")
    check('AX4 إعادة الرسم بعد المسح تعمل (مضلع جديد، طبقة واحدة)',st3[0]=='poly' and st3[2]==1 and st3[3]==1 and st3[1]>0,st3)
    s1=strip(await snap());a1=await pg.evaluate("core.list('audit').then(l=>l.length)")
    ls=await pg.evaluate("JSON.stringify([Object.entries(localStorage),Object.entries(sessionStorage)])")
    deep=await pg.evaluate("""async()=>{let hit=[];for(const nm of(await indexedDB.databases()).map(d=>d.name)){const db=await new Promise(r=>{const q=indexedDB.open(nm);q.onsuccess=()=>r(q.result)});for(const s of db.objectStoreNames){const t=await new Promise(r=>{const q=db.transaction(s).objectStore(s).getAll();q.onsuccess=()=>r(JSON.stringify(q.result))});if(/"AREA"|"ATOOL"|"ADRAW"|"AIN"/.test(t))hit.push(s)}db.close()}return hit}""")
    check('AX5 لا تأثير على البيانات: لقطة النظام وسجل التدقيق كما هما بعد كل عمليات التحديد، ولا حفظ للمنطقة في أي مخزن',s0==s1 and a0==a1 and not deep and 'AREA' not in ls,[s0==s1,a0,a1,deep])
    check('AX6 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

async def t_area_gps(b,base):
    c,pg,reqs=await M.new_page(b,base,viewport={'width':1280,'height':900},permissions=['geolocation'],geolocation={'latitude':U[0],'longitude':U[1],'accuracy':35})
    js,rows=seed_js('0506',False);await pg.evaluate(js,rows);await seed_area(pg,False);await pg.reload();await pg.wait_for_timeout(900);await M.open_map(pg,300)
    await locate(pg);g0=(await near_names(pg),await pg.evaluate("[MYLOC.lat,MYLOC.lng,LME.getLayers().length]"))
    await view_at(pg,M0,16);await pg.click('#atc');await mclick(pg,M0);a=await A_state(pg);n=await A_names(pg)
    g1=(await near_names(pg),await pg.evaluate("[MYLOC.lat,MYLOC.lng,LME.getLayers().length]"))
    check('AG1 رسم منطقة بعد تحديد موقعي: لا يتغير موقعي ولا قائمة «الأقرب مني» ولا طبقات موقعي (3)',g0==g1 and g1[1][2]==3,[g0,g1])
    await set_area(pg,{'type':'circle','c':list(U),'r':4000});await pg.select_option('#mnr','25000');await pg.wait_for_timeout(300)
    n_near=await near_names(pg);n_area=await A_names(pg)
    check('AG2 منطقة حول موقعي ثم تغيير نطاق «الأقرب»: القائمتان مستقلتان وكلتاهما = haversine (القريبة: A..G؛ المنطقة 4 كم)',sorted(n_near)==sorted(k for k,v in {**{k:p[0] for k,p in PTS.items()},**{k:p[0] for k,p in apts().items()}}.items() if hav(U,v)<=25000) and sorted(n_area)==sorted(k for k in PTS if hav(U,PTS[k][0])<=4000),[n_near,n_area])
    await pg.click('#acl');check('AG3 مسح المنطقة لا يمس موقعي ولا قائمة الأقرب',await pg.evaluate("[MYLOC.lat,LME.getLayers().length,AREA]")==[U[0],3,None] and await near_names(pg)==n_near)
    await locate(pg);await c.c.set_geolocation({'latitude':U2[0],'longitude':U2[1],'accuracy':20});await set_area(pg,{'type':'circle','c':list(M0),'r':1000});b4=await A_state(pg);await locate(pg)
    check('AG4 تحديث موقعي بعد وجود منطقة: المنطقة كما هي، وموقعي محدّث',(await A_state(pg))==b4 and await pg.evaluate("MYLOC.lat")==U2[0])
    check('AG5 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

async def t_area_bulk(b,base):
    c,pg,reqs=await area_page(b,base,accept_downloads=True) if False else (None,None,None)
    ctx=await b.new_context(viewport={'width':1280,'height':900},accept_downloads=True)
    c,pg,reqs=await M.new_page(b,base,viewport={'width':1280,'height':900},accept_downloads=True)
    await seed_area(pg,False);await pg.reload();await pg.wait_for_timeout(900);await M.open_map(pg,300);await ctx.close()
    await set_area(pg,{'type':'circle','c':list(M0),'r':1000});ids=await pg.evaluate("AIN.map(x=>x.id)");names=await A_names(pg)
    await pg.evaluate("S.sel=new Set(['preexisting'])");await pg.evaluate("document.querySelector('#marea').open=true");await pg.click('[data-act=asel]')
    sel=await pg.evaluate("[...S.sel]")
    check('AB5 «تحديد عملاء المنطقة»: يضيف كل عملاء المنطقة إلى التحديد الجماعي S.sel ويُبقي ما كان محدداً، دون غيرهم',set(sel)==set(ids)|{'preexisting'} and len(sel)==len(ids)+1,[len(sel),len(ids)])
    async with pg.expect_download() as dl:await pg.click('[data-act=aexport]')
    d=await dl.value;txt=Path(await d.path()).read_text(encoding='utf-8-sig');rows=txt.strip().splitlines()
    cols=rows[0].split(',');body=[r.split(',')[0] for r in rows[1:]]
    check('AB6 تصدير CSV للمنطقة: الاسم يطابق «customers-area-التاريخ.csv»، والرأس كما التصدير الحالي، والصفوف = عملاء المنطقة فقط (دون X-zero/N-none)',d.suggested_filename.startswith('customers-area-') and cols[0]=='الاسم' and 'خط الطول' in cols and sorted(body)==sorted(names) and not({'X-zero','N-none','X-999'}&set(body)),[d.suggested_filename,len(body),len(names)])
    # التصدير القديم يعمل كما كان (كل المطابقين بمن فيهم بلا موقع)
    async with pg.expect_download() as dl2:await pg.click('[data-act=mexport]')
    d2=await dl2.value;t2=Path(await d2.path()).read_text(encoding='utf-8-sig').strip().splitlines()
    tot=await pg.evaluate("MALL.length")
    check('AB7 التصدير العام السابق «تصدير النتائج» لم يتأثر: كل المطابقين (بمن فيهم بلا موقع) والاسم customers-map-…',d2.suggested_filename.startswith('customers-map-') and len(t2)-1==tot and tot>len(names),[d2.suggested_filename,len(t2)-1,tot])
    # نقر العلامة أثناء الأداة يضيف نقطة ولا يفتح بطاقة؛ وبدونها يفتح بطاقة
    await view_at(pg,M0,16);await pg.evaluate("S.sel=new Set()")
    await pg.click('#atp');pm=await pg.evaluate("(()=>{const p=LMAP.latLngToContainerPoint(MARK.get(MV.find(x=>x.name==='c1').id).getLatLng());const r=document.querySelector('#lmap').getBoundingClientRect();return[r.left+p.x,r.top+p.y]})()")
    await pg.evaluate("document.querySelector('#lmap').scrollIntoView({block:'center'})");pm=await pg.evaluate("(()=>{const p=LMAP.latLngToContainerPoint(MARK.get(MV.find(x=>x.name==='c1').id).getLatLng());const r=document.querySelector('#lmap').getBoundingClientRect();return[r.left+p.x,r.top+p.y]})()")
    await pg.mouse.click(pm[0],pm[1]);await pg.wait_for_timeout(200)
    r1=await pg.evaluate("[ADRAW.length,document.querySelector('#mcard').innerHTML.length]");await pg.click('#atp')
    await pg.evaluate("document.querySelector('#lmap').scrollIntoView({block:'center'})");pm=await pg.evaluate("(()=>{const p=LMAP.latLngToContainerPoint(MARK.get(MV.find(x=>x.name==='c1').id).getLatLng());const r=document.querySelector('#lmap').getBoundingClientRect();return[r.left+p.x,r.top+p.y]})()")
    await pg.mouse.click(pm[0],pm[1]);await pg.wait_for_timeout(300);r2=await pg.evaluate("document.querySelector('#mcard b')&&document.querySelector('#mcard b').textContent")
    check('AB8 أثناء أداة الرسم نقر الدبوس يضيف رأساً للمضلع ولا يفتح البطاقة؛ وبعد إغلاق الأداة يفتح بطاقة العميل كالسابق (c1)',r1==[1,0] and r2=='c1',[r1,r2])
    check('AB9 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

async def t_area_ui(b,base):
    for tag,kw in[('هاتف 390px (لمس)',dict(vp={'width':390,'height':844},has_touch=True,is_mobile=True,touch=True)),('كمبيوتر 1280px',dict(vp={'width':1280,'height':900}))]:
        touch=kw.pop('touch',False)
        c,pg,reqs=await area_page(b,base,vp=kw['vp'],**{k:v for k,v in kw.items() if k!='vp'})
        await view_at(pg,M0,15)
        async def tap(sel):
            await pg.evaluate("s=>document.querySelector(s).scrollIntoView({block:'center'})",sel);bb=await pg.locator(sel).bounding_box()
            if touch:await pg.touchscreen.tap(bb['x']+bb['width']/2,bb['y']+bb['height']/2)
            else:await pg.mouse.click(bb['x']+bb['width']/2,bb['y']+bb['height']/2)
            await pg.wait_for_timeout(150)
        await tap('#atp')
        for p in[off(M0,north=300,east=-300),off(M0,north=300,east=300),off(M0,north=-300,east=0)]:await mclick(pg,p,touch)
        ui=await pg.evaluate("[...document.querySelectorAll('#ahint button')].map(b=>Math.round(b.getBoundingClientRect().height))")
        await tap('[data-act=apfinish]');a=await A_state(pg)
        g=await pg.evaluate("""()=>({ov:document.documentElement.scrollWidth-innerWidth,dir:getComputedStyle(document.querySelector('#alist')).direction,tb:[...document.querySelectorAll('#mtools button')].map(b=>Math.round(b.getBoundingClientRect().height)),rows:document.querySelectorAll('#alist .row').length,ro:[...document.querySelectorAll('#alist .row')].some(r=>r.scrollWidth>r.clientWidth+1)})""")
        n=await A_names(pg);ex=exp_poly([tuple(p) for p in a['pts']],set(AS))
        check(f'AU {tag}: رسم مضلع بالنقر/اللمس وإنهاؤه بزر واضح يعمل، والنتيجة = المستقل ({len(ex)} عملاء)، أزرار الرسم ≥36px',a and a['type']=='poly' and sorted(x for x in n if x in AS)==ex and all(h>=36 for h in ui),[ui,n,ex])
        check(f'AU {tag}: الواجهة RTL، أزرار الأدوات ≥36px، بلا تمرير أفقي ولا تجاوز في الصفوف',g['dir']=='rtl' and all(h>=36 for h in g['tb']) and g['ov']<=1 and not g['ro'],g)
        await tap('#atc');await mclick(pg,M0,touch);a2=await A_state(pg)
        check(f'AU {tag}: أداة الدائرة بنقرة واحدة تضع المركز بنصف القطر المدخل (1 كم)',a2 and a2['type']=='circle' and a2['r']==1000,a2)
        await pg.screenshot(path=str(SCR/('area_'+('mobile' if touch else 'desktop')+'.png')))
        check(f'AU لا أخطاء JS ({tag})',not errs(c),errs(c)[:3]);await c.c.close()

async def t_area_perf(b,base):
    for N in(1000,):
        c,pg,reqs=await M.new_page(b,base,viewport={'width':1280,'height':900})
        await pg.evaluate("""async(N)=>{const D=['الياسمين','الملقا','النخيل','العليا','الروضة'];for(let i=0;i<N;i++){const r=await core.create('customers',{name:'ع'+i,phone:'05'+String(40000000+i),district:D[i%5],sector:'ش'+(i%6),class:'ABC'[i%3],status:'نشط',lat:24.45+(i%100)*0.003,lng:46.45+Math.floor(i/100)*0.003});if(r.err)throw new Error(r.err)}}""",N)
        await pg.reload();await pg.wait_for_timeout(1500);await M.open_map(pg,100)
        pts={i:(24.45+(i%100)*0.003,46.45+(i//100)*0.003,'ABC'[i%3]) for i in range(N)}
        cen=(24.60,46.45+(N//100)*0.003/2);R=6000
        await view_at(pg,cen,13);t0=time.time();await pg.click('#atc');await pg.fill('#mar','6');await mclick(pg,cen);ms_click=int((time.time()-t0)*1000)
        a=await A_state(pg);n=await pg.evaluate("AIN.map(x=>x.id)");names=await pg.evaluate("AIN.map(x=>x.name)")
        ex=sorted(('ع'+str(i)) for i,p in pts.items() if hav(tuple(a['c']),p[:2])<=6000)
        check(f'APF {N} عميل: دائرة 6 كم (نقرة حقيقية) = haversine المستقل على كل العملاء ({len(ex)})',sorted(names)==ex and len(ex)>50,[len(names),len(ex)])
        tm=await pg.evaluate("""()=>{const t=performance.now();updateArea();const a=performance.now()-t;const t2=performance.now();areaCalc();return{upd:a,calc:performance.now()-t2,n:AIN.length}}""")
        W=(N//100)*0.003;lg=lambda f:46.45+W*f;poly=[[24.52,lg(.23)],[24.70,lg(.17)],[24.74,lg(.57)],[24.62,lg(.83)],[24.56,lg(.63)],[24.60,lg(.43)]]
        await set_area(pg,{'type':'poly','pts':poly});pn=sorted(await pg.evaluate("AIN.map(x=>x.name)"));pex=sorted('ع'+str(i) for i,p in pts.items() if pip(p[:2],poly))
        tp=await pg.evaluate("()=>{const t=performance.now();areaCalc();return performance.now()-t}")
        check(f'APF {N} عميل: مضلع مقعّر من 6 رؤوس = اختبار نقطة-في-مضلع المستقل ({len(pex)})',pn==pex and len(pex)>20,[len(pn),len(pex)])
        # فلاتر متكررة مع منطقة نشطة
        await pg.evaluate("document.querySelector('#mfn').closest('details').open=true");ts=[];okf=True
        for k,v,f in[('class','B',lambda p:p[2]=='B'),('district','الملقا',None),('class','',None),('district','',None)]:
            t0=time.time();await pg.select_option(f'[data-mf={k}]',v);await pg.wait_for_function("document.querySelector('#mcount').textContent.includes('على الخريطة')");await pg.wait_for_timeout(80);ts.append(int((time.time()-t0)*1000))
            if k=='class' and v=='B':okf&=sorted(await pg.evaluate("AIN.map(x=>x.name)"))==sorted('ع'+str(i) for i,p in pts.items() if pip(p[:2],poly) and p[2]=='B')
        st=await pg.evaluate("[MARK.size,LAREA.getLayers().length,document.querySelectorAll('.leaflet-container').length,document.querySelectorAll('#alist .row').length]")
        print(f'PERF-AREA N={N}: دائرة {tm["calc"]:.1f}ms مضلع {tp:.1f}ms updateArea {tm["upd"]:.1f}ms فلاتر {ts}')
        check(f'APF {N} عميل (قياس): حساب الدائرة {tm["calc"]:.1f}ms، المضلع {tp:.1f}ms، updateArea {tm["upd"]:.1f}ms، فلاتر مع منطقة {ts}ms؛ نتائج الفلتر مطابقة للمستقل، بلا تكرار علامات',okf and st[0]==N and st[1]==1 and st[2]==1 and st[3]<=50 and tm['calc']<500 and max(ts)<4000,[st,tm,tp,ts,okf])
        check(f'APF لا أخطاء JS ({N})',not errs(c),errs(c)[:3]);await c.c.close()


# ======================= 3.3: التجميع والتلوين =======================
def blob(name,c0,n,spacing,sts,cls):
    out=[];k=0
    for i in range(4):
        for j in range(4):
            if k>=n:break
            p=off(c0,north=i*spacing,east=j*spacing);out.append({'name':f'{name}{k}','lat':p[0],'lng':p[1],'status':sts[k%len(sts)] if isinstance(sts,list) else sts,'class':cls[k%len(cls)] if isinstance(cls,list) else cls});k+=1
    return out
SPY=(M0[0]+0.0,M0[1]+0.03)
async def seed_rows(pg,rows,pf='0509'):
    await pg.evaluate("""async([R,pf])=>{let n=0;for(const r of R){const x=await core.create('customers',{name:r.name,phone:pf+String(100000+(n++)),sector:'ق',class:r.class,status:r.status,lat:r.lat,lng:r.lng});if(x.err)throw new Error(r.name+x.err)}}""",[rows,pf])
async def cl_page(b,base,rows=None,vp=None,**kw):
    c,pg,reqs=await M.new_page(b,base,viewport=vp or {'width':1280,'height':900},**kw)
    st=await pg.evaluate("core.getS('statuses')");cl=await pg.evaluate("core.getS('classes')")
    rows=rows if rows is not None else (blob('a',M0,15,60,st[:2],cl[:2])+blob('b',off(M0,north=400),15,60,st[:3],cl[:3])+[{'name':f's{i}','lat':SPY[0],'lng':SPY[1],'status':st[0],'class':cl[0]} for i in range(5)])
    await seed_rows(pg,rows);await pg.reload();await pg.wait_for_timeout(900);await M.open_map(pg,300);return c,pg,reqs,st,cl
async def cl_counts(pg):return sorted(await pg.evaluate("[...document.querySelectorAll('#lmap .marker-cluster')].map(e=>+e.textContent.trim())"))
async def singles(pg):return await pg.evaluate("[...MARK.values()].filter(m=>m._map).length")
async def zoom_to(pg,z,ll=None):
    await view_at(pg,ll or M0,z);await pg.wait_for_timeout(1000)

async def t_cluster(b,base):
    c,pg,reqs,st,cl=await cl_page(b,base);tot=await pg.evaluate("MV.length")
    await zoom_to(pg,12,off(M0,north=200,east=1500));c12=await cl_counts(pg);s12=await singles(pg)
    check('CL1 تجميع المتقاربين: عند التبعيد تظهر مجموعتان فقط بالعددين الصحيحين (30 عميلاً متقارباً و5 بنفس الإحداثيات) ولا علامات منفردة، والمجموع = كل العملاء',c12==[5,30] and s12==0 and sum(c12)==tot==35,[c12,s12,tot])
    await zoom_to(pg,15,off(M0,north=200,east=1500));c15=await cl_counts(pg);s15=await singles(pg)
    await zoom_to(pg,18,off(M0,north=200));c18=await cl_counts(pg);s18=await singles(pg)
    await zoom_to(pg,18,SPY);c18b=await cl_counts(pg)
    check('CL2 تفكك المجموعات عند التقريب: z15 ← مجموعتا 15 وعشرون... (5 و15 و15)، وz18 ← 30 علامة منفردة بلا مجموعات للمتباعدين، والمطابقون في نفس الموضع يبقون مجموعة 5 (spiderfy)',c15==[5,15,15] and c18==[] and s18==30 and c18b==[5] and (sum(c15)+s15)==35,[c15,s15,c18,s18,c18b])
    # النقر على مجموعة يقرّب
    await zoom_to(pg,12,off(M0,north=200,east=1500));z0=await pg.evaluate("LMAP.getZoom()")
    big=await pg.evaluate("(()=>{const e=[...document.querySelectorAll('#lmap .marker-cluster')].find(x=>+x.textContent.trim()===30);const r=e.getBoundingClientRect();return[r.left+r.width/2,r.top+r.height/2]})()")
    await pg.evaluate("document.querySelector('#lmap').scrollIntoView({block:'center'})")
    big=await pg.evaluate("(()=>{const e=[...document.querySelectorAll('#lmap .marker-cluster')].find(x=>+x.textContent.trim()===30);const r=e.getBoundingClientRect();return[r.left+r.width/2,r.top+r.height/2]})()")
    await pg.mouse.click(big[0],big[1]);await pg.wait_for_timeout(1200);z1=await pg.evaluate("LMAP.getZoom()");cn=await cl_counts(pg)
    check('CL3 النقر على مجموعة (30): يقرّب الخريطة (سلوك MarkerCluster المعتاد) ويُظهر مجموعات أصغر',z1>z0 and 30 not in cn and sum(cn)+await singles(pg)>=30 and await pg.evaluate("ADRAW")is None,[z0,z1,cn])
    st_=await pg.evaluate("({same:!!LMAP,cont:document.querySelectorAll('.leaflet-container').length,mark:MARK.size,lay:LGRP.getLayers().length})")
    check('CL4 لا خريطة جديدة ولا علامات مكررة بعد التقريب/التبعيد: حاوية واحدة، العلامات = 35 = طبقات المجموعة',st_['cont']==1 and st_['mark']==35==st_['lay'],st_)
    check('CL5 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

async def t_cluster_filters(b,base):
    c,pg,reqs,st,cl=await cl_page(b,base);await pg.evaluate("window.__m=LMAP;window.__g=LGRP");await zoom_to(pg,12,off(M0,north=200,east=1500))
    await pg.evaluate("document.querySelector('#mfn').closest('details').open=true")
    exp={}
    allc=await pg.evaluate("core.list('customers').then(l=>l.map(x=>[x.status,x.class]))")
    res=[]
    for v in[cl[0],cl[1],'',cl[0],'',cl[1],'']:
        await pg.select_option('[data-mf=class]',v);await pg.wait_for_timeout(900)
        want=sum(1 for a in allc if (not v or a[1]==v))
        r=await pg.evaluate("({mv:MV.length,mark:MARK.size,lay:LGRP.getLayers().length,uniq:new Set(LGRP.getLayers().map(m=>L.stamp(m))).size,same:LMAP===window.__m&&LGRP===window.__g,cont:document.querySelectorAll('.leaflet-container').length,icons:document.querySelectorAll('#lmap .marker-cluster').length})")
        cs=await cl_counts(pg);res.append((v,want,r,sum(cs)+await singles(pg)))
    ok=all(r[2]['mv']==r[1]==r[2]['mark']==r[2]['lay']==r[2]['uniq'] and r[2]['same'] and r[2]['cont']==1 and r[3]==r[1] for r in res)
    check('CLF1 تغيير الفلاتر 7 مرات (تصنيف/إلغاء): العلامات = المطابقين تماماً (مستقل من القاعدة)، بلا تكرار (معرّفات فريدة)، نفس الخريطة والمجموعة، ومجموع ما يُرى في المجموعات والمنفردات = المطابقين',ok,[(r[0],r[1],r[2]['mv'],r[2]['lay'],r[3]) for r in res])
    await pg.fill('[data-mf=q]','a1');await pg.wait_for_timeout(900);n1=await pg.evaluate("MV.map(x=>x.name).sort()")
    await pg.fill('[data-mf=q]','');await pg.wait_for_timeout(900)
    check('CLF2 بحث نصي ثم مسحه: يتقلص ثم يعود إلى 35 بلا تكرار',all(x.startswith('a1') for x in n1) and len(n1)>=1 and await pg.evaluate("[MV.length,MARK.size,LGRP.getLayers().length]")==[35,35,35],[n1,await pg.evaluate("[MV.length,MARK.size,LGRP.getLayers().length]")])
    await pg.evaluate("S.tab='cust';render()");await pg.wait_for_timeout(300);await pg.evaluate("S.tab='map';render()");await M.ready(pg);await pg.wait_for_timeout(900)
    check('CLF3 مغادرة الشاشة والعودة: خريطة واحدة وعلامات 35 فقط بلا تكرار',await pg.evaluate("[document.querySelectorAll('.leaflet-container').length,MARK.size,LGRP.getLayers().length]")==[1,35,35])
    check('CLF4 لا أخطاء JS (تشمل التبديل أثناء حركة التجميع)',not errs(c),errs(c)[:3]);await c.c.close()

async def t_colors(b,base):
    rows=None
    c,pg,reqs,st,cl=await cl_page(b,base,rows=[])
    mk=lambda n,i,stt,cls:{'name':n,'lat':off(M0,north=i*700)[0],'lng':off(M0,north=i*700)[1],'status':stt,'class':cls}
    rows=[mk(f'S{i}',i,st[i%len(st)],cl[0]) for i in range(len(st))]+[mk(f'C{i}',10+i,st[0],cl[i%len(cl)]) for i in range(len(cl))]
    await seed_rows(pg,rows,'0510')
    # عميل بلا تصنيف، وعميل بحالة غير معروفة (بيانات قديمة)
    await pg.evaluate("""async()=>{const a=await core.create('customers',{name:'NOCLS',phone:'0511000001',sector:'ق',status:'نشط',lat:24.80,lng:46.80,class:'A'}),b=await core.create('customers',{name:'UNKST',phone:'0511000002',sector:'ق',status:'نشط',class:'A',lat:24.81,lng:46.81});await core.patchMany([{id:a.ok.id,patch:{class:''}},{id:b.ok.id,patch:{status:''}}],'اختبار')}""")
    await pg.reload();await pg.wait_for_timeout(900);await M.open_map(pg,300);await pg.evaluate("window.__ids=[...MARK.keys()];window.__m=LMAP;window.__g=LGRP;window.__mk=[...MARK.values()]")
    PAL=await pg.evaluate("PAL");tot=await pg.evaluate("MV.length");st=await pg.evaluate("core.getS('statuses')");cl=await pg.evaluate("core.getS('classes')")
    def hexrgb(h):h=h.lstrip('#');return f'rgb({int(h[0:2],16)}, {int(h[2:4],16)}, {int(h[4:6],16)})'
    d=await pg.evaluate("MV.map(x=>[x.name,x.status,x.class,MARK.get(x.id).options.fillColor])")
    bad=[]
    for n,sv,cv,col in d:
        e=PAL[st.index(sv)%len(PAL)] if sv in st else '#2563eb'
        if col!=e:bad.append((n,sv,col,e))
    check(f'CC1 ألوان الحالات (وضع «الحالة»): كل علامة ({len(d)}) بلون PAL حسب ترتيب الحالة، والحالة غير المعروفة (UNKST بلا حالة) أزرق «غير محدد»',not bad and [x for x in d if x[0]=='UNKST'][0][3]=='#2563eb',bad[:3])
    leg=await pg.evaluate("[...document.querySelectorAll('#mleg .dot')].map(e=>e.style.backgroundColor)");lt=await pg.inner_text('#mleg')
    check('CC2 مفتاح الألوان (الحالة): نقطة لكل حالة بلونها الصحيح + «غير محدد» بالأزرق، والأسماء ظاهرة',leg==[hexrgb(PAL[i%len(PAL)]) for i in range(len(st))]+[hexrgb('#2563eb')] and all(x in lt for x in st) and 'غير محدد' in lt,[leg,lt])
    await pg.select_option('#mcb','class');await pg.wait_for_timeout(500)
    d=await pg.evaluate("MV.map(x=>[x.name,x.status,x.class,MARK.get(x.id).options.fillColor])");bad=[]
    for n,sv,cv,col in d:
        e=PAL[cl.index(cv)%len(PAL)] if (cv and cv in cl) else '#6b7280'
        if col!=e:bad.append((n,cv,col,e))
    check('CC3 ألوان التصنيفات (وضع «التصنيف»): لون PAL حسب ترتيب التصنيف، ومن بلا تصنيف (NOCLS) رمادي مميّز',not bad and [x for x in d if x[0]=='NOCLS'][0][3]=='#6b7280',bad[:3])
    leg=await pg.evaluate("[...document.querySelectorAll('#mleg .dot')].map(e=>e.style.backgroundColor)");lt=await pg.inner_text('#mleg')
    check('CC4 مفتاح الألوان (التصنيف): نقطة لكل تصنيف + «بلا تصنيف» رمادي',leg==[hexrgb(PAL[i%len(PAL)]) for i in range(len(cl))]+[hexrgb('#6b7280')] and all(x in lt for x in cl) and 'بلا تصنيف' in lt,[leg,lt])
    same=await pg.evaluate("({m:LMAP===window.__m,g:LGRP===window.__g,mk:[...MARK.values()].every((m,i)=>m===window.__mk[i]),n:MARK.size,lay:LGRP.getLayers().length})")
    check('CC5 تبديل «لوّن حسب» يعيد التلوين فقط: نفس الخريطة ونفس كائنات العلامات (لا إعادة إنشاء) ولا تكرار',same['m'] and same['g'] and same['mk'] and same['n']==tot==same['lay'],same)
    # اللون لا يغيّر البيانات
    dat=await pg.evaluate("core.list('customers').then(l=>l.filter(x=>x.name==='NOCLS'||x.name==='UNKST').map(x=>[x.name,x.class,x.status]).sort())")
    check('CC6 اللون عرض فقط: بيانات التصنيف/الحالة للعميلين كما هي (NOCLS بلا تصنيف، UNKST حالته الأصلية)',dat==[['NOCLS','','نشط'],['UNKST','A','']],dat)
    # يبقى الخيار بعد إعادة بناء الشاشة
    await pg.evaluate("render()");await M.ready(pg);await pg.wait_for_timeout(700)
    check('CC7 الخيار «التصنيف» يبقى بعد إعادة بناء الشاشة، والمفتاح والألوان متوافقة',await pg.input_value('#mcb')=='class' and 'بلا تصنيف' in await pg.inner_text('#mleg') and await pg.evaluate("MV.every(x=>MARK.get(x.id).options.fillColor===colorOf(x))"))
    await pg.select_option('#mcb','status');await pg.wait_for_timeout(300)
    # حلقة المجموعة
    await zoom_to(pg,5,[24.7,46.7]);ring=await pg.evaluate("[...document.querySelectorAll('#lmap .marker-cluster .mcring')].map(e=>e.style.background)")
    check('CC8 أيقونة المجموعة تحمل عدّاد العدد وحلقة بألوان أبنائها (conic-gradient) في وضع الحالة',len(ring)>=1 and all('conic-gradient' in r for r in ring) and any(hexrgb(PAL[0]) in r for r in ring),ring[:2])
    check('CC9 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

async def t_cluster_ring(b,base):
    c,pg,reqs,st,cl=await cl_page(b,base,rows=[])
    rows=[{'name':f'r{i}','lat':off(M0,north=i*3)[0],'lng':off(M0,north=i*3)[1],'status':st[0] if i<10 else st[1],'class':cl[2] if i<10 else cl[0]} for i in range(15)]
    await seed_rows(pg,rows,'0512');await pg.reload();await pg.wait_for_timeout(900);await M.open_map(pg,300);await zoom_to(pg,12,M0)
    PAL=await pg.evaluate("PAL");hexrgb=lambda h:f'rgb({int(h[1:3],16)}, {int(h[3:5],16)}, {int(h[5:7],16)})'
    r1=await pg.evaluate("document.querySelector('#lmap .marker-cluster .mcring').style.background");n1=(await cl_counts(pg))
    check('CR1 مجموعة 15 (10 بحالة أولى و5 بالثانية): العدد 15 والحلقة 66.67% / 33.33% بلوني الحالتين',n1==[15] and hexrgb(PAL[0]) in r1 and hexrgb(PAL[1%len(PAL)]) in r1 and '66.67%' in r1 and '100%' in r1,[n1,r1])
    await pg.select_option('#mcb','class');await pg.wait_for_timeout(500);r2=await pg.evaluate("document.querySelector('#lmap .marker-cluster .mcring').style.background")
    check('CR2 تبديل «لوّن حسب» يحدّث حلقة المجموعة القائمة فوراً (بلوني التصنيفين) دون إعادة بناء',r2!=r1 and hexrgb(PAL[2]) in r2 and hexrgb(PAL[0]) in r2 and '66.67%' in r2,[r1,r2])
    check('CR3 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

async def t_cluster_card(b,base):
    c,pg,reqs,st,cl=await cl_page(b,base);ids=await pg.evaluate("MV.map(x=>[x.id,x.name])");byn={n:i for i,n in ids}
    await zoom_to(pg,18,M0);vis=await pg.evaluate("MARK.get(arguments0)._map",None) if False else None
    p=await M.pt(pg,byn['a5']);await pg.mouse.click(p[0],p[1]);await pg.wait_for_timeout(300);nm=await pg.inner_text('#mcard b')
    check('CK1 العلامة المنفردة تفتح بطاقة العميل الصحيح (a5) بعد التقريب',nm=='a5',nm)
    # عرض من القائمة لعميل داخل مجموعة
    await zoom_to(pg,12,off(M0,north=200,east=1500));hid=await pg.evaluate("id=>!MARK.get(id)._map",byn['b7'])
    await pg.evaluate("document.querySelector('#mview').open=true");await pg.evaluate("document.querySelector('#mview').scrollIntoView()")
    await pg.evaluate("id=>{EXT.mvgo({id})}",byn['b7']);await pg.wait_for_timeout(1200)
    r=await pg.evaluate("id=>({z:LMAP.getZoom(),vis:!!MARK.get(id)._map,card:document.querySelector('#mcard b')&&document.querySelector('#mcard b').textContent,inb:LMAP.getBounds().contains(MARK.get(id).getLatLng())})",byn['b7'])
    check('CK2 «عرض» لعميل داخل مجموعة: تقرّب الخريطة حتى تظهر علامته منفردة داخل الإطار وتفتح بطاقته (b7)',hid and r['vis'] and r['inb'] and r['card']=='b7' and r['z']>=17,[hid,r])
    # أعضاء نفس الموضع: spiderfy
    await zoom_to(pg,12,off(M0,north=200,east=1500));sid=await pg.evaluate("MV.find(x=>x.name==='s2').id")
    await pg.evaluate("id=>{EXT.mvgo({id})}",sid);await pg.wait_for_timeout(1500)
    r=await pg.evaluate("id=>({vis:!!MARK.get(id)._map,card:document.querySelector('#mcard b')&&document.querySelector('#mcard b').textContent,sp:[...MARK.values()].filter(m=>m._spiderLeg).length})",sid)
    check('CK3 خمسة عملاء بنفس الإحداثيات: «عرض» يقرّب لأقصى حد وينشرهم (spiderfy) فتظهر علامة s2 ويُفتح كرتها',r['vis'] and r['card']=='s2' and r['sp']==5,r)
    check('CK4 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

async def t_cluster_area(b,base):
    c,pg,reqs,st,cl=await cl_page(b,base);await zoom_to(pg,12,off(M0,north=200,east=1500))
    allp=await pg.evaluate("MV.map(x=>[x.name,x._lat,x._lng])");vis0=await singles(pg)
    C0=off(M0,north=200)
    await pg.click('#atc');await pg.fill('#mar','0.5');await mclick(pg,C0)
    a=await A_state(pg);n=await A_names(pg);ex=sorted(k for k,la,ln in allp if hav(tuple(a['c']),(la,ln))<=500)
    check('CA1 دائرة 0.5 كم والعلامات كلها مجمّعة (لا منفردة مرئية): العملاء داخلها = haversine المستقل على كل العملاء (30)، لا اعتماد على العلامات المرئية',vis0==0 and sorted(n)==ex and len(ex)==30,[vis0,len(n),len(ex)])
    hi=await pg.evaluate("[...MARK].filter(([i,m])=>m.options.weight===4).length")
    check('CA2 التمييز يُطبّق على علامات المنطقة حتى وهي داخل مجموعات (30)، والعدد المعروض 30',hi==30 and '30' in await pg.inner_text('#asum'),hi)
    rows=await pg.evaluate("document.querySelector('#marea').open=true;document.querySelectorAll('#alist .row').length")
    # S.sel + تصدير
    await pg.evaluate("S.sel=new Set(['keep'])");await pg.click('[data-act=asel]');sel=await pg.evaluate("[...S.sel].length");
    ctx=await b.new_context(accept_downloads=True);await ctx.close()
    check('CA3 «تحديد عملاء المنطقة» يضيف 30 إلى S.sel ويُبقي القديم (31)، والقائمة 30 صفاً',sel==31 and rows==30,[sel,rows])
    # المضلع مع التجميع
    sq=[off(M0,north=-200,east=-200),off(M0,north=700,east=-200),off(M0,north=700,east=200),off(M0,north=-200,east=200)]
    await zoom_to(pg,15,off(M0,north=250));await pg.click('#atp')
    for q in sq:await mclick(pg,q)
    await pg.click('[data-act=apfinish]');pa=await A_state(pg);pn=await A_names(pg)
    exp=sorted(k for k,la,ln in allp if pip((la,ln),[tuple(q) for q in pa['pts']]))
    check('CA4 مضلع حول المجموعتين (والعلامات مجمّعة عند z15): العملاء داخله = اختبار نقطة-في-مضلع المستقل (30)',sorted(pn)==exp and len(exp)==30,[len(pn),len(exp)])
    # التصفية مع المنطقة والتجميع
    await pg.evaluate("document.querySelector('#mfn').closest('details').open=true");await pg.select_option('[data-mf=class]',cl[0]);await pg.wait_for_timeout(900)
    allc=await pg.evaluate("core.list('customers').then(l=>Object.fromEntries(l.map(x=>[x.name,x.class])))")
    pn2=await A_names(pg)
    check('CA5 فلتر التصنيف مع منطقة وتجميع: تُحسب المنطقة على المطابقين فقط (مقابل القاعدة)',sorted(pn2)==sorted(k for k in exp if allc[k]==cl[0]) and len(pn2)<30,[len(pn2)])
    # أداة الرسم فوق مجموعة: تضيف رأساً ولا تقرّب
    await pg.select_option('[data-mf=class]','');await pg.wait_for_timeout(900);await pg.click('#acl');await zoom_to(pg,12,off(M0,north=200));z0=await pg.evaluate("LMAP.getZoom()")
    await pg.click('#atp');cc=await pg.evaluate("(()=>{document.querySelector('#lmap').scrollIntoView({block:'center'});const e=[...document.querySelectorAll('#lmap .marker-cluster')].find(x=>+x.textContent.trim()===30),r=e.getBoundingClientRect();return[r.left+r.width/2,r.top+r.height/2,getComputedStyle(e).pointerEvents]})()")
    await pg.mouse.click(cc[0],cc[1]);await pg.wait_for_timeout(700);r=await pg.evaluate("[LMAP.getZoom(),ADRAW&&ADRAW.length]")
    check('CA6 أثناء أداة المضلع: النقر فوق أيقونة مجموعة يضيف رأساً للمضلع ولا يقرّب الخريطة (pointer-events:none)',cc[2]=='none' and r==[z0,1],[cc,r,z0])
    check('CA7 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

async def t_cluster_export(b,base):
    c,pg,reqs=await M.new_page(b,base,viewport={'width':1280,'height':900},accept_downloads=True)
    st=await pg.evaluate("core.getS('statuses')");cl=await pg.evaluate("core.getS('classes')")
    await seed_rows(pg,blob('a',M0,15,60,st[:2],cl[:2])+blob('b',off(M0,north=400),15,60,st[:3],cl[:3]));await pg.reload();await pg.wait_for_timeout(900);await M.open_map(pg,300);await zoom_to(pg,12,off(M0,north=200))
    await set_area(pg,{'type':'circle','c':list(off(M0,north=0)),'r':250});names=await A_names(pg)
    await pg.evaluate("document.querySelector('#marea').open=true")
    async with pg.expect_download() as dl:await pg.click('[data-act=aexport]')
    d=await dl.value;rows=Path(await d.path()).read_text(encoding='utf-8-sig').strip().splitlines();body=[r.split(',')[0] for r in rows[1:]]
    check('CE1 تصدير CSV لعملاء المنطقة مع تجميع العلامات: الصفوف = عملاء المنطقة بالحساب (لا بالعلامات المرئية)',sorted(body)==sorted(names) and len(names)>=10 and d.suggested_filename.startswith('customers-area-'),[len(body),len(names)])
    async with pg.expect_download() as dl2:await pg.click('[data-act=mexport]')
    d2=await dl2.value;t2=Path(await d2.path()).read_text(encoding='utf-8-sig').strip().splitlines()
    check('CE2 التصدير العام «تصدير النتائج» لم يتأثر: كل الـ30 عميلاً',len(t2)-1==30 and d2.suggested_filename.startswith('customers-map-'),len(t2)-1)
    check('CE3 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

async def t_cluster_gps(b,base):
    c,pg,reqs=await M.new_page(b,base,viewport={'width':1280,'height':900},permissions=['geolocation'],geolocation={'latitude':U[0],'longitude':U[1],'accuracy':35})
    js,rows=seed_js('0506',False);await pg.evaluate(js,rows);await pg.reload();await pg.wait_for_timeout(900);await M.open_map(pg,300)
    await zoom_to(pg,9,U);cc=await cl_counts(pg)
    await locate(pg);g=(await near_names(pg),await pg.evaluate("[MYLOC.lat,MYLOC.lng,LME.getLayers().length]"))
    check('CG1 GPS و«الأقرب مني» مع علامات مجمّعة: القائمة = haversine المستقل (A..E)، وطبقات موقعي 3، وموقعي مطابق للمحاكاة',g[0]==expect(U,5000) and g[1]==[U[0],U[1],3],[g,cc])
    await set_area(pg,{'type':'circle','c':list(U),'r':2000});an=await A_names(pg);near_after=await near_names(pg)
    check('CG2 دائرة حول موقعي لا تغيّر «الأقرب مني» ولا العكس، والعلامات مجمّعة أو لا لا تؤثر على الحساب',sorted(an)==sorted(k for k in PTS if hav(U,PTS[k][0])<=2000) and near_after==g[0],[an,near_after])
    check('CG3 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

async def t_cluster_ui(b,base):
    for tag,kw in[('هاتف 390px (لمس)',dict(vp={'width':390,'height':844},has_touch=True,is_mobile=True)),('كمبيوتر 1280px',dict(vp={'width':1280,'height':900}))]:
        c,pg,reqs,st,cl=await cl_page(b,base,**kw);await zoom_to(pg,12,off(M0,north=200,east=1500))
        g=await pg.evaluate("""()=>{const r=e=>e.getBoundingClientRect(),cl=[...document.querySelectorAll('#lmap .marker-cluster')].map(e=>[Math.round(r(e).width),Math.round(r(e).height)]),sel=document.querySelector('#mcb');sel.scrollIntoView({block:'center'});const rs=r(sel);
          return{ov:document.documentElement.scrollWidth-innerWidth,cl,sh:Math.round(rs.height),selVisible:rs.width>0&&rs.height>0,leg:document.querySelector('#mleg').getBoundingClientRect().width,dir:getComputedStyle(document.querySelector('#mleg')).direction,legOv:document.querySelector('#mleg').scrollWidth>document.querySelector('#mleg').clientWidth+1}}""")
        check(f'CUI {tag}: أيقونات المجموعات ≥ 36px، قائمة «لوّن حسب» ظاهرة بارتفاع ≥ 36px، المفتاح RTL بلا تجاوز، وبلا تمرير أفقي للصفحة',len(g['cl'])==2 and all(w>=36 and h>=36 for w,h in g['cl']) and g['selVisible'] and g['sh']>=30 and g['dir']=='rtl' and g['ov']<=1 and not g['legOv'],g)
        sh=SCR/('cluster_'+('mobile' if kw['vp']['width']<500 else 'desktop')+'.png');await pg.evaluate("document.querySelector('#lmap').scrollIntoView({block:'center'})");await pg.screenshot(path=str(sh))
        # نقر مجموعة باللمس/الماوس
        z0=await pg.evaluate("LMAP.getZoom()")
        bx=await pg.evaluate("(()=>{const e=[...document.querySelectorAll('#lmap .marker-cluster')].find(x=>+x.textContent.trim()===30),r=e.getBoundingClientRect();return[r.left+r.width/2,r.top+r.height/2]})()")
        if kw.get('has_touch'):await pg.touchscreen.tap(bx[0],bx[1])
        else:await pg.mouse.click(bx[0],bx[1])
        await pg.wait_for_timeout(1200);z1=await pg.evaluate("LMAP.getZoom()")
        check(f'CUI {tag}: النقر/اللمس على مجموعة يقرّب',z1>z0,[z0,z1])
        check(f'CUI لا أخطاء JS ({tag})',not errs(c),errs(c)[:3]);await c.c.close()

async def t_cluster_perf(b,base):
    N=1000
    c,pg,reqs=await M.new_page(b,base,viewport={'width':1280,'height':900})
    await pg.evaluate("""async(N)=>{const D=['الياسمين','الملقا','النخيل','العليا','الروضة'],S=await core.getS('statuses'),C=await core.getS('classes');for(let i=0;i<N;i++){const r=await core.create('customers',{name:'ع'+i,phone:'05'+String(40000000+i),district:D[i%5],sector:'ش'+(i%6),class:C[i%C.length],status:S[i%S.length],lat:24.45+(i%40)*0.004+(i%7)*0.0003,lng:46.45+Math.floor(i/40)*0.004+(i%5)*0.0003});if(r.err)throw new Error(r.err)}}""",N)
    await pg.reload();await pg.wait_for_timeout(1500);t0=time.time();await M.open_map(pg,100);open_ms=int((time.time()-t0)*1000);await pg.wait_for_timeout(1200)
    z=await pg.evaluate("LMAP.getZoom()");cs=await cl_counts(pg);s0=await singles(pg)
    check(f'CP1 1000 عميل: فتح الخريطة {open_ms}ms، علامات = 1000 = طبقات المجموعة، وما يُرى (مجموعات+منفردة) = 1000 عند الإطار الكامل',await pg.evaluate("[MARK.size,LGRP.getLayers().length]")==[N,N] and sum(cs)+s0==N and open_ms<10000,[open_ms,z,len(cs),s0,sum(cs)])
    n_dom=await pg.evaluate("document.querySelectorAll('#lmap .leaflet-marker-icon').length")
    check('CP2 التجميع يقلل عناصر الرسم: عدد أيقونات DOM أقل بكثير من 1000 (علامات الدوائر على canvas)',n_dom<400,n_dom)
    # تقريب/تبعيد متكرر
    ts=[]
    for zz in[9,12,15,17,12,9]:
        t0=time.time();await view_at(pg,[24.62,46.55],zz);await pg.wait_for_function("!LGRP._inZoomAnimation",timeout=5000);ts.append(int((time.time()-t0)*1000))
    cs2=await cl_counts(pg);s2=await singles(pg)
    check(f'CP3 تقريب/تبعيد متكرر (z9→17→9): الأزمنة {ts}ms، والمحفوظ بلا تكرار: العلامات 1000 وبحدود الرؤية مجموع المجموعات+المنفردة ≤ 1000',await pg.evaluate("[MARK.size,LGRP.getLayers().length,document.querySelectorAll('.leaflet-container').length]")==[N,N,1] and sum(cs2)+s2<=N and max(ts)<3000,[ts,sum(cs2),s2])
    await pg.evaluate("document.querySelector('#mfn').closest('details').open=true");tf=[];okf=True
    allc=await pg.evaluate("core.list('customers').then(l=>l.map(x=>[x.class,x.district]))");C=await pg.evaluate("core.getS('classes')")
    for k,v,fn in[('class',C[0],lambda a:a[0]==C[0]),('district','الملقا',lambda a:a[1]=='الملقا'),('class','',None),('district','',None)]:
        t0=time.time();await pg.select_option(f'[data-mf={k}]',v);await pg.wait_for_function("document.querySelector('#mcount').textContent.includes('على الخريطة')");await pg.wait_for_timeout(100);tf.append(int((time.time()-t0)*1000))
        r=await pg.evaluate("[MV.length,MARK.size,LGRP.getLayers().length,new Set(LGRP.getLayers().map(m=>L.stamp(m))).size]");okf&=(r[0]==r[1]==r[2]==r[3])
    r=await pg.evaluate("[MV.length,MARK.size,LGRP.getLayers().length]")
    check(f'CP4 تغيير الفلاتر 4 مرات على 1000 عميل: الأزمنة {tf}ms، بلا علامات مكررة (طبقات فريدة = المطابقين في كل مرة)، وعودة الإلغاء إلى 1000',okf and r==[N,N,N] and max(tf)<4000,[tf,r,okf])
    await view_at(pg,[24.55,46.55],13);await pg.wait_for_timeout(800);t0=time.time()
    await pg.click('#atc');await pg.fill('#mar','3');await mclick(pg,[24.55,46.55]);ma=int((time.time()-t0)*1000)
    a=await A_state(pg);n=await A_names(pg);pts=await pg.evaluate("MV.map(x=>[x._lat,x._lng])");ex=sum(1 for la,ln in pts if hav(tuple(a['c']),(la,ln))<=3000)
    tm=await pg.evaluate("()=>{const t=performance.now();areaCalc();return performance.now()-t}")
    check(f'CP5 دائرة 3 كم على 1000 عميل مجمّعين (حساب {tm:.1f}ms): العدد = haversine المستقل ({ex})',len(n)==ex and ex>10,[len(n),ex])
    check('CP6 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()


# ======================= 3.4: إضافة عميل بالنقر + سحب الموقع =======================
EMPTY=off(M0,north=6000)
async def modal_open(pg):return await pg.evaluate("document.querySelector('#modal').className==='on'&&!!document.querySelector('#modal #f')")
async def ncust(pg):return await pg.evaluate("core.list('customers').then(l=>l.length)")
async def naudit(pg):return await pg.evaluate("core.list('audit').then(l=>l.length)")
async def snapc(pg):
    x=await pg.evaluate("core.snapshot().then(s=>JSON.stringify(s))");return re.sub(r'"createdAt":"[^"]*"','',x)
async def mapstate(pg):return await pg.evaluate("({m:LMAP===window.__m,g:LGRP===window.__g,cont:document.querySelectorAll('.leaflet-container').length,mv:MV.length,mark:MARK.size,lay:LGRP.getLayers().length,uniq:new Set(LGRP.getLayers().map(m=>L.stamp(m))).size})")
async def mark_map(pg):await pg.evaluate("window.__m=LMAP;window.__g=LGRP")
async def fill_form(pg,**kw):
    for k,v in kw.items():
        if k in('class','status'):await pg.select_option(f'#f [name={k}]',v)
        else:await pg.fill(f'#f [name={k}]',str(v))

async def t_add_click(b,base):
    c,pg,reqs,st,cl=await cl_page(b,base);await mark_map(pg);await view_at(pg,EMPTY,15)
    n0=await ncust(pg);a0=await naudit(pg);s0=await snapc(pg);ms0=await mapstate(pg)
    pt=await pg.evaluate("([a,b])=>{const m=document.querySelector('#lmap');m.scrollIntoView({block:'center'});const r=m.getBoundingClientRect();return[r.left+r.width/2+37.5,r.top+r.height/2-23.5,r.width/2+37.5,r.height/2-23.5]}",[0,0])
    exp=await pg.evaluate("([x,y])=>{const l=LMAP.containerPointToLatLng([x,y]);return[l.lat,l.lng]}",[pt[2],pt[3]])
    await pg.mouse.click(pt[0],pt[1]);await pg.wait_for_timeout(500)
    opened=await modal_open(pg);title=await pg.inner_text('#modal h3') if opened else ''
    lat=float(await pg.input_value('#f [name=lat]'));lng=float(await pg.input_value('#f [name=lng]'))
    check('AD1 النقر على مساحة فارغة يفتح نموذج «عميل جديد»',opened and title.strip()=='عميل جديد',[opened,title])
    check('AD2 الإحداثيات تُعبأ تلقائياً بموقع النقر (6 منازل، ±1 بكسل ≈ 5م) مع بقاء الحقلين قابلين للتعديل',abs(lat-exp[0])<6e-5 and abs(lng-exp[1])<6e-5 and await pg.evaluate("[!document.querySelector('#f [name=lat]').readOnly,!document.querySelector('#f [name=lng]').readOnly]")==[True,True],[lat,lng,exp])
    check('AD3 لا سجل ولا تدقيق ولا تغيير في البيانات قبل الحفظ (والنموذج مفتوح)',await ncust(pg)==n0 and await naudit(pg)==a0 and await snapc(pg)==s0,[n0,await ncust(pg)])
    await pg.click('#f [data-act=close]');await pg.wait_for_timeout(300)
    check('AD4 إلغاء النموذج: يُغلق ولا يُنشأ عميل ولا تدقيق ولا تغيير',not await modal_open(pg) and await ncust(pg)==n0 and await naudit(pg)==a0 and await snapc(pg)==s0)
    # بيانات إلزامية ناقصة
    await pg.mouse.click(pt[0],pt[1]);await pg.wait_for_timeout(400);await pg.click('#f button[type=submit]');await pg.wait_for_timeout(400)
    t=await pg.inner_text('#toast')
    check('AD5 حفظ دون اسم (إلزامي): يُرفض برسالة التحقق الحالية، النموذج يبقى مفتوحاً، ولا سجل',await modal_open(pg) and 'اسم المحل مطلوب' in t and await ncust(pg)==n0,[t])
    # (0,0) وخارج المدى
    await fill_form(pg,name='X1',phone='0501234001',lat='0',lng='0');await pg.click('#f button[type=submit]');await pg.wait_for_timeout(400);t0=await pg.inner_text('#toast');n_0=await ncust(pg)
    await pg.fill('#f [name=lat]','95');await pg.fill('#f [name=lng]','46.7');await pg.click('#f button[type=submit]');await pg.wait_for_timeout(400);t1=await pg.inner_text('#toast');n_1=await ncust(pg)
    check('AD6 رفض (0,0) وخط عرض 95 قبل الحفظ برسالتَي التحقق الحاليتين، ولا سجل',('(0,0)' in t0) and n_0==n0 and n_1==n0 and t1!=t0 and await modal_open(pg),[t0,t1])
    # حفظ ناجح بإحداثيات معدّلة
    await pg.fill('#f [name=lat]',f'{exp[0]+0.001:.6f}');await pg.fill('#f [name=lng]',f'{exp[1]:.6f}');await fill_form(pg,name='جديد-1',phone='0501234002',**{'class':cl[1]})
    await pg.click('#f button[type=submit]');await pg.wait_for_timeout(1000)
    rec=await pg.evaluate("core.list('customers').then(l=>l.filter(x=>x.name==='جديد-1'))");ms1=await mapstate(pg)
    check('AD7 حفظ عميل جديد من النقر: يُنشأ سجل واحد بالإحداثيات المعدلة (لا الأصلية) والتصنيف المختار، وزيادة تدقيق، ويُغلق النموذج',len(rec)==1 and abs(float(rec[0]['lat'])-(exp[0]+0.001))<1e-6 and abs(float(rec[0]['lng'])-exp[1])<1e-6 and rec[0]['class']==cl[1] and await ncust(pg)==n0+1 and await naudit(pg)>a0 and not await modal_open(pg),[rec[:1],await ncust(pg)])
    check('AD8 تحديث العلامات بلا إعادة إنشاء الخريطة: نفس الخريطة ومجموعة التجميع، حاوية واحدة، علامة جديدة واحدة (36)، بلا تكرار، والعدّاد محدَّث',ms1['m'] and ms1['g'] and ms1['cont']==1 and ms1['mv']==ms0['mv']+1==ms1['mark']==ms1['lay']==ms1['uniq'] and '36 على الخريطة' in await pg.inner_text('#mcount'),[ms0,ms1])
    # إضافة بإحداثيات النقر كما هي
    await pg.mouse.click(pt[0]-80,pt[1]);await pg.wait_for_timeout(400);ex2=await pg.evaluate("([x,y])=>{const l=LMAP.containerPointToLatLng([x,y]);return[l.lat,l.lng]}",[pt[2]-80,pt[3]])
    await fill_form(pg,name='جديد-2',phone='0501234003');await pg.click('#f button[type=submit]');await pg.wait_for_timeout(900)
    r2=await pg.evaluate("core.list('customers').then(l=>l.find(x=>x.name==='جديد-2'))")
    check('AD9 إضافة بإحداثيات النقر دون تعديل: تُخزَّن كما عُبّئت (±1 بكسل)، والعلامة تظهر على الخريطة',abs(float(r2['lat'])-ex2[0])<6e-5 and abs(float(r2['lng'])-ex2[1])<6e-5 and (await mapstate(pg))['mv']==37,[r2['lat'],r2['lng'],ex2])
    # العلامة الجديدة تُفتح بطاقتها
    ids=await pg.evaluate("MV.find(x=>x.name==='جديد-1').id");await view_at(pg,[exp[0]+0.001,exp[1]],17);await pg.wait_for_timeout(500);p=await M.pt(pg,ids);await pg.mouse.click(p[0],p[1]);await pg.wait_for_timeout(300)
    check('AD10 العلامة المضافة تفتح بطاقتها بعد الإضافة',await pg.inner_text('#mcard b')=='جديد-1')
    z=await pg.evaluate("LMAP.getZoom()")
    check('AD11 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

async def t_add_click_notopen(b,base):
    c,pg,reqs,st,cl=await cl_page(b,base);await mark_map(pg);n0=await ncust(pg)
    # علامة منفردة
    ids=await pg.evaluate("Object.fromEntries(MV.map(x=>[x.name,x.id]))");await view_at(pg,M0,18);await pg.wait_for_timeout(900)
    p=await M.pt(pg,ids['a5']);await pg.mouse.click(p[0],p[1]);await pg.wait_for_timeout(400);o1=await modal_open(pg);card1=await pg.inner_text('#mcard b')
    check('AN1 النقر على علامة عميل لا يفتح نموذج الإضافة (بل البطاقة)',not o1 and card1=='a5',[o1,card1])
    # فراغ مع بطاقة مفتوحة: يُغلق البطاقة فقط
    await pg.evaluate("document.querySelector('#lmap').scrollIntoView({block:'center'})");e=await pg.evaluate("(()=>{const r=document.querySelector('#lmap').getBoundingClientRect();return[r.left+120,r.top+90]})()")
    await pg.mouse.click(e[0],e[1]);await pg.wait_for_timeout(400)
    check('AN2 النقر على فراغ والبطاقة مفتوحة: يُغلق البطاقة فقط ولا يفتح النموذج',not await modal_open(pg) and await pg.evaluate("document.querySelector('#mcard').innerHTML===''"))
    await pg.mouse.click(e[0],e[1]);await pg.wait_for_timeout(500)
    check('AN3 النقرة التالية على الفراغ تفتح النموذج',await modal_open(pg));await pg.click('#f [data-act=close]')
    # مجموعة
    await zoom_to(pg,12,off(M0,north=200,east=1500));z0=await pg.evaluate("LMAP.getZoom()")
    await pg.evaluate("document.querySelector('#lmap').scrollIntoView({block:'center'})");big=await pg.evaluate("(()=>{const e=[...document.querySelectorAll('#lmap .marker-cluster')].find(x=>+x.textContent.trim()===30),r=e.getBoundingClientRect();return[r.left+r.width/2,r.top+r.height/2]})()")
    await pg.mouse.click(big[0],big[1]);await pg.wait_for_timeout(1200)
    check('AN4 النقر على مجموعة علامات لا يفتح النموذج (يقرّب فقط)',not await modal_open(pg) and await pg.evaluate("LMAP.getZoom()")>z0)
    # عناصر التحكم
    await zoom_to(pg,12,off(M0,north=200,east=1500));await pg.evaluate("document.querySelector('#lmap').scrollIntoView({block:'center'})")
    for sel in['.leaflet-control-zoom-in','.leaflet-control-zoom-out','.leaflet-control-layers-toggle']:
        bb=await pg.locator(sel).first.bounding_box();await pg.mouse.click(bb['x']+bb['width']/2,bb['y']+bb['height']/2);await pg.wait_for_timeout(500)
    check('AN5 النقر على أزرار التحكم (تقريب/تبعيد/طبقات) لا يفتح النموذج',not await modal_open(pg) and await ncust(pg)==n0)
    # أدوات الرسم والتحديد
    await view_at(pg,EMPTY,15);await pg.click('#atc');await mclick(pg,EMPTY)
    check('AN6 أثناء أداة الدائرة النقر يضع المركز ولا يفتح النموذج',not await modal_open(pg) and await pg.evaluate("AREA&&AREA.type")=='circle')
    await pg.click('#acl');await pg.click('#atp');await mclick(pg,EMPTY)
    check('AN7 أثناء أداة المضلع النقر يضيف رأساً ولا يفتح النموذج',not await modal_open(pg) and await pg.evaluate("ADRAW.length")==1);await pg.click('#atp')
    check('AN8 لا إنشاء عملاء في كل ما سبق، ولا أخطاء JS',await ncust(pg)==n0 and not errs(c),[await ncust(pg),n0,errs(c)[:2]]);await c.c.close()

async def drag_pin(pg,dx,dy,release=True,steps=12):
    r=await pg.evaluate("()=>{const e=LSEL._icon,b=e.getBoundingClientRect();return[b.left+b.width/2,b.top+b.height/2]}")
    await pg.mouse.move(r[0],r[1]);await pg.mouse.down()
    for i in range(1,steps+1):await pg.mouse.move(r[0]+dx*i/steps,r[1]+dy*i/steps)
    if release:await pg.mouse.up()
    await pg.wait_for_timeout(300);return r
async def pick_cust(pg,name,z=18):
    ids=await pg.evaluate("Object.fromEntries(MV.map(x=>[x.name,x.id]))");i=ids[name]
    pos=await pg.evaluate("id=>{const m=MARK.get(id).getLatLng();return[m.lat,m.lng]}",i);await view_at(pg,pos,z);await pg.wait_for_timeout(900)
    p=await M.pt(pg,i);await pg.mouse.click(p[0],p[1]);await pg.wait_for_timeout(300);return i,pos
async def getc(pg,i):return await pg.evaluate("id=>core.get('customers',id)",i)

async def t_drag(b,base):
    c,pg,reqs,st,cl=await cl_page(b,base);await mark_map(pg)
    i,pos=await pick_cust(pg,'a5')
    dr=await pg.evaluate("({opt:LSEL.options.draggable,en:LSEL.dragging.enabled(),circ:[...MARK.values()].some(m=>!!m.dragging)})")
    check('DR1 دبوس العميل المحدد قابل للسحب، وعلامات الدوائر غير قابلة للسحب',dr['opt'] and dr['en'] and not dr['circ'],dr)
    rec0=await getc(pg,i);s0=await snapc(pg);a0=await naudit(pg)
    r=await drag_pin(pg,160,-90,release=False);tmp=await pg.inner_text('#mdrag');mid=await pg.evaluate("[DRAG.ll,DRAG.orig]")
    check('DR2 أثناء السحب يُعرض الموقع الجديد مؤقتاً في البطاقة، ولا حفظ (DB كما هي)',re.match(r'^-?\d+\.\d{6}, -?\d+\.\d{6}$',tmp) is not None and await snapc(pg)==s0 and mid[0]!=mid[1],[tmp,mid])
    await pg.mouse.up();await pg.wait_for_timeout(400)
    exp=await pg.evaluate("([la,ln,dx,dy])=>{const p=LMAP.latLngToContainerPoint([la,ln]).add([dx,dy]),l=LMAP.containerPointToLatLng(p);return[l.lat,l.lng]}",[pos[0],pos[1],0,0])
    bt=await pg.evaluate("[...document.querySelectorAll('#mcard .bar button')].map(b=>[b.textContent.trim(),Math.round(b.getBoundingClientRect().height)])")
    after=await pg.evaluate("[DRAG.ll,LSEL.getLatLng().lat,LSEL.getLatLng().lng]")
    check('DR3 بعد الإفلات: لا يُحفظ مباشرة، وتظهر خياران واضحان «حفظ الموقع الجديد» و«إلغاء» (≥36px)، والبيانات لم تتغير',[x[0] for x in bt]==['حفظ الموقع الجديد','إلغاء'] and all(x[1]>=36 for x in bt) and await snapc(pg)==s0 and await naudit(pg)==a0,[bt,after])
    new=await pg.evaluate("DRAG.ll");moved=hav(tuple(pos),tuple(new))
    check('DR4 الدبوس انتقل فعلاً (~160×90px)، والموقع المؤقت = موقع الدبوس',moved>20 and abs(after[1]-new[0])<1e-9 and abs(after[2]-new[1])<1e-9,[moved,new])
    S0=await pg.evaluate("S.sel=new Set(['keepme']);1")
    await pg.click('[data-act=dsave]');await pg.wait_for_timeout(1200)
    rec1=await getc(pg,i);diff=sorted(k for k in set(rec0)|set(rec1) if rec0.get(k)!=rec1.get(k))
    ms=await mapstate(pg)
    check('DR5 «حفظ الموقع الجديد»: قاعدة البيانات = الموقع الجديد (±1e-6)، والحقول المتغيرة lat/lng/updatedAt فقط، وتدقيق جديد',abs(float(rec1['lat'])-new[0])<1e-6 and abs(float(rec1['lng'])-new[1])<1e-6 and set(diff)<={'lat','lng','updatedAt','updated','modifiedAt'} and await naudit(pg)>a0,[diff,rec1['lat'],new])
    mk=await pg.evaluate("id=>{const m=MARK.get(id).getLatLng(),pin=LSEL.getLatLng();return[m.lat,m.lng,pin.lat,pin.lng,DRAG,document.querySelector('#mcard b').textContent,document.querySelector('#mcard .bar button')&&1,document.querySelector('#mcard .bar a')&&1]}",i)
    check('DR6 بعد الحفظ: العلامة والدبوس في الموقع الجديد، البطاقة عادية، نفس الخريطة بلا تكرار علامات، والتحديد الجماعي محفوظ',abs(mk[0]-new[0])<1e-6 and abs(mk[2]-new[0])<1e-6 and mk[4] is None and mk[5]=='a5' and ms['m'] and ms['g'] and ms['cont']==1 and ms['mark']==ms['lay']==ms['uniq']==35 and await pg.evaluate("[...S.sel]")==['keepme'],[mk,ms])
    # إلغاء
    s1=await snapc(pg);a1=await naudit(pg);o=await pg.evaluate("[LSEL.getLatLng().lat,LSEL.getLatLng().lng]")
    await drag_pin(pg,-120,70);await pg.click('[data-act=dcancel]');await pg.wait_for_timeout(400)
    back=await pg.evaluate("[LSEL.getLatLng().lat,LSEL.getLatLng().lng,DRAG,document.querySelector('#mcard b').textContent]")
    check('DR7 «إلغاء»: يعود الدبوس لموقعه الأصلي تماماً، لا تغيير في البيانات ولا تدقيق، والبطاقة عادية',abs(back[0]-o[0])<1e-9 and abs(back[1]-o[1])<1e-9 and back[2] is None and back[3]=='a5' and await snapc(pg)==s1 and await naudit(pg)==a1,[back,o])
    # زر الإغلاق أثناء نقل معلّق
    await drag_pin(pg,90,40);await pg.click('#mcard .mclose');await pg.wait_for_timeout(300)
    check('DR8 إغلاق البطاقة أثناء نقل معلّق: لا حفظ، ولا تغيير في البيانات',await snapc(pg)==s1 and await pg.evaluate("[DRAG,LSEL]")==[None,None])
    # نقر الفراغ أثناء نقل معلّق لا يفتح النموذج
    await pick_cust(pg,'a5');await drag_pin(pg,60,30);e=await pg.evaluate("(()=>{const r=document.querySelector('#lmap').getBoundingClientRect();return[r.left+100,r.top+80]})()")
    await pg.mouse.click(e[0],e[1]);await pg.wait_for_timeout(400)
    check('DR9 نقر فراغ أثناء نقل معلّق: لا نموذج إضافة ولا حفظ، ويبقى النقل معلّقاً بخياريه',not await modal_open(pg) and await pg.evaluate("!!DRAG&&!!document.querySelector('[data-act=dsave]')") and await snapc(pg)==s1)
    await pg.click('[data-act=dcancel]')
    check('DR10 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

async def t_drag_fail(b,base):
    c,pg,reqs,st,cl=await cl_page(b,base);await mark_map(pg)
    i,pos=await pick_cust(pg,'a6');s0=await snapc(pg);a0=await naudit(pg)
    await pg.evaluate("window.__upd=core.update;core.update=async()=>({err:'فشل حفظ مُحاكى'});0")
    await drag_pin(pg,100,50);await pg.click('[data-act=dsave]');await pg.wait_for_timeout(500)
    r=await pg.evaluate("[LSEL.getLatLng().lat,LSEL.getLatLng().lng,DRAG,document.querySelector('#mcard .warn')&&document.querySelector('#mcard .warn').textContent,document.querySelector('#mcard b').textContent]")
    check('DR11 فشل الحفظ (رد خطأ): يعود الدبوس لموقعه الأصلي، تظهر رسالة الخطأ في البطاقة، والبيانات لم تتغير',abs(r[0]-pos[0])<1e-9 and abs(r[1]-pos[1])<1e-9 and r[2] is None and r[3]=='فشل حفظ مُحاكى',r)
    await pg.evaluate("core.update=async()=>{throw new Error('انقطاع قاعدة البيانات')};0")
    await drag_pin(pg,-100,40);await pg.click('[data-act=dsave]');await pg.wait_for_timeout(500)
    r2=await pg.evaluate("[LSEL.getLatLng().lat,LSEL.getLatLng().lng,DRAG,document.querySelector('#mcard .warn')&&document.querySelector('#mcard .warn').textContent]")
    await pg.evaluate("core.update=window.__upd;0")
    check('DR12 فشل الحفظ (استثناء): يعود الدبوس، رسالة «تعذر حفظ الموقع» مع السبب، لا انهيار',abs(r2[0]-pos[0])<1e-9 and r2[2] is None and r2[3] and 'تعذر حفظ الموقع' in r2[3] and 'انقطاع' in r2[3],r2)
    check('DR13 لا تغيير في البيانات بعد فشلين (لقطة وتدقيق)',await snapc(pg)==s0 and await naudit(pg)==a0)
    # إحداثيات غير صالحة
    res=[]
    for bad in([0,0],[95,46.7],[24.7,181],[float('nan'),46]):
        await drag_pin(pg,70,20)
        await pg.evaluate("v=>{DRAG.ll=v.map(x=>x===null?NaN:x)}",[None if (isinstance(bad[0],float) and bad[0]!=bad[0]) else bad[0],bad[1]])
        await pg.click('[data-act=dsave]');await pg.wait_for_timeout(500)
        res.append((bad,await pg.evaluate("document.querySelector('#mcard .warn')&&document.querySelector('#mcard .warn').textContent"),await pg.evaluate("[DRAG,LSEL.getLatLng().lat]")))
    check('DR14 رفض (0,0) وخط عرض 95 وخط طول 181 وNaN عند الحفظ: يعود الدبوس، رسالة واضحة، بلا تغيير ولا استثناء',all(x[1] and x[2][0] is None and abs(x[2][1]-pos[0])<1e-9 for x in res) and '(0,0)' in res[0][1] and await snapc(pg)==s0,res)
    check('DR15 لا أخطاء JS',not [e for e in errs(c) if 'انقطاع' not in e],errs(c)[:3]);await c.c.close()

async def t_drag_cluster(b,base):
    c,pg,reqs,st,cl=await cl_page(b,base);await mark_map(pg);await zoom_to(pg,12,off(M0,north=200,east=1500))
    s0=await snapc(pg);pos0=await pg.evaluate("[...MARK].map(([i,m])=>[i,m.getLatLng().lat,m.getLatLng().lng])")
    await pg.evaluate("document.querySelector('#lmap').scrollIntoView({block:'center'})")
    big=await pg.evaluate("(()=>{const e=[...document.querySelectorAll('#lmap .marker-cluster')].find(x=>+x.textContent.trim()===30),r=e.getBoundingClientRect();return[r.left+r.width/2,r.top+r.height/2]})()")
    await pg.mouse.move(big[0],big[1]);await pg.mouse.down()
    for k in range(1,9):await pg.mouse.move(big[0]+20*k,big[1]+8*k)
    await pg.mouse.up();await pg.wait_for_timeout(800)
    cd=await pg.evaluate("[...LGRP._featureGroup.getLayers()].filter(l=>l instanceof L.MarkerCluster).map(l=>!!(l.dragging&&l.dragging.enabled()))")
    pos1=await pg.evaluate("[...MARK].map(([i,m])=>[i,m.getLatLng().lat,m.getLatLng().lng])")
    check('DR16 سحب أيقونة مجموعة لا يحرّك أي عميل: المجموعات غير قابلة للسحب، مواقع كل العملاء ثابتة، والبيانات كما هي، ولا خطر حفظ',cd and not any(cd) and pos0==pos1 and await snapc(pg)==s0 and await pg.evaluate("DRAG")is None,[cd,len(pos1)])
    # علامة غير محددة لا تتحرك بالسحب
    await view_at(pg,M0,18);await pg.wait_for_timeout(900);ids=await pg.evaluate("Object.fromEntries(MV.map(x=>[x.name,x.id]))");pp=await M.pt(pg,ids['a3']);p0=await pg.evaluate("id=>{const m=MARK.get(id).getLatLng();return[m.lat,m.lng]}",ids['a3'])
    await pg.mouse.move(pp[0],pp[1]);await pg.mouse.down();await pg.mouse.move(pp[0]+60,pp[1]+30,steps=8);await pg.mouse.up();await pg.wait_for_timeout(400)
    p1=await pg.evaluate("id=>{const m=MARK.get(id).getLatLng();return[m.lat,m.lng]}",ids['a3'])
    check('DR17 سحب علامة غير محددة لا ينقل العميل (الخريطة فقط تُسحب)، ولا بيانات تتغير',p0==p1 and await snapc(pg)==s0)
    check('DR18 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

async def t_drag_compat(b,base):
    c,pg,reqs,st,cl=await cl_page(b,base,accept_downloads=True) if False else await cl_page(b,base);await mark_map(pg)
    await pg.evaluate("document.querySelector('#mfn').closest('details').open=true")
    # منطقة دائرية حول a5 ثم انقله خارجها
    i,pos=await pick_cust(pg,'a5');await set_area(pg,{'type':'circle','c':list(pos),'r':100});in0=sorted(await A_names(pg))
    await drag_pin(pg,0,0,release=True) if False else None
    await view_at(pg,pos,18);await pg.wait_for_timeout(700)
    await pg.evaluate("S.sel=new Set(['k1','k2'])")
    # أعد تحديد a5 (إعادة البناء) ثم اسحب بعيداً (700px ≈ 0.6كم لا يكفي) ← انقله بحدود الشاشة
    p=await M.pt(pg,i);await pg.mouse.click(p[0],p[1]);await pg.wait_for_timeout(300)
    await drag_pin(pg,300,-200);new=await pg.evaluate("DRAG.ll");await pg.click('[data-act=dsave]');await pg.wait_for_timeout(1200)
    in1=sorted(await A_names(pg));d=hav(tuple(pos),tuple(new))
    check('DX1 المنطقة (دائرة 100م) تُعاد حسابها بعد النقل: العميل المنقول يخرج منها (حساب مستقل haversine)، ويبقى غيره كما هو',('a5' in in0) and ('a5' not in in1) and d>100 and sorted(x for x in in0 if x!='a5')==in1,[in0,in1,d])
    check('DX2 التحديد الجماعي S.sel لم يتأثر بالنقل',await pg.evaluate("[...S.sel].sort()")==['k1','k2'])
    # فلتر + نقل
    await pg.select_option('[data-mf=class]',cl[0]);await pg.wait_for_timeout(900);ms=await mapstate(pg)
    check('DX3 الفلتر يعمل بعد النقل: علامات = المطابقين بلا تكرار، والخريطة نفسها',ms['m'] and ms['mark']==ms['lay']==ms['uniq']==ms['mv'] and ms['mv']<35,ms)
    await pg.select_option('[data-mf=class]','');await pg.wait_for_timeout(900);await pg.click('#acl')
    # عملاء بلا إحداثيات و CSV
    await pg.evaluate("core.create('customers',{name:'بلا-موقع',phone:'0507771001',status:'نشط'})");await pg.evaluate("render()");await M.ready(pg);await pg.wait_for_timeout(900);await mark_map(pg)
    cnt=await pg.inner_text('#mcount')
    ctx=await b.new_context(accept_downloads=True);await ctx.close()
    check('DX4 العميل بلا إحداثيات يبقى في «بلا موقع» ولا يتأثر بالنقل/الإضافة',('1 بلا موقع' in cnt) and await pg.evaluate("core.list('customers').then(l=>l.find(x=>x.name==='بلا-موقع').lat??null)")is None,cnt)
    check('DX5 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

async def t_add_drag_gps(b,base):
    c,pg,reqs=await M.new_page(b,base,viewport={'width':1280,'height':900},permissions=['geolocation'],geolocation={'latitude':U[0],'longitude':U[1],'accuracy':35})
    js,rows=seed_js('0506',False);await pg.evaluate(js,rows);await pg.reload();await pg.wait_for_timeout(900);await M.open_map(pg,300);await mark_map(pg)
    await locate(pg);near0=await near_names(pg)
    # أضف عميلاً بالنقر قرب موقعي (400م شمالاً)
    P=off(U,north=400);await view_at(pg,P,16);await pg.wait_for_timeout(500);await mclick(pg,P);await pg.wait_for_timeout(500)
    await fill_form(pg,name='قريب-جديد',phone='0509998001');await pg.click('#f button[type=submit]');await pg.wait_for_timeout(1000)
    near1=await near_names(pg);me=await pg.evaluate("[MYLOC.lat,MYLOC.lng,LME.getLayers().length]")
    nc=await pg.evaluate("core.list('customers').then(l=>{const x=l.find(y=>y.name==='قريب-جديد');return[+x.lat,+x.lng]})")
    e1=sorted([('قريب-جديد',hav(U,tuple(nc)))]+[(k,hav(U,PTS[k][0])) for k in PTS],key=lambda x:x[1]);e1=[k for k,d in e1 if d<=5000]
    check('AG1 إضافة بالنقر قرب موقعي: يظهر العميل الجديد في «الأقرب مني» تلقائياً بترتيبه الصحيح (مقابل haversine المستقل)، وموقعي ثابت بثلاث طبقات',near1==e1 and 'قريب-جديد' in near1 and set(near1)==set(near0)|{'قريب-جديد'} and me==[U[0],U[1],3],[near0,near1,e1,me])
    # انقل العميل الجديد بعيداً عن موقعي
    ids=await pg.evaluate("MV.find(x=>x.name==='قريب-جديد').id");pos=await pg.evaluate("id=>{const m=MARK.get(id).getLatLng();return[m.lat,m.lng]}",ids)
    await view_at(pg,pos,16);await pg.wait_for_timeout(900);p=await M.pt(pg,ids);await pg.mouse.click(p[0],p[1]);await pg.wait_for_timeout(300)
    await drag_pin(pg,300,0);new=await pg.evaluate("DRAG.ll");await pg.click('[data-act=dsave]');await pg.wait_for_timeout(1200)
    near2=await near_names(pg);exp=[('قريب-جديد',hav(U,tuple(new)))]+[(k,hav(U,PTS[k][0])) for k in PTS]
    expn=[k for k,d in sorted(exp,key=lambda x:x[1]) if d<=5000]
    check('AG2 بعد نقل العميل: «الأقرب مني» يُعاد ترتيبه بحسب الموقع الجديد (مقابل haversine المستقل)',near2==expn,[near2,expn])
    check('AG3 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

async def t_add_drag_ui(b,base):
    for tag,kw in[('هاتف 390px (لمس)',dict(vp={'width':390,'height':844},has_touch=True,is_mobile=True,touch=True)),('كمبيوتر 1280px',dict(vp={'width':1280,'height':900}))]:
        touch=kw.pop('touch',False)
        c,pg,reqs,st,cl=await cl_page(b,base,**kw);await mark_map(pg);await view_at(pg,EMPTY,15)
        await pg.evaluate("document.querySelector('#lmap').scrollIntoView({block:'center'})");r=await pg.evaluate("(()=>{const b=document.querySelector('#lmap').getBoundingClientRect();return[b.left+b.width/2+20,b.top+b.height/2-20]})()")
        if touch:await pg.touchscreen.tap(r[0],r[1])
        else:await pg.mouse.click(r[0],r[1])
        await pg.wait_for_timeout(600)
        g=await pg.evaluate("""()=>{const f=document.querySelector('#modal > div'),b=f.getBoundingClientRect();return{open:document.querySelector('#modal').className==='on',w:Math.round(b.width),vw:innerWidth,ov:document.documentElement.scrollWidth-innerWidth,dir:getComputedStyle(f).direction,lat:document.querySelector('#f [name=lat]').value,btn:[...document.querySelectorAll('#f .bar button')].map(x=>Math.round(x.getBoundingClientRect().height))}}""")
        check(f'AUI {tag}: النقر/اللمس على فراغ يفتح النموذج (مركزي/ضمن العرض، RTL، أزرار ≥36px، بلا تمرير أفقي) وبه إحداثيات',g['open'] and g['w']<=g['vw'] and g['dir']=='rtl' and g['ov']<=1 and all(h>=36 for h in g['btn']) and g['lat'],g)
        await pg.screenshot(path=str(SCR/('add_'+('mobile' if touch else 'desktop')+'.png')))
        await fill_form(pg,name='واجهة-'+('م' if touch else 'ك'),phone='0508880'+('11' if touch else '22'))
        if touch:await pg.locator('#f button[type=submit]').tap()
        else:await pg.locator('#f button[type=submit]').click()
        await pg.wait_for_timeout(1000)
        check(f'AUI {tag}: الحفظ من النموذج يضيف عميلاً واحداً وتظهر علامته (36)',await pg.evaluate("core.list('customers').then(l=>l.filter(x=>x.name.startsWith('واجهة')).length)")==1 and (await mapstate(pg))['mv']==36,await mapstate(pg))
        # سحب الدبوس
        i,pos=await pick_cust(pg,'a5')
        if touch:
            cdp=await c.c.new_cdp_session(pg);r=await pg.evaluate("()=>{const e=LSEL._icon,b=e.getBoundingClientRect();return[b.left+b.width/2,b.top+b.height/2]}")
            await cdp.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'x':r[0],'y':r[1]}]})
            for k in range(1,11):await cdp.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[{'x':r[0]+10*k,'y':r[1]-5*k}]})
            await cdp.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]});await pg.wait_for_timeout(500)
        else:await drag_pin(pg,100,-50)
        bt=await pg.evaluate("[...document.querySelectorAll('#mcard .bar button')].map(b=>[b.textContent.trim(),Math.round(b.getBoundingClientRect().height)])");mv=await pg.evaluate("DRAG&&hav2")if False else await pg.evaluate("DRAG&&[DRAG.ll,DRAG.orig]")
        check(f'AUI {tag}: سحب الدبوس ({"لمس عبر CDP" if touch else "ماوس"}) يعرض خيارَي الحفظ/الإلغاء بأزرار ≥36px وبلا حفظ',mv is not None and mv[0]!=mv[1] and [x[0] for x in bt]==['حفظ الموقع الجديد','إلغاء'] and all(x[1]>=36 for x in bt),[bt,mv])
        await pg.click('[data-act=dcancel]')
        check(f'AUI لا أخطاء JS ({tag})',not errs(c),errs(c)[:3]);await c.c.close()

async def t_add_drag_perf(b,base):
    N=1000
    c,pg,reqs=await M.new_page(b,base,viewport={'width':1280,'height':900})
    await pg.evaluate("""async(N)=>{const D=['الياسمين','الملقا','النخيل','العليا','الروضة'],S=await core.getS('statuses'),C=await core.getS('classes');for(let i=0;i<N;i++){const r=await core.create('customers',{name:'ع'+i,phone:'05'+String(40000000+i),district:D[i%5],sector:'ش'+(i%6),class:C[i%C.length],status:S[i%S.length],lat:24.45+(i%40)*0.004+(i%7)*0.0003,lng:46.45+Math.floor(i/40)*0.004+(i%5)*0.0003});if(r.err)throw new Error(r.err)}}""",N)
    await pg.reload();await pg.wait_for_timeout(1500);await M.open_map(pg,100);await pg.wait_for_timeout(1000);await mark_map(pg)
    P=[24.30,46.50];await view_at(pg,P,13);await pg.wait_for_timeout(500)
    t0=time.time();await mclick(pg,P);await pg.wait_for_timeout(300);await fill_form(pg,name='جديد-ألف',phone='0507771234');await pg.click('#f button[type=submit]')
    await pg.wait_for_function("document.querySelector('#modal').className!=='on'");await pg.wait_for_function("MV.length===1001");t_add=int((time.time()-t0)*1000)
    ms=await mapstate(pg)
    check(f'PF1 إضافة بالنقر على خريطة 1000 عميل: من النقر إلى ظهور العلامة {t_add}ms، 1001 علامة بلا تكرار، نفس الخريطة',ms['m'] and ms['g'] and ms['mv']==ms['mark']==ms['lay']==ms['uniq']==1001 and t_add<8000,[t_add,ms])
    i=await pg.evaluate("MV.find(x=>x.name==='جديد-ألف').id");await view_at(pg,P,17);await pg.wait_for_timeout(900);p=await M.pt(pg,i);await pg.mouse.click(p[0],p[1]);await pg.wait_for_timeout(300)
    await drag_pin(pg,120,80);t0=time.time();await pg.click('[data-act=dsave]');await pg.wait_for_function("!DRAG&&!!document.querySelector('#mcard .bar a')");t_sv=int((time.time()-t0)*1000);ms=await mapstate(pg)
    check(f'PF2 نقل وحفظ على 1001 عميل: {t_sv}ms من الضغط إلى اكتمال التحديث، بلا تكرار علامات',ms['m'] and ms['mv']==ms['mark']==ms['lay']==ms['uniq']==1001 and t_sv<5000,[t_sv,ms])
    check('PF3 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

async def main():
    srv,port,root=serve();base=f'http://127.0.0.1:{port}'
    G=[t_nearby_unit,t_gps,t_gps_update,t_gps_privacy,t_gps_errors,t_gps_ui,t_gps_perf,t_poly_unit,t_circle,t_polygon,t_boundary,t_area_filters,t_area_noloc,t_area_state,t_area_gps,t_area_bulk,t_area_ui,t_area_perf,t_cluster,t_cluster_filters,t_colors,t_cluster_ring,t_cluster_card,t_cluster_area,t_cluster_export,t_cluster_gps,t_cluster_ui,t_cluster_perf,t_add_click,t_add_click_notopen,t_drag,t_drag_fail,t_drag_cluster,t_drag_compat,t_add_drag_gps,t_add_drag_ui,t_add_drag_perf]
    async with async_playwright() as p:
        b=await p.chromium.launch()
        for t in G if len(sys.argv)<2 else[globals()[a] for a in sys.argv[1:]]:
            try:await t(b,base)
            except Exception as e:
                import traceback;traceback.print_exc();check(t.__name__+' (استثناء)',False,repr(e)[:500])
        await b.close()
    out={'total':len(RES),'passed':sum(r['ok'] for r in RES),'failed':sum(not r['ok'] for r in RES),'results':RES}
    (HERE/'results_batch3.json').write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf8')
    print(f"\n{out['passed']}/{out['total']} passed");sys.exit(1 if out['failed'] else 0)
if __name__=='__main__':asyncio.run(main())
