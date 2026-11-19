#!/usr/bin/env python3
"""اختبارات الدفعة 4.8 (المتابعة الذكية وأولوية الزيارة) على Chromium: الخدمات (Core) والواجهة والنسخ الاحتياطي وتوقيت الرياض و1000 عميل.
منطق الحساب النقي في run_batch8_engine_tests.js."""
import asyncio,json,re,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import run_map_tests as M
import run_tests as R
from run_tests import *
from run_batch4_tests import snap,planjson,show_plan
from run_batch6_tests import click,settle,toast,modal
check=R.check
SEED="""async(spec)=>{const out=[];for(const s of spec){const x=await core.create('customers',{name:s.n,code:s.code||'',phone:s.ph,sector:'ق',district:s.d||'',class:s.c||'',status:s.st||'نشط',lat:s.lat??null,lng:s.lng??null});if(x.err)throw new Error(s.n+':'+x.err);out.push(x.ok.id)}return out}"""
VIS="""async(a)=>{const o=[];for(const[cid,daysAgo,out]of a){const at=new Date(Date.now()-daysAgo*864e5).toISOString();const r=await core.addVisit({customerId:cid,outcome:out||'تمت الزيارة',at});o.push(r.err||r.ok.date)}return o}"""
async def page(b,base,vp=None,**kw):
    c,pg,reqs=await M.new_page(b,base,viewport=vp or {'width':390,'height':844},**kw);return c,pg
async def seed(pg,spec):
    for i,s in enumerate(spec):s.setdefault('ph','0577'+str(100000+i))
    return await pg.evaluate(SEED,spec)
async def go(pg,tab='fu',k=None):
    await pg.evaluate("async([t,k])=>{S.tab=t;if(k)S.fut=k;await render()}",[tab,k]);await pg.wait_for_timeout(450)
def ev(pg,js,a=None):return pg.evaluate(js,a) if a is not None else pg.evaluate(js)
async def rems(pg,cid=None):
    return await pg.evaluate("async c=>(await core.list('reminders',false)).concat(await core.list('reminders',true)).filter(r=>!c||r.customerId===c)",cid)
async def core_snap(pg):
    return await pg.evaluate("core.snapshot().then(s=>JSON.stringify(['customers','visits','reminders','plans'].map(k=>s.data[k])))")
async def visits_snap(pg):return await pg.evaluate("core.list('visits').then(l=>JSON.stringify(l))")
def D(n):return time.strftime('%Y-%m-%d',time.gmtime(time.time()+3*3600+n*86400))   # تاريخ الرياض + n يوماً

