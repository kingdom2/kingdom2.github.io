#!/usr/bin/env python3
"""4.8 fix1 على Chromium: (1) دمج tasks المفتوحة في مركز المتابعة، (2) ذرية التأجيل."""
import asyncio,json,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import run_tests as R
from run_batch8_tests import *
from run_batch8_tests import page,seed,go,ev,rems,visits_snap,core_snap,D,VIS,plan_state
check=R.check
PUT="""async([st,r])=>new Promise((res,rej)=>{const q=indexedDB.open('fieldsales');q.onsuccess=()=>{const t=q.result.transaction(st,'readwrite');t.objectStore(st).put(r);t.oncomplete=()=>res();t.onerror=()=>rej(t.error)}})"""
async def tasks(pg):return await pg.evaluate("core.allTasks()")
async def stores(pg):return await pg.evaluate("new Promise(r=>{const q=indexedDB.open('fieldsales');q.onsuccess=()=>r({v:q.result.version,s:[...q.result.objectStoreNames].sort()})})")
async def old_rem(pg,cid,title,due):
    x=await ev(pg,"async a=>core.addReminder({customerId:a[0],title:a[1],due:'"+D(60)+"'})",[cid,title]);r=await ev(pg,"async id=>core.get('reminders',id)",x['ok']['id']);r['due']=due;await pg.evaluate(PUT,['reminders',r]);return r['id']
async def mk_task(pg,cid,due,**kw):
    t={'id':'t'+str(abs(hash((cid,due,str(kw))))%10**8),'customerId':cid,'title':kw.pop('title','مهمة'),'due':due,'status':'open','createdAt':'2026-11-01T00:00:00Z',**kw};await pg.evaluate(PUT,['tasks',t]);return t['id']

async def h_sources(b,base):
    c,pg=await page(b,base);ids=await seed(pg,[{'n':'ألف','c':'A','code':'1'},{'n':'باء','c':'B','code':'2'},{'n':'جيم','c':'C','code':'3'}]);a,bb,cc=ids
    # مهمة حقيقية ناتجة عن زيارة «يحتاج إلى متابعة» (data.js: mkTask)
    r=await pg.evaluate("async a=>{const at=new Date(Date.now()-10*864e5).toISOString();return core.addVisit({customerId:a[0],outcome:'يحتاج إلى متابعة',at,followDate:a[1]})}",[a,D(-4)])
    check('H1 زيارة حقيقية «يحتاج إلى متابعة» تنشئ مهمة آلية (data.js الأصلي، بلا تغيير)',r.get('ok') and len(await tasks(pg))==1,r)
    await mk_task(pg,bb,D(-2),orderId='o1',title='متابعة دفعة الطلبية')
    await mk_task(pg,cc,D(0),title='مهمة بلا مصدر')
    await go(pg,'fu','over');tx=await pg.inner_text('#app')
    check('H2 «المتأخرة»: مهمة الزيارة (ألف) ومهمة الطلبية (باء) بمصدريهما الواضحين، ومتابعة اليوم ليست فيها',all(x in tx for x in ['ألف','مهمة ناتجة عن زيارة','باء','مهمة ناتجة عن طلبية','متابعة دفعة الطلبية','متأخرة منذ 4 أيام']) and 'جيم' not in tx,tx[:600])
    await go(pg,'fu','due');tx=await pg.inner_text('#app');check('H3 «اليوم»: المهمة الآلية بلا مصدر محدد تظهر «مهمة آلية»','جيم' in tx and 'مهمة آلية' in tx)
    await go(pg,'fu','prio');tx=await pg.inner_text('#app');check('H4 الأولوية: ثلاثة عملاء بترتيب (متأخرة 4 أيام ثم 2 ثم اليوم) والسبب يذكر المصدر',tx.index('ألف')<tx.index('باء')<tx.index('جيم') and 'مهمة ناتجة عن زيارة' in tx and tx.count('لماذا؟')==3,tx[:500])
    await go(pg,'fu','none');tx=await pg.inner_text('#app');check('H5 أصحاب المهام ليسوا في «بلا موعد»','ألف' not in tx and 'باء' not in tx and 'جيم' not in tx)
    await c.c.close()

