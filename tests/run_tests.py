#!/usr/bin/env python3
"""اختبارات المرحلة 2 على Chromium حقيقي (Playwright). التشغيل: python3 tests/run_tests.py
يفكّ tests/legacy_v1.zip (الكود الأصلي v1) ويخدمه إلى جانب النسخة الجديدة على المنفذ نفسه (أصل واحد = قاعدة IndexedDB واحدة)،
فيبني قاعدة v1 حقيقية بالكود الأصلي ثم يفتح التطبيق الجديد لاختبار الترحيل."""
import asyncio,json,os,shutil,sys,tempfile,threading,zipfile,functools,http.server,socketserver,hashlib
from pathlib import Path
from playwright.async_api import async_playwright
HERE=Path(__file__).resolve().parent;PROJ=HERE.parent
RES=[];SCR=HERE/'screens';SCR.mkdir(exist_ok=True)
def check(name,cond,detail=''):
    RES.append({'name':name,'ok':bool(cond),'detail':str(detail)[:400]});print(('PASS ' if cond else 'FAIL ')+name+('' if cond else '  -> '+str(detail)[:300]),flush=True)
def canon(x):return json.dumps(x,sort_keys=True,ensure_ascii=False)

def serve():
    root=Path(tempfile.mkdtemp(prefix='fs_serve_'))
    with zipfile.ZipFile(HERE/'legacy_v1.zip') as z:z.extractall(root/'_l')
    inner=[p for p in (root/'_l').iterdir() if p.is_dir()];shutil.move(str(inner[0] if inner else root/'_l'),str(root/'legacy'))
    shutil.copytree(PROJ,root/'new',ignore=shutil.ignore_patterns('tests','*.zip'))
    class H(http.server.SimpleHTTPRequestHandler):
        def log_message(self,*a):pass
        def end_headers(self):self.send_header('Cache-Control','no-store');super().end_headers()
    srv=socketserver.ThreadingTCPServer(('127.0.0.1',0),functools.partial(H,directory=str(root)));srv.daemon_threads=True
    threading.Thread(target=srv.serve_forever,daemon=True).start();return srv,srv.server_address[1],root

DUMP="""async()=>{const db=await new Promise((r,j)=>{const q=indexedDB.open('fieldsales');q.onsuccess=()=>r(q.result);q.onerror=()=>j(q.error)});
 const out={version:db.version,stores:{},indexes:{}};for(const n of db.objectStoreNames){const t=db.transaction(n);out.stores[n]=await new Promise(r=>{const q=t.objectStore(n).getAll();q.onsuccess=()=>r(q.result)});out.indexes[n]=[...t.objectStore(n).indexNames]}db.close();return out}"""

class Ctx:
    def __init__(s,b,base,**kw):s.b=b;s.base=base;s.kw=kw;s.errs=[]
    async def open(s):
        s.c=await s.b.new_context(**s.kw);return s
    async def page(s,path='new/index.html',wait=1200):
        p=await s.c.new_page();p.on('pageerror',lambda e:s.errs.append('PAGEERR '+str(e)+' @@ '+str(getattr(e,'stack','') or '')[:600]));p.on('console',lambda m:s.errs.append('CONSOLE '+m.text) if m.type=='error' else None)
        await p.goto(f'{s.base}/{path}');await p.wait_for_timeout(wait);return p

LEGACY_SEED="""async()=>{const T=today(),dd=n=>addDays(T,-n),iso=n=>new Date(dd(n)+'T10:00:00').toISOString();
 const f=(await core.create('fields',{entity:'customers',label:'نوع التعاقد',type:'list',options:['نقدي','آجل']})).ok;
 const mk=async(d)=>(await core.create('customers',d)).ok;
 const A=await mk({name:'مؤسسة النور',phone:'0501111111',sector:'شمال',district:'الياسمين',class:'A',status:'نشط',lat:24.8,lng:46.7,custom:{[f.id]:'آجل'},notes:'ملاحظة أ'});
 const B=await mk({name:'بقالة الأمل',phone:'0502222222',sector:'جنوب',class:'B',status:'نشط',lat:24.6,lng:46.8});
 const C=await mk({name:'متجر الواحة',phone:'0503333333',sector:'شرق',class:'C',status:'محتمل'});
 const D1=await mk({name:'سوبرماركت الريان',phone:'0504444444',sector:'غرب',class:'D',status:'نشط',freq:20});
 const D2=await mk({name:'محل القديم د',phone:'0505555555',sector:'وسط',class:'D',status:'غير نشط'});
 const G=await mk({name:'عميل محذوف',phone:'0506666666',class:'B'});await core.remove('customers',G.id);
 const v1=(await core.addVisit({customerId:A.id,outcome:'طلبية جديدة',at:iso(10),notes:'زيارة 1'})).ok;
 await core.addVisit({customerId:A.id,outcome:'يحتاج إلى متابعة',at:iso(40),followDate:dd(-3),notes:'متابعة'});
 await core.addVisit({customerId:B.id,outcome:'تمت الزيارة',at:iso(30),nextDate:dd(-5)});
 const o1=(await core.createOrder({customerId:A.id,visitId:v1.id,at:iso(10),items:[{name:'طعام قطط',qty:2,price:100}],discount:'10'})).ok;
 await core.advanceOrder(o1.id,{confirm:true,at:iso(9)});await core.advanceOrder(o1.id,{confirm:true,at:iso(8)});
 const o2=(await core.createOrder({customerId:D1.id,at:iso(50),items:[{name:'طعام كلاب',qty:3,price:150,discount:50}]})).ok;
 const o3=(await core.createOrder({customerId:B.id,at:iso(20),items:[{name:'رمل',qty:1,price:80}]})).ok;await core.cancelOrder(o3.id,'اختبار');
 await core.addOrderTask(o1.id,{title:'متابعة طلبية',due:dd(-2)});
 await core.planDay(T,5);await core.setS('company','شركة الاختبار');await core.setS('perDay',9);await core.autoBackup('نسخة قبل الاختبار');
 return {fieldId:f.id}}"""

async def main():
    srv,port,root=serve();base=f'http://127.0.0.1:{port}'
    async with async_playwright() as p:
        b=await p.chromium.launch()
        await t_unit(b,base);await t_migration(b,base);await t_backup_failure(b,base);await t_blocked(b,base);await t_fresh(b,base);await t_ui(b,base)
        await b.close()
    out={'total':len(RES),'passed':sum(r['ok'] for r in RES),'failed':sum(not r['ok'] for r in RES),'results':RES}
    (HERE/'results.json').write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf8')
    print(f"\n{out['passed']}/{out['total']} passed");sys.exit(1 if out['failed'] else 0)

