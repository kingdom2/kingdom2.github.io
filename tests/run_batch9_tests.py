#!/usr/bin/env python3
"""اختبارات الدفعة 4.9 على Chromium (390px): أزرار ميدانية، ملخص الخطة، تحصين 4.8، 1000 عميل."""
import asyncio,json,re,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import run_tests as R
from run_batch8_tests import *
from run_batch8_tests import page,seed,go,ev,rems,core_snap,D,snap
from run_batch6_tests import settle
from run_batch8fix1_tests import PUT,old_rem,mk_task,tasks
check=R.check
TD="today()"
async def td(pg):return await pg.evaluate("today()")
async def patchc(pg,cid,**kw):
    r=await pg.evaluate("core.get('customers','%s')"%cid);r.update(kw);await pg.evaluate(PUT,['customers',r])
async def badphone(pg,cid):await patchc(pg,cid,phone='12')
async def addplan(pg,ids):
    t=await td(pg)
    for i in ids:
        r=await pg.evaluate("async a=>core.planAdd(a[0],a[1])",[t,i]);assert 'err' not in r,r
async def plan(pg):
    await pg.evaluate("async()=>{S.tab='plan';S.pm='day';S.pd=today();await render()}");await pg.wait_for_timeout(450)
def card(pg,name):return pg.locator('#app .row',has_text=name).filter(has=pg.locator('b',has_text=name)).first
async def noscroll(pg):return await pg.evaluate("document.documentElement.scrollWidth<=window.innerWidth+1")
async def block_nav(pg):
    await pg.evaluate("document.addEventListener('click',e=>{if(e.target.closest('[data-fa]'))e.preventDefault()},true);0")

SP=[{'n':'كامل','c':'A','lat':24.7,'lng':46.7},{'n':'بلارقم','c':'B','ph':'','lat':24.71,'lng':46.71},{'n':'رقمسيئ','c':'B','lat':24.72,'lng':46.72},
    {'n':'بلاموقع','c':'C'},{'n':'صفرصفر','c':'C'}]

async def k_plan_buttons(b,base):
    c,pg=await page(b,base);ids=await seed(pg,SP);await badphone(pg,ids[2]);await patchc(pg,ids[4],lat=0,lng=0);await addplan(pg,ids);await plan(pg);await block_nav(pg)
    x=card(pg,'كامل');n_loc=await x.locator('a',has_text='الموقع').count()
    tel=await x.locator('a[data-fa=tel]').get_attribute('href');wa=await x.locator('a[data-fa=wa]').get_attribute('href')
    check('K1 بطاقة الخطة: اتصال tel: وواتساب دولي لعميل ذي رقم وموقع',tel=='tel:0577100000' and wa=='https://wa.me/966577100000',[tel,wa])
    check('K2 «الموقع» موجود مرة واحدة فقط (لا تكرار) وبرابط gmUrl الحالي',n_loc==1 and 'google' in (await x.locator('a',has_text='الموقع').get_attribute('href')),n_loc)
    bars=x.locator('.bar');fb=await bars.nth(0).inner_text();sb=await bars.nth(1).inner_text()
    check('K3 «بدء الزيارة» ▲ ▼ إزالة في الصف الأول، واتصال/واتساب في صف ثانٍ',('بدء الزيارة' in fb) and ('اتصال' not in fb) and ('اتصال' in sb and 'واتساب' in sb),[fb,sb])
    y=card(pg,'بلارقم');z=card(pg,'رقمسيئ')
    check('K4 بلا رقم أو رقم غير صالح: لا اتصال ولا واتساب',await y.locator('[data-fa=tel],[data-fa=wa]').count()==0 and await z.locator('[data-fa=tel],[data-fa=wa]').count()==0)
    w=card(pg,'بلاموقع');check('K5 بلا موقع: لا زر «الموقع» ولا يظهر زر جديد بديل، ويبقى الاتصال',await w.locator('a',has_text='الموقع').count()==0 and await w.locator('a[data-fa=tel]').count()==1)
    # سلوك قائم لم يُمسّ: 0,0 في بطاقة الخطة يعرض «الموقع» (c.lat!=null) مع شارة «بلا موقع»
    zz=card(pg,'صفرصفر');tx=await zz.inner_text();check('K6 (توثيق سلوك قائم) صفر/صفر: الشارة «بلا موقع» تظهر كما كانت',('بلا موقع' in tx))
    # صف معالَج
    t=await td(pg);r=await pg.evaluate("async a=>core.addVisit({customerId:a,outcome:'تمت الزيارة'})",ids[0]);await plan(pg);x=card(pg,'كامل')
    check('K7 الصف المعالَج: لا أزرار اتصال/واتساب جديدة، ويبقى شريط النتيجة والتعديل',await x.locator('[data-fa]').count()==0 and 'تعديل' in await x.inner_text() and '✔' in await x.inner_text())
    check('K8 عرض 390px بلا تجاوز أفقي',await noscroll(pg))
    await c.c.close()

