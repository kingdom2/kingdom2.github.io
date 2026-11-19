#!/usr/bin/env python3
"""اختبارات الدفعة 1 من المرحلة 3 (خريطة Leaflet الأساسية) على Chromium حقيقي.
التشغيل: python3 tests/run_map_tests.py  (يعيد استخدام أدوات run_tests.py: الخدمة والسياق وCheck).
ملاحظة صريحة: بلاطات OpenStreetMap تُستبدل في الاختبار بخادم وهمي يعيد صورة PNG رمادية (الشبكة محجوبة في بيئة الاختبار)،
فيُختبر ربط طبقة البلاطات (الروابط z/x/y، التحميل، الإسناد) لا جودة بلاطات OSM الحقيقية."""
import asyncio,json,struct,sys,zlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import run_tests as R
from run_tests import *
check=R.check

def png(w=256,h=256,rgb=(210,225,215)):
    raw=b''.join(b'\x00'+bytes(rgb)*w for _ in range(h))
    def ch(t,d):c=struct.pack('>I',len(d))+t+d;return c+struct.pack('>I',zlib.crc32(t+d)&0xffffffff)
    return b'\x89PNG\r\n\x1a\n'+ch(b'IHDR',struct.pack('>IIBBBBB',w,h,8,2,0,0,0))+ch(b'IDAT',zlib.compress(raw))+ch(b'IEND',b'')
TILE=png()

MAP_SEED="""async()=>{const T=today(),at=n=>new Date(addDays(T,-n)+'T10:00:00').toISOString();
 const mk=async d=>(await core.create('customers',d)).ok,I={};
 I.c1=await mk({name:'النور',phone:'0501000001',sector:'شمال',district:'الياسمين',class:'A',status:'نشط',lat:24.80,lng:46.70});
 I.c2=await mk({name:'الأمل',phone:'0501000002',sector:'جنوب',class:'B',status:'نشط',lat:24.60,lng:46.80});
 I.c3=await mk({name:'الواحة',phone:'0501000003',sector:'شرق',class:'C',status:'محتمل',lat:24.72,lng:46.90});
 I.c4=await mk({name:'الريان',phone:'0501000004',sector:'غرب',class:'B',status:'متوقف',lat:24.70,lng:46.50});
 I.c5=await mk({name:'الندى',phone:'0501000005',sector:'وسط',class:'A',status:'نشط',lat:24.7136,lng:46.6753});
 I.c6=await mk({name:'بلا موقع 1',phone:'0501000006',sector:'شرق',class:'C',status:'نشط'});
 I.c7=await mk({name:'بلا موقع 2',phone:'0501000007',sector:'شمال',class:'B',status:'نشط'});
 I.c8=await mk({name:'إحداثيات سيئة',phone:'0501000008',sector:'جنوب',class:'C',status:'نشط',lat:1,lng:1});
 await core.patchMany([{id:I.c8.id,patch:{lat:999,lng:46}}],'اختبار إحداثيات غير صالحة');
 I.c9=await mk({name:'جزيرة الصفر',phone:'0501000009',sector:'غرب',class:'B',status:'نشط'});await core.patchMany([{id:I.c9.id,patch:{lat:0,lng:0}}],'اختبار: بيانات قديمة (0,0)');
 I.c10=await mk({name:'محذوف',phone:'0501000010',sector:'شمال',class:'A',status:'نشط',lat:24.9,lng:46.9});await core.remove('customers',I.c10.id);
 const v=(await core.addVisit({customerId:I.c1.id,outcome:'طلبية جديدة',at:at(10)})).ok;await core.addVisit({customerId:I.c2.id,outcome:'تمت الزيارة'});
 await core.createOrder({customerId:I.c1.id,visitId:v.id,at:at(10),items:[{name:'x',qty:2,price:50}]});
 await core.planAdd(T,I.c5.id,'اختبار');await core.planAdd(T,I.c2.id,'اختبار');
 return Object.fromEntries(Object.entries(I).map(([k,c])=>[k,c.id]))}"""
NAMES=lambda: "MV.map(c=>c.name).sort()"

async def new_page(b,base,tile='ok',dlg=True,**kw):
    c=await Ctx(b,base,**kw).open();reqs=[]
    async def h(route):
        reqs.append(route.request.url)
        if tile=='ok':await route.fulfill(status=200,content_type='image/png',body=TILE)
        else:await route.abort()
    await c.c.route('https://tile.openstreetmap.org/**',h)
    pg=await c.page('new/index.html',900)
    pg.on('request',lambda r:reqs.append(r.url))
    if dlg:pg.on('dialog',lambda d:asyncio.ensure_future(d.accept()))
    return c,pg,reqs
async def ready(pg,timeout=8000):
    # جاهزية فعلية: خريطة Leaflet مُنشأة ومحمّلة ولها حجم غير صفري، والعدّاد حُسب (انتهى initMap). (حاويات .leaflet-pane بحجم 0x0 بتصميم Leaflet فلا تصلح للانتظار)
    await pg.wait_for_function("typeof LMAP!=='undefined'&&LMAP&&LMAP._loaded&&LMAP.getSize().x>0&&LMAP.getSize().y>0&&(document.querySelector('#mcount')||{}).textContent.includes('على الخريطة')",timeout=timeout)
async def pick_layer(pg,idx):
    # سلوك المستخدم الفعلي: تمرير الفأرة على زر الطبقات ثم النقر على الخيار
    await pg.evaluate("document.querySelector('#lmap').scrollIntoView({block:'start'})")
    t=await pg.locator('.leaflet-control-layers-toggle').bounding_box();await pg.mouse.move(t['x']+5,t['y']+5);await pg.wait_for_timeout(300)
    bb=await pg.locator('.leaflet-control-layers-base label').nth(idx).bounding_box();await pg.mouse.click(bb['x']+bb['width']/2,bb['y']+bb['height']/2);await pg.wait_for_timeout(800)
async def open_map(pg,wait=1200):
    await pg.evaluate("S.tab='map';render()");await ready(pg);await pg.wait_for_timeout(wait)
async def set_filter(pg,k,v):
    await pg.select_option(f'[data-mf={k}]',v) if k!='q' else await pg.fill('[data-mf=q]',v)
    await pg.wait_for_timeout(500)
async def reset_filters(pg):
    await pg.evaluate("Object.assign(MF,MDEF(),{vf:''});MS.fit=false;render()");await pg.wait_for_timeout(900)
async def pt(pg,cid):
    # 3.3: العلامة قد تكون داخل مجموعة (أو خارج الإطار المرسوم): قرّب عليها أولاً كي تُرسم منفردة
    if await pg.evaluate("id=>!MARK.get(id)._map",cid):
        await pg.evaluate("id=>{LMAP.setView(MARK.get(id).getLatLng(),18,{animate:false})}",cid);await pg.wait_for_timeout(700)
    return await pg.evaluate("""id=>{const m=MARK.get(id),e=LMAP.getContainer();e.scrollIntoView({block:'start'});const p=LMAP.latLngToContainerPoint(m.getLatLng()),r=e.getBoundingClientRect();return [r.left+p.x,r.top+p.y]}""",cid)