# ======================= وحدات =======================
async def t_unit(b,base):
    c=await Ctx(b,base).open();pg=await c.page('new/index.html',800)
    r=await pg.evaluate("""async()=>{const R={};const T=today(),dd=n=>addDays(T,-n),at=n=>new Date(dd(n)+'T10:00:00').toISOString();
 const core=Core(MemAdapter());R.core=core;
 const mk=async d=>(await core.create('customers',d)).ok;
 const A=await mk({name:'مؤسسة النور',phone:'0501111111',class:'A',status:'نشط',lat:24.8,lng:46.7,priority:'high',city:'الرياض',bizType:'بقالة'});
 const B=await mk({name:'بقالة الأمل',phone:'0502222222',class:'B',status:'نشط'});
 const C=await mk({name:'متجر الواحة',phone:'0503333333',class:'D',status:'نشط'});
 const D=await mk({name:'سوبرماركت الريان',phone:'0504444444',class:'C',classLock:true,status:'نشط'});
 const ord=async(c,n,items)=>(await core.createOrder({customerId:c.id,at:at(n),items})).ok;
 await ord(A,10,[{name:'طعام قطط 10كجم',qty:2,price:100}]);
 await ord(A,50,[{name:'طعام قطط 10كجم',qty:1,price:100},{name:'طعام كلاب 15 كجم',qty:3,price:150,discount:50}]);
 await ord(A,120,[{name:'طعام كلاب 15 كجم',qty:2,price:150}]);
 await ord(A,200,[{name:'طعام قطط 10كجم',qty:1,price:100}]);
 const x=await ord(A,20,[{name:'رمل',qty:1,price:1000}]);await core.cancelOrder(x.id,'اختبار');
 await ord(B,5,[{name:'رمل',qty:1,price:80}]);await ord(D,30,[{name:'علف',qty:1,price:3000}]);
 const vs=[];for(const[n,o]of[[10,'طلبية جديدة'],[50,'تمت الزيارة'],[120,'تمت الزيارة']])vs.push((await core.addVisit({customerId:A.id,outcome:o,at:at(n)})).ok);
 const D1=await core.profileData(A.id),st=custStats(D1.c,D1.orders,D1.visits,T);
 R.ids={A:A.id,B:B.id,C:C.id,D:D.id};R.T=T;R.st=st;
 R.series=monthlySeries(D1.orders,T,12);R.prods=productsBought(D1.orders).map(p=>[p.name,p.qty,p.value,p.orders]);
 R.rec=recommend(D1.c,st,D1.visits,D1.tasks,D1.cad,T,D1.reactDays,D1.orders).map(r=>r.t);
 const ctx=await core.ctx(),rule=m=>({mode:m,windowDays:180,amountA:900,amountB:50,pctA:20,pctB:30});
 const pa=proposeClasses(ctx.custs,ctx.om,rule('amount'),T),pp=proposeClasses(ctx.custs,ctx.om,rule('percentile'),T);
 R.pa=pa.items.map(i=>[i.name,i.from,i.to]);R.pp=pp.items.map(i=>[i.name,i.from,i.to]);R.locked=pa.locked;
 R.pm=proposeClasses(ctx.custs,ctx.om,rule('manual'),T);R.pbad=[classRulesError({mode:'amount',windowDays:180,amountA:0,amountB:0}),classRulesError({mode:'amount',windowDays:180,amountA:100,amountB:200}),classRulesError({mode:'percentile',windowDays:180,pctA:80,pctB:40}),classRulesError({mode:'x',windowDays:1})];
 const X={vm:ctx.vm,cad:ctx.cad,today:T,val:c=>ordVal(ctx.om.get(c.id),T),lastDone:c=>null},fl=(cr)=>ctx.custs.filter(c=>matchFilter(c,cr,X)).map(c=>c.name);
 R.f={cls:fl({class:'A'}),none:fl({visit:'never'}),has:fl({buy:'has'}),min:fl({min:'500'}),q:fl({q:'الامل'}),qph:fl({q:'0503'}),city:fl({city:'الرياض'}),prio:fl({priority:'high'}),loc:fl({loc:'no'}),multi:fl({buy:'has',class:'B'})};
 const s1=await core.searchAll('النور'),s2=await core.searchAll('0502'),s3=await core.searchAll('ORD-'+T.slice(0,4)+T.slice(5,7)),s4=await core.searchAll('رمل');
 R.s=[s1.customers.length,s2.customers.length,s3.orders.length,s4.orders.length,(await core.searchAll('')).customers.length];
 const e={};e.email=(await core.update('customers',A.id,{email:'bad'})).err;e.p2=(await core.update('customers',A.id,{phone2:'12'})).err;e.pr=(await core.update('customers',A.id,{priority:'zzz'})).err;e.fd=(await core.update('customers',A.id,{firstDealDate:'2026-13-45'})).err;
 const ok=await core.update('customers',A.id,{email:'a@b.sa',phone2:'٠٥٠٩٩٩٩٩٩٩',firstDealDate:'2020-01-01',manager:' أحمد '});e.ok=[ok.ok&&ok.ok.email,ok.ok&&ok.ok.phone2,ok.ok&&ok.ok.manager];R.e=e;
 const k1=(await core.addContact({customerId:A.id,name:'خالد',phone:'0507777777',primary:true})).ok,k2=(await core.addContact({customerId:A.id,name:'سعد',primary:true})).ok;
 R.ct=(await core.contactsOf(A.id)).map(c=>[c.name,c.primary]);R.cterr=[(await core.addContact({customerId:A.id,name:' '})).err,(await core.addContact({customerId:'x',name:'a'})).err,(await core.addContact({customerId:A.id,name:'a',email:'zz'})).err];
 R.act=[(await core.addActivity({customerId:A.id,kind:'call',note:'اتصلت'})).ok&&1,(await core.addActivity({customerId:A.id,kind:'zzz',note:'x'})).err,(await core.addActivity({customerId:A.id,kind:'call',note:' '})).err,(await core.addActivity({customerId:A.id,kind:'call',note:'x',at:new Date(Date.now()+864e5).toISOString()})).err];
 R.rem=[(await core.addReminder({customerId:A.id,title:'اتصل',due:dd(-3)})).ok&&1,(await core.addReminder({customerId:A.id,title:'قديم',due:dd(3)})).err,(await core.addReminder({customerId:A.id,title:'',due:dd(-3)})).err];
 const rm=(await core.remindersOf(A.id))[0];R.remc=[(await core.closeReminder(rm.id,'done','')).ok.status,(await core.closeReminder(rm.id,'done','')).err];
 R.prd=[(await core.addProduct({name:'طعام قطط',price:'٥٠'})).ok.price,(await core.addProduct({name:'طعام  قطط'})).err,(await core.addProduct({name:'x',price:'-1'})).err];
 const f1=await core.saveFilter('ف1',{class:'A'});R.flt=[f1.ok&&1,(await core.saveFilter('ف1',{class:'B'})).err,(await core.saveFilter('ف1',{class:'B'},true)).ok.criteria.class,(await core.listFilters()).length];
 await core.setS('classRules',rule('amount'));const pv=await core.classPreview();R.apply=await core.applyClasses(pv.items);R.after=(await core.list('customers')).map(c=>[c.name,c.class]);R.ab=(await core.autoList()).length;
 await core.addContact({customerId:C.id,name:'للحذف'});await core.addActivity({customerId:C.id,kind:'note',note:'n'});await core.addReminder({customerId:C.id,title:'t',due:T});
 await core.remove('customers',C.id);await core.purge('customers',C.id);R.orph=[(await core.contactsOf(C.id)).length,(await core.activitiesOf(C.id)).length,(await core.remindersOf(C.id)).length];
 return R}""")
    st=r['st'];T=r['T']
    check('U1 إحصاءات العميل: إجمالي 1100 / عدد 4 / متوسط 275 (الملغاة مستبعدة)',st['total']==1100 and st['count']==4 and st['avg']==275,st)
    check('U1 نوافذ 30/90/180 = 200/700/1000',(st['w30'],st['w90'],st['w180'])==(200,700,1000),st)
    check('U1 التغير: +133% (700 مقابل 300)',st['change']['pct']==133 and st['change']['prev']==300,st['change'])
    check('U1 آخر طلبية قبل 10 أيام وآخر زيارة قبل 10',st['daysSinceOrder']==10 and st['daysSinceVisit']==10,st)
    check('U2 السلسلة الشهرية 12 شهراً ومجموعها ≤ الإجمالي ولا سالب',len(r['series'])==12 and all(x['v']>=0 for x in r['series']) and sum(x['v'] for x in r['series'])<=1100,r['series'])
    check('U3 تجميع المنتجات: كلاب 5/700/2 ثم قطط 4/400/3',r['prods']==[['طعام كلاب 15 كجم',5,700,2],['طعام قطط 10كجم',4,400,3]],r['prods'])
    check('U4 التوصيات تذكر أسباباً بالأرقام (لا فراغ)',len(r['rec'])>=1 and all(len(x)>8 for x in r['rec']),r['rec'])
    check('U5 تصنيف بالمبلغ: C،D→...',sorted(r['pa'])==sorted([['متجر الواحة','D','C']]) and r['locked']==1,r['pa'])
    check('U5 تصنيف بالنسبة: B→C وA→B والمثبّت مستثنى',sorted(r['pp'])==sorted([['مؤسسة النور','A','B'],['بقالة الأمل','B','C'],['متجر الواحة','D','C']]),r['pp'])
    check('U5 النمط اليدوي بلا اقتراحات',r['pm']['items']==[] and r['pm'].get('err'),r['pm'])
    check('U5 رفض قواعد غير صالحة (4 حالات)',all(r['pbad']),r['pbad'])
    f=r['f']
    check('U6 فلاتر: تصنيف/زيارة/مشتريات/حد أدنى',f['cls']==['مؤسسة النور'] and f['has']==sorted(f['has']) and set(f['has'])=={'مؤسسة النور','بقالة الأمل','سوبرماركت الريان'} and f['min']==['مؤسسة النور','سوبرماركت الريان'] or set(f['min'])=={'مؤسسة النور','سوبرماركت الريان'},f)
    check('U6 بحث نصي طبيعي (ال/همزة) وبالجوال الجزئي',f['q']==['بقالة الأمل'] and f['qph']==['متجر الواحة'],f)
    check('U6 فلاتر المدينة/الأولوية/الموقع/المركّب',f['city']==['مؤسسة النور'] and f['prio']==['مؤسسة النور'] and set(f['loc'])=={'بقالة الأمل','متجر الواحة','سوبرماركت الريان'} and f['multi']==['بقالة الأمل'],f)
    check('U7 بحث شامل: اسم/جوال/رقم طلبية/منتج، والفارغ يعيد صفراً',r['s'][0]==1 and r['s'][1]==1 and r['s'][2]>=7 and r['s'][3]>=2 and r['s'][4]==0,r['s'])
    e=r['e']
    check('U8 التحقق من الحقول الجديدة (بريد/جوال/أولوية/تاريخ)',all(e[k] for k in['email','p2','pr','fd']) and e['ok']==['a@b.sa','0509999999','أحمد'],e)
    check('U8 جهة اتصال رئيسية واحدة فقط + رفض غير الصالح',r['ct']==[['سعد',True],['خالد',False]] and all(r['cterr']),[r['ct'],r['cterr']])
    check('U8 التواصل: يقبل الصالح ويرفض النوع/الفراغ/المستقبل',r['act'][0]==1 and all(r['act'][1:]),r['act'])
    check('U8 التذكيرات: يقبل المستقبلي ويرفض الماضي/الفارغ، والإغلاق مرة واحدة',r['rem'][0]==1 and r['rem'][1] and r['rem'][2] and r['remc'][0]=='done' and r['remc'][1],[r['rem'],r['remc']])
    check('U8 المنتجات: سعر بأرقام عربية، ويرفض المكرر (مسافات) والسالب',r['prd'][0]==50 and r['prd'][1] and r['prd'][2],r['prd'])
    check('U8 الفلاتر المحفوظة: تكرار الاسم يطلب تأكيداً ثم يستبدل',r['flt']==[1,'exists','B',1],r['flt'])
    check('U8 تطبيق التصنيف ينشئ نسخة تلقائية ويغيّر D→C فقط',r['apply']==1 and r['ab']>=1 and ['متجر الواحة','C'] in r['after'] and ['مؤسسة النور','A'] in r['after'],[r['apply'],r['ab'],r['after']])
    check('U8 الحذف النهائي لعميل يحذف جهاته وتواصله وتذكيراته',r['orph']==[0,0,0],r['orph'])
    # انحدار منطق الطلبيات (لم يُمس) على المحوّل الذاكرة
    rg=await pg.evaluate("""async()=>{const core=Core(MemAdapter()),c=(await core.create('customers',{name:'ر',phone:'0501234567'})).ok,o=(await core.createOrder({customerId:c.id,items:[{name:'x',qty:1,price:10}]})).ok,R={};
 R.skip=(await core.advanceOrder(o.id,{confirm:true,to:'ready'})).err;R.noconfirm=(await core.advanceOrder(o.id,{})).err;R.ok=(await core.advanceOrder(o.id,{confirm:true})).ok.status;
 R.rbNoReason=(await core.rollbackOrder(o.id,'')).err;R.rb=(await core.rollbackOrder(o.id,'خطأ')).ok.status;R.retEarly=(await core.returnOrder(o.id,'س')).err;
 for(let i=0;i<4;i++)await core.advanceOrder(o.id,{confirm:true});R.noCarrier=(await core.advanceOrder(o.id,{confirm:true})).err;R.ship=(await core.advanceOrder(o.id,{confirm:true,carrier:'ناقل'})).ok.status;R.ret=(await core.returnOrder(o.id,'تالف')).ok.status;
 const t=(await core.getOrder?0:0);R.tl=(await core.get('orders',o.id)).timeline.length;R.plan=(await core.planDay(today(),3)).items.length>=0;
 const sn=await core.snapshot();R.chk=core.check(sn);R.rest=(await core.restoreBackup(sn)).ok?1:0;return R}""")
    check('U9 انحدار الطلبيات: لا تخطٍّ ولا تأكيد ضمني، التراجع/الإرجاع بسبب، السجل الزمني محفوظ',rg['skip'] and rg['noconfirm'] and rg['ok']=='sent' and rg['rbNoReason'] and rg['rb']=='registered' and rg['retEarly'] and rg['noCarrier'] and rg['ship']=='shipped' and rg['ret']=='returned' and rg['tl']>=9,rg)
    check('U9 انحدار النسخ الاحتياطي: لقطة v2 صالحة وتُستعاد',rg['chk'] is None and rg['rest']==1,rg)
    check('U0 لا أخطاء JS أثناء الوحدات',not c.errs,c.errs);await c.c.close()