async def k_center_buttons(b,base):
    c,pg=await page(b,base);ids=await seed(pg,SP);await badphone(pg,ids[2]);await patchc(pg,ids[4],lat=0,lng=0)
    for i,i_ in enumerate(ids):await old_rem(pg,i_,'متابعة %d'%i,D(-2))
    await go(pg,'fu','over');await block_nav(pg)
    x=card(pg,'كامل')
    check('K9 بطاقة المركز: تسجيل زيارة + اتصال + واتساب + الموقع، و«ملف العميل» باقٍ',all([await x.locator(s).count()==1 for s in ['[data-act=fuvisit]','a[data-fa=tel]','a[data-fa=wa]','a[data-fa=loc]','[data-act=fugo]']]))
    check('K10 المركز: بلا رقم/رقم غير صالح ⇒ لا اتصال ولا واتساب؛ بلا موقع أو 0,0 ⇒ لا «الموقع»؛ وتسجيل الزيارة يبقى',
      all([await card(pg,n).locator('[data-fa=tel],[data-fa=wa]').count()==0 for n in['بلارقم','رقمسيئ']]) and all([await card(pg,n).locator('[data-fa=loc]').count()==0 for n in['بلاموقع','صفرصفر']]) and all([await card(pg,n).locator('[data-act=fuvisit]').count()==1 for n in['بلارقم','رقمسيئ','بلاموقع','صفرصفر']]))
    s0=await core_snap(pg);a0=await pg.evaluate("core.list('audit').then(l=>l.length)") if False else None
    for sel in ['a[data-fa=tel]','a[data-fa=wa]','a[data-fa=loc]']:await x.locator(sel).click()
    await pg.wait_for_timeout(300);check('K11 النقر على اتصال/واتساب/الموقع لا يغيّر أي بيانات',await core_snap(pg)==s0)
    await go(pg,'fu','prio');x=card(pg,'كامل');check('K12 تبويب الأولوية أيضاً يعرض الأزرار',await x.locator('[data-act=fuvisit]').count()==1)
    check('K13 المركز عند 390px بلا تجاوز أفقي',await noscroll(pg));await c.c.close()