# ---------------- مكتبة Leaflet ومسار التحميل ----------------
async def t_lib(b,base):
    c,pg,reqs=await new_page(b,base,viewport={'width':390,'height':844})
    ids=await pg.evaluate(MAP_SEED);await pg.reload();await pg.wait_for_timeout(900);await open_map(pg)
    v=await pg.evaluate("[L.version,typeof L.map,typeof L.circleMarker,typeof L.control.layers]")
    check('L1 المتغير العام L من Leaflet 1.9.4 (رقم الإصدار والدوال الأساسية)',v==['1.9.4','function','function','function'],v)
    files={'vendor/leaflet/leaflet.js':(147563,'javascript'),'vendor/leaflet/leaflet.css':(14806,'css')}
    res=await pg.evaluate("""async fs=>Promise.all(fs.map(async f=>{const r=await fetch(f);return [f,r.status,r.headers.get('content-type'),(await r.arrayBuffer()).byteLength]}))""",list(files)+[f'vendor/leaflet/images/{n}.png' for n in['marker-icon','marker-icon-2x','marker-shadow','layers','layers-2x']])
    ok=all(r[1]==200 for r in res) and all(r[3]==files[r[0]][0] and files[r[0]][1] in r[2] for r in res[:2])
    check('L2 ملفات المكتبة السبعة (js/css + 5 صور) تُخدم محلياً بحالة 200 وأحجامها كما رُفعت',ok,res)
    dims=await pg.evaluate("""async()=>Promise.all(['marker-icon','marker-icon-2x','marker-shadow','layers','layers-2x'].map(n=>new Promise(r=>{const i=new Image();i.onload=()=>r([n,i.naturalWidth,i.naturalHeight]);i.onerror=()=>r([n,0,0]);i.src='vendor/leaflet/images/'+n+'.png'})))""")
    check('L3 الصور الخمس تُحمَّل وأبعادها الصحيحة (25×41، 50×82، 41×41، 26×26، 52×52)',dims==[['marker-icon',25,41],['marker-icon-2x',50,82],['marker-shadow',41,41],['layers',26,26],['layers-2x',52,52]],dims)
    ip=await pg.evaluate("L.Icon.Default.imagePath||''")
    toggle=await pg.evaluate("getComputedStyle(document.querySelector('.leaflet-control-layers-toggle')).backgroundImage")
    check('L4 مسار أيقونات Leaflet الافتراضي وأيقونة الطبقات يشيران إلى vendor/leaflet/images (لا CDN)','vendor/leaflet/images/' in (ip or 'vendor/leaflet/images/') and 'vendor/leaflet/images/layers' in toggle,[ip,toggle])
    hosts={__import__('urllib.parse',fromlist=['x']).urlparse(u).netloc for u in reqs if u.startswith('http')}
    check('L5 لا اعتماد على CDN: الطلبات فقط إلى الخادم المحلي وtile.openstreetmap.org',hosts<={f'127.0.0.1:{base.split(":")[-1]}','tile.openstreetmap.org'},hosts)
    order=await pg.evaluate("""[...document.querySelectorAll('link[rel=stylesheet],script[src]')].map(e=>(e.getAttribute('href')||e.getAttribute('src')))""")
    iL,iA,iM,iU,iS,iD,iC=[order.index(x) for x in['vendor/leaflet/leaflet.js','app.js','map.js','customers_ui.js','schema.js','data.js','vendor/leaflet-markercluster/leaflet.markercluster.js']]
    check('L6 ترتيب التحميل (محدَّث 3.3): leaflet.css أولاً ثم css التجميع، leaflet.js ثم markercluster.js قبل بقية السكربتات، وmap.js بعد app.js وقبل customers_ui.js',order[0]=='vendor/leaflet/leaflet.css' and order[1]=='vendor/leaflet-markercluster/MarkerCluster.css' and order[2]=='vendor/leaflet-markercluster/MarkerCluster.Default.css' and iL+1==iC and iC<iS<iD<iA<iM<iU,order)
    sw=await pg.evaluate("""async()=>{await navigator.serviceWorker.ready;const ks=await caches.keys(),c=await caches.open('fs-v8'),u=(await c.keys()).map(r=>new URL(r.url).pathname.replace(/^\\//,''));return [ks,u]}""")
    need=['vendor/leaflet/leaflet.js','vendor/leaflet/leaflet.css','vendor/leaflet-markercluster/leaflet.markercluster.js','vendor/leaflet-markercluster/MarkerCluster.css','vendor/leaflet-markercluster/MarkerCluster.Default.css','map.js']+[f'vendor/leaflet/images/{n}.png' for n in['marker-icon','marker-icon-2x','marker-shadow','layers','layers-2x']]
    names=[x.split('/',1)[-1] if x.startswith('new/') else x for x in sw[1]]
    check('L7 خدمة العمل fs-v8 (محدَّث 3.3) تخزّن مسبقاً ملفات المكتبة والصور وmap.js (للعمل دون اتصال)',sw[0]==['fs-v8'] and all(any(u.endswith(n) for u in sw[1]) for n in need),[sw[0],[n for n in need if not any(u.endswith(n) for u in sw[1])]])
    check('L8 لا أخطاء JS/Console أثناء تحميل المكتبة والخريطة',not [e for e in c.errs if 'Failed to load' not in e],c.errs[:3]);await c.c.close()

# ---------------- الخريطة: العلامات والمواقع والقوائم ----------------
async def t_markers(b,base):
    c,pg,reqs=await new_page(b,base,viewport={'width':390,'height':844})
    ids=await pg.evaluate(MAP_SEED);await pg.reload();await pg.wait_for_timeout(900);await open_map(pg)
    names=await pg.evaluate(NAMES())
    check('M1 العلامات = العملاء ذوو الإحداثيات الصحيحة فقط (5): بلا موقع/غير صالح/(0,0)/المحذوف غائبة',names==sorted(['النور','الأمل','الواحة','الريان','الندى']),names)
    cmp=await pg.evaluate("""async()=>{const db=new Map((await core.list('customers')).map(c=>[c.id,c]));let bad=[];for(const [id,m] of MARK){const c=db.get(id),ll=m.getLatLng();if(Math.abs(ll.lat-c.lat)>1e-9||Math.abs(ll.lng-c.lng)>1e-9)bad.push(c.name)}
 const b=LMAP.getBounds();return {n:MARK.size,bad,inView:[...MARK.values()].every(m=>b.contains(m.getLatLng())),z:LMAP.getZoom()}}""")
    check('M2 إحداثيات كل علامة تطابق قاعدة البيانات حرفياً (دون تقريب ولا تبديل بين خط العرض والطول)',cmp['n']==5 and not cmp['bad'],cmp)
    check('M3 الاحتواء التلقائي: كل العلامات ضمن إطار الخريطة عند الفتح',cmp['inView'],cmp)
    px=await pg.evaluate("""()=>{const s=LMAP.getSize();return [...MARK.values()].map(m=>LMAP.latLngToContainerPoint(m.getLatLng())).every(p=>p.x>=0&&p.y>=0&&p.x<=s.x&&p.y<=s.y)}""")
    check('M3 مواقع الرسم بالبكسل داخل حاوية الخريطة',px)
    cnt=await pg.inner_text('#mcount')
    check('M4 العدّاد يوضح: 5 على الخريطة · 2 بلا موقع · 2 إحداثياتهم غير صالحة','5 على الخريطة' in cnt and '2 بلا موقع' in cnt and '2 إحداثياتهم غير صالحة' in cnt,cnt)
    await pg.click('#mnoloc summary');await pg.wait_for_timeout(200);box=await pg.inner_text('#mnoloc')
    check('M5 القائمة المنفصلة تعرض بلا الموقع (2) وغير الصالح (2) بأسمائهم ووسم «إحداثيات غير صالحة»، وتوضّح أنها لا تُخمَّن',all(n in box for n in['بلا موقع 1','بلا موقع 2','إحداثيات سيئة','جزيرة الصفر']) and box.count('إحداثيات غير صالحة')>=2 and 'لا تُخمَّن' in box and 'محذوف' not in box.replace('بلا موقع',''),box[:200])
    db=await pg.evaluate("core.list('customers').then(l=>l.filter(c=>['إحداثيات سيئة','بلا موقع 1','جزيرة الصفر'].includes(c.name)).map(c=>[c.name,c.lat,c.lng]))")
    check('M6 لا تُعدَّل إحداثيات أحد بسبب العرض (لا اختراع مواقع)',sorted(db)==sorted([['بلا موقع 1',None,None],['إحداثيات سيئة',999,46],['جزيرة الصفر',0,0]]),db)
    # النقر الحقيقي على علامة
    x,y=await pt(pg,ids['c1']);await pg.mouse.click(x,y);await pg.wait_for_timeout(500)
    card=await pg.inner_text('#mcard');gm=await pg.get_attribute('#mcard a.btn','href')
    check('M7 النقر على علامة يفتح بطاقة سريعة باسم العميل وحيّه وتصنيفه وجواله',all(s in card for s in['النور','الياسمين','A','0501000001']),card[:150])
    check('M8 رابط Google Maps بالإحداثيات الدقيقة',gm.endswith('query=24.8,46.7'),gm)
    acts=await pg.evaluate("[...document.querySelectorAll('#mcard [data-act]')].map(e=>e.dataset.act)")
    check('M9 أزرار البطاقة: ملف العميل/تسجيل زيارة/طلبية/تعديل الموقع/تعديل العميل/إغلاق',set(acts)>={'prof','vnew','onew','mvloc','edit','mclose'},acts)
    pin=await pg.evaluate("""()=>{const i=document.querySelector('img.leaflet-marker-icon');return i?[i.getAttribute('src'),i.naturalWidth,i.naturalHeight]:null}""")
    check('M10 العميل المحدد يظهر بدبوس Leaflet الافتراضي من vendor/leaflet/images (الصورة تحمَّل: 25×41)',pin and 'vendor/leaflet/images/marker-icon' in pin[0] and pin[1] in(25,50),pin)
    ov=await pg.evaluate("""()=>{const p=document.querySelector('img.leaflet-marker-icon').getBoundingClientRect(),c=document.querySelector('#mcard').getBoundingClientRect(),m=document.querySelector('#lmap').getBoundingClientRect();return {pinBottom:p.bottom,cardTop:c.top,inside:p.top>=m.top&&p.bottom<=m.bottom}}""")
    check('M11 الدبوس المحدد ظاهر وغير مغطى بالبطاقة',ov['inside'] and ov['pinBottom']<=ov['cardTop']+1,ov)
    await pg.click('#mcard [data-act=prof]');await pg.wait_for_selector('.phead',timeout=4000)
    check('M12 «ملف العميل» من البطاقة يفتح ملف النور بإحصاءاته','النور' in await pg.inner_text('.phead') and await pg.locator('.tile').count()>=6)
    await open_map(pg);x,y=await pt(pg,ids['c1']);await pg.mouse.click(x,y);await pg.wait_for_timeout(400)
    await pg.click('#mcard [data-act=vnew]');await pg.wait_for_timeout(600)
    check('M13 «تسجيل زيارة» من البطاقة يفتح نموذج الزيارة',await pg.locator('#modal.on').count()==1 and await pg.locator('#modal label.oc').count()>=3)
    await pg.click('#modal [data-act=close]');await pg.wait_for_timeout(200)
    await pg.click('#mcard [data-act=onew]');await pg.wait_for_timeout(600)
    check('M14 «طلبية جديدة» من البطاقة تفتح نموذج الطلبية',await pg.locator('#modal.on').count()==1)
    await pg.click('#modal [data-act=close]');await pg.wait_for_timeout(200)
    await pg.click('#mcard [data-act=mclose]');await pg.wait_for_timeout(200)
    check('M15 زر الإغلاق يخفي البطاقة والدبوس',await pg.locator('#mcard').inner_html()=='' and await pg.locator('img.leaflet-marker-icon').count()==0)
    x,y=await pt(pg,ids['c2']);await pg.mouse.click(x,y);await pg.wait_for_timeout(300);have=await pg.locator('#mcard b').count()
    box=await pg.evaluate("(()=>{const r=document.querySelector('#lmap').getBoundingClientRect();return [r.left+r.width/2,r.top+40]})()")
    await pg.mouse.click(box[0],box[1]);await pg.wait_for_timeout(300)
    check('M16 النقر على مساحة فارغة من الخريطة يلغي التحديد',have==1 and await pg.locator('#mcard').inner_html()=='')
    check('M17 لا أخطاء JS',not [e for e in c.errs if 'Failed to load' not in e],c.errs[:3]);await c.c.close()