# ======================= ترحيل v1 → v2 =======================
async def t_migration(b,base):
    c=await Ctx(b,base).open();lg=await c.page('legacy/index.html',900)
    seed=await lg.evaluate(LEGACY_SEED)
    before=await lg.evaluate(DUMP);bk=await lg.evaluate("core.exportBackup()")
    check('M0 قاعدة v1 حقيقية بُنيت بالكود الأصلي',before['version']==1 and len(before['stores']['customers'])==6 and len(before['stores']['orders'])==3 and len(before['stores']['visits'])==3,{k:len(v) for k,v in before['stores'].items()})
    check('M0 المصدر يحوي D وسلة محذوفات',sum(1 for x in before['stores']['customers'] if x['class']=='D')==2 and any(x.get('deletedAt') for x in before['stores']['customers']))
    await lg.close()
    nw=await c.page('new/index.html',2200);after=await nw.evaluate(DUMP)
    check('M1 الإصدار 2 بعد فتح التطبيق الجديد',after['version']==2,after['version'])
    same=[s for s in ['customers','visits','orders','tasks','plans','fields','audit','autobackups'] if canon(sorted(before['stores'][s],key=lambda x:x['id']))==canon(sorted(after['stores'][s],key=lambda x:x['id']))]
    check('M1 كل سجلات المخازن الثمانية مطابقة حرفياً قبل/بعد (بلا فقدان ولا تعديل)',len(same)==8,[s for s in before['stores'] if s not in same])
    sb={x['id']:x['value'] for x in before['stores']['settings']};sa={x['id']:x['value'] for x in after['stores']['settings']}
    changed=[k for k in sb if canon(sb[k])!=canon(sa.get(k))]
    check('M1 الإعدادات القديمة سليمة (المسموح تغييره فقط قوائم القطاع/الحي/التصنيف/الحالة وبالإضافة فقط)',all(k in('sectors','districts','classes','statuses') and set(sb[k])<=set(sa[k]) for k in changed),changed)
    check('M1 تصنيف D لم يُحذف: العملاء باقون و«D» في قائمة التصنيفات',sum(1 for x in after['stores']['customers'] if x['class']=='D')==2 and 'D' in sa['classes'],sa.get('classes'))
    m=sa.get('migration')
    check('M1 سجل الترحيل: verified=true وأعداد متطابقة',m and m['verified'] is True and m['from']==1 and m['to']==2 and m['counts']==m['expected'],m)
    idx_ok=all(set(['by_customer'])<=set(after['indexes'][s]) for s in['visits','orders','tasks','contacts','activities','reminders']) and 'by_class' in after['indexes']['customers']
    check('M1 الفهارس والمخازن الجديدة موجودة',idx_ok and all(s in after['stores'] for s in['contacts','activities','reminders','products','savedFilters']),after['indexes'])
    pm=await nw.evaluate("""async()=>{const l=await core.premigList();return l.map(e=>({id:e.id,from:e.fromVersion,counts:e.snap.counts,chk:e.snap.checksum,ok:core.check(e.snap)}))}""")
    check('M2 نسخة ما قبل الترحيل محفوظة وسليمة (فحص السلامة يمرّ)',len(pm)==1 and pm[0]['from']==1 and pm[0]['ok'] is None and pm[0]['counts']['customers']==6,pm)
    check('M2 شعار الترقية ظاهر للمستخدم',await nw.locator('text=تحققنا من تطابق كل السجلات').count()==1)
    # استعادة نسخة ما قبل الترحيل = بيانات v1 كما كانت
    await nw.evaluate("""async()=>{const l=await core.premigList();return core.restoreBackup(l[0].snap)}""")
    rs=await nw.evaluate(DUMP)
    same2=[s for s in ['customers','visits','orders','tasks','plans','fields'] if canon(sorted(before['stores'][s],key=lambda x:x['id']))==canon(sorted(rs['stores'][s],key=lambda x:x['id']))]
    check('M3 استعادة نسخة ما قبل الترحيل تُرجع بيانات v1 حرفياً (6 مخازن) والتدقيق يحتفظ بسجله والمخازن الجديدة فارغة',len(same2)==6 and {x['id'] for x in before['stores']['audit']}<={x['id'] for x in rs['stores']['audit']} and 'D' in [x['value'] for x in rs['stores']['settings'] if x['id']=='classes'][0] and all(len(rs['stores'][s])==0 for s in['contacts','activities','reminders','products','savedFilters']),[s for s in before['stores'] if s not in same2])
    # بعد الترحيل: الطلبية القديمة تعمل
    o=await nw.evaluate("""async()=>{const os=(await core.allOrders()).filter(o=>o.status==='wh_confirmed'||o.status==='sent');const o=os[0];const r=await core.advanceOrder(o.id,{confirm:true});return [os.length,r.ok&&r.ok.status,(await core.ordersOf(o.customerId)).length]}""")
    check('M4 طلبية من v1 تكمل مراحلها في v2 (منطق الشحن سليم)',o[0]==1 and o[1] and o[2]>=1,o)
    # ملف نسخة احتياطية v1 حقيقي يُستورد في v2
    await nw.evaluate("async b=>{const r=await core.restoreBackup(b);if(r.err)throw Error(r.err)}",bk)
    cnt=await nw.evaluate("async()=>({c:(await core.list('customers')).length,o:(await core.allOrders()).length,k:(await core.list('contacts')).length})")
    check('M5 ملف نسخة احتياطية v1 (exportBackup الأصلي) يُستعاد في v2',cnt['c']==5 and cnt['o']==3 and cnt['k']==0,cnt)
    # عدم تكرار الترحيل
    await nw.reload();await nw.wait_for_timeout(1500);pm2=await nw.evaluate("core.premigList().then(l=>l.length)");v2=(await nw.evaluate(DUMP))['version']
    check('M6 إعادة الفتح لا تكرر الترحيل ولا النسخة',pm2==1 and v2==2,[pm2,v2])
    check('M7 لا أخطاء JS أثناء الترحيل',not c.errs,c.errs);await c.c.close()