async def k_visit(b,base):
    c,pg=await page(b,base,dlg=False);ids=await seed(pg,[{'n':'داخلي','c':'A'},{'n':'خارجي','c':'A'}]);a,bb=ids;t=await td(pg)
    for i in ids:await old_rem(pg,i,'متابعة',D(-1))
    await addplan(pg,[a]);p0=json.dumps(await pg.evaluate("async t=>core.getPlan(t)",t))
    await go(pg,'fu','over');await card(pg,'داخلي').locator('[data-act=fuvisit]').click();await pg.wait_for_selector('#vf')
    d=await pg.evaluate("({c:vf.dataset.c,p:vf.dataset.plan,u:vf.dataset.un})")
    check('K14 عميل في خطة اليوم: النموذج لنفس العميل بـ planId=p+اليوم وغير «غير مخططة»',d['c']==a and d['p']=='p'+t and not d['u'],d)
    await pg.click('input[name=outcome][value="تمت الزيارة"]');await pg.click('#vf button[type=submit]');await settle(pg,600)
    vs=await pg.evaluate("core.allVisits()");v=vs[0] if vs else {}
    check('K15 بعد الحفظ: زيارة واحدة لهذا العميل مرتبطة بالخطة وغير غير-مخططة، والخطة نفسها بلا تغيير في الترتيب',len(vs)==1 and v['customerId']==a and v['planId']=='p'+t and not v['unplanned'] and json.dumps(await pg.evaluate("async t=>core.getPlan(t)",t))==p0)
    await go(pg,'fu','over');await card(pg,'خارجي').locator('[data-act=fuvisit]').click();await pg.wait_for_selector('#vf')
    d=await pg.evaluate("({c:vf.dataset.c,p:vf.dataset.plan,u:vf.dataset.un})")
    check('K16 عميل خارج الخطة: النموذج لنفس العميل «غير مخططة» بلا planId',d['c']==bb and not d['p'] and d['u']=='1',d)
    await pg.evaluate("closeModal();0");await pg.wait_for_timeout(200);vf0=await pg.locator('#vf').count()
    # زيارة اليوم موجودة: تأكيد صريح. الرفض ⇒ لا نموذج ولا زيارة
    await go(pg,'fu','over');msgs=[];mode={'a':False}
    async def dh(dl):
        msgs.append(dl.message)
        await (dl.accept() if mode['a'] else dl.dismiss())
    pg.on('dialog',dh)
    await card(pg,'داخلي').locator('[data-act=fuvisit]').click();await pg.wait_for_timeout(500)
    check('K17 عميل لديه زيارة اليوم: يُسأل أولاً ويُذكر نتيجة الزيارة؛ عند الرفض لا نموذج ولا زيارة مكررة',len(msgs)==1 and 'زيارة اليوم' in msgs[0] and 'تمت الزيارة' in msgs[0] and (await pg.locator('#vf').count()==vf0) and not (await pg.locator('#vf').first.is_visible() if vf0 else False) and len(await pg.evaluate("core.allVisits()"))==1,[vf0,msgs,await pg.locator('#vf').count(),len(await pg.evaluate("core.allVisits()"))])
    mode['a']=True
    await card(pg,'داخلي').locator('[data-act=fuvisit]').click();await pg.wait_for_selector('#vf',timeout=4000)
    check('K18 عند القبول (الزيارات المتعددة مدعومة) يُفتح النموذج، ولا تُكتب زيارة قبل الحفظ',len(await pg.evaluate("core.allVisits()"))==1)
    await c.c.close()