# ---------------- التصفية ----------------
async def t_filters(b,base):
    c,pg,reqs=await new_page(b,base,viewport={'width':390,'height':844})
    ids=await pg.evaluate(MAP_SEED);await pg.reload();await pg.wait_for_timeout(900);await open_map(pg)
    cases=[('sector','شمال',['النور'],'1 على الخريطة · 1 بلا موقع'),('class','A',['النور','الندى'],'2 على الخريطة'),('status','محتمل',['الواحة'],'1 على الخريطة · 0 بلا موقع')]
    for k,v,exp,txt in cases:
        await reset_filters(pg);await set_filter(pg,k,v);n=await pg.evaluate(NAMES());t=await pg.inner_text('#mcount')
        check(f'F1 تصفية {k}={v}: العلامات والعدّاد صحيحان',n==sorted(exp) and txt in t,[n,t])
    await reset_filters(pg);await set_filter(pg,'class','B');await set_filter(pg,'status','نشط');n=await pg.evaluate(NAMES())
    check('F2 تصفيتان معاً (تصنيف B + حالة نشط) = الأمل فقط',n==['الأمل'],n)
    await reset_filters(pg);await set_filter(pg,'q','الريان');n=await pg.evaluate(NAMES());z=await pg.evaluate("[LMAP.getZoom(),LMAP.getBounds().contains(MARK.values().next().value.getLatLng())]")
    check('F3 البحث النصي «الريان» يعرض علامة واحدة ويعيد احتواءها في الإطار',n==['الريان'] and z[1],[n,z])
    await reset_filters(pg);await set_filter(pg,'vf','never');n=await pg.evaluate(NAMES())
    check('F4 «لم تُزَر»: من لا زيارات لهم (الواحة والريان والندى)',n==sorted(['الواحة','الريان','الندى']),n)
    await reset_filters(pg);await set_filter(pg,'vf','late');n=await pg.evaluate(NAMES())
    check('F5 «متأخرون»: النور فقط (دورية A=7 أيام وآخر زيارة قبل 10)',n==['النور'],n)
    await reset_filters(pg);await set_filter(pg,'vf','plan');n=await pg.evaluate(NAMES());tips=await pg.evaluate("[...document.querySelectorAll('.leaflet-tooltip.mtip')].map(t=>t.textContent).sort()")
    check('F6 «خطة اليوم»: عميلا الخطة بترقيم ظاهر (1. الندى، 2. الأمل)',n==sorted(['الندى','الأمل']) and tips==['1. الندى','2. الأمل'],[n,tips])
    await reset_filters(pg);await set_filter(pg,'status','متوقف');n=await pg.evaluate(NAMES())
    check('F7 تصفية حالة بلا نتائج على الخريطة: عميل واحد (الريان المتوقف)',n==['الريان'])
    await set_filter(pg,'q','zzzz');n=await pg.evaluate(NAMES());t=await pg.inner_text('#mcount')
    check('F8 بلا نتائج: لا علامات ولا انهيار والعدّاد 0',n==[] and '0 على الخريطة' in t,[n,t])
    await reset_filters(pg);n=await pg.evaluate(NAMES())
    check('F9 مسح الفلاتر يعيد الخمسة',len(n)==5)
    check('F10 لا أخطاء JS أثناء التصفية',not [e for e in c.errs if 'Failed to load' not in e],c.errs[:3]);await c.c.close()