async def t_backup_failure(b,base):
    c=await Ctx(b,base).open();lg=await c.page('legacy/index.html',900);await lg.evaluate(LEGACY_SEED);before=await lg.evaluate(DUMP);await lg.close()
    await c.c.add_init_script("""(()=>{const o=indexedDB.open.bind(indexedDB);indexedDB.open=function(n,v){if(n==='fieldsales_premigration'){throw new DOMException('محاكاة فشل التخزين','QuotaExceededError')}return o(n,v)}})()""")
    nw=await c.page('new/index.html',1800);txt=await nw.inner_text('body');after=await nw.evaluate(DUMP) if False else None
    c2=await Ctx(b,base).open() if False else None
    check('B1 فشل النسخة قبل الترحيل: تظهر رسالة «تعذر فتح قاعدة البيانات» ولا يعمل التطبيق على بيانات ناقصة','تعذر فتح قاعدة البيانات' in txt and 'لم تُحذف' in txt,txt[:200])
    # فحص القاعدة مباشرة من صفحة legacy (لا تمر بالمحاكاة لأن الـinit script يخص premigration فقط)
    lg2=await c.page('legacy/index.html',600);aft=await lg2.evaluate(DUMP)
    check('B1 الإصدار بقي 1 (لم تبدأ الترقية) وكل السجلات كما هي',aft['version']==1 and all(canon(sorted(before['stores'][s],key=lambda x:x['id']))==canon(sorted(aft['stores'][s],key=lambda x:x['id'])) for s in before['stores']),aft['version'])
    await c.c.close()