async def k_summary(b,base):
    c,pg=await page(b,base);ids=await seed(pg,[{'n':'ج%d'%i,'c':'A'} for i in range(6)])
    await go(pg,'tab');await plan(pg);tx=await pg.inner_text('#app')
    check('K19 الصفر يُعرض صفراً (بلا خطة وبلا متابعات)','متأخرة 0' in tx and 'مستحقة اليوم 0' in tx,tx[:200])
    # عميل 0: بندان متأخران (عميل واحد)، عميل 1: متأخرة، عميل 2: مهمة آلية متأخرة، عميل 3: يوم، عميل 4: يوم + بند متأخر (يُحسب في «المتأخرة» والمستحقة معاً بحسب تعريف التبويبين)
    for i,dd in [(0,-3),(0,-1),(1,-5),(3,0),(4,0),(4,-2),(5,6)]:await old_rem(pg,ids[i],'ب%d'%i,D(dd))
    await mk_task(pg,ids[2],D(-4),title='م آلية');await plan(pg);tx=await pg.inner_text('#app')
    m=re.search(r'متأخرة (\d+) · مستحقة اليوم (\d+)',tx);o,d=int(m.group(1)),int(m.group(2)) if m else (None,None)
    await go(pg,'fu','over');t1=await pg.inner_text('#app');await go(pg,'fu','due');t2=await pg.inner_text('#app')
    to=int(re.search(r'متأخرة \((\d+)\)',t1).group(1));tdd=int(re.search(r'اليوم \((\d+)\)',t1).group(1))
    check('K20 عدّادا الملخص = عدّادا تبويبي «متأخرة» و«اليوم» في المركز (عدد العملاء لا البنود)',(o,d)==(to,tdd) and o>=1,[o,d,to,tdd])
    check('K21 العدّاد يحسب العميل ذا البندين المتأخرين مرة واحدة (4 عملاء متأخرين: 0,1,2,4 لا 5 بنود)',o==4,[o,d])
    await plan(pg);await pg.click('[data-act=tab][data-k=fu]');await pg.wait_for_timeout(500)
    check('K22 الضغط على الملخص يفتح مركز المتابعة',await pg.evaluate("S.tab")=='fu' and 'مركز المتابعة' in await pg.inner_text('#app'))
    s0=await core_snap(pg);await plan(pg);check('K23 عرض الملخص لا يكتب على القاعدة',await core_snap(pg)==s0)
    await pg.evaluate("window.__fc=core.fuCenter;core.fuCenter=async()=>{throw new Error('boom')};0")
    await plan(pg);tx=await pg.inner_text('#app')
    check('K24 فشل حساب الملخص: رسالة «تعذّر حساب المتابعات» والخطة تُرسم كاملة (المتأخرون عن الموعد، مهام المتابعة)','تعذّر حساب المتابعات' in tx and 'المتأخرون عن موعد الزيارة' in tx and 'مهام المتابعة' in tx)
    await pg.evaluate("core.fuCenter=window.__fc;0")
    await pg.evaluate("async()=>{S.pm='week';await render()}");await pg.wait_for_timeout(300);tx=await pg.inner_text('#app')
    check('K25 عرض الأسبوع لا يعرض الملخص (النطاق: عرض اليوم فقط)','مستحقة اليوم' not in tx)
    await pg.evaluate("S.pm='day'");await plan(pg);check('K26 الملخص عند 390px بلا تجاوز',await noscroll(pg))
    await c.c.close()