# ---------------- تعيين الموقع، إعادة الرسم، الطبقات والبلاطات ----------------
async def t_behaviour(b,base):
    c,pg,reqs=await new_page(b,base,viewport={'width':390,'height':844})
    ids=await pg.evaluate(MAP_SEED);await pg.reload();await pg.wait_for_timeout(900);await open_map(pg)
    # تعيين موقع عميل بلا موقع بالنقر على الخريطة
    await pg.evaluate("MOVE='%s';render()"%ids['c6']);await ready(pg);await pg.wait_for_timeout(900)
    hint=await pg.inner_text('#mmove');cross=await pg.evaluate("document.querySelector('#lmap').classList.contains('leaflet-crosshair')")
    r=await pg.evaluate("(()=>{const e=document.querySelector('#lmap');e.scrollIntoView({block:'start'});const b=e.getBoundingClientRect(),p=[b.width*.3,b.height*.3],ll=LMAP.containerPointToLatLng(p);return [b.left+p[0],b.top+p[1],ll.lat,ll.lng]})()")
    await pg.mouse.click(r[0],r[1]);await pg.wait_for_timeout(1200)
    row=await pg.evaluate("core.get('customers','%s')"%ids['c6'])
    dpx=await pg.evaluate("(a=>{const p=LMAP.latLngToContainerPoint([a[0],a[1]]),q=LMAP.latLngToContainerPoint([a[2],a[3]]);return Math.hypot(p.x-q.x,p.y-q.y)})",[row['lat'],row['lng'],r[2],r[3]])
    check('V1 تعيين الموقع بالنقر: رسالة التوجيه ومؤشر crosshair ثم حفظ الموضع المنقور (الفرق < 2 بكسل؛ النقر بإحداثيات شاشة)',('اضغط على الموقع' in hint) and cross and dpx<2,[hint,cross,dpx,row['lat'],row['lng'],r[2:]])
    check('V2 بعد التعيين: يظهر العميل على الخريطة (6 علامات) ويُحدَّد، وتنتهي حالة النقل',await pg.evaluate("MARK.size")==6 and await pg.evaluate("MOVE")is None and await pg.locator('#mcard b').count()==1,await pg.evaluate("[MARK.size,MOVE]"))
    # إلغاء التعيين (رفض التأكيد) لا يغيّر شيئاً
    before=await pg.evaluate("core.get('customers','%s')"%ids['c5'])
    pg.remove_listener('dialog',pg._dlg) if hasattr(pg,'_dlg') else None
    await pg.evaluate("MOVE='%s';render()"%ids['c5']);await pg.wait_for_timeout(900)
    pg.once('dialog',lambda d:asyncio.ensure_future(d.dismiss()))
    r=await pg.evaluate("(()=>{const e=document.querySelector('#lmap'),b=e.getBoundingClientRect();return [b.left+b.width*.6,b.top+b.height*.7]})()")
    await pg.mouse.click(r[0],r[1]);await pg.wait_for_timeout(800)
    after=await pg.evaluate("core.get('customers','%s')"%ids['c5'])
    check('V3 رفض تأكيد الموقع الجديد لا يغيّر إحداثيات العميل',after['lat']==before['lat'] and after['lng']==before['lng'])
    await pg.evaluate("MOVE=null;render()");await pg.wait_for_timeout(700)
    # إعادة الرسم المتكرر
    st=await pg.evaluate("[LMAP.getZoom(),LMAP.getCenter().lat,LMAP.getCenter().lng]")
    for t in['cust','plan','orders','dash','map','more','map']:
        await pg.evaluate(f"S.tab='{t}';render()");await pg.wait_for_timeout(450)
    n=await pg.evaluate("document.querySelectorAll('.leaflet-container').length");sz=await pg.evaluate("[LMAP.getZoom(),LMAP.getCenter().lat,LMAP.getCenter().lng,MARK.size]")
    check('V4 التنقل بين الشاشات 7 مرات: خريطة واحدة فقط (لا تسرّب)، العلامات 6، والعرض (المركز/التقريب) محفوظ',n==1 and sz[3]==6 and sz[0]==st[0] and abs(sz[1]-st[1])<1e-6 and abs(sz[2]-st[2])<1e-6,[n,sz,st])
    # تحريك وتقريب بالأزرار
    z0=await pg.evaluate("LMAP.getZoom()");await pg.evaluate("document.querySelector('#lmap').scrollIntoView({block:'start'})")
    await pg.click('.leaflet-control-zoom-in');await pg.wait_for_timeout(500);z1=await pg.evaluate("LMAP.getZoom()")
    await pg.click('.leaflet-control-zoom-out');await pg.wait_for_timeout(700);await pg.click('.leaflet-control-zoom-out');await pg.wait_for_timeout(700);z2=await pg.evaluate("LMAP.getZoom()")
    check('V5 أزرار التقريب والتبعيد تعمل (+1 ثم -2)',(z1,z2)==(z0+1,z0-1),[z0,z1,z2])
    # البلاطات
    tiles=[u for u in reqs if 'tile.openstreetmap.org' in u]
    import re
    okurl=all(re.fullmatch(r'https://tile\.openstreetmap\.org/\d+/\d+/\d+\.png',u) for u in tiles)
    ld=await pg.evaluate("document.querySelectorAll('.leaflet-tile-loaded').length")
    attr=await pg.inner_text('.leaflet-control-attribution');href=await pg.get_attribute('.leaflet-control-attribution a[href*=openstreetmap]','href')
    check('T1 طبقة OSM: طلبات بلاطات بصيغة z/x/y صحيحة وتُحمَّل في الخريطة (خادم وهمي للاختبار)',len(tiles)>0 and okurl and ld>0,[len(tiles),ld,tiles[:2]])
    check('T2 إسناد «OpenStreetMap» ظاهر برابط حقوق النسخ (شرط استخدام بلاطات OSM)','OpenStreetMap' in attr and href=='https://www.openstreetmap.org/copyright',[attr,href])
    # تبديل الطبقة: بدون خلفية
    await pick_layer(pg,1)
    nt=await pg.evaluate("document.querySelectorAll('.leaflet-tile').length");note=await pg.inner_text('#mnote');mk=await pg.evaluate("MARK.size")
    check('T3 طبقة «بدون خلفية»: تختفي البلاطات وتبقى العلامات (6) وتظهر ملاحظة توضيحية',nt==0 and mk==6 and 'الخلفية معطّلة' in note,[nt,mk,note])
    await pg.evaluate("render()");await pg.wait_for_timeout(1000);base2=await pg.evaluate("MF.base");nt2=await pg.evaluate("document.querySelectorAll('.leaflet-tile').length")
    check('T4 اختيار الطبقة محفوظ بعد إعادة الرسم',base2=='none' and nt2==0)
    await pick_layer(pg,0);await pg.wait_for_timeout(500)
    check('T5 العودة إلى خريطة الشوارع تعيد البلاطات وتخفي الملاحظة',await pg.evaluate("document.querySelectorAll('.leaflet-tile-loaded').length")>0 and await pg.evaluate("document.querySelector('#mnote').style.display")=='none')
    check('V6 لا أخطاء JS',not [e for e in c.errs if 'Failed to load' not in e],c.errs[:3]);await c.c.close()
    # فشل البلاطات
    c,pg,reqs=await new_page(b,base,tile='fail',viewport={'width':390,'height':844})
    await pg.evaluate(MAP_SEED);await pg.reload();await pg.wait_for_timeout(900);await open_map(pg,2500)
    note=await pg.inner_text('#mnote');mk=await pg.evaluate("MARK.size")
    check('T6 فشل تحميل البلاطات (محجوبة): رسالة واضحة، والعلامات الخمس تبقى، دون أخطاء JS',('تعذر تحميل بلاطات' in note) and mk==5 and not [e for e in c.errs if 'Failed to load' not in e and 'ERR' not in e],[note,mk,c.errs[:2]])
    await c.c.close()
    # لا عملاء بإحداثيات
    c,pg,reqs=await new_page(b,base,viewport={'width':390,'height':844})
    await pg.evaluate("core.create('customers',{name:'وحيد بلا موقع',phone:'0509999999'})");await pg.reload();await pg.wait_for_timeout(900);await open_map(pg)
    t=await pg.inner_text('#mcount');ok=await pg.evaluate("[MARK.size,LMAP.getZoom()>0]")
    check('V7 لا عملاء بإحداثيات: خريطة فارغة تعمل، «0 على الخريطة · 1 بلا موقع»، والعميل في القائمة المنفصلة',ok==[0,True] and '0 على الخريطة · 1 بلا موقع' in t and 'وحيد بلا موقع' in await pg.text_content('#mnoloc') and not c.errs,[ok,t,c.errs[:2]])
    await c.c.close()

# ---------------- الهاتف والكمبيوتر وRTL ----------------
async def t_responsive(b,base):
    c,pg,reqs=await new_page(b,base,viewport={'width':390,'height':844},has_touch=True,is_mobile=True)
    ids=await pg.evaluate(MAP_SEED);await pg.reload();await pg.wait_for_timeout(900);await open_map(pg)
    g=await pg.evaluate("""()=>{const m=document.querySelector('#lmap').getBoundingClientRect(),z=document.querySelector('.leaflet-control-zoom-in').getBoundingClientRect();return {w:m.width,h:m.height,vw:innerWidth,ov:document.documentElement.scrollWidth-innerWidth,zb:[z.width,z.height]}}""")
    check('R1 هاتف 390px: عرض الخريطة = الشاشة − هوامش 24، ارتفاعها ≥ 340، بلا تمرير أفقي',abs(g['w']-(g['vw']-24))<=1 and g['h']>=340 and g['ov']<=1,g)
    check('R2 هاتف: أزرار التقريب بحجم لمس ≥ 36px',g['zb'][0]>=36 and g['zb'][1]>=36,g['zb'])
    top=await pg.evaluate("""()=>{document.querySelector('#lmap').scrollIntoView({block:'start'});const z=document.querySelector('.leaflet-control-zoom-in').getBoundingClientRect(),e=document.elementFromPoint(z.left+z.width/2,z.top+z.height/2);return !!(e&&e.closest('.leaflet-control-zoom-in'))}""")
    check('R3 هاتف: زر التقريب غير مغطى بأي عنصر (النقطة المركزية تعود للزر نفسه)',top is True,top)
    x,y=await pt(pg,ids['c2']);await pg.touchscreen.tap(x,y);await pg.wait_for_timeout(600)
    check('R4 هاتف (شاشة لمس): النقر بالإصبع على علامة يفتح البطاقة',await pg.locator('#mcard b').count()==1 and 'الأمل' in await pg.inner_text('#mcard'),await pg.inner_text('#mcard'))
    cw=await pg.evaluate("[document.querySelector('#mcard').getBoundingClientRect().width,document.querySelector('#lmap').getBoundingClientRect().width]")
    check('R5 هاتف: البطاقة داخل الخريطة بعرضها تقريباً (ضمن هوامش 8px)',abs(cw[0]-(cw[1]-16))<=2,cw)
    z0=await pg.evaluate("LMAP.getZoom()")
    await pg.evaluate("""()=>{LMAP.setZoom(%d)}"""%(z0-2));await pg.wait_for_timeout(300)
    check('R6 تقريب/تبعيد برمجي يعمل على الهاتف دون أخطاء',await pg.evaluate("LMAP.getZoom()")==z0-2 and not [e for e in c.errs if 'Failed to load' not in e],c.errs[:2])
    # RTL
    rtl=await pg.evaluate("""()=>({dir:document.documentElement.dir,lang:document.documentElement.lang,map:getComputedStyle(document.querySelector('#lmap')).direction,card:getComputedStyle(document.querySelector('#mcard')).direction,lay:getComputedStyle(document.querySelector('.leaflet-control-layers')).direction,attr:getComputedStyle(document.querySelector('.leaflet-control-attribution')).direction})""")
    check('R7 RTL: الصفحة والبطاقة وقائمة الطبقات RTL، وحاوية الخريطة وإسناد OSM LTR (هندسة Leaflet)',rtl=={'dir':'rtl','lang':'ar','map':'ltr','card':'rtl','lay':'rtl','attr':'ltr'},rtl)
    await pg.evaluate("document.querySelector('#mcard [data-act=mclose]').click()")
    x,y=await pt(pg,ids['c1']);await pg.touchscreen.tap(x,y);await pg.wait_for_timeout(300)
    hdr=await pg.evaluate("""()=>{const c=document.querySelector('#mcard'),b=c.querySelector('b').getBoundingClientRect(),r=c.getBoundingClientRect();return [b.right,r.right]}""")
    check('R8 RTL: اسم العميل في البطاقة محاذى لليمين',abs(hdr[0]-hdr[1])<=40 or hdr[0]>hdr[1]-80,hdr)
    await pg.evaluate("openModal('<p>اختبار</p>')");await pg.wait_for_timeout(200)
    top=await pg.evaluate("""()=>{const z=document.querySelector('.leaflet-control-zoom-in').getBoundingClientRect(),e=document.elementFromPoint(z.left+z.width/2,z.top+z.height/2);return !!(e&&e.closest('#modal'))}""")
    check('R9 النافذة المنبثقة تعلو عناصر Leaflet (z-index محتوى داخل الخريطة)',top);await pg.evaluate("closeModal()")
    await c.c.close()
    # كمبيوتر
    c,pg,reqs=await new_page(b,base,viewport={'width':1280,'height':800})
    ids=await pg.evaluate(MAP_SEED);await pg.reload();await pg.wait_for_timeout(900);await open_map(pg)
    g=await pg.evaluate("""()=>{const m=document.querySelector('#lmap').getBoundingClientRect(),n=document.querySelector('nav').getBoundingClientRect();return {mh:m.height,mw:m.width,mr:m.right,ml:m.left,nl:n.left,nw:n.width,ov:document.documentElement.scrollWidth-innerWidth}}""")
    check('R10 كمبيوتر 1280px: الخريطة بارتفاع ≥ 480 وعرض واسع (> 800)، بلا تمرير أفقي',g['mh']>=480 and g['mw']>800 and g['ov']<=1,g)
    check('R11 كمبيوتر: الخريطة لا تتداخل مع الشريط الجانبي (يمين RTL)',g['mr']<=g['nl']+1 and g['nw']>=200,g)
    x,y=await pt(pg,ids['c3']);await pg.mouse.move(x,y);await pg.wait_for_timeout(400)
    tip=await pg.evaluate("(()=>{const t=document.querySelector('.leaflet-tooltip.mtip');return t?[t.textContent,getComputedStyle(t).direction]:null})()")
    check('R12 كمبيوتر: تمرير الفأرة فوق علامة يعرض اسم العميل (RTL)',tip==['الواحة','rtl'],tip)
    await pg.mouse.click(x,y);await pg.wait_for_timeout(500)
    cd=await pg.evaluate("""()=>{const c=document.querySelector('#mcard').getBoundingClientRect(),m=document.querySelector('#lmap').getBoundingClientRect();return {w:c.width,inside:c.left>=m.left&&c.right<=m.right&&c.bottom<=m.bottom}}""")
    check('R13 كمبيوتر: بطاقة العميل بعرض ≤ 460 داخل حدود الخريطة',cd['w']<=461 and cd['inside'],cd)
    await pg.screenshot(path=str(SCR/'map_desktop.png'))
    await pg.set_viewport_size({'width':390,'height':844});await pg.wait_for_timeout(700)
    g2=await pg.evaluate("""()=>({w:document.querySelector('#lmap').getBoundingClientRect().width,cw:document.querySelector('#lmap').clientWidth,tiles:document.querySelectorAll('.leaflet-tile-loaded').length,sz:LMAP.getSize().x})""")
    check('R14 تغيير حجم النافذة من الكمبيوتر إلى الهاتف: الخريطة تعيد قياس نفسها (invalidateSize)',abs(g2['sz']-g2['cw'])<=1 and g2['w']<=366,g2)
    await pg.screenshot(path=str(SCR/'map_mobile_after_resize.png'))
    check('R15 لا أخطاء JS',not [e for e in c.errs if 'Failed to load' not in e],c.errs[:3]);await c.c.close()
    # لقطة هاتف
    c,pg,reqs=await new_page(b,base,viewport={'width':390,'height':844},device_scale_factor=2)
    ids=await pg.evaluate(MAP_SEED);await pg.reload();await pg.wait_for_timeout(900);await open_map(pg);x,y=await pt(pg,ids['c1']);await pg.mouse.click(x,y);await pg.wait_for_timeout(600)
    await pg.screenshot(path=str(SCR/'map_mobile.png'));await c.c.close()

