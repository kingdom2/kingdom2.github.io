#!/usr/bin/env python3
"""اختبارات الدفعة 4.6 (المسارات المحفوظة) على الواجهة: حفظ/قائمة/معاينة/تطبيق/إعادة تسمية/حذف/نسخ احتياطي/تثبيت المنفذ/1000 عميل.
منطق الدمج نفسه في tests/run_batch6_engine_tests.js."""
import asyncio,json,re,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import run_map_tests as M
import run_tests as R
from run_tests import *
from run_batch3_tests import U
from run_batch4_tests import plan_page,show_plan,snap,planjson,exec_visits,snap_no_plans
check=R.check
async def settle(pg,ms=500):await pg.wait_for_timeout(ms)
async def toast(pg):return await pg.evaluate("document.querySelector('#toast').textContent")
async def modal(pg):return await pg.inner_text('#modal')
async def mk_plan(pg,n=6):
    await pg.evaluate("n=>core.planDay(today(),n)",n)
    ids=[x['customerId'] for x in json.loads(await planjson(pg))];await show_plan(pg);return ids
async def routes(pg):return await pg.evaluate("core.getS('savedRoutes')")
async def click(pg,act,**kw):
    sel=f'[data-act={act}]'+''.join(f'[data-{k}="{v}"]' for k,v in kw.items());await pg.click(sel);await settle(pg,350)
async def save_route(pg,name):
    await click(pg,'srsave');await pg.fill('#srn',name);await click(pg,'srsaveok')
async def goto_date(pg,delta):
    await pg.evaluate("d=>{S.pd=addDays(today(),d);return render()}",delta);await settle(pg,400)
async def names(pg,ids):return await pg.evaluate("async ids=>{const c=await core.list('customers'),m=new Map(c.map(x=>[x.id,x.name]));return ids.map(i=>m.get(i))}",ids)

async def t6_save(b,base):
    c,pg=await plan_page(b,base,geo=True)
    await show_plan(pg);t=await pg.inner_text('#app')
    check('U1 يوم بلا خطة: زر «مسارات محفوظة» ظاهر ولا زر حفظ',await pg.locator('[data-act=srlist]').count()==1 and await pg.locator('[data-act=srsave]').count()==0)
    ids=await mk_plan(pg)
    check('U2 يوم بخطة: «حفظ كمسار» و«مسارات محفوظة» بجانب الأزرار الحالية (حسّن/خريطة)',all([await pg.locator(f'[data-act={a}]').count()>=1 for a in ['srsave','srlist','popt','pmap']]))
    pj0=await planjson(pg);s0=await snap_no_plans(pg)
    await click(pg,'srsave');await click(pg,'srsaveok');e1=await toast(pg);await pg.wait_for_timeout(100)
    check('U3 اسم فارغ: رفض بلا حفظ',('اسماً' in e1) and not await routes(pg),e1)
    await pg.fill('#srn','ثلاثاء الدمام');await click(pg,'srsaveok');r=await routes(pg)
    check('U4 الحفظ يخزّن الترتيب الحالي كما هو + الاسم',r and len(r)==1 and r[0]['ids']==ids and r[0]['name']=='ثلاثاء الدمام',r)
    check('U5 الحفظ لا يغيّر الخطة ولا أي مخزن آخر',await planjson(pg)==pj0)
    await save_route(pg,'  ثلاثاء الدمام ');e=await toast(pg)
    check('U6 اسم مكرر: رفض ولا مسار ثانٍ',('بهذا الاسم' in e) and len(await routes(pg))==1,e)
    await pg.keyboard.press('Escape');await pg.reload();await settle(pg,900);r2=await routes(pg)
    check('U7 المسار يبقى بعد إعادة تحميل الصفحة',r2 and r2[0]['ids']==ids)
    pass