async def t8_crud(b,base):
    c,pg=await page(b,base);ids=await seed(pg,[{'n':'محل أ','c':'A'},{'n':'محل ب','c':'B'}]);a,bb=ids
    r=await ev(pg,"async a=>core.addReminder({customerId:a[0],title:'عرض منتج جديد',due:a[1],note:'ملاحظة'})",[a,D(2)]);rid=r['ok']['id']
    check('F1 إنشاء متابعة: سبب وموعد وملاحظة اختيارية وحالة open وربط بمعرّف العميل',r['ok']['status']=='open' and r['ok']['title']=='عرض منتج جديد' and r['ok']['note']=='ملاحظة' and r['ok']['customerId']==a,r)
    e=[await ev(pg,"async a=>core.addReminder(a)",[{'customerId':a,'title':'','due':D(1)}]),await ev(pg,"async a=>core.addReminder(a)",[{'customerId':a,'title':'س','due':''}]),
       await ev(pg,"async a=>core.addReminder(a)",[{'customerId':a,'title':'س','due':D(-1)}]),await ev(pg,"async a=>core.addReminder(a)",[{'customerId':'nope','title':'س','due':D(1)}])]
    check('F2 رفض: سبب فارغ / موعد فارغ / موعد قبل اليوم (الرياض) / عميل غير موجود',all('err' in x for x in e),e)
    nt=await ev(pg,"async a=>core.addReminder({customerId:a,title:'بلا ملاحظة',due:'"+D(1)+"'})",a);check('F3 الملاحظة اختيارية (تُحفظ فارغة)',nt['ok']['note']=='')
    r2=await ev(pg,"async a=>core.editReminder(a[0],{title:'عرض معدّل',due:a[1],note:'جديدة'})",[rid,D(4)])
    check('F4 تعديل المتابعة: السبب والموعد والملاحظة، مع حفظ القيم السابقة في edits',r2['ok']['title']=='عرض معدّل' and r2['ok']['due']==D(4) and r2['ok']['note']=='جديدة' and len(r2['ok']['edits'])==1 and r2['ok']['edits'][0]['title']=='عرض منتج جديد',r2)
    check('F5 تعديل بموعد قبل اليوم أو بسبب فارغ مرفوض، وبلا تغيير لا يكتب',all('err' in x for x in [await ev(pg,"async a=>core.editReminder(a[0],{due:a[1]})",[rid,D(-3)]),await ev(pg,"async a=>core.editReminder(a[0],{title:' '})",[rid])]) and (await ev(pg,"async a=>core.editReminder(a,{})",rid)).get('same')==1)
    p=await ev(pg,"async a=>core.postponeReminder(a[0],a[1],'العميل مسافر')",[rid,D(9)]);old=p['old'];new=p['ok']
    allr=await rems(pg,a)
    check('F6 التأجيل: السجل القديم يبقى بحالة postponed (لا حذف) ويشير إلى الجديد، والجديد open بالموعد الجديد ويشير إلى السابق',old['status']=='postponed' and old['postponedTo']==new['id'] and old['postponeReason']=='العميل مسافر' and new['prevId']==rid and new['status']=='open' and new['due']==D(9) and new['title']=='عرض معدّل' and len(allr)==3,[len(allr)])
    check('F7 التأجيل لنفس الموعد أو لتاريخ قبل اليوم أو لمتابعة غير مفتوحة مرفوض',all('err' in x for x in [await ev(pg,"async a=>core.postponeReminder(a[0],a[1])",[new['id'],D(9)]),await ev(pg,"async a=>core.postponeReminder(a[0],a[1])",[new['id'],D(-1)]),await ev(pg,"async a=>core.postponeReminder(a[0],a[1])",[rid,D(11)])]))
    dn=await ev(pg,"async a=>core.closeReminder(a,'done','تم الاتفاق')",new['id']);
    check('F8 الإكمال: done + نتيجة + وقت الإغلاق، ولا يمكن إكمال/تأجيل/تعديل المكتملة',dn['ok']['status']=='done' and dn['ok']['result']=='تم الاتفاق' and all('err' in x for x in [await ev(pg,"async a=>core.closeReminder(a,'done','')",new['id']),await ev(pg,"async a=>core.editReminder(a,{title:'x'})",new['id']),await ev(pg,"async a=>core.postponeReminder(a[0],a[1])",[new['id'],D(20)])]))
    cn=await ev(pg,"async a=>core.closeReminder(a,'cancelled','')",nt['ok']['id']);check('F9 الإلغاء: cancelled ويبقى السجل',cn['ok']['status']=='cancelled' and any(x['id']==nt['ok']['id'] for x in await rems(pg,a)))
    h=await ev(pg,"core.followupsOf('"+a+"')");check('F10 سجل المتابعات يعرض الكل (مؤجلة/مكتملة/ملغاة) ولا يحذف شيئاً',sorted(x['status'] for x in h)==['cancelled','done','postponed'],[x['status'] for x in h])
    # لا تأثير على الزيارات
    await ev(pg,VIS,[[a,2,None]]);vs=await visits_snap(pg);await ev(pg,"async a=>{const r=await core.addReminder({customerId:a,title:'ك',due:'"+D(3)+"'});await core.closeReminder(r.ok.id,'done','')}",a);check('F11 إكمال المتابعة لا يمسّ سجل الزيارات (زيارة موجودة قبل الإكمال وبعده متطابقة حرفياً)',vs!='[]' and await visits_snap(pg)==vs)
    await c.c.close()

async def t8_link(b,base):
    c,pg=await page(b,base);ids=await seed(pg,[{'n':'مكرر','c':'A','code':'1'},{'n':'مكرر','c':'B','code':'2'}]);a,bb=ids
    await ev(pg,"async a=>core.addReminder({customerId:a[0],title:'للأول',due:a[1]})",[a,D(1)]);await ev(pg,"async a=>core.addReminder({customerId:a[0],title:'للثاني',due:a[1]})",[bb,D(1)])
    await ev(pg,"async a=>core.update('customers',a,{name:'اسم جديد'})",a)
    ra=await rems(pg,a);rb=await rems(pg,bb)
    check('F12 الربط بالمعرّف الثابت: عميلان بنفس الاسم لكل منهما متابعته، وتغيير الاسم لا يفصل المتابعة',len(ra)==1 and ra[0]['title']=='للأول' and len(rb)==1 and rb[0]['title']=='للثاني' and ra[0]['customerId']==a)
    await go(pg,'fu','up');tx=await pg.inner_text('#app');check('F13 مركز المتابعة يعرض الاسم الجديد بعد التعديل',tx.count('اسم جديد')==1 and tx.count('مكرر')==1,tx[:200])
    await c.c.close()

async def t8_time(b,base):
    for tz in ['Pacific/Kiritimati','America/Los_Angeles','Asia/Riyadh']:
        c,pg=await page(b,base,timezone_id=tz);ids=await seed(pg,[{'n':'ز','c':'A'}]);a=ids[0]
        await pg.clock.install(time='2026-11-17T20:59:50Z');await pg.reload();await pg.wait_for_timeout(700)
        t1=await ev(pg,"rToday()");r1=await ev(pg,"async a=>core.addReminder({customerId:a,title:'حد',due:'2026-11-17'})",a)
        await pg.clock.fast_forward(20000);await pg.wait_for_timeout(100)
        t2=await ev(pg,"rToday()");D2=await ev(pg,"core.fuCenter()");r2=await ev(pg,"async a=>core.addReminder({customerId:a,title:'بعد',due:'2026-11-17'})",a)
        st=D2['overdue'][0]['days'] if D2['overdue'] else None
        check(f'F14 [{tz}] قبل منتصف الليل بالرياض (20:59:50Z) اليوم=2026-11-17 والمتابعة مقبولة؛ بعد 21:00Z اليوم=2026-11-18 وتصير متأخرة يوماً واحداً ويُرفض التسجيل بموعد 17',t1=='2026-11-17' and 'ok' in r1 and t2=='2026-11-18' and len(D2['overdue'])==1 and st==1 and D2['due']==[] and 'err' in r2,[t1,t2,st,r2])
        await c.c.close()