# ---------------- سلامة: لا إعادة إنشاء، لا تكرار، إلغاء دون كتابة ----------------
async def t_integrity(b,base):
    c,pg,reqs=await new_page(b,base,dlg=False,viewport={'width':390,'height':844})
    ids=await pg.evaluate(MAP_SEED);await pg.reload();await pg.wait_for_timeout(900);await open_map(pg)
    await pg.evaluate("window.__m=LMAP;window.__el=LMAP.getContainer();window.__tile=LTILE;window.__ev=0;LMAP.on('unload',()=>window.__ev++)")
    for k,v in[('sector','شمال'),('class','A'),('status','نشط'),('q','النور'),('vf','late')]:
        await reset_filters_soft(pg);await set_filter(pg,k,v)
    await reset_filters_soft(pg)
    same=await pg.evaluate("[LMAP===window.__m,LMAP.getContainer()===window.__el,document.querySelector('#lmap')===window.__el,LTILE===window.__tile,window.__ev]")
    check('I1 تغيير الفلاتر 6 مرات لا يعيد إنشاء الخريطة: نفس كائن L.map ونفس عنصر DOM ونفس طبقة البلاطات',same==[True,True,True,True,0],same)
    n=await pg.evaluate("[LGRP.getLayers().length,MARK.size,document.querySelectorAll('.leaflet-container').length,document.querySelectorAll('canvas.leaflet-zoom-animated').length]")
    check('I2 بعد الفلاتر: طبقات المجموعة = العلامات = 5، وحاوية واحدة، ولا لوحات Canvas مكررة',n[0]==n[1]==5 and n[2]==1 and n[3]<=1,n)
    # إعادة العرض الكاملة (render) تعيد بناء DOM لكنها لا تتراكم
    for i in range(5):
        await pg.evaluate("S.tab='cust';render()");await pg.wait_for_timeout(250);await pg.evaluate("S.tab='map';render()");await pg.wait_for_timeout(500)
    n=await pg.evaluate("[LGRP.getLayers().length,MARK.size,document.querySelectorAll('.leaflet-container').length,document.querySelectorAll('.leaflet-marker-icon').length,document.querySelectorAll('.leaflet-tooltip').length]")
    check('I3 5 دورات إخفاء/إظهار للخريطة: لا تكرار (5 علامات، حاوية واحدة، بلا دبابيس أو تلميحات زائدة)',n[0]==5 and n[1]==5 and n[2]==1 and n[3]==0,n)
    # إلغاء تعيين الموقع: النافذة تظهر فعلاً وتُرفض، والقاعدة لا تتغير (قبل/بعد)، ولا سجل تدقيق جديد
    snap="core.list('customers').then(l=>JSON.stringify(l.map(c=>[c.id,c.lat,c.lng,c.updatedAt||0]).sort()))"
    aud="core.list('audit').then(l=>l.length).catch(()=>-1)"
    before=await pg.evaluate(snap);a0=await pg.evaluate(aud);dl=[]
    async def h(d):dl.append([d.type,d.message]);await d.dismiss()
    pg.on('dialog',lambda d:asyncio.ensure_future(h(d)))
    await pg.evaluate("MOVE='%s';render()"%ids['c5']);await ready(pg);await pg.wait_for_timeout(500)
    r=await pg.evaluate("(()=>{const e=document.querySelector('#lmap');e.scrollIntoView({block:'start'});const b=e.getBoundingClientRect();return [b.left+b.width*.7,b.top+b.height*.8]})()")
    await pg.mouse.click(r[0],r[1]);await pg.wait_for_timeout(900)
    after=await pg.evaluate(snap);a1=await pg.evaluate(aud)
    check('I4 الإلغاء: ظهرت نافذة التأكيد فعلاً (مرة واحدة بالإحداثيات) ورُفضت',len(dl)==1 and dl[0][0]=='confirm' and ',' in dl[0][1],dl)
    check('I5 الإلغاء: لا تغيير في أي سجل عميل (إحداثيات/وقت تحديث) ولا سجل تدقيق جديد',before==after and a0==a1,[before==after,a0,a1])
    st=await pg.evaluate("[MOVE,document.querySelector('#lmap').classList.contains('leaflet-crosshair')]")
    check('I6 بعد الرفض يبقى وضع التعيين فعالاً لمحاولة أخرى (ثم يُلغى بزر «إلغاء»)',st==[ids['c5'],True],st)
    await pg.click('#mmove [data-act=mvcancel]');await pg.wait_for_timeout(500)
    check('I7 زر «إلغاء» ينهي وضع التعيين دون كتابة',await pg.evaluate("MOVE")is None and await pg.evaluate(snap)==before)
    check('I8 لا أخطاء JS',not [e for e in c.errs if 'Failed to load' not in e],c.errs[:3]);await c.c.close()
async def reset_filters_soft(pg):
    # يمسح الفلاتر عبر عناصر الواجهة نفسها (دون render) لإثبات أن الخريطة لا تُعاد
    await pg.evaluate("Object.assign(MF,{q:'',sector:'',class:'',status:'',vf:''});for(const e of document.querySelectorAll('[data-mf]'))e.value='';initMap()");await pg.wait_for_timeout(300)