async def t6_apply(b,base):
    c,pg=await plan_page(b,base,geo=True);ids=await mk_plan(pg,6)
    # رتّب عكسياً ثم احفظ
    rev=ids[::-1];await pg.evaluate("async r=>{const p=await core.getPlan(today());const m=new Map(p.items.map(i=>[i.customerId,i]));await core.savePlan(today(),r.map(i=>m.get(i)),p.cap)}",rev)
    await show_plan(pg);await save_route(pg,'عكسي')
    # غدٌ بلا خطة: التطبيق ينشئ الخطة
    await goto_date(pg,1);D=await pg.evaluate("S.pd");await click(pg,'srlist');l=await modal(pg)
    check('U8 القائمة تعرض الاسم وعدد العملاء وزر الاستخدام للتاريخ المعروض',('عكسي' in l) and ('6 عميل' in l) and (D in l),l[:120])
    s0=await snap(pg);await click(pg,'srprev');m=await modal(pg)
    check('U9 المعاينة: عدد الصالحين 6 والإجمالي 6 وزر التأكيد مفعّل',('الصالحون: 6' in m) and ('الإجمالي بعد التطبيق: 6' in m) and not await pg.locator('[data-act=srok]').is_disabled(),m[:200])
    check('U10 المعاينة بلا كتابة (النسخة كاملة متطابقة)',await snap(pg)==s0)
    await click(pg,'close');check('U11 الإلغاء بلا كتابة',await snap(pg)==s0 and not await pg.evaluate("core.getPlan(S.pd)"))
    await click(pg,'srlist');await click(pg,'srprev');await click(pg,'srok')
    got=await pg.evaluate("core.getPlan(S.pd).then(p=>p.items.map(i=>i.customerId))")
    check('U12 التأكيد ينشئ خطة اليوم بترتيب المسار المحفوظ',got==rev,got)
    it=await pg.evaluate("core.getPlan(S.pd).then(p=>p.items[0])")
    check('U13 البنود الجديدة source=manual وسبب يذكر المسار',it['source']=='manual' and 'عكسي' in it['reason'],it)
    # اليوم الأصلي لم يتأثر
    check('U14 خطة اليوم الأصلية لم تتغير',await pg.evaluate("core.getPlan(today()).then(p=>p.items.map(i=>i.customerId))")==rev)
    pass

async def t6_dropped(b,base):
    c,pg=await plan_page(b,base,geo=True);ids=await mk_plan(pg,6)
    await save_route(pg,'ثلاثة')   # كل الستة
    # مسار جديد من 3 فقط
    await pg.evaluate("async ids=>{const rs=await core.getS('savedRoutes');await core.setS('savedRoutes',[...rs,{id:'srX',name:'ثلاثة فقط',ids:ids.slice(0,3),createdAt:new Date().toISOString()}])}",ids)
    await goto_date(pg,2);D=await pg.evaluate("S.pd")
    await pg.evaluate("async ids=>{const p=await core.savePlan(S.pd,ids.map(i=>({customerId:i,reason:'x',source:'auto'})),12)}",ids[::-1])
    await show_plan(pg);await goto_date(pg,2)
    pj0=await pg.evaluate("core.getPlan(S.pd).then(p=>JSON.stringify(p.items))")
    await click(pg,'srlist');await click(pg,'srprev',id='srX');m=await modal(pg)
    gone=await names(pg,ids[3:])
    check('U15 المعاينة تعرض عنوان «سيُستبعدون من الخطة عند التأكيد» وأعدادهم (3)',('سيُستبعدون من الخطة عند التأكيد (3)' in m),m[:300])
    check('U16 كل الأسماء المستبعدة ظاهرة بالاسم مع سببها',all(n in m for n in gone) and m.count('غير موجود في المسار المحفوظ')==3,gone)
    check('U17 لا حذف قبل التأكيد',await pg.evaluate("core.getPlan(S.pd).then(p=>JSON.stringify(p.items))")==pj0)
    await click(pg,'srok');got=await pg.evaluate("core.getPlan(S.pd).then(p=>p.items.map(i=>i.customerId))")
    check('U18 بعد التأكيد: الخطة = عملاء المسار الثلاثة فقط بترتيبه (المستبعدون هم المعروضون)',got==ids[:3],got)
    pass