INJ="window.__op=IDBObjectStore.prototype.put;IDBObjectStore.prototype.put=function(v,k){if(this.name==='%s'&&v&&%s)throw new DOMException('inj','DataError');return window.__op.call(this,v,k)};0"
UNINJ="IDBObjectStore.prototype.put=window.__op;0"
async def k_harden(b,base):
    c,pg=await page(b,base);ids=await seed(pg,[{'n':'تحصين','c':'A'}]);a=ids[0]
    tid=await mk_task(pg,a,D(-2),title='مهمة');rid=await old_rem(pg,a,'تذكير',D(-1))
    t0=await tasks(pg);r0=await rems(pg,a)
    await pg.evaluate(INJ%('tasks','v.status===\'done\''));await go(pg,'fu','over');await pg.click('[data-act=futask]');await settle(pg,600)
    tt=await pg.inner_text('body');t1=await tasks(pg)
    check('K27 futask عند فشل الكتابة: رسالة خطأ واضحة، لا «أُغلقت المهمة»، والمهمة ما زالت مفتوحة',('تعذّر إكمال المهمة' in tt) and ('أُغلقت المهمة' not in tt) and t1==t0,tt[-160:])
    await pg.evaluate(UNINJ)
    await pg.evaluate(INJ%('reminders','v.status===\'done\''));await go(pg,'fu','over');await pg.click('[data-act=fudone]');await settle(pg,600)
    tt=await pg.inner_text('body');check('K28 fudone عند الفشل: رسالة خطأ، لا «تم إكمال»، والبيانات بلا تغيير',('تعذّر إكمال المتابعة' in tt) and ('تم إكمال المتابعة' not in tt) and await rems(pg,a)==r0)
    await pg.evaluate(UNINJ)
    await pg.evaluate(INJ%('reminders','v.status===\'cancelled\''));await go(pg,'fu','over');await pg.click('[data-act=fucancel]');await settle(pg,600)
    tt=await pg.inner_text('body');check('K29 fucancel عند الفشل: رسالة خطأ ولا نجاح، والبيانات بلا تغيير',('تعذّر إلغاء المتابعة' in tt) and ('أُلغيت المتابعة' not in tt) and await rems(pg,a)==r0)
    await pg.evaluate(UNINJ)
    # الحارس يُفرَّغ بعد الفشل: العملية التالية تنجح
    await go(pg,'fu','over');await pg.click('[data-act=fudone]');await settle(pg,600)
    check('K30 بعد الفشل يُفرَّغ الحارس: إكمال المتابعة ينجح لاحقاً فعلاً',any(x['status']=='done' for x in await rems(pg,a)) and 'تم إكمال المتابعة' in await pg.inner_text('body'))
    await go(pg,'fu','over');await pg.click('[data-act=futask]');await settle(pg,600);t2=await tasks(pg)
    check('K31 إكمال المهمة ينجح بعد زوال الفشل (المهمة done وحدها)',[x['status'] for x in t2]==['done'])
    # التأجيل: فشل سجل التدقيق لا يُظهر فشلاً
    rid2=await old_rem(pg,a,'ثانٍ',D(3))
    await pg.evaluate(INJ%('audit','true'))
    r=await ev(pg,"async a=>core.postponeReminder(a[0],a[1],'س')",[rid2,D(9)]);rs=await rems(pg,a)
    check('K32 فشل سجل التدقيق بعد نجاح التأجيل: تعيد الدالة ok والسجلان مكتوبان (قديم postponed + جديد open)','ok' in r and any(x['id']==rid2 and x['status']=='postponed' for x in rs) and any(x.get('prevId')==rid2 and x['status']=='open' for x in rs),r)
    await pg.evaluate(UNINJ)
    rid3=await old_rem(pg,a,'ثالث',D(4))
    await pg.evaluate(INJ%('audit','true'));await go(pg,'fu','up')
    ids3=await pg.evaluate("[...document.querySelectorAll('[data-act=fupost]')].map(e=>e.dataset.id)")
    await pg.click('[data-act=fupost][data-id="%s"]'%rid3);await pg.wait_for_selector('#fu_d');await pg.fill('#fu_d',D(12));await pg.click('[data-act=fupostok]');await settle(pg,600)
    tt=await pg.inner_text('body');check('K33 الواجهة: فشل التدقيق لا يُظهر «تعذّر التأجيل» بل «تم التأجيل»','تم التأجيل' in tt and 'تعذّر التأجيل' not in tt,tt[-160:])
    await pg.evaluate(UNINJ)
    r4=await old_rem(pg,a,'رابع',D(5));rr=await ev(pg,"async a=>core.postponeReminder(a[0],a[1],'x')",[r4,D(5)])
    check('K34 تحقق التأجيل لم يتغيّر: نفس التاريخ يُرفض بخطأ واضح','err' in rr)
    await c.c.close()