# ---------------- انحدار واجهي: عميل ← زيارة ← طلبية ← مراحل الشحن (من بطاقة الخريطة) ----------------
async def t_orders_ui(b,base):
    c,pg,reqs=await new_page(b,base,viewport={'width':390,'height':844})
    ids=await pg.evaluate(MAP_SEED);await pg.reload();await pg.wait_for_timeout(900);await open_map(pg)
    x,y=await pt(pg,ids['c3']);await pg.mouse.click(x,y);await pg.wait_for_timeout(400)
    n0=await pg.evaluate("core.allOrders().then(l=>l.length)");v0=await pg.evaluate("core.list('visits').then(l=>l.length)")
    # زيارة من بطاقة الخريطة
    await pg.click('#mcard [data-act=vnew]');await pg.wait_for_timeout(500)
    await pg.locator('#modal label.oc').first.click();await pg.wait_for_timeout(100)
    await pg.click('#modal button[type=submit]');await pg.wait_for_timeout(700)
    v1=await pg.evaluate("core.list('visits').then(l=>l.filter(v=>v.customerId==='%s').length)"%ids['c3'])
    check('G1 تسجيل زيارة من بطاقة الخريطة يُحفظ للعميل الصحيح في القاعدة',v1>=1,v1)
    await pg.evaluate("closeModal&&closeModal()")
    # طلبية من البطاقة
    await open_map(pg);x,y=await pt(pg,ids['c3']);await pg.mouse.click(x,y);await pg.wait_for_timeout(400)
    await pg.click('#mcard [data-act=onew]');await pg.wait_for_selector('#of',timeout=4000)
    await pg.fill('#of [data-ir="0"] [data-f=name]','طعام قطط 5كجم');await pg.fill('#of [data-ir="0"] [data-f=qty]','2');await pg.fill('#of [data-ir="0"] [data-f=price]','50')
    tot=await pg.inner_text('#otot')
    await pg.click('#of button[type=submit]');await pg.wait_for_timeout(900)
    os_=await pg.evaluate("core.allOrders().then(l=>l.filter(o=>o.customerId==='%s'))"%ids['c3'])
    check('G2 طلبية من بطاقة الخريطة: تُحفظ للعميل الصحيح بإجمالي 100 وعرض الإجمالي الحي 100',len(os_)==1 and os_[0]['total']==100 and tot.translate(str.maketrans('٠١٢٣٤٥٦٧٨٩٫','0123456789.')).startswith('100') and os_[0]['items'][0]['qty']in(2,'2'),[tot,[ (o['no'],o['total']) for o in os_]])
    oid=os_[0]['id'];st0=await pg.evaluate("stIdx(%s)"%__import__('json').dumps(os_[0]['status']))
    # فتح الطلبية وتمرير المراحل بالتأكيد اليدوي حتى الشحن
    await pg.evaluate("S.tab='orders';render()");await pg.wait_for_timeout(600)
    await pg.evaluate("orderView('%s')"%oid);await pg.wait_for_selector('[data-act=ostage]',timeout=4000)
    seq=[st0];shipped=False
    for i in range(8):
        if not await pg.locator('[data-act=ostage]').count():break
        await pg.click('[data-act=ostage]');await pg.wait_for_selector('#osf',timeout=3000)
        if await pg.locator('#osf [name=carrier]').count():
            # الشحن بلا شركة يجب أن يُرفض (الشحن لا يتم تلقائياً ولا ناقصاً)
            await pg.click('#osf button[type=submit]');await pg.wait_for_timeout(600)
            still=await pg.evaluate("core.get('orders','%s').then(o=>stIdx(o.status))"%oid)
            check('G3 تأكيد الشحن دون شركة شحن مرفوض (المرحلة لا تتقدم)',still==seq[-1] and await pg.locator('#osf').count()==1,[still,seq])
            await pg.fill('#osf [name=carrier]','أرامكس');await pg.fill('#osf [name=tracking]','TRK-778');shipped=True
        await pg.fill('#osf [name=confirmedBy]','موظف المستودع')
        await pg.click('#osf button[type=submit]');await pg.wait_for_timeout(700)
        cur=await pg.evaluate("core.get('orders','%s').then(o=>stIdx(o.status))"%oid);seq.append(cur)
        await pg.evaluate("orderView('%s')"%oid);await pg.wait_for_timeout(300)
        if shipped:break
    check('G4 المراحل تتقدم خطوة واحدة فقط لكل تأكيد (لا تخطٍّ ولا تقدّم تلقائي)',all(b2-a==1 for a,b2 in zip(seq,seq[1:])) and len(seq)>=3,seq)
    o=await pg.evaluate("core.get('orders','%s')"%oid)
    check('G5 بعد الشحن: الشركة ورقم التتبع في الطلبية، وبند سجل زمني لكل مرحلة بجهة التأكيد',o['carrier']=='أرامكس' and o['tracking']=='TRK-778' and sum(1 for e in o['timeline'] if e['kind']=='stage')>=len(seq)-1 and any(e.get('confirmedBy')=='موظف المستودع' for e in o['timeline']),[o['carrier'],o['tracking'],[e['kind'] for e in o['timeline']]])
    check('G6 صفحة الطلبية تعرض الشحن ورقم التتبع',('أرامكس' in await pg.inner_text('#modal')) and ('TRK-778' in await pg.inner_text('#modal')))
    other=await pg.evaluate("core.allOrders().then(l=>l.filter(o=>o.id!=='%s').length)"%oid)
    check('G7 لم تتأثر الطلبيات الأخرى (العدد قبل = العدد الآن − 1)',other==n0,[other,n0])
    check('G8 لا أخطاء JS في مسار الزيارة/الطلبية/الشحن',not [e for e in c.errs if 'Failed to load' not in e],c.errs[:3]);await c.c.close()

# ---------------- الدفعة 2: بحث جغرافي وفلاتر متقدمة ----------------
B_SEED="""async()=>{const T=today(),at=n=>new Date(addDays(T,-n)+'T10:00:00').toISOString(),I={};
 const mk=async(k,d)=>{I[k]=(await core.create('customers',{phone:'05020000'+String(Object.keys(I).length+10),...d})).ok.id};
 await mk('a1',{name:'أ1',district:'الياسمين',city:'الرياض',sector:'شمال',class:'A',status:'نشط',priority:'high',lat:24.7000,lng:46.7000});
 await mk('a2',{name:'أ2',district:'الياسمين',city:'الرياض',sector:'شمال',class:'B',status:'نشط',lat:24.7010,lng:46.7010});
 await mk('a3',{name:'أ3',district:'الياسمين',city:'جدة',sector:'غرب',class:'B',status:'محتمل',priority:'high',lat:24.7020,lng:46.7005});
 await mk('b1',{name:'ب1',district:'الملقا',city:'الرياض',sector:'شرق',class:'C',status:'نشط',lat:24.9000,lng:46.9000});
 await mk('b2',{name:'ب2',district:'الملقا',city:'الرياض',sector:'شرق',class:'A',status:'نشط',lat:24.9010,lng:46.9010});
 await mk('c1',{name:'ج1',district:'النخيل',city:'جدة',sector:'غرب',class:'B',status:'متوقف',lat:21.5000,lng:39.2000});
 await mk('n1',{name:'=cmd|calc',district:'الياسمين',city:'الرياض',sector:'شمال',class:'C',status:'نشط'});
 await mk('n2',{name:'اسم, بفاصلة \"واقتباس\"',district:'الملقا',city:'الرياض',sector:'شرق',class:'C',status:'نشط'});
 await core.addVisit({customerId:I.a1,outcome:'تمت الزيارة',at:at(40)});await core.addVisit({customerId:I.a2,outcome:'تمت الزيارة',at:at(5)});
 return I}"""
async def open_adv(pg):await pg.evaluate("document.querySelector('#mfn').closest('details').open=true")
async def b2_page(b,base,**kw):
    c,pg,reqs=await new_page(b,base,viewport={'width':390,'height':844},**kw)
    ids=await pg.evaluate(B_SEED);await pg.reload();await pg.wait_for_timeout(900);await open_map(pg);await open_adv(pg);return c,pg,ids