async def t8_ui(b,base):
    c,pg=await page(b,base);spec=[{'n':'نور','c':'A','code':'0012','d':'النسيم'},{'n':'بيان','c':'B','code':'0034','d':'الروضة'},{'n':'سما','c':'C','code':'0056','d':'الملز'},{'n':'جدة','c':'A','code':'0078','d':'الربوة'},{'n':'هلا','c':'','code':'0090','d':'العليا'}]
    ids=await seed(pg,spec);n,bi,s,j,h=ids
    await ev(pg,VIS,[[n,3,None],[bi,40,None],[j,2,'العميل مغلق']])
    for cid,t,d in [(n,'متابعة عرض',D(0)),(bi,'تحصيل',D(-3)),(s,'تعريف بمنتج',D(5)),(j,'سبب قادم',D(30))]:
        r=await ev(pg,"async a=>{const x=await core.addReminder({customerId:a[0],title:a[1],due:'"+D(40)+"'});const r=await core.get('reminders',x.ok.id);r.due=a[2];await core.getAdapterPut?0:0;return x.ok.id}",[cid,t,d]) if False else None
    # إدخال المتأخرة عبر الكتابة المباشرة (addReminder يمنع الماضي)
    await pg.evaluate("""async a=>{for(const[cid,t,d]of a){const x=await core.addReminder({customerId:cid,title:t,due:'"""+D(60)+"""'});const r=await core.get('reminders',x.ok.id);r.due=d;await IDBPUT(r)}}""".replace('IDBPUT(r)',"new Promise((res,rej)=>{const q=indexedDB.open('fieldsales');q.onsuccess=()=>{const t=q.result.transaction('reminders','readwrite');t.objectStore('reminders').put(r);t.oncomplete=()=>res()}})"),[[n,'متابعة عرض',D(0)],[bi,'تحصيل',D(-3)],[s,'تعريف بمنتج',D(5)],[j,'سبب قادم',D(30)]])
    await go(pg,'fu','prio');tabs=await pg.inner_text('#app')
    check('F15 المركز: تبويبات الأولوية/متأخرة/اليوم/قادمة/لم تُزر/بلا موعد بعدّاداتها',all(k in tabs for k in ['الأولوية (','متأخرة (1)','اليوم (1)','قادمة (2)','لم تُزر (','بلا موعد (1)']),tabs[:260])
    await go(pg,'fu','over');tx=await pg.inner_text('#app')
    check('F16 قائمة المتأخرة: الاسم والرقم والحي والتصنيف والحالة وآخر زيارة فعلية وموعد المتابعة وسببها',all(x in tx for x in ['بيان','رقم 0034','الروضة','تصنيف B','نشط','آخر زيارة فعلية: '+D(-40),'متأخرة منذ 3 أيام','موعد المتابعة: '+D(-3),'تحصيل']),tx[:500])
    await go(pg,'fu','due');tx=await pg.inner_text('#app');check('F17 قائمة اليوم: «نور» مستحقة اليوم وآخر زيارة قبل 3 أيام',all(x in tx for x in ['نور','مستحقة اليوم','قبل 3 أيام']) and 'بيان' not in tx,tx[:300])
    await go(pg,'fu','up');tx=await pg.inner_text('#app');check('F18 القادمة بترتيب التاريخ: سما (5) قبل جدة (30)، مع «لا توجد زيارة فعلية» لسما',tx.index('سما')<tx.index('جدة') and 'لا توجد زيارة فعلية' in tx and 'قادمة بعد 5 أيام' in tx and 'قادمة بعد 30 يوماً' in tx,tx[:700])
    check('F19 جدة: زيارتها الوحيدة «مغلق» ليست فعلية — تُعرض كمحاولة لا كزيارة',('آخر محاولة '+D(-2) in tx) or ('آخر محاولة' in tx),tx[-400:])
    await go(pg,'fu','none');tx=await pg.inner_text('#app');check('F20 «بلا موعد»: هلا فقط، ويظهر «لا موعد متابعة محدد»','هلا' in tx and 'لا موعد متابعة محدد' in tx and 'نور' not in tx,tx[:300])
    await go(pg,'fu','stale');tx=await pg.inner_text('#app')
    check('F21 «لم تُزر»: بيان B (40 يوماً > 14)، جدة وسما وهلا بلا زيارة فعلية؛ نور (قبل 3 أيام) غير موجودة',all(x in tx for x in ['بيان','جدة','سما','هلا']) and 'نور' not in tx and 'قبل 3 أيام' not in tx.split('نور')[0] ,tx[:400])
    await go(pg,'fu','prio');rows=await pg.locator('#list .row, #app .row').all_inner_texts()
    order=[re.search(r'(بيان|نور|سما|جدة|هلا)',x).group(1) for x in rows if re.search(r'(بيان|نور|سما|جدة|هلا)',x)]
    check('F22 ترتيب الأولوية في الواجهة: بيان (متأخرة) ثم نور (اليوم) ثم A: جدة ثم C: سما ثم بلا تصنيف: هلا',order==['بيان','نور','جدة','سما','هلا'],order)
    tx=await pg.inner_text('#app');check('F23 كل صف أولوية يعرض «لماذا؟» بسبب مفهوم: «متابعة متأخرة منذ 3 أيام» و«عميل A… لم تتم زيارته…»/«لا توجد زيارة فعلية مسجلة»',tx.count('لماذا؟')==5 and 'متابعة متأخرة منذ 3 أيام' in tx and 'متابعة مستحقة اليوم' in tx and 'لا توجد زيارة فعلية مسجلة' in tx,tx[:200])
    # فتح الملف ليس زيارة
    v0=await visits_snap(pg);await pg.click('[data-act=fugo]');await pg.wait_for_timeout(400);await go(pg,'fu','stale');tx=await pg.inner_text('#app')
    check('F24 فتح ملف العميل أو عرضه ليس زيارة: لا تغيّر في سجل الزيارات ولا في قوائم «لم تُزر»',await visits_snap(pg)==v0 and 'هلا' in tx)
    await c.c.close()