async def h_mixed(b,base):
    c,pg=await page(b,base);ids=await seed(pg,[{'n':'مختلط','c':'A','code':'9'},{'n':'آخر','c':'B','code':'8'}]);a,bb=ids
    await ev(pg,VIS,[[a,3,None],[bb,3,None]])
    await old_rem(pg,a,'تذكير يدوي',D(-3));tid=await mk_task(pg,a,D(-6),visitId='vx',title='مهمة من زيارة')
    t0=await tasks(pg);r0=await rems(pg);v0=await visits_snap(pg);s0=await stores(pg)
    await go(pg,'fu','over');tx=await pg.inner_text('#app');cards=await pg.locator('#app .row',has_text='مختلط').count()
    check('H6 الحالة الإلزامية: تذكير يدوي + مهمة آلية متأخرة: بطاقة واحدة للعميل في «المتأخرة» تعرض البندين بمصدريهما',cards==1 and 'متابعة يدوية' in tx and 'مهمة ناتجة عن زيارة' in tx and 'تذكير يدوي' in tx and 'مهمة من زيارة' in tx and 'متأخرة (1)' in tx,[cards,tx[:500]])
    card=pg.locator('#app .row',has_text='مختلط')
    check('H7 إجراءات المهمة الآلية: «إكمال» فقط؛ التذكير اليدوي: إكمال/تأجيل/تعديل/إلغاء؛ لا تعديل ولا تأجيل ولا إلغاء للمهمة',await card.locator('[data-act=futask]').count()==1 and await card.locator('[data-act=fudone]').count()==1 and await card.locator('[data-act=fupost]').count()==1 and await card.locator('[data-act=fuedit]').count()==1 and await card.locator('[data-act=fucancel]').count()==1 and 'من الزيارة/الطلبية الأصلية' in tx)
    await go(pg,'fu','prio');tx=await pg.inner_text('#app');cards=await pg.locator('#app .row',has_text='مختلط').count()
    check('H8 الأولوية: بطاقة واحدة للعميل، وسببها من الأقدم (المهمة منذ 6 أيام)، وتفاصيله تسرد الموعدين ومصدريهما',cards==1 and 'متابعة متأخرة منذ 6 أيام: مهمة من زيارة (مهمة ناتجة عن زيارة)' in tx and 'المتابعات المفتوحة (2)' in tx and D(-6) in tx and D(-3) in tx and 'تذكير يدوي [متابعة يدوية' in tx,tx[:700])
    check('H9 العرض لا يكتب: المهام والتذكيرات والزيارات والمخازن كما هي ولا مخزن جديد',await tasks(pg)==t0 and await rems(pg)==r0 and await visits_snap(pg)==v0 and await stores(pg)==s0 and s0['v']==2 and 'followups' not in s0['s'],s0)
    # إكمال المهمة عبر completeTask
    await go(pg,'fu','over');await pg.locator('#app .row',has_text='مختلط').locator('[data-act=futask]').click();await settle(pg,500)
    t1=await tasks(pg);r1=await rems(pg)
    check('H10 إكمال المهمة: done عبر completeTask، التذكير اليدوي لم يُمسّ، لا سجلات جديدة، والزيارات كما هي',len(t1)==1 and t1[0]['status']=='done' and 'doneAt' in t1[0] and r1==r0 and await visits_snap(pg)==v0)
    await go(pg,'fu','over');tx=await pg.inner_text('#app');check('H11 بعد الإكمال تبقى بطاقة العميل بالتذكير اليدوي فقط (المهمة اختفت من المفتوح)','تذكير يدوي' in tx and 'مهمة من زيارة' not in tx and 'متأخرة (1)' in tx)
    await c.c.close()

async def h_plan(b,base):
    c,pg=await page(b,base);ids=await seed(pg,[{'n':'خطة','c':'A','lat':24.71,'lng':46.71}]);a=ids[0]
    await ev(pg,VIS,[[a,3,None]]);await mk_task(pg,a,D(-1),orderId='o9',title='متابعة طلبية')
    await go(pg,'fu','prio');await pg.click('[data-act=fuplan]');await settle(pg,300);m=await modal(pg)
    check('H12 الإضافة للخطة من بطاقة مهمة: نافذة الشرح تذكر السبب ومصدره',('سبب الاقتراح' in m and 'مهمة ناتجة عن طلبية' in m and 'متابعة طلبية' in m),m[:250])
    await pg.click('[data-act=fuplanok]');await settle(pg,500);pj=json.loads(await plan_state(pg));check('H13 أُضيف مرة واحدة في النهاية ولا يتكرر',[x['customerId'] for x in pj]==[a])
    await go(pg,'fu','prio');tx=await pg.inner_text('#app');check('H14 بعد الإضافة تظهر «✓ في خطة اليوم» بدل الزر','✓ في خطة اليوم' in tx and await pg.locator('[data-act=fuplan]').count()==0)
    await c.c.close()