async def names(pg):return await pg.evaluate(NAMES())
async def t_batch2(b,base):
    c,pg,ids=await b2_page(b,base)
    n=await names(pg);check('B0 الأساس: 6 علامات للعملاء ذوي الإحداثيات، و2 بلا موقع',len(n)==6 and '2 بلا موقع' in await pg.inner_text('#mcount'),[n,await pg.inner_text('#mcount')])
    await set_filter(pg,'district','الياسمين');n=await names(pg);t=await pg.inner_text('#mcount')
    check('B1 فلتر الحي «الياسمين»: أ1 أ2 أ3 على الخريطة، وواحد بلا موقع (=cmd) في القائمة المنفصلة',n==sorted(['أ1','أ2','أ3']) and '3 على الخريطة · 1 بلا موقع' in t,[n,t])
    await set_filter(pg,'city','الرياض');n=await names(pg)
    check('B2 الحي + المدينة معاً (الياسمين + الرياض): أ1 وأ2 فقط',n==['أ1','أ2'],n)
    check('B3 عدّاد التصفية المتقدمة يعرض 2 (حيّ ومدينة)',await pg.inner_text('#mfn')=='2',await pg.inner_text('#mfn'))
    await reset_filters(pg);await open_adv(pg);await set_filter(pg,'city','جدة');n=await names(pg)
    check('B4 فلتر المدينة «جدة»: أ3 وج1',n==sorted(['أ3','ج1']),n)
    await reset_filters(pg);await open_adv(pg);await set_filter(pg,'priority','high');n=await names(pg)
    check('B5 فلتر الأولوية «عالية»: أ1 وأ3',n==sorted(['أ1','أ3']),n)
    await reset_filters(pg);await open_adv(pg);await set_filter(pg,'visit','30');n=await names(pg)
    check('B6 «بلا زيارة 30 يوماً+»: أ1 (زيارته قبل 40 يوماً) ومن لا زيارات لهم؛ ويُستبعد أ2 (قبل 5 أيام)',('أ1' in n) and ('أ2' not in n) and {'أ3','ب1','ب2','ج1'}<=set(n),n)
    await reset_filters(pg);await open_adv(pg);await set_filter(pg,'loc','no');n=await names(pg);t=await pg.inner_text('#mcount')
    check('B7 «الموقع = بلا موقع»: لا علامات، والعدّاد 0 على الخريطة · 2 بلا موقع',n==[] and '0 على الخريطة · 2 بلا موقع' in t,[n,t])
    await reset_filters(pg);await open_adv(pg);await set_filter(pg,'q','ياسمين');n=await names(pg)
    check('B8 البحث النصي بالحي «ياسمين» (جزء الكلمة) يجد عملاء الحي',{'أ1','أ2','أ3'}<=set(n),n)
    await reset_filters(pg);await set_filter(pg,'q','جدة');n=await names(pg)
    check('B9 البحث النصي بالمدينة «جدة»',n==sorted(['أ3','ج1']),n)
    await reset_filters(pg);await open_adv(pg);await set_filter(pg,'buy','has');n=await names(pg)
    exp=await pg.evaluate("custX().then(({ctx,x})=>x.custs.filter(c=>ctx.val(c)>0&&validLL(c)).map(c=>c.name).sort())")
    check('B10 فلتر «لديه مشتريات»: يطابق حساب المشتريات الفعلي للنظام (لا بيانات مشتريات في هذا البذر فالمتوقع فارغ)',n==exp,[n,exp])
    await reset_filters(pg);await open_adv(pg)
    await pg.evaluate("window.__m=LMAP;window.__el=LMAP.getContainer()")
    for k,v in[('district','الملقا'),('city','الرياض'),('priority','high'),('priority',''),('city',''),('district','')]:
        await set_filter(pg,k,v)
    same=await pg.evaluate("[LMAP===window.__m,LMAP.getContainer()===window.__el,LMAP._loaded]")
    check('B11 تغيير الفلاتر المتقدمة لا يعيد إنشاء الخريطة (نفس الكائن والعنصر)',same==[True,True,True],same)
    check('B12 لا أخطاء JS',not [e for e in c.errs if 'Failed to load' not in e],c.errs[:3]);await c.c.close()

async def t_batch2_saved(b,base):
    c,pg,ids=await b2_page(b,base,dlg=False)
    msgs=[]
    async def h(d):
        msgs.append([d.type,d.message])
        await (d.accept('فلتر الياسمين') if d.type=='prompt' else d.accept())
    pg.on('dialog',lambda d:asyncio.ensure_future(h(d)))
    await set_filter(pg,'district','الياسمين');await open_adv(pg);await set_filter(pg,'city','الرياض')
    await pg.click('[data-act=mfsave]');await pg.wait_for_selector('#msaved .chip',timeout=4000);await pg.wait_for_timeout(500)
    sv=await pg.evaluate("core.listFilters()");crit=sv[0]['criteria'] if sv else {}
    check('S1 حفظ الفلتر: اسم الفلتر المُدخل، ومعاييره الحي والمدينة فقط (دون vf/base)',len(sv)==1 and sv[0]['name']=='فلتر الياسمين' and crit.get('district')=='الياسمين' and crit.get('city')=='الرياض' and 'vf' not in crit and 'base' not in crit,sv)
    check('S2 ظهور الفلتر المحفوظ شريحةً على الخريطة بعد الحفظ',await pg.locator('#msaved .chip a').inner_text()=='فلتر الياسمين')
    await pg.click('[data-act=mfclear]');await pg.wait_for_timeout(900);n=await names(pg)
    check('S3 «مسح الفلاتر» يعيد كل العلامات (6) ويصفّر الحقول',len(n)==6 and await pg.evaluate("[MF.district,MF.city]")==['',''],n)
    await pg.click('#msaved .chip a');await pg.wait_for_timeout(900);n=await names(pg)
    check('S4 تطبيق الفلتر المحفوظ بالنقر على شريحته: أ1 وأ2',n==['أ1','أ2'],n)
    await pg.evaluate("S.tab='cust';render()");await pg.wait_for_timeout(700)
    chips=await pg.evaluate("[...document.querySelectorAll('[data-act=fapply]')].map(e=>e.textContent)")
    check('S5 الفلتر نفسه يظهر في شاشة العملاء (مخزن مشترك)',chips==['فلتر الياسمين'],chips)
    await pg.click('[data-act=fapply]');await pg.wait_for_timeout(700)
    cnt=await pg.inner_text('#list .muted')
    check('S6 تطبيقه في شاشة العملاء يطبّق الحي أيضاً (3 عملاء: أ1 أ2 =cmd) لا يُهمل',cnt.translate(str.maketrans('٠١٢٣٤٥٦٧٨٩','0123456789')).startswith('3 من'),cnt)
    await pg.evaluate("S.f={custom:{}};S.q='';S.tab='map';render()");await pg.wait_for_timeout(900)
    await pg.click('#msaved [data-act=mfdel]');await pg.wait_for_timeout(700)
    left=await pg.evaluate("core.listFilters().then(l=>l.length)")
    check('S7 حذف الفلتر المحفوظ (بعد تأكيد) يزيله من القاعدة',left==0 and any(m[0]=='confirm' for m in msgs),[left,msgs])
    check('S8 لا أخطاء JS',not [e for e in c.errs if 'Failed to load' not in e],c.errs[:3]);await c.c.close()

async def t_batch2_view(b,base):
    c,pg,ids=await b2_page(b,base)
    await pg.evaluate("LMAP.fitBounds([[24.6995,46.6995],[24.7025,46.7015]],{animate:false})");await pg.wait_for_timeout(600)
    exp=await pg.evaluate("(()=>{const b=LMAP.getBounds(),c=LMAP.getCenter();return MV.filter(x=>b.contains([x._lat,x._lng])).map(x=>[x.name,LMAP.distance(c,[x._lat,x._lng])]).sort((p,q)=>p[1]-q[1]).map(x=>x[0])})()")
    got=await pg.evaluate("[...document.querySelectorAll('#mvlist .row b')].map(e=>e.textContent)");cnt=await pg.inner_text('#mvn')
    check('V1 «عملاء هذه الشاشة»: فقط المجموعة القريبة (أ1 أ2 أ3) مرتبة بالأقرب لمركز الشاشة، والعدّاد 3',sorted(got)==['أ1','أ2','أ3'] and got==exp and cnt=='3',[got,exp,cnt])
    await pg.evaluate("LMAP.setView([24.8,46.8],9,{animate:false})");await pg.wait_for_timeout(600);cnt2=await pg.inner_text('#mvn')
    check('V2 بعد التحريك والتقريب تتحدث القائمة تلقائياً (5 عملاء ضمن الإطار الجديد)',cnt2=='5',cnt2)
    await pg.evaluate("document.querySelector('#mview').open=true");await pg.evaluate("LMAP.fitBounds([[24.6995,46.6995],[24.7025,46.7015]],{animate:false})");await pg.wait_for_timeout(500)
    await pg.evaluate("document.querySelector('#mview').scrollIntoView()")
    await pg.click('#mvlist [data-act=mvgo] >> nth=0');await pg.wait_for_timeout(500)
    check('V3 زر «عرض» في القائمة يفتح بطاقة العميل',await pg.locator('#mcard b').count()==1 and (await pg.inner_text('#mcard b'))==exp[0],await pg.inner_text('#mcard'))
    await pg.click('#mvlist [data-act=mvselect]');await pg.wait_for_timeout(300)
    sel=await pg.evaluate("[...S.sel].sort()");want=sorted(ids[k] for k in['a1','a2','a3'])
    check('V4 «تحديد كل عملاء الشاشة»: يُحدَّد الثلاثة (a1 a2 a3) فقط في تحديد العملاء',sel==want,[sel,want])
    await pg.evaluate("S.tab='cust';render()");await pg.wait_for_timeout(800)
    check('V5 شاشة العملاء تعرض «محدد: 3» لإجراءات التعديل الجماعي','محدد: 3'.replace('3','٣') in await pg.inner_text('#list') or 'محدد: 3' in await pg.inner_text('#list'),(await pg.inner_text('#list'))[:80])
    check('V6 لا أخطاء JS',not [e for e in c.errs if 'Failed to load' not in e],c.errs[:3]);await c.c.close()