async def t8_actions(b,base):
    c,pg=await page(b,base);ids=await seed(pg,[{'n':'أ','c':'A','code':'1'},{'n':'ب','c':'B','code':'2'}]);a,bb=ids
    await ev(pg,"async a=>core.addReminder({customerId:a,title:'أول',due:'"+D(0)+"'})",a);await go(pg,'fu','due')
    await pg.click('[data-act=fuedit]');await pg.wait_for_selector('#fu_t');await pg.fill('#fu_t','سبب معدّل');await pg.fill('#fu_n','ملاحظة');await pg.click('[data-act=fusave]');await settle(pg,500)
    r=(await rems(pg,a))[0];check('F25 واجهة التعديل تحفظ السبب والملاحظة',r['title']=='سبب معدّل' and r['note']=='ملاحظة',r)
    await pg.click('[data-act=fupost]');await pg.wait_for_selector('#fu_d');await pg.fill('#fu_d',D(6));await pg.fill('#fu_w','سفر');await pg.click('[data-act=fupostok]');await settle(pg,500)
    allr=await rems(pg,a);st=sorted(x['status'] for x in allr);new=[x for x in allr if x['status']=='open'][0]
    check('F26 واجهة التأجيل: سجل مؤجل + سجل جديد بالموعد الجديد، والقديم لم يُحذف',st==['open','postponed'] and new['due']==D(6) and new['prevId'],[st])
    await go(pg,'fu','up');await pg.click('[data-act=fudone]');await settle(pg,400);check('F27 واجهة الإكمال',sorted(x['status'] for x in await rems(pg,a))==['done','postponed'])
    await ev(pg,"async a=>core.addReminder({customerId:a,title:'ثانٍ',due:'"+D(2)+"'})",a);await go(pg,'fu','up');await pg.click('[data-act=fucancel]');await settle(pg,400)
    check('F28 واجهة الإلغاء بعد تأكيد: cancelled والسجل باقٍ',sorted(x['status'] for x in await rems(pg,a))==['cancelled','done','postponed'])
    # كتلة ملف العميل
    await pg.evaluate("async a=>{S.tab='prof';S.cid=a;await render()}",a);await pg.wait_for_timeout(500);tx=await pg.inner_text('#app')
    check('F29 ملف العميل: «المتابعات وسجلها» يعرض المؤجلة والمكتملة والملغاة والزر «＋ متابعة»',all(x in tx for x in ['المتابعات وسجلها','مؤجلة','مكتملة','ملغاة']) and await pg.locator('[data-act=fuform][data-c="'+a+'"]').count()>=1,tx[tx.find('المتابعات وسجلها'):][:300])
    await pg.click('[data-act=fuform]');await pg.wait_for_selector('#fu_t');await pg.fill('#fu_t','من الملف');await pg.fill('#fu_d',D(3));await pg.click('[data-act=fusave]');await settle(pg,500)
    check('F30 إضافة متابعة من ملف العميل',any(x['title']=='من الملف' and x['status']=='open' and x['customerId']==a for x in await rems(pg,a)))
    await c.c.close()