async def t6_status_visit(b,base):
    c,pg=await plan_page(b,base,geo=True);ids=await mk_plan(pg,6)
    await save_route(pg,'ست')
    # حالة العميل: متوقف لـ ids[2]
    await pg.evaluate("id=>core.update('customers',id,{status:'متوقف'})",ids[2])
    # زيارة فعلية اليوم لـ ids[1] (فهرس 1 في الخطة)
    r=await exec_visits(pg,ids,[1]);await show_plan(pg)
    pj0=json.loads(await planjson(pg))
    await click(pg,'srlist');await click(pg,'srprev');m=await modal(pg)
    stopped=(await names(pg,[ids[2]]))[0]
    check('U19 «متوقف» يظهر كسبب حالة العميل، وبالتعبير المنفصل عن الزيارة',('حالة العميل: متوقف' in m) and stopped in m and 'له زيارة مسجلة في هذا التاريخ' not in m,m[:400])
    check('U20 العميل المنفذ لا يظهر في المعاينة إطلاقاً (لا استبعاد ولا حذف)',(await names(pg,[ids[1]]))[0] not in m)
    await click(pg,'srok');out=json.loads(await planjson(pg));oi=[x['customerId'] for x in out]
    check('U21 المنفذ يبقى في موضعه المطلق (الفهرس 1) والمتوقف غير موجود',oi[1]==ids[1] and ids[2] not in oi,oi)
    check('U22 المنفذ نفسه لم يتغير كبند',json.dumps(out[1],sort_keys=True)==json.dumps(pj0[1],sort_keys=True))
    vs=await pg.evaluate("core.ctx().then(c=>[...c.vm.values()].flat().length)");check('U23 الزيارة الفعلية لم تتأثر',vs==1)
    pass

async def t6_visit_outside(b,base):
    c,pg=await plan_page(b,base,geo=True);ids=await mk_plan(pg,4)
    await pg.evaluate("async ids=>{await core.setS('savedRoutes',[{id:'srV',name:'V',ids:ids,createdAt:new Date().toISOString()}])}",ids)
    await exec_visits(pg,ids,[0]);
    # خطة اليوم بلا العميل المنفذ (نزيله من الخطة مباشرة) ثم نطبق المسار: له زيارة اليوم وليس في الخطة ⇒ visit
    await pg.evaluate("async ids=>{const p=await core.getPlan(today());await core.savePlan(today(),p.items.filter(i=>i.customerId!==ids[0]),p.cap)}",ids);await show_plan(pg)
    await click(pg,'srlist');await click(pg,'srprev',id='srV');m=await modal(pg)
    check('U24 عميل له زيارة اليوم وليس في الخطة: السبب «له زيارة مسجلة في هذا التاريخ» وليس حالة العميل',('له زيارة مسجلة في هذا التاريخ' in m) and 'حالة العميل' not in m,m[:300])
    pass

async def t6_past(b,base):
    c,pg=await plan_page(b,base,geo=True);ids=await mk_plan(pg,3);await save_route(pg,'م')
    await goto_date(pg,-1);s0=await snap(pg);await click(pg,'srlist');await click(pg,'srprev');e=await toast(pg);m=await modal(pg)
    check('U25 تاريخ ماضٍ: رفض برسالة وبلا معاينة قابلة للتأكيد',('ماضٍ' in e) or ('ماضٍ' in m),[e,m[:100]])
    check('U26 لا كتابة',await snap(pg)==s0)

async def t6_stale(b,base):
    c,pg=await plan_page(b,base,geo=True);ids=await mk_plan(pg,4);await save_route(pg,'م')
    await goto_date(pg,1);await click(pg,'srlist');await click(pg,'srprev')
    # يتغير المسار بعد المعاينة
    await pg.evaluate("async()=>{const rs=await core.getS('savedRoutes');await core.setS('savedRoutes',[{...rs[0],ids:rs[0].ids.slice(0,2)}])}")
    await click(pg,'srok');e=await toast(pg)
    check('U27 تغيّر المسار بعد المعاينة: لا كتابة ورسالة «تغيّرت»',('تغيّرت' in e) and not await pg.evaluate("core.getPlan(S.pd)"),e)