async def h_atomic(b,base):
    c,pg=await page(b,base);ids=await seed(pg,[{'n':'ذرية','c':'A'}]);a=ids[0]
    rid=await old_rem(pg,a,'سبب',D(2));r0=await rems(pg,a);s0=await core_snap(pg)
    r=await ev(pg,"async a=>core.postponeReminder(a[0],a[1],'سفر')",[rid,D(9)]);rs=await rems(pg,a)
    check('H15 نجاح التأجيل: السجلان في معاملة واحدة، القديم postponed→الجديد، والجديد open يشير إليه (prevId/postponedTo)','ok' in r and len(rs)==2 and any(x['status']=='postponed' and x['postponedTo']==r['ok']['id'] for x in rs) and r['ok']['prevId']==rid)
    # تفريغ لحالة البداية ثم حقن فشل
    await pg.evaluate("async o=>core.restoreBackup(o)",await pg.evaluate("core.snapshot().then(s=>s)")) if False else None
    await pg.evaluate("async r=>{await new Promise((res,rej)=>{const q=indexedDB.open('fieldsales');q.onsuccess=()=>{const t=q.result.transaction('reminders','readwrite');t.objectStore('reminders').clear();t.oncomplete=res}})}",None)
    for r in r0:await pg.evaluate(PUT,['reminders',r])
    base0=await rems(pg,a)
    # فشل في الكتابة الثانية (السجل القديم المؤجَّل): الأولى (الجديدة) كُتبت ضمن المعاملة ثم يجب أن تُلغى
    await pg.evaluate("window.__op=IDBObjectStore.prototype.put;IDBObjectStore.prototype.put=function(v,k){if(this.name==='reminders'&&v&&v.status==='postponed')throw new DOMException('inj2','DataError');return window.__op.call(this,v,k)};0")
    r=await ev(pg,"async a=>core.postponeReminder(a[0],a[1],'x')",[rid,D(9)]);rs=await rems(pg,a)
    check('H16 فشل الكتابة الثانية: يعيد خطأ واضحاً، ولا سجل جديد (الأولى أُلغيت)، والقديمة مفتوحة بلا تغيير حرفياً','err' in r and 'لم يتغيّر شيء' in r['err'] and rs==base0,[r,len(rs)])
    Dc=await ev(pg,"core.fuCenter()");check('H17 بعد الفشل المتابعة القديمة ما زالت ظاهرة في «القادمة» بالموعد الأصلي ولم تُخفَ',len(Dc['upcoming'])==1 and Dc['upcoming'][0]['r']['id']==rid and Dc['upcoming'][0]['r']['due']==D(2))
    await pg.evaluate("IDBObjectStore.prototype.put=window.__op;0")
    # فشل في الكتابة الأولى (السجل الجديد: prevId)
    await pg.evaluate("window.__op=IDBObjectStore.prototype.put;IDBObjectStore.prototype.put=function(v,k){if(this.name==='reminders'&&v&&v.prevId)throw new DOMException('inj1','DataError');return window.__op.call(this,v,k)};0")
    r=await ev(pg,"async a=>core.postponeReminder(a[0],a[1],'x')",[rid,D(9)]);rs=await rems(pg,a)
    check('H18 فشل الكتابة الأولى: خطأ، ولا تغيير',('err' in r) and rs==base0)
    await pg.evaluate("IDBObjectStore.prototype.put=window.__op;0")
    # الواجهة: فشل لا يُظهر نجاحاً
    await pg.evaluate("window.__op=IDBObjectStore.prototype.put;IDBObjectStore.prototype.put=function(v,k){if(this.name==='reminders'&&v&&v.status==='postponed')throw new DOMException('inj','DataError');return window.__op.call(this,v,k)};0")
    await go(pg,'fu','up');await pg.click('[data-act=fupost]');await pg.wait_for_selector('#fu_d');await pg.fill('#fu_d',D(11));await pg.click('[data-act=fupostok]');await settle(pg,600)
    tt=await pg.inner_text('body');rs=await rems(pg,a)
    check('H19 الواجهة عند الفشل: رسالة «تعذّر التأجيل ولم يتغيّر شيء» ولا «تم التأجيل»، والبيانات كما هي',('تعذّر التأجيل' in tt) and ('تم التأجيل' not in tt) and rs==base0,tt[-200:])
    await pg.evaluate("IDBObjectStore.prototype.put=window.__op;0")
    await pg.click('[data-act=close]') if await pg.locator('[data-act=close]').count() else None
    # الواجهة عند النجاح
    await go(pg,'fu','up');await pg.click('[data-act=fupost]');await pg.wait_for_selector('#fu_d');await pg.fill('#fu_d',D(11));await pg.click('[data-act=fupostok]');await settle(pg,600);rs=await rems(pg,a)
    check('H20 الواجهة عند النجاح: سجلان (مؤجلة + مفتوحة جديدة) ورسالة «تم التأجيل»',sorted(x['status'] for x in rs)==['open','postponed'] and any(x['due']==D(11) and x['prevId']==rid for x in rs))
    # المحوّلات مباشرة
    res=await pg.evaluate("""async()=>{const ad=IdbAdapter();const ok={id:'pm_ok',customerId:'x',title:'t',due:'2030-01-01',status:'open'};let e1=null;try{await ad.putMany('reminders',[ok,{customerId:'no-id'}])}catch(e){e1=e.name||'err'}
     const left=await ad.getAll('reminders');const stillThere=left.some(r=>r.id==='pm_ok');
     await ad.putMany('reminders',[ok,{...ok,id:'pm_ok2'}]);const both=(await ad.getAll('reminders')).filter(r=>r.id.startsWith('pm_ok')).length;
     const m=MemAdapter();let e2=null;try{await m.putMany('reminders',[ok,{customerId:'no-id'}])}catch(e){e2=1}const mem1=(await m.getAll('reminders')).length;await m.putMany('reminders',[ok,{...ok,id:'pm_ok2'}]);const mem2=(await m.getAll('reminders')).length;
     return{e1,stillThere,both,e2,mem1,mem2}}""")
    check('H21 IdbAdapter.putMany: عند وجود سجل غير صالح يُلغى الكل (لا يبقى الصالح)، وعند النجاح يُكتب الاثنان',res['e1'] is not None and res['stillThere'] is False and res['both']==2,res)
    check('H22 MemAdapter.putMany (النظير): نفس السلوك ذرياً',res['e2']==1 and res['mem1']==0 and res['mem2']==2,res)
    # Core على MemAdapter: نجاح وفشل
    res=await pg.evaluate("""async()=>{const m=MemAdapter(),k=Core(m);const c=await k.create('customers',{name:'م',code:'1',phone:'0551110000',sector:'ق',district:'ح',class:'A',status:'نشط',lat:null,lng:null});
     const r=await k.addReminder({customerId:c.ok.id,title:'ت',due:rToday()});const due=(await k.get('reminders',r.ok.id)).due;
     const f=m.putMany;m.putMany=async()=>{throw new Error('x')};const bad=await k.postponeReminder(r.ok.id,addDays(rToday(),3),'');m.putMany=f;const after=(await m.getAll('reminders')).length;
     const good=await k.postponeReminder(r.ok.id,addDays(rToday(),3),'');return{bad:!!bad.err,after,good:!!good.ok,total:(await m.getAll('reminders')).length}}""")
    check('H23 Core فوق MemAdapter: فشل المعاملة ⇒ خطأ وسجل واحد؛ النجاح ⇒ سجلان',res=={'bad':True,'after':1,'good':True,'total':2},res)
    await c.c.close()