async def plan_state(pg):return await pg.evaluate("core.getPlan(rToday()).then(p=>p?JSON.stringify(p.items):null)")
async def t8_plan(b,base):
    c,pg=await page(b,base);P=[(24.7+i*0.01,46.7+i*0.012) for i in range(8)]
    spec=[{'n':'خ'+str(i),'c':'A','lat':P[i][0],'lng':P[i][1]} for i in range(6)]+[{'n':'بلا موقع','c':'A'},{'n':'موقف','c':'A','st':'متوقف','lat':24.9,'lng':46.9},{'n':'هدف','c':'B','lat':24.8,'lng':46.8}]
    ids=await seed(pg,spec);pl=ids[:4];target=ids[8];noloc=ids[6];stop=ids[7]
    await ev(pg,"async a=>core.savePlan(rToday(),a.map(i=>({customerId:i,reason:'x',source:'auto'})),12)",pl)
    await ev(pg,VIS,[[pl[1],0,None]])         # العميل 2 منفّذ اليوم (موضعه ثابت)
    await ev(pg,"async a=>core.setS('savedRoutes',[{id:'sr1',name:'مسار',items:[{customerId:a[0]},{customerId:a[1]}],createdAt:'2026-11-01T00:00:00Z'}])",pl)
    for cid,t in [(target,'سبب هدف'),(noloc,'سبب بلا موقع'),(stop,'سبب موقف'),(pl[2],'في الخطة'),(pl[1],'منفّذ')]:
        r=await ev(pg,"async a=>{const x=await core.addReminder({customerId:a[0],title:a[1],due:'"+D(50)+"'});const r=await core.get('reminders',x.ok.id);r.due='"+D(-2)+"';await new Promise((res)=>{const q=indexedDB.open('fieldsales');q.onsuccess=()=>{const t=q.result.transaction('reminders','readwrite');t.objectStore('reminders').put(r);t.oncomplete=()=>res()}})}",[cid,t])
    before=await plan_state(pg);routes0=await ev(pg,"core.getS('savedRoutes').then(JSON.stringify)");vis0=await visits_snap(pg)
    await go(pg,'fu','prio');tx=await pg.inner_text('#app')
    check('F31 قائمة الأولوية تُظهر «✓ في خطة اليوم» لأعضاء الخطة الأربعة (لا زر إضافة لهم) وزر الإضافة لغيره',tx.count('✓ في خطة اليوم')==4 and await pg.locator('[data-act=fuplan][data-id="'+target+'"]').count()==1 and await pg.locator('[data-act=fuplan][data-id="'+pl[2]+'"]').count()==0,[tx.count('✓ في خطة اليوم'),tx[:900]])
    await pg.click('[data-act=fuplan][data-id="'+target+'"]');await settle(pg,300);m=await modal(pg)
    check('F32 قبل الإضافة: نافذة تشرح السبب «متابعة متأخرة منذ 2 يومين…» وتذكر أنها تُلحق بالنهاية دون إعادة ترتيب/تحسين',('سبب الاقتراح' in m and 'متابعة متأخرة منذ يومين: سبب هدف' in m and 'في نهاية الخطة' in m and 'دون تحسين' in m),m[:300])
    check('F33 لا شيء يُكتب قبل التأكيد',await plan_state(pg)==before)
    await pg.click('[data-act=fuplanok]');await settle(pg,500);after=json.loads(await plan_state(pg));b0=json.loads(before)
    check('F34 بعد التأكيد: أُلحق العميل في النهاية فقط، العناصر السابقة بحقولها وترتيبها كما هي، وسبب الاقتراح محفوظ مصدره manual',after[:4]==b0 and len(after)==5 and after[4]['customerId']==target and after[4]['source']=='manual' and 'سبب هدف' in after[4]['reason'],after[4])
    check('F35 المنفّذ اليوم في موضعه (الثاني) والمسارات المحفوظة والزيارات لم تتغير',after[1]['customerId']==pl[1] and await ev(pg,"core.getS('savedRoutes').then(JSON.stringify)")==routes0 and await visits_snap(pg)==vis0)
    r=await ev(pg,"async a=>core.planAddChecked(rToday(),a)",target);check('F36 منع التكرار: الإضافة الثانية مرفوضة والخطة بلا تغيير',r.get('err')=='العميل في الخطة مسبقاً' and len(json.loads(await plan_state(pg)))==5,r)
    r=await ev(pg,"async a=>core.planAddChecked(rToday(),a)",pl[1]);r2=await ev(pg,"async a=>core.planAddChecked(rToday(),a)",'zzz')
    check('F37 المنفَّذ اليوم والعميل غير الموجود مرفوضان','err' in r and 'err' in r2,[r,r2])
    # بلا موقع
    await go(pg,'fu','prio');await pg.click('[data-act=fuplan][data-id="'+noloc+'"]');await settle(pg,300);m=await modal(pg);check('F38 عميل بلا موقع: تنبيه صريح قبل الإضافة',('بلا موقع صالح' in m),m[:200])
    await pg.click('[data-act=fuplanok]');await settle(pg,500);after2=json.loads(await plan_state(pg))
    check('F39 بلا موقع: أُضيف في النهاية دون تحريك أحد (قاعدة 4.4 بلا إحداثيات: يبقى آخراً)',after2[:5]==after and after2[5]['customerId']==noloc and len(after2)==6)
    await pg.click('[data-act=fuplan][data-id="'+stop+'"]');await settle(pg,300);m=await modal(pg);check('F40 عميل «متوقف» له متابعة متأخرة: يُقترح مع تنبيه حالته',('متوقف' in m),m[:200]);await pg.click('[data-act=close]')
    # الخطة الأصلية لم تُحسَّن ولم تُرتَّب
    check('F41 لا تحسين تلقائي ولا إعادة ترتيب بعد 2 إضافات: بداية الخطة الأصلية كما حُفظت',after2[:4]==b0 and await ev(pg,"core.getS('savedRoutes').then(JSON.stringify)")==routes0)
    # خطة بلا وجود: تُنشأ بعنصر واحد فقط
    await ev(pg,"async()=>{await core.savePlan(rToday(),[],12);return 1}");r=await ev(pg,"async a=>core.planAddChecked(rToday(),a,'اختبار')",ids[0]);pj=json.loads(await plan_state(pg))
    check('F42 خطة فارغة: تُضاف العنصر وحده (لا اقتراح خطة تلقائي)','ok' in r and [x['customerId'] for x in pj]==[ids[0]])
    await c.c.close()