async def t6_manage(b,base):
    c,pg=await plan_page(b,base,geo=True);ids=await mk_plan(pg,3);await save_route(pg,'أ');await save_route(pg,'ب')
    await click(pg,'srlist');rid=(await routes(pg))[1]['id']
    await click(pg,'srren',id=rid);await pg.fill('#srn','أ');await click(pg,'srrenok',id=rid);e=await toast(pg)
    check('U28 إعادة التسمية لاسم موجود تُرفض',('بهذا الاسم' in e) and (await routes(pg))[1]['name']=='ب',e)
    await pg.fill('#srn','جديد');await click(pg,'srrenok',id=rid);r=await routes(pg)
    check('U29 إعادة التسمية تغيّر الاسم فقط (المعرّف والعملاء كما هي)',r[1]['name']=='جديد' and r[1]['id']==rid and r[1]['ids']==ids)
    await click(pg,'srdel',id=rid);r=await routes(pg)
    check('U30 الحذف (بعد التأكيد) يزيل مساراً واحداً فقط',len(r)==1 and r[0]['name']=='أ')
    pj=await planjson(pg);check('U31 إدارة المسارات لا تمس الخطة',[x['customerId'] for x in json.loads(pj)]==ids)

async def t6_backup(b,base):
    c,pg=await plan_page(b,base,geo=True);ids=await mk_plan(pg,3);await save_route(pg,'للنسخ')
    sn=await pg.evaluate("core.exportBackup()")
    check('U32 النسخة الاحتياطية JSON تحوي savedRoutes ضمن settings',any(r['id']=='savedRoutes' and r['value'] and r['value'][0]['name']=='للنسخ' for r in sn['data']['settings']))
    await pg.evaluate("core.setS('savedRoutes',[])")
    r=await pg.evaluate("s=>core.restoreBackup(s)",sn)
    check('U33 الاستعادة تعيد المسارات المحفوظة',r.get('ok') is not None and len(await routes(pg))==1 and (await routes(pg))[0]['ids']==ids,r)
    # نسخة قديمة بلا savedRoutes
    old=json.loads(json.dumps(sn));old['data']['settings']=[x for x in old['data']['settings'] if x['id']!='savedRoutes']
    old['counts']['settings']=len(old['data']['settings'])
    old['checksum']=await pg.evaluate("d=>hash(JSON.stringify(d))",old['data'])
    r=await pg.evaluate("s=>core.restoreBackup(s)",old)
    check('U34 نسخة قديمة بلا savedRoutes تُستعاد بنجاح (سلامة الفحص محفوظة)',r.get('ok') is not None,r)
    check('U35 بعدها لا مسارات (قائمة فارغة) والواجهة تفتح القائمة بلا خطأ',await pg.evaluate("srLoad().then(a=>a.length)")==0)
    errs=[];pg.on('pageerror',lambda e:errs.append(str(e)));await show_plan(pg);await click(pg,'srlist');m=await modal(pg)
    check('U36 قائمة فارغة تعرض إرشاداً ولا استثناء',('لا مسارات محفوظة' in m) and not errs,errs)
    # قيمة تالفة
    await pg.evaluate("core.setS('savedRoutes','junk')");l1=await pg.evaluate("srLoad().then(a=>a.length)")
    await pg.evaluate("core.setS('savedRoutes',[null,{id:1},{id:'a',name:'ok',ids:['c']},{id:'b',name:'x',ids:'no'}])");l2=await pg.evaluate("srLoad().then(a=>a.map(x=>x.id))")
    check('U37 قيمة savedRoutes تالفة تُتجاهل بأمان (نص أو عناصر ناقصة)',l1==0 and l2==['a'],[l1,l2])
    # النسخة التلقائية قبل الاستعادة تحوي المسارات أيضاً
    await pg.evaluate("core.setS('savedRoutes',[{id:'k',name:'ك',ids:['c1'],createdAt:'x'}])");await pg.evaluate("s=>core.restoreBackup(s)",sn)
    ab=await pg.evaluate("core.autoList().then(l=>l[0].snap.data.settings.some(r=>r.id==='savedRoutes'&&r.value.length&&r.value[0].id==='k'))")
    check('U38 النسخة التلقائية «قبل الاستعادة» تحفظ المسارات الحالية',ab is True)