async def h_backup(b,base):
    c,pg=await page(b,base);ids=await seed(pg,[{'n':'نسخ','c':'A'}]);a=ids[0]
    rid=await old_rem(pg,a,'ق',D(3));await ev(pg,"async a=>core.postponeReminder(a[0],a[1],'')",[rid,D(7)]);await mk_task(pg,a,D(-2),visitId='v',title='م')
    bk=await pg.evaluate("core.snapshot().then(s=>JSON.parse(JSON.stringify(s)))");C0=await ev(pg,"core.fuCenter().then(d=>JSON.stringify([d.priority.map(x=>[x.id,x.reason,x.all]),d.overdue.length,d.upcoming.length]))")
    res=await pg.evaluate("async o=>core.restoreBackup(o)",bk);C1=await ev(pg,"core.fuCenter().then(d=>JSON.stringify([d.priority.map(x=>[x.id,x.reason,x.all]),d.overdue.length,d.upcoming.length]))");rs=await rems(pg)
    check('H24 نسخة تحوي تذكيراً مؤجَّلاً + جديداً + مهمة: استعادتها لا تكرر ولا تفقد، والمركز مطابق قبل/بعد',('err' not in res) and len(rs)==2 and len(await tasks(pg))==1 and C0==C1,[res])
    await c.c.close()

async def main():
    srv,port,root=serve();base=f'http://127.0.0.1:{port}'
    G=[h_sources,h_mixed,h_plan,h_atomic,h_backup]
    async with async_playwright() as p:
        b=await p.chromium.launch()
        for t in G if len(sys.argv)<2 else[globals()[a] for a in sys.argv[1:]]:
            try:await t(b,base)
            except Exception as e:
                import traceback;traceback.print_exc();check(t.__name__+' (استثناء)',False,repr(e)[:500])
        await b.close()
    out={'total':len(RES),'passed':sum(r['ok'] for r in RES),'failed':sum(not r['ok'] for r in RES),'results':RES}
    (HERE/'results_batch8fix1.json').write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf8')
    print(f"\n{out['passed']}/{out['total']} passed");sys.exit(1 if out['failed'] else 0)
if __name__=='__main__':asyncio.run(main())