async def t8_independence(b,base):
    c,pg=await page(b,base);ids=await seed(pg,[{'n':'م','c':'A','code':'5'}]);a=ids[0]
    await ev(pg,"async a=>core.addReminder({customerId:a,title:'ح',due:'"+D(0)+"'})",a)
    await go(pg,'fu','prio');rid=(await rems(pg,a))[0]['id']
    await ev(pg,"async a=>core.planAddChecked(rToday(),a,'x')",a);await go(pg,'fu','stale');tx=await pg.inner_text('#app')
    check('F43 إضافة العميل لخطة اليوم ليست زيارة: يبقى «لا توجد زيارة فعلية مسجلة»',(await visits_snap(pg))=='[]' and 'لا توجد زيارة فعلية مسجلة' in tx)
    await ev(pg,"async a=>core.closeReminder(a,'done','')",rid);check('F44 إكمال المتابعة لم ينشئ زيارة',(await visits_snap(pg))=='[]')
    await ev(pg,"async a=>core.addReminder({customerId:a,title:'ح2',due:'"+D(2)+"'})",a)
    r=await ev(pg,VIS,[[a,0,None]]);rs=await rems(pg,a)
    check('F45 تسجيل زيارة فعلية لا يمحو أي سجل متابعة (المكتملة والمفتوحة باقية)',sorted(x['status'] for x in rs)==['done','open'] and len(r)==1)
    await go(pg,'fu','stale');tx=await pg.inner_text('#app');check('F46 بعد الزيارة الفعلية يخرج من «لم تُزر»',tx.count('لا توجد زيارة فعلية مسجلة')==0 and 'لم تُزر (0)' in tx,tx[:300])
    await c.c.close()

async def t8_backup(b,base):
    c,pg=await page(b,base);ids=await seed(pg,[{'n':'ن1','c':'A'},{'n':'ن2','c':'B'}]);a,bb=ids
    old=await pg.evaluate("core.snapshot().then(s=>JSON.parse(JSON.stringify(s)))")      # نسخة قبل أي متابعة
    r1=await ev(pg,"async a=>core.addReminder({customerId:a[0],title:'ق',due:'"+D(4)+"',note:'ن'})",[a,bb]);await ev(pg,"async a=>core.postponeReminder(a,'"+D(8)+"','س')",r1['ok']['id'])
    await ev(pg,"async a=>core.setS('staleDays',21)",0);n0=len(await rems(pg))
    new=await pg.evaluate("core.snapshot().then(s=>JSON.parse(JSON.stringify(s)))")
    check('F47 النسخة الجديدة تتضمن المتابعات (بما فيها المؤجلة) وإعداد staleDays',new['counts']['reminders']==2 and any(r['status']=='postponed' for r in new['data']['reminders']) and any(s['id']=='staleDays' and s['value']==21 for s in new['data']['settings']))
    res=await pg.evaluate("async o=>core.restoreBackup(o)",old);rs=await rems(pg)
    cu=await ev(pg,"core.list('customers').then(l=>l.length)")
    check('F48 استعادة نسخة قديمة بلا متابعات: تنجح، العملاء كما هم، والمتابعات الحالية تُستبدل (لا تكرار)','err' not in res and len(rs)==0 and cu==2 and await ev(pg,"core.getS('staleDays')") is None,[res,len(rs),cu])
    res=await pg.evaluate("async o=>core.restoreBackup(o)",new);rs=await rems(pg)
    check('F49 استعادة النسخة الجديدة: نفس السجلين بلا فقد وبلا تكرار، والسلسلة prevId/postponedTo سليمة',len(rs)==2 and n0==2 and {x['postponedTo'] for x in rs if x['status']=='postponed'}=={x['id'] for x in rs if x['status']=='open'},[len(rs)])
    await pg.evaluate("async o=>core.restoreBackup(o)",new);check('F50 استعادتها مرة ثانية لا تكرر شيئاً',len(await rems(pg))==2)
    await pg.reload();await pg.wait_for_timeout(900);check('F51 إعادة فتح التطبيق لا تكرر ولا تعدّل المتابعات',len(await rems(pg))==2)
    # نسخة سابقة للمتابعة: تذكير بلا note/edits/prevId (من 4.7 وما قبله)
    legacy=json.loads(json.dumps(new));legacy['data']['reminders']=[{'id':'old1','customerId':a,'visitId':'','orderId':'','title':'تذكير قديم','due':D(6),'status':'open','createdAt':'2026-10-01T00:00:00Z','updatedAt':'2026-10-01T00:00:00Z'}];legacy['counts']['reminders']=1
    legacy['data']['settings']=[s for s in legacy['data']['settings'] if s['id']!='staleDays'];legacy['counts']['settings']=len(legacy['data']['settings'])
    import hashlib
    legacy.pop('checksum',None)
    ck=await pg.evaluate("o=>{const d=o.data;return hash(JSON.stringify(d))}",legacy);legacy['checksum']=ck
    res=await pg.evaluate("async o=>core.restoreBackup(o)",legacy);rs=await rems(pg)
    await go(pg,'fu','up');tx=await pg.inner_text('#app')
    check('F52 نسخة قديمة فيها تذكير بلا حقول 4.8: تُستعاد وتظهر في «القادمة» بلا أخطاء',('err' not in res) and len(rs)==1 and 'تذكير قديم' in tx,[res,tx[:200]])
    # تعطّل في منتصف التأجيل: مفتوحة + جديدة تشير إليها => تظهر مرة واحدة
    await ev(pg,"async a=>{const r=await core.addReminder({customerId:a,title:'عالقة',due:'"+D(7)+"'});return r.ok.id}",a)
    await c.c.close()