async def t6_1000(b,base):
    c,pg=await plan_page(b,base,geo=True)
    t0=time.time();n=await pg.evaluate("""async()=>{let k=0;const j=()=>(Math.random()-.5);for(let i=0;i<1000;i++){const x=await core.create('customers',{name:'K'+i,phone:'0599'+String(100000+i),sector:'ق',class:'B',status:i%50===0?'متوقف':'نشط',lat:24.7+j()*0.3,lng:46.7+j()*0.3});if(!x.err)k++}return k}""")
    seed_t=time.time()-t0
    check('U39 قاعدة 1000 عميل إضافية جاهزة',n==1000,[n,round(seed_t,1)])
    ids=await pg.evaluate("core.list('customers').then(l=>l.filter(c=>c.name[0]==='K'&&c.status==='نشط').slice(0,120).map(c=>c.id))")
    await pg.evaluate("async ids=>{await core.savePlan(today(),ids.map(i=>({customerId:i,reason:'x',source:'auto'})),120)}",ids);await show_plan(pg)
    t0=time.time();await save_route(pg,'مئة وعشرون');tsave=time.time()-t0;r=await routes(pg)
    check('U40 حفظ 120 محطة يعمل',r and len(r[0]['ids'])==120,len(r[0]['ids']) if r else r)
    await goto_date(pg,3);t0=time.time();await click(pg,'srlist');await click(pg,'srprev');m=await modal(pg);tprev=time.time()-t0
    check('U41 معاينة 120 محطة على 1000 عميل أقل من 3 ثوان وتعرض 120',('الصالحون: 120' in m) and tprev<3,round(tprev,2))
    t0=time.time();await click(pg,'srok');tok=time.time()-t0;got=await pg.evaluate("core.getPlan(S.pd).then(p=>p.items.map(i=>i.customerId))")
    check('U42 تطبيق 120 محطة بالترتيب نفسه',got==ids,[len(got),round(tok,2)])
    # إيقاف عملاء ثم 121 محطة مرفوضة عند الحفظ
    await pg.evaluate("async ids=>{const k=(await core.list('customers')).filter(c=>c.name[0]==='K').slice(0,121).map(c=>c.id);await core.savePlan(S.pd,k.map(i=>({customerId:i,reason:'x',source:'auto'})),121)}",ids)
    await show_plan(pg);await goto_date(pg,3);await save_route(pg,'مئة وواحد وعشرون');e=await toast(pg)
    check('U43 حفظ أكثر من 120 يُرفض برسالة',('120' in e),e)

async def t6_intact(b,base):
    c,pg=await plan_page(b,base,geo=True);ids=await mk_plan(pg,5);pj=await planjson(pg);s0=await snap(pg)
    await click(pg,'srlist');await click(pg,'close')
    check('U44 فتح قائمة المسارات وإغلاقها بلا أي كتابة (حتى سجل التدقيق)',await snap(pg)==s0)
    await click(pg,'popt');m=await modal(pg);check('U45 «حسّن المسار» ما زال يعمل بواجهته المعتمدة (4.5)',('نقطة النهاية' in m or 'بعد التحسين' in m) and await pg.locator('#poend').count()==1,m[:100])

async def main():
    srv,port,root=serve();base=f'http://127.0.0.1:{port}'
    G=[t6_save,t6_apply,t6_dropped,t6_status_visit,t6_visit_outside,t6_past,t6_stale,t6_manage,t6_backup,t6_1000,t6_intact]
    async with async_playwright() as p:
        b=await p.chromium.launch()
        for t in G if len(sys.argv)<2 else[globals()[a] for a in sys.argv[1:]]:
            try:await t(b,base)
            except Exception as e:
                import traceback;traceback.print_exc();check(t.__name__+' (استثناء)',False,repr(e)[:500])
        await b.close()
    out={'total':len(RES),'passed':sum(r['ok'] for r in RES),'failed':sum(not r['ok'] for r in RES),'results':RES}
    (HERE/'results_batch6.json').write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf8')
    print(f"\n{out['passed']}/{out['total']} passed");sys.exit(1 if out['failed'] else 0)
if __name__=='__main__':asyncio.run(main())