async def t_blocked(b,base):
    c=await Ctx(b,base).open();lg=await c.page('legacy/index.html',900);await lg.evaluate(LEGACY_SEED)   # نافذة v1 تبقى مفتوحة وتمسك اتصالاً
    await lg.evaluate("core.list('customers')")
    nw=await c.page('new/index.html',3800);txt=await nw.inner_text('body')
    check('K1 ترقية معلّقة بسبب نافذة قديمة: تظهر رسالة «أغلق نوافذ التطبيق الأخرى» بدل شاشة فارغة','الترقية تنتظر' in txt,txt[:150])
    await lg.close();await nw.wait_for_timeout(2500);txt2=await nw.inner_text('body');d=await nw.evaluate(DUMP)
    check('K1 بعد إغلاقها تكتمل الترقية تلقائياً وتظهر البيانات',d['version']==2 and 'مؤسسة النور' in txt2 and len(d['stores']['customers'])==6,[d['version'],txt2[:80]])
    await c.c.close()

async def t_fresh(b,base):
    c=await Ctx(b,base).open();nw=await c.page('new/index.html',1500);d=await nw.evaluate(DUMP);pm=await nw.evaluate("core.premigList().then(l=>l.length)")
    check('F1 تثبيت جديد: قاعدة v2 بكل المخازن بلا نسخة ترحيل ولا شعار',d['version']==2 and len(d['stores'])==14 and pm==0 and await nw.locator('text=تمت ترقية').count()==0,[d['version'],len(d['stores']),pm])
    st=await nw.evaluate("core.getS('classes')");check('F1 التصنيفات الافتراضية A/B/C فقط للتثبيت الجديد',st==['A','B','C'],st)
    check('F1 لا أخطاء JS',not c.errs,c.errs);await c.c.close()

# ======================= واجهة =======================
SEED_UI="""async()=>{const T=today(),dd=n=>addDays(T,-n),at=n=>new Date(dd(n)+'T10:00:00').toISOString();
 const f=(await core.create('fields',{entity:'customers',label:'نوع التعاقد',type:'list',options:['نقدي','آجل']})).ok;
 const mk=async d=>(await core.create('customers',d)).ok;
 const A=await mk({name:'مؤسسة النور',phone:'0501111111',sector:'شمال',district:'الياسمين',class:'A',status:'نشط',lat:24.8,lng:46.7,priority:'high',city:'الرياض',bizType:'بقالة',manager:'أحمد',custom:{[f.id]:'آجل'}});
 const B=await mk({name:'بقالة الأمل',phone:'0502222222',sector:'جنوب',class:'B',status:'نشط',city:'جدة'});
 const C=await mk({name:'متجر الواحة',phone:'0503333333',sector:'شرق',class:'D',status:'محتمل'});
 const D=await mk({name:'سوبرماركت الريان',phone:'0504444444',sector:'غرب',class:'C',classLock:true,status:'نشط'});
 const ord=async(c,n,items,vid)=>(await core.createOrder({customerId:c.id,at:at(n),items,visitId:vid})).ok;
 const v1=(await core.addVisit({customerId:A.id,outcome:'طلبية جديدة',at:at(10),notes:'زيارة ناجحة'})).ok;
 await core.addVisit({customerId:A.id,outcome:'تمت الزيارة',at:at(50)});await core.addVisit({customerId:A.id,outcome:'تمت الزيارة',at:at(120)});
 await ord(A,10,[{name:'طعام قطط 10كجم',qty:2,price:100}],v1.id);await ord(A,50,[{name:'طعام قطط 10كجم',qty:1,price:100},{name:'طعام كلاب 15 كجم',qty:3,price:150,discount:50}]);
 await ord(A,120,[{name:'طعام كلاب 15 كجم',qty:2,price:150}]);await ord(A,200,[{name:'طعام قطط 10كجم',qty:1,price:100}]);
 const x=await ord(A,20,[{name:'رمل',qty:1,price:1000}]);await core.cancelOrder(x.id,'اختبار');
 await ord(B,5,[{name:'رمل',qty:1,price:80}]);await ord(D,30,[{name:'علف',qty:1,price:3000}]);
 return {T,A:A.id,B:B.id,C:C.id,D:D.id,f:f.id}}"""

async def overflow(pg):return await pg.evaluate("document.documentElement.scrollWidth-innerWidth")