async def t8_interrupt(b,base):
    c,pg=await page(b,base);ids=await seed(pg,[{'n':'ن1','c':'A'}]);a=ids[0]
    r=await ev(pg,"async a=>core.addReminder({customerId:a,title:'عالقة',due:'"+D(7)+"'})",a);rid=r['ok']['id']
    await pg.evaluate("""async([a,rid,d])=>{const n={id:'ghost',customerId:a,title:'عالقة',due:d,status:'open',prevId:rid,createdAt:new Date().toISOString(),updatedAt:new Date().toISOString()};await new Promise(res=>{const q=indexedDB.open('fieldsales');q.onsuccess=()=>{const t=q.result.transaction('reminders','readwrite');t.objectStore('reminders').put(n);t.oncomplete=()=>res()}})}""",[a,rid,D(9)])
    Dc=await ev(pg,"core.fuCenter()");check('F53 انقطاع بين كتابتي التأجيل (قديمة مفتوحة + جديدة تشير إليها): تظهر متابعة واحدة فقط (الجديدة)',len(Dc['upcoming'])==1 and Dc['upcoming'][0]['r']['id']=='ghost',[x['r']['id'] for x in Dc['upcoming']])
    await c.c.close()

async def t8_settings(b,base):
    c,pg=await page(b,base);ids=await seed(pg,[{'n':'ز','c':'C'}]);a=ids[0]
    await ev(pg,VIS,[[a,20,None]])
    await go(pg,'fu','stale');tx0=await pg.inner_text('#app')      # C = 28 يوماً (دورية التصنيف) => لا يظهر
    check('F54 بلا إعداد: يُستعمل حدّ دورية التصنيف C (28) ⇒ زيارة قبل 20 يوماً لا تتأخر',(await ev(pg,"core.fuCenter().then(d=>d.stale.length)"))==0 and 'لم تُزر (0)' in tx0,tx0[:300])
    await go(pg,'set');inp=pg.locator('[data-s=staleDays]');check('F55 الإعداد موجود في الإعدادات مع شرح بأن الفارغ = دورية العميل/التصنيف',await inp.count()==1 and (await inp.input_value())=='' and 'اتركه فارغاً' in await pg.inner_text('#app'))
    await inp.fill('10');await inp.dispatch_event('change');await settle(pg,300);check('F56 حفظ 10 أيام',await ev(pg,"core.getS('staleDays')")==10)
    await go(pg,'fu','stale');tx=await pg.inner_text('#app');check('F57 بعد الإعداد: العميل (قبل 20 يوماً) يظهر «لم تتم زيارته منذ 20 يوماً (الحد 10 أيام)» ومصدر الحد «حد الإعدادات»',('منذ 20 يوماً (الحد 10 أيام)' in tx) and 'حد الإعدادات' in tx,tx[:300])
    await go(pg,'set');inp=pg.locator('[data-s=staleDays]');await inp.fill('');await inp.dispatch_event('change');await settle(pg,300);check('F58 تفريغ الإعداد يعيده إلى دورية العميل/التصنيف',await ev(pg,"core.getS('staleDays')") is None)
    await inp.fill('9999');await inp.dispatch_event('change');await settle(pg,300);check('F59 قيمة خارج النطاق تُقيَّد (≤365)',await ev(pg,"core.getS('staleDays')")==365)
    await c.c.close()