async def k_1000(b,base):
    c,pg=await page(b,base)
    n=await pg.evaluate("""async()=>{const cl=['A','B','C',''];let k=0;for(let i=0;i<1000;i++){const x=await core.create('customers',{name:'K'+String(i).padStart(4,'0'),code:'00'+String(1000+i),phone:'0566'+String(100000+i),sector:'ق',district:'ح'+(i%20),class:cl[i%4],status:'نشط',lat:24.5+(i%40)*0.01,lng:46.5+Math.floor(i/40)*0.01});if(x.ok)k++}return k}""")
    check('K35 قاعدة 1000 عميل جاهزة',n==1000,n)
    ids=await pg.evaluate("core.list('customers').then(l=>l.map(c=>c.id))");t=await td(pg)
    await pg.evaluate("""async ids=>{for(let i=0;i<ids.length;i++){if(i%5)await core.addVisit({customerId:ids[i],outcome:'تمت الزيارة',at:new Date(Date.now()-(i%60)*864e5).toISOString()})}}""",ids)
    await pg.evaluate("""async ids=>{for(let i=0;i<ids.length;i+=3){const x=await core.addReminder({customerId:ids[i],title:'س'+i,due:'"""+D(50)+"""'});const r=await core.get('reminders',x.ok.id);r.due=(i%9===0?'"""+D(-4)+"""':i%9===3?'"""+D(0)+"""':'"""+D(12)+"""');await new Promise(res=>{const q=indexedDB.open('fieldsales');q.onsuccess=()=>{const t=q.result.transaction('reminders','readwrite');t.objectStore('reminders').put(r);t.oncomplete=()=>res()}})}}""",ids)
    await addplan(pg,ids[:25])
    s0=await snap(pg);k0=await core_snap(pg)
    async def tm(js,rep=3):
        xs=[]
        for _ in range(rep):
            await pg.evaluate("async()=>{S.tab='tab'}");t0=time.time();await pg.evaluate(js);xs.append(time.time()-t0)
        return sorted(xs)[len(xs)//2]
    JS="async()=>{S.tab='plan';S.pm='day';S.pd=today();await render()}"
    with_s=await tm(JS)
    await pg.evaluate("window.__fs=fuSummaryHtml;window.fuSummaryHtml=async()=>'';0")   # خط أساس بلا الملخص
    base_t=await tm(JS);await pg.evaluate("window.fuSummaryHtml=window.__fs;0")
    add=with_s-base_t
    check('K36 1000 عميل: عرض الخطة مع الملخص أقل من 3 ث، والإضافة بسبب الملخص مقاسة (موثّقة)',with_s<3,{'with':round(with_s,3),'without':round(base_t,3),'add':round(add,3)})
    print('   تفصيل زمن 1000 عميل:',{'with':round(with_s,3),'without':round(base_t,3),'add':round(add,3)})
    await plan(pg);tx=await pg.inner_text('#app');m=re.search(r'متأخرة (\d+) · مستحقة اليوم (\d+)',tx)
    await go(pg,'fu','over');t1=await pg.inner_text('#app');to=int(re.search(r'متأخرة \((\d+)\)',t1).group(1));tdd=int(re.search(r'اليوم \((\d+)\)',t1).group(1))
    check('K37 على 1000 عميل: الملخص = عدّادا المركز',m and (int(m.group(1)),int(m.group(2)))==(to,tdd) and to>0,[m and m.groups(),to,tdd])
    t0=time.time();await go(pg,'fu','prio');dc=time.time()-t0;rows=await pg.locator('#app [data-act=fuvisit]').count()
    check('K38 مركز المتابعة على 1000 عميل مع الأزرار الجديدة: أقل من 4 ث وأزرار «تسجيل زيارة» على كل صف مرسوم',dc<4 and rows>=40,[round(dc,2),rows])
    check('K39 لا كتابة على القاعدة من عرض الخطة والمركز',await snap(pg)==s0 and await core_snap(pg)==k0)
    await plan(pg);check('K40 الخطة على 1000 عميل عند 390px بلا تجاوز',await noscroll(pg));await go(pg,'fu','prio');check('K41 المركز عند 390px بلا تجاوز',await noscroll(pg))
    await c.c.close()

async def main():
    srv,port,root=serve();base=f'http://127.0.0.1:{port}'
    G=[k_plan_buttons,k_center_buttons,k_visit,k_summary,k_harden,k_1000]
    async with async_playwright() as p:
        b=await p.chromium.launch()
        for t in G if len(sys.argv)<2 else[globals()[a] for a in sys.argv[1:]]:
            try:await t(b,base)
            except Exception as e:
                import traceback;traceback.print_exc();check(t.__name__+' (استثناء)',False,repr(e)[:500])
        await b.close()
    out={'total':len(RES),'passed':sum(r['ok'] for r in RES),'failed':sum(not r['ok'] for r in RES),'results':RES}
    (HERE/'results_batch9.json').write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf8')
    print(f"\n{out['passed']}/{out['total']} passed");sys.exit(1 if out['failed'] else 0)
if __name__=='__main__':asyncio.run(main())