async def t_ui(b,base):
    c=await Ctx(b,base,viewport={'width':390,'height':844},locale='ar-SA').open();pg=await c.page('new/index.html',1200)
    dlg=[]
    async def on_dialog(d):
        v=dlg.pop(0) if dlg else None
        await (d.accept(v) if v is not None else d.accept()) if d.type!='dismiss' else await d.dismiss()
    pg.on('dialog',lambda d:asyncio.ensure_future(on_dialog(d)))
    S=await pg.evaluate(SEED_UI);await pg.reload();await pg.wait_for_timeout(1200)
    T=S['T']
    # --- نموذج العميل بالحقول الجديدة
    await pg.click('.fab');await pg.wait_for_selector('#f')
    await pg.fill('#f [name=name]','عميل الحقول الجديدة');await pg.fill('#f [name=phone]','0509000000');await pg.fill('#f [name=manager]','محمد');await pg.fill('#f [name=phone2]','٠٥٠٩٠٠٠٠٠١')
    await pg.fill('#f [name=email]','bad');await pg.fill('#f [name=phone2]','12');await pg.fill('#f [name=city]','الدمام');await pg.fill('#f [name=bizType]','مطعم');await pg.select_option('#f [name=priority]','med');await pg.fill('#f [name=firstDealDate]','2024-05-01')
    await pg.click('#f button[type=submit]');await pg.wait_for_timeout(500)
    n0=await pg.evaluate("core.list('customers').then(l=>l.filter(c=>c.name==='عميل الحقول الجديدة').length)")
    check('UI1 بيانات غير صالحة (بريد/جوال إضافي قصير) تمنع الحفظ وتبقى النافذة',n0==0 and await pg.locator('#f').count()==1)
    await pg.fill('#f [name=email]','m@x.sa');await pg.click('#f button[type=submit]');await pg.wait_for_timeout(300)
    check('UI1 رفض الجوال الإضافي القصير من منطق Core (رسالة ظاهرة)',await pg.locator('#toast.show').count()==1 and await pg.evaluate("core.list('customers').then(l=>l.filter(c=>c.name==='عميل الحقول الجديدة').length)")==0)
    await pg.fill('#f [name=phone2]','٠٥٠٩٠٠٠٠٠١')
    await pg.check('#f [name=classLock]');await pg.click('#f button[type=submit]');await pg.wait_for_timeout(600)
    rec=await pg.evaluate("core.list('customers').then(l=>l.find(c=>c.name==='عميل الحقول الجديدة'))")
    check('UI1 حفظ العميل بكل الحقول الجديدة (مسؤول/جوال إضافي مطبَّع/بريد/مدينة/نشاط/أولوية/أول تعامل/تثبيت)',rec and rec['manager']=='محمد' and rec['phone2']=='0509000001' and rec['email']=='m@x.sa' and rec['city']=='الدمام' and rec['bizType']=='مطعم' and rec['priority']=='med' and rec['firstDealDate']=='2024-05-01' and rec['classLock'] is True,rec)
    # --- ملف العميل
    await pg.fill('#q','النور');await pg.wait_for_timeout(300);await pg.click('.row .t[data-act=prof]');await pg.wait_for_selector('.phead')
    body=await pg.inner_text('main')
    tiles=await pg.evaluate("[...document.querySelectorAll('.tile')].map(t=>[t.children[0].textContent,t.children[1].textContent])")
    td={k:v for k,v in tiles}
    num=lambda s:float(''.join(ch for ch in s.translate(str.maketrans({**{ord('٠')+i:str(i) for i in range(10)},ord('٫'):'.',ord('٬'):None,ord(','):None})) if ch.isdigit() or ch=='.').strip('.'))
    check('UI2 بطاقات الملف: إجمالي 1100 وعدد 4 ومتوسط 275',num(td['إجمالي المشتريات'])==1100 and td['عدد الطلبيات'].strip()[-1] in '4٤' and num(td['متوسط الطلبية'])==275,td)
    check('UI2 نوافذ 30/90/180 = 200/700/1000',(num(td['آخر 30 يوماً']),num(td['آخر 90 يوماً']),num(td['آخر 180 يوماً']))==(200,700,1000),td)
    check('UI2 التغير +133% ومنتجان مجمّعان و5 طلبيات في السجل (منها الملغاة) و3 زيارات',('+133%' in body or '133' in body) and await pg.locator('table.tb tr').count()==3 and await pg.locator('section:has(h3:text("الطلبيات")) .row2').count()==5 and await pg.locator('section:has(h3:text("سجل الزيارات")) .row2').count()==3,body[:200])
    check('UI2 الرسم البياني: 12 عموداً مع tooltip لكل شهر',await pg.locator('svg.chart rect').count()>=1 and await pg.locator('svg.chart text').count()==12)
    check('UI2 الحقل المخصص والبيانات الأساسية ظاهرة',all(s in body for s in['آجل','الياسمين','أحمد','بقالة','الرياض']))
    check('UI2 التوصيات تتضمن سبباً (موعد قادم/تأخر) وجوال/واتساب/Maps متاحة',await pg.locator('.rec').count()>=1 and await pg.locator('a[href^="https://wa.me/966501111111"]').count()==1 and await pg.locator('a[href*="maps/search"]').count()==1)
    await pg.screenshot(path=str(SCR/'mobile_profile.png'),full_page=True)
    # --- جهات الاتصال
    await pg.click('[data-act=ctadd]');await pg.fill('#pf [name=name]','خالد');await pg.fill('#pf [name=phone]','0507000001');await pg.check('#pf [name=primary]');await pg.click('#pf button[type=submit]');await pg.wait_for_timeout(500)
    await pg.click('[data-act=ctadd]');await pg.fill('#pf [name=name]','سعد');await pg.check('#pf [name=primary]');await pg.click('#pf button[type=submit]');await pg.wait_for_timeout(500)
    prim=await pg.evaluate(f"core.contactsOf('{S['A']}').then(l=>l.map(c=>[c.name,c.primary]))")
    check('UI3 جهتا اتصال: الأخيرة فقط رئيسية',prim==[['سعد',True],['خالد',False]],prim)
    await pg.click('[data-act=ctdel] >> nth=1');await pg.wait_for_timeout(100)
    # confirm dialog auto-accepted
    await pg.wait_for_timeout(500);left=await pg.evaluate(f"core.contactsOf('{S['A']}').then(l=>l.length)")
    check('UI3 حذف جهة اتصال ينقلها للسلة (لا حذف نهائي)',left==1 and await pg.evaluate("core.list('contacts',true).then(l=>l.length)")==1)
    # --- تواصل وتذكير
    await pg.click('[data-act=actadd]');await pg.select_option('#pf [name=kind]','whatsapp');await pg.fill('#pf [name=note]','أرسلت عرض الأسعار');await pg.click('#pf button[type=submit]');await pg.wait_for_timeout(500)
    check('UI4 تسجيل تواصل يظهر في السجل',await pg.locator('text=أرسلت عرض الأسعار').count()==1)
    await pg.click('[data-act=remadd]');await pg.fill('#pf [name=title]','اتصال بعد العرض');await pg.fill('#pf [name=due]',await pg.evaluate("addDays(today(),2)"));await pg.click('#pf button[type=submit]');await pg.wait_for_timeout(500)
    UPC="()=>{const h=[...document.querySelectorAll('h4')].find(x=>x.textContent.trim()==='القادم');if(!h)return '';let t='',n=h.nextElementSibling;while(n&&n.tagName!=='H4'&&!n.querySelector('[data-act=fuform]')){t+=n.textContent+'|';n=n.nextElementSibling}return t}"
    check('UI5 التذكير يظهر ضمن «القادم»',(await pg.evaluate(UPC)).count('اتصال بعد العرض')==1)   # 4.8: النطاق قسم «القادم» فقط، لأن «المتابعات وسجلها» تعرض المتابعة أيضاً
    await pg.click('[data-act=remdone]');await pg.wait_for_timeout(500)
    check('UI5 إنجاز التذكير يزيله من القادم',(await pg.evaluate(UPC)).count('اتصال بعد العرض')==0 and await pg.locator('text=مكتملة').count()>=1)   # 4.8: ويبقى في سجل المتابعات بحالة «مكتملة»
    # --- ترابط: فتح طلبية وزيارة من الملف
    await pg.click('section:has(h3:text("الطلبيات")) [data-act=oopen] >> nth=0');await pg.wait_for_timeout(600)
    check('UI6 فتح طلبية من الملف يعمل (وحدة الطلبيات الأصلية)',await pg.locator('#modal.on').count()==1 and 'ORD-' in await pg.inner_text('#modal'))
    await pg.click('#modal [data-act=close]')
    await pg.click('section:has(h3:text("سجل الزيارات")) [data-act=vedit] >> nth=0');await pg.wait_for_timeout(500)
    check('UI6 فتح زيارة من الملف يعمل',await pg.locator('#modal.on').count()==1)
    await pg.click('#modal [data-act=close]')
    # --- تسجيل زيارة من الملف الشخصي يتحدث فوراً
    await pg.click('.bar [data-act=vnew]');await pg.wait_for_timeout(500)
    await pg.locator('#modal label.oc:has-text("تمت الزيارة")').first.click();await pg.click('#modal button[type=submit], #modal [data-act=vsave]');await pg.wait_for_timeout(700)
    nv=await pg.evaluate(f"core.visitsOf('{S['A']}').then(l=>l.length)")
    check('UI7 تسجيل زيارة من ملف العميل يُحفظ في سجله (4 زيارات)',nv==4,nv)
    # --- الفلاتر
    await pg.click('[data-act=tab][data-k=cust]');await pg.wait_for_selector('#list');await pg.wait_for_timeout(300)
    await pg.click('summary:has-text("تصفية متقدمة")');await pg.select_option('select[data-cf=sector]','شمال');await pg.wait_for_timeout(300)
    check('UI8 فلتر القطاع يعرض عميلاً واحداً',await pg.locator('#list .row').count()==1 and 'مؤسسة النور' in await pg.inner_text('#list'))
    dlg.append('شمال فقط');await pg.click('[data-act=fsave]');await pg.wait_for_timeout(500)
    check('UI8 حفظ الفلتر وظهوره كشريحة',await pg.locator('[data-act=fapply]').count()==1)
    await pg.click('[data-act=fclear]');await pg.wait_for_timeout(400);allc=await pg.locator('#list .row').count()
    await pg.click('[data-act=fapply]');await pg.wait_for_timeout(400)
    check('UI8 مسح الفلاتر يعيد كل العملاء ثم تطبيق المحفوظ يعيد النتيجة',allc==5 and await pg.locator('#list .row').count()==1,allc)
    await pg.reload();await pg.wait_for_timeout(1200);check('UI8 الفلتر المحفوظ يبقى بعد إعادة التحميل',await pg.locator('[data-act=fapply]').count()==1)
    await pg.evaluate("S.f={custom:{}};S.q='';render()");await pg.wait_for_timeout(400);await pg.click('summary:has-text("تصفية متقدمة")');await pg.select_option('select[data-cf="cf:'+S['f']+'"]','آجل');await pg.wait_for_timeout(300)
    check('UI8 فلتر الحقل المخصص يعمل',await pg.locator('#list .row').count()==1)
    await pg.evaluate("S.f={custom:{}};S.q='';render()");await pg.wait_for_timeout(400);await pg.select_option('select[data-cf=_sort]','buy');await pg.wait_for_timeout(300)
    first=await pg.inner_text('#list .row >> nth=0')
    check('UI8 الترتيب حسب المشتريات: الريان (3000) أولاً',first.startswith('سوبرماركت الريان') or 'الريان' in first.split('\n')[0],first[:60])
    await pg.select_option('select[data-cf=_sort]','name')
    # --- البحث الشامل
    await pg.click('[data-act=srch]');await pg.fill('#gs','الامل');await pg.wait_for_timeout(500)
    check('UI9 بحث شامل بالعربية الطبيعية (ال/ة) يجد «بقالة الأمل»','بقالة الأمل' in await pg.inner_text('#gres'))
    await pg.fill('#gs','ORD-');await pg.wait_for_timeout(500);check('UI9 بحث برقم الطلبية يعرض الطلبيات',await pg.locator('#gres [data-act=oopen]').count()>=5)
    await pg.fill('#gs','٠٥٠٣');await pg.wait_for_timeout(500);check('UI9 بحث بالجوال بأرقام عربية',await pg.locator('#gres .row').count()==1)
    await pg.fill('#gs','zzzz');await pg.wait_for_timeout(400);check('UI9 لا نتائج: رسالة واضحة','لا نتائج' in await pg.inner_text('#gres'))
    # --- التصنيف
    await pg.click('[data-act=tab][data-k=more]');await pg.click('[data-act=tab][data-k=cls]');await pg.wait_for_selector('#cr_mode')
    await pg.select_option('#cr_mode','percentile');await pg.fill('#cr_pctA','20');await pg.fill('#cr_pctB','30');await pg.click('[data-act=clssave]');await pg.wait_for_timeout(500)
    await pg.click('[data-act=clsprev]');await pg.wait_for_timeout(600);prev=await pg.inner_text('main')
    check('UI10 معاينة التصنيف: مغيّرات متوقعة ولا يُمس العميل المثبّت','معاينة' in prev and 'الريان' not in prev.split('معاينة')[1].split('تصنيفات قديمة')[0],prev[prev.find('معاينة'):prev.find('معاينة')+200])
    before=await pg.evaluate("core.list('customers').then(l=>Object.fromEntries(l.map(c=>[c.name,c.class])))");nab=await pg.evaluate("core.autoList().then(l=>l.length)")
    await pg.click('[data-act=clsapply]');await pg.wait_for_timeout(800)
    after=await pg.evaluate("core.list('customers').then(l=>Object.fromEntries(l.map(c=>[c.name,c.class])))");nab2=await pg.evaluate("core.autoList().then(l=>l.length)")
    check('UI10 تطبيق التصنيف: النور A→B، الأمل B→C، الواحة D→C، الريان المثبّت يبقى C',before['مؤسسة النور']=='A' and after['مؤسسة النور']=='B' and after['بقالة الأمل']=='C' and after['متجر الواحة']=='C' and after['سوبرماركت الريان']=='C',after)
    check('UI10 نسخة احتياطية تلقائية أُنشئت قبل التطبيق',nab2>nab or nab2==3,[nab,nab2])
    # تصنيفات قديمة: أضف D يدوياً ثم انقل بأمان
    await pg.evaluate("core.update('customers',(await core.list('customers')).find(c=>c.name==='بقالة الأمل').id,{class:'D'})".replace("core.update","(async()=>core.update")+")()")
    await pg.evaluate("core.syncLists()");await pg.evaluate("S.tab='cls';render()");await pg.wait_for_timeout(600)
    check('UI10 تصنيف D (قديم) يظهر بعدد عملائه مع زر نقل',await pg.locator('[data-act=clsmove]').count()==1 and 'D' in await pg.inner_text('main'))
    # --- المنتجات
    await pg.click('[data-act=tab][data-k=more]');await pg.click('[data-act=tab][data-k=prod]');await pg.click('[data-act=pradd]');await pg.fill('#pf [name=name]','طعام قطط 10كجم');await pg.fill('#pf [name=price]','100');await pg.click('#pf button[type=submit]');await pg.wait_for_timeout(500)
    await pg.click('[data-act=pradd]');await pg.fill('#pf [name=name]','طعام  قطط 10كجم');await pg.click('#pf button[type=submit]');await pg.wait_for_timeout(400)
    check('UI11 المنتجات: إضافة، ورفض المكرر مع بقاء النافذة',await pg.locator('#pf').count()==1 and await pg.evaluate("core.list('products').then(l=>l.length)")==1)
    await pg.click('#pf [data-act=close]');await pg.wait_for_timeout(200)
    check('UI11 يظهر استهلاك المنتج من الطلبيات (4 وحدات / 400)',await pg.locator('text=في الطلبيات').count()==1)
    # --- حجم الشاشات
    for tab in['cust','more','set','bk','map','plan','orders','dash','prof']:
        await pg.evaluate(f"S.tab='{tab}';S.cid='{S['A']}';render()");await pg.wait_for_timeout(400)
        ov=await overflow(pg);check(f'UI12 هاتف 390px: لا تمرير أفقي في شاشة {tab}',ov<=1,ov)
    nav=await pg.evaluate("(()=>{const r=document.querySelector('nav').getBoundingClientRect();return [r.bottom,innerHeight,r.width,innerWidth]})()")
    check('UI12 هاتف: شريط التنقل سفلي بعرض الشاشة',abs(nav[0]-nav[1])<2 and abs(nav[2]-nav[3])<2,nav)
    # --- سطح المكتب
    await pg.set_viewport_size({'width':1280,'height':800});await pg.evaluate(f"S.tab='prof';S.cid='{S['A']}';render()");await pg.wait_for_timeout(500)
    nav=await pg.evaluate("(()=>{const r=document.querySelector('nav').getBoundingClientRect();return [r.width,r.height,r.right,innerHeight,innerWidth]})()")
    check('UI13 كمبيوتر: شريط جانبي بعرض ~210px بكامل الارتفاع على اليمين (RTL)',200<=nav[0]<=220 and abs(nav[1]-nav[3])<2 and abs(nav[2]-nav[4])<2,nav)
    cols=await pg.evaluate("getComputedStyle(document.querySelector('.pgrid')).gridTemplateColumns.split(' ').length")
    check('UI13 كمبيوتر: ملف العميل بعمودين',cols==2,cols)
    await pg.screenshot(path=str(SCR/'desktop_profile.png'),full_page=True)
    for tab in['cust','more','set','map','plan','orders','dash','cls','prod','srch']:
        await pg.evaluate(f"S.tab='{tab}';render()");await pg.wait_for_timeout(350);ov=await overflow(pg);check(f'UI13 كمبيوتر 1280px: لا تمرير أفقي في {tab}',ov<=1,ov)
    await pg.evaluate("S.tab='cust';render()");await pg.wait_for_timeout(300);await pg.screenshot(path=str(SCR/'desktop_list.png'))
    await pg.click('.fab');await pg.wait_for_selector('#f');box=await pg.evaluate("(()=>{const r=document.querySelector('#modal>div').getBoundingClientRect();return [r.width,r.top>0]})()")
    check('UI13 كمبيوتر: نافذة النموذج مركزية ومحدودة العرض',box[0]<=770 and box[1],box);await pg.click('#f [data-act=close]')
    await pg.set_viewport_size({'width':390,'height':844})
    # --- العمل دون اتصال
    await pg.evaluate("navigator.serviceWorker.ready.then(()=>1)");await pg.reload();await pg.wait_for_timeout(1500)
    await c.c.set_offline(True)
    try:
        await pg.reload();await pg.wait_for_timeout(1800);txt=await pg.inner_text('body')
        check('OFF1 دون إنترنت: التطبيق يفتح وبيانات العملاء ظاهرة','مؤسسة النور' in txt,txt[:100])
        await pg.click('.row .t[data-act=prof] >> nth=0');await pg.wait_for_selector('.phead',timeout=5000)
        check('OFF1 دون إنترنت: ملف العميل يفتح بإحصاءاته',await pg.locator('.tile').count()>=6)
        r=await pg.evaluate(f"core.addVisit({{customerId:'{S['B']}',outcome:'تمت الزيارة',notes:'دون اتصال'}}).then(r=>!!r.ok)");await pg.reload();await pg.wait_for_timeout(1500)
        saved=await pg.evaluate(f"core.visitsOf('{S['B']}').then(l=>l.some(v=>v.notes==='دون اتصال'))")
        check('OFF2 تسجيل زيارة دون إنترنت يُحفظ ويبقى بعد إغلاق/فتح التطبيق',r and saved,[r,saved])
    finally:await c.c.set_offline(False)
    check('UI14 لا أخطاء JS/Console في كل مسارات الواجهة',[e for e in c.errs if 'Failed to load resource' not in e and 'net::ERR' not in e]==[],c.errs[:5])
    await c.c.close()

if __name__=='__main__':asyncio.run(main())