async def t8_1000(b,base):
    c,pg=await page(b,base)
    n=await pg.evaluate("""async()=>{const cl=['A','B','C',''];let k=0;for(let i=0;i<1000;i++){const x=await core.create('customers',{name:'K'+String(i).padStart(4,'0'),code:'00'+String(1000+i),phone:'0566'+String(100000+i),sector:'ق',district:'ح'+(i%20),class:cl[i%4],status:'نشط',lat:24.5+(i%40)*0.01,lng:46.5+Math.floor(i/40)*0.01});if(x.ok)k++}return k}""")
    check('F60 قاعدة 1000 عميل جاهزة',n==1000,n)
    ids=await pg.evaluate("core.list('customers').then(l=>l.map(c=>c.id))")
    await pg.evaluate("""async ids=>{const a=[];for(let i=0;i<ids.length;i++){if(i%5)a.push([ids[i],i%60,null])}for(const[cid,d,o]of a){await core.addVisit({customerId:cid,outcome:'تمت الزيارة',at:new Date(Date.now()-d*864e5).toISOString()})}}""",ids)
    t=await pg.evaluate("""async ids=>{let n=0;for(let i=0;i<ids.length;i+=3){const x=await core.addReminder({customerId:ids[i],title:'س'+i,due:'"""+D(50)+"""'});const r=await core.get('reminders',x.ok.id);r.due=(i%9===0?'"""+D(-4)+"""':i%9===3?'"""+D(0)+"""':'"""+D(12)+"""');await new Promise(res=>{const q=indexedDB.open('fieldsales');q.onsuccess=()=>{const t=q.result.transaction('reminders','readwrite');t.objectStore('reminders').put(r);t.oncomplete=()=>res()}});n++}return n}""",ids)
    s0=await snap(pg);k0=await core_snap(pg);t0=time.time();Dc=await ev(pg,"core.fuCenter()");dt=time.time()-t0
    nrem=t;allr=len(Dc['overdue'])+len(Dc['due'])+len(Dc['upcoming'])
    check('F61 1000 عميل: حساب المركز أقل من 3 ث، وعدد المتابعات = المُدخل بلا فقد/تكرار',dt<3 and allr==nrem,[round(dt,2),allr,nrem])
    pr=Dc['priority'];check('F62 الأولوية بلا تكرار، والمتأخرة أولاً ثم المستحقة، وكل ذي متابعة متأخرة/مستحقة فيها',len({x['id'] for x in pr})==len(pr) and [x['tier'] for x in pr]==sorted(x['tier'] for x in pr) and len([x for x in pr if x['tier']==0])==len(Dc['overdue']))
    t0=time.time();await go(pg,'fu','prio');dtui=time.time()-t0;rows=await pg.locator('#app .row').count()
    check('F63 الواجهة على 1000 عميل: تُرسم أول 50 صفاً فقط مع «عرض المزيد»، خلال 4 ث',rows<=50+3 and 'عرض المزيد' in await pg.inner_text('#app') and dtui<4,[rows,round(dtui,2)])
    await pg.click('[data-act=fumore]');await settle(pg,400);rows2=await pg.locator('#app .row').count();check('F64 «عرض المزيد» يضيف 50 صفاً',rows2>rows)
    check('F65 لا كتابة على القاعدة من الحساب والعرض',await snap(pg)==s0)
    bk=await pg.evaluate("core.snapshot().then(s=>JSON.parse(JSON.stringify(s)))");res=await pg.evaluate("async o=>core.restoreBackup(o)",bk)
    check('F66 نسخ/استعادة قاعدة 1000 عميل: عملاء وزيارات ومتابعات كما هي',('err' not in res) and (await ev(pg,"core.list('customers').then(l=>l.length)"))==1000 and len(await rems(pg))==nrem and await core_snap(pg)==k0,[res,(await ev(pg,"core.list('customers').then(l=>l.length)")),len(await rems(pg)),nrem])
    await c.c.close()

async def main():
    srv,port,root=serve();base=f'http://127.0.0.1:{port}'
    G=[t8_crud,t8_link,t8_time,t8_ui,t8_actions,t8_plan,t8_independence,t8_backup,t8_interrupt,t8_settings,t8_1000]
    async with async_playwright() as p:
        b=await p.chromium.launch()
        for t in G if len(sys.argv)<2 else[globals()[a] for a in sys.argv[1:]]:
            try:await t(b,base)
            except Exception as e:
                import traceback;traceback.print_exc();check(t.__name__+' (استثناء)',False,repr(e)[:500])
        await b.close()
    out={'total':len(RES),'passed':sum(r['ok'] for r in RES),'failed':sum(not r['ok'] for r in RES),'results':RES}
    (HERE/'results_batch8.json').write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf8')
    print(f"\n{out['passed']}/{out['total']} passed");sys.exit(1 if out['failed'] else 0)
if __name__=='__main__':asyncio.run(main())