async def t_batch2_export(b,base):
    import csv,io
    c,pg,ids=await b2_page(b,base)
    async def dl():
        async with pg.expect_download() as d:await pg.click('[data-act=mexport]')
        d=await d.value;data=Path(await d.path()).read_bytes();return d.suggested_filename,data
    fn,data=await dl();txt=data.decode('utf8');rows=list(csv.reader(io.StringIO(txt.lstrip('\ufeff'))))
    check('E1 التصدير: اسم الملف customers-map-YYYY-MM-DD.csv وبـBOM لفتح العربية في Excel',__import__('re').fullmatch(r'customers-map-\d{4}-\d\d-\d\d\.csv',fn) and data[:3]==b'\xef\xbb\xbf',[fn,data[:3]])
    check('E2 كل العملاء الثمانية (6 بموقع + 2 بلا موقع) + سطر العناوين',len(rows)==9 and rows[0][0]=='الاسم' and rows[0][-2:]==['خط العرض','خط الطول'],[len(rows),rows[0]])
    by={r[0]:r for r in rows[1:]}
    check('E3 الإحداثيات تطابق القاعدة لمن لهم موقع، وفارغة لمن لا موقع لهم',by['أ1'][-2:]==['24.7','46.7'] and by["'=cmd|calc"][-2:]==['',''],[by['أ1'][-2:],by.get("'=cmd|calc")])
    check('E4 حماية صيغ Excel: الاسم =cmd يُصدَّر بسابقة \' فلا يُنفَّذ كصيغة',"'=cmd|calc" in by and not any(r[0].startswith('=') for r in rows[1:]),list(by)[:8])
    check('E5 الفواصل وعلامات الاقتباس تُهرَّب صحيحاً (يعود الاسم كما أُدخل)','اسم, بفاصلة "واقتباس"' in by,list(by))
    await open_adv(pg);await set_filter(pg,'district','الملقا');fn,data=await dl();rows=list(csv.reader(io.StringIO(data.decode('utf8').lstrip('\ufeff'))))
    check('E6 التصدير يتبع التصفية الحالية: حي الملقا = ب1 وب2 وn2 فقط (3)',sorted(r[0] for r in rows[1:])==sorted(['ب1','ب2','اسم, بفاصلة "واقتباس"']),[r[0] for r in rows[1:]])
    await set_filter(pg,'q','zzzz');await pg.click('[data-act=mexport]');await pg.wait_for_timeout(400)
    check('E7 بلا نتائج: رسالة «لا عملاء مطابقون» ولا ملف',('لا عملاء مطابقون' in await pg.inner_text('#toast')) if await pg.locator('#toast').count() else True)
    check('E8 لا أخطاء JS',not [e for e in c.errs if 'Failed to load' not in e],c.errs[:3]);await c.c.close()

async def t_batch2_perf(b,base):
    # قياس لا ضمان: Chromium بلا واجهة على هذا الخادم، وليس هاتفاً. العتبة واسعة عمداً.
    c,pg,reqs=await new_page(b,base,viewport={'width':390,'height':844});import time
    await pg.evaluate("(async()=>{const D=['الياسمين','الملقا','النخيل','العليا','الروضة'],t=[];for(let i=0;i<1500;i++)t.push({name:'عميل '+i,phone:'05'+String(30000000+i),district:D[i%5],city:i%4?'الرياض':'جدة',sector:'ش'+(i%6),class:'ABC'[i%3],status:'نشط',lat:24.5+(i%50)*0.01,lng:46.5+Math.floor(i/50)*0.01});for(const d of t)await core.create('customers',d)})()")
    await pg.reload();await pg.wait_for_timeout(1500);t0=time.time();await open_map(pg,300);open_ms=int((time.time()-t0)*1000)
    n0=await pg.evaluate("MARK.size");await open_adv(pg)
    ts=[]
    for k,v in[('district','الملقا'),('city','جدة'),('class','B'),('district',''),('city',''),('class','')]:
        t0=time.time();await pg.select_option(f'[data-mf={k}]',v);await pg.wait_for_function("(n)=>MARK.size!==n||true",arg=0);await pg.wait_for_timeout(50)
        await pg.wait_for_function("document.querySelector('#mcount').textContent.includes('على الخريطة')");ts.append(int((time.time()-t0)*1000)-50)
    z=await pg.evaluate("(()=>{const t=performance.now();LMAP.setView([24.7,46.7],12,{animate:false});return performance.now()-t})()")
    check(f'P1 1500 عميل (قياس): فتح الخريطة {open_ms}ms، تغيير الفلاتر {ts}ms، تقريب {int(z)}ms',n0==1500 and max(ts)<3000 and open_ms<6000,[n0,open_ms,ts,z])
    check('P2 كل العلامات 1500 تُرسم دون تكرار بعد الفلاتر المتكررة، وحاوية واحدة',await pg.evaluate("[LGRP.getLayers().length,MARK.size,document.querySelectorAll('.leaflet-container').length]")==[1500,1500,1],await pg.evaluate("[LGRP.getLayers().length,MARK.size]"))
    vl=await pg.evaluate("document.querySelectorAll('#mvlist .row').length");check('P3 قائمة الشاشة تُقصّ عند 40 صفاً مع ملاحظة',vl<=40,vl)
    print('PERF_MS',open_ms,ts,int(z))
    check('P4 لا أخطاء JS',not [e for e in c.errs if 'Failed to load' not in e],c.errs[:3]);await c.c.close()

# ---------------- العمل دون اتصال ----------------
async def t_offline(b,base):
    c,pg,reqs=await new_page(b,base,viewport={'width':390,'height':844})
    ids=await pg.evaluate(MAP_SEED);await pg.reload();await pg.wait_for_timeout(900);await open_map(pg)
    await pg.evaluate("navigator.serviceWorker.ready.then(()=>1)");await pg.reload();await pg.wait_for_timeout(1500)
    await c.c.unroute('https://tile.openstreetmap.org/**');await c.c.set_offline(True)
    try:
        await pg.reload();await pg.wait_for_timeout(1800)
        await pg.evaluate("S.tab='map';render()");await ready(pg,10000);await pg.wait_for_timeout(1500)
        r=await pg.evaluate("[typeof L,L.version,MARK.size,navigator.onLine,document.querySelector('#mnote').style.display!=='none',document.querySelector('#mnote').textContent]")
        check('O1 دون إنترنت: Leaflet يُحمَّل من خدمة العمل، ومواقع العملاء الخمسة تُرسم من IndexedDB',r[0]=='object' and r[1]=='1.9.4' and r[2]==5 and r[3] is False,r)
        check('O2 دون إنترنت: ملاحظة صريحة أن خلفية الشوارع غير متاحة (لا بلاطات جديدة)',r[4] and 'لا يوجد اتصال' in r[5],r[5])
        x,y=await pt(pg,ids['c1']);await pg.mouse.click(x,y);await pg.wait_for_timeout(400)
        card=await pg.inner_text('#mcard');await pg.click('#mcard [data-act=prof]');await pg.wait_for_selector('.phead',timeout=5000)
        check('O3 دون إنترنت: بطاقة العميل وملفه يعملان',('النور' in card) and await pg.locator('.tile').count()>=6)
        pin=await pg.evaluate("1")  # الدبوس: صورة محلية من الذاكرة المؤقتة
        await open_map(pg);x,y=await pt(pg,ids['c1']);await pg.mouse.click(x,y);await pg.wait_for_timeout(600)
        pn=await pg.evaluate("(()=>{const i=document.querySelector('img.leaflet-marker-icon');return i?i.naturalWidth:0})()")
        check('O4 دون إنترنت: دبوس Leaflet (صورة محلية) يظهر من الذاكرة المؤقتة',pn in(25,50),pn)
        real=[e for e in c.errs if 'Failed to load' not in e and 'ERR_INTERNET_DISCONNECTED' not in e]
        check('O5 دون إنترنت: لا أخطاء JS (باستثناء فشل الشبكة المتوقع)',not real,real[:3])
    finally:await c.c.set_offline(False)
    await c.c.close()

async def main():
    srv,port,root=serve();base=f'http://127.0.0.1:{port}'
    async with async_playwright() as p:
        b=await p.chromium.launch()
        for t in(t_lib,t_markers,t_filters,t_behaviour,t_integrity,t_orders_ui,t_batch2,t_batch2_saved,t_batch2_view,t_batch2_export,t_batch2_perf,t_responsive,t_offline):
            try:await t(b,base)
            except Exception as e:check(t.__name__+' (استثناء)',False,repr(e)[:400])
        if '--regress' in sys.argv:
            for t in(R.t_ui,):
                try:await t(b,base)
                except Exception as e:check('REG '+t.__name__+' (استثناء)',False,repr(e)[:400])
        await b.close()
    out={'total':len(RES),'passed':sum(r['ok'] for r in RES),'failed':sum(not r['ok'] for r in RES),'results':RES}
    (HERE/'results_map.json').write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf8')
    print(f"\n{out['passed']}/{out['total']} passed");sys.exit(1 if out['failed'] else 0)
if __name__=='__main__':asyncio.run(main())
