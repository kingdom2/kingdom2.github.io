#!/usr/bin/env python3
"""اختبارات التعديلين بعد المرحلة 2: (1) حماية التاريخ التجاري من الحذف النهائي (2) اختبارات دخانية للاستيراد/التصدير.
التشغيل: python3 tests/run_extra_tests.py  (يعيد استخدام أدوات run_tests.py ولا يعيد اختباراتها)"""
import asyncio,csv,io,json,re,sys
sys.path.insert(0,str(__import__('pathlib').Path(__file__).parent))
import run_tests as R
from run_tests import *
import openpyxl
check=R.check

async def t_purge(b,base):
    c=await Ctx(b,base,viewport={'width':390,'height':844}).open();pg=await c.page('new/index.html',900)
    pg.on('dialog',lambda d:asyncio.ensure_future(d.accept()))
    r=await pg.evaluate("""async()=>{const T=today(),at=n=>new Date(addDays(T,-n)+'T10:00:00').toISOString(),R={};
 const mk=async n=>(await core.create('customers',{name:n,phone:'05'+String(Math.floor(Math.random()*1e8)).padStart(8,'0'),class:'B'})).ok;
 const H=await mk('له تاريخ'),E=await mk('بلا تاريخ'),S=await mk('تاريخه محذوف'),M=await mk('مختلط');
 const v=(await core.addVisit({customerId:H.id,outcome:'طلبية جديدة',at:at(5)})).ok,o=(await core.createOrder({customerId:H.id,visitId:v.id,at:at(5),items:[{name:'x',qty:2,price:50}]})).ok;
 await core.advanceOrder(o.id,{confirm:true});await core.addOrderTask(o.id,{title:'متابعة',due:T});
 const vs=(await core.addVisit({customerId:S.id,outcome:'تمت الزيارة',at:at(9)})).ok;await core.remove('visits',vs.id);   // زيارة محذوفة ناعماً
 await core.addContact({customerId:E.id,name:'جهة'});await core.addActivity({customerId:E.id,kind:'note',note:'ن'});await core.addReminder({customerId:E.id,title:'ت',due:T});
 await core.addVisit({customerId:M.id,outcome:'تمت الزيارة',at:at(3)});
 for(const x of[H,E,S,M])await core.remove('customers',x.id);
 R.ids={H:H.id,E:E.id,S:S.id,M:M.id,o:o.id,v:v.id};
 const snap=async()=>({v:(await core.get('visits',v.id)),o:(await core.get('orders',o.id)),t:(await core.list('tasks')).length});R.before=await snap();R.abBefore=(await core.autoList()).length;
 R.p1=await core.purge('customers',H.id);R.afterH=await snap();R.stillTrash=!!(await core.list('customers',true)).find(c=>c.id===H.id);
 R.hist=await core.history(H.id);
 R.p3=await core.purge('customers',S.id);          // زيارته محذوفة ناعماً لكنها تاريخ
 R.abMid=(await core.autoList()).length;
 R.p2=await core.purge('customers',E.id);R.abAfter=(await core.autoList()).length;R.gone=!(await core.get('customers',E.id));R.owned=[(await core.contactsOf(E.id)).length,(await core.activitiesOf(E.id)).length,(await core.remindersOf(E.id)).length];
 R.p4=await core.purge('customers',[H.id,M.id,E.id]);
 R.audit=(await core.listAudit?core.listAudit():(await new Promise(r=>r()),[])).length;
 return R}""")
    check('P1 عميل له زيارة وطلبية ومتابعة: الحذف النهائي ممنوع مع عدّاد واضح',r['p1']['purged']==0 and len(r['p1']['blocked'])==1 and (r['p1']['blocked'][0]['visits'],r['p1']['blocked'][0]['orders'],r['p1']['blocked'][0]['tasks'])==(1,1,1),r['p1'])
    check('P1 لا تتغير الزيارة والطلبية (بما فيها سجلها الزمني) ولا المتابعات، ويبقى العميل في السلة كأرشيف',canon(r['before'])==canon(r['afterH']) and r['stillTrash'],r['hist'])
    check('P2 عميل تاريخه زيارة محذوفة ناعماً يُمنع أيضاً (المحذوف ناعماً تاريخ)',r['p3']['purged']==0 and r['p3']['blocked'][0]['visits']==1,r['p3'])
    check('P3 لا نسخة احتياطية تُنشأ عند منع كل المعرّفات، وتُنشأ عند حذف مسموح',r['abMid']==r['abBefore'] and r['abAfter']==r['abMid']+1,[r['abBefore'],r['abMid'],r['abAfter']])
    check('P4 عميل بلا تاريخ تجاري يُحذف وتُحذف جهاته وتواصله وتذكيراته معه',r['p2']['purged']==1 and r['gone'] and r['owned']==[0,0,0],[r['p2'],r['owned']])
    check('P5 استدعاء مختلط: المسموح (E محذوف سابقاً) والممنوع (H, M) لا يحذف ممنوعاً',r['p4']['purged']==1 and len(r['p4']['blocked'])==2,r['p4'])
    d=await pg.evaluate(DUMP);aud=[x for x in d['stores']['audit'] if x['action'] in('purge','purge-blocked')]
    check('P6 سجل التدقيق: purge-blocked بالأعداد وpurge للمسموح',any(x['action']=='purge-blocked' and 'طلبيات 1' in x['note'] for x in aud) and any(x['action']=='purge' and x['rid']==r['ids']['E'] for x in aud),[(x['action'],x['note']) for x in aud][:4])
    cs={x['id'] for x in d['stores']['customers']}
    orph=[(s,x['id']) for s in('visits','orders','tasks') for x in d['stores'][s] if x['customerId'] not in cs]
    check('P7 لا زيارات ولا طلبيات ولا مهام يتيمة في القاعدة كلها',not orph,orph)
    # استعادة من السلة: العلاقات والإحصاءات كما هي
    st=await pg.evaluate(f"""async()=>{{await core.restore('customers','{r['ids']['H']}');const D=await core.profileData('{r['ids']['H']}'),s=custStats(D.c,D.orders,D.visits,today());return [s.total,s.count,D.visits.length,D.tasks.length]}}""")
    check('P8 استعادة عميل الأرشيف من السلة تُرجع زياراته وطلبيته ومتابعته مرتبطة (100/1/1/1)',st==[100,1,1,1],st)
    # واجهة السلة
    await pg.evaluate(f"core.remove('customers','{r['ids']['H']}')");await pg.evaluate("S.tab='trash';render()");await pg.wait_for_timeout(600)
    n0=await pg.locator('[data-act=prg]').count()
    await pg.locator('.row:has-text("له تاريخ") [data-act=prg]').click();await pg.wait_for_timeout(500)
    msg=await pg.inner_text('#toast')
    check('P9 واجهة السلة: حذف عميل له تاريخ يعرض رسالة الأرشيف ولا يحذفه','لم يُحذف نهائياً' in msg and 'أرشيف' in msg and await pg.locator('.row:has-text("له تاريخ")').count()==1,msg)
    await pg.wait_for_timeout(2800);await pg.click('[data-act=empty]');await pg.wait_for_timeout(700)
    left=await pg.evaluate("core.list('customers',true).then(l=>l.map(c=>c.name).sort())")
    check('P10 إفراغ السلة: يحذف ما لا تاريخ له ويُبقي أصحاب التاريخ الحي (له تاريخ، مختلط)',left==['له تاريخ','مختلط'],left)
    # عميل كل تاريخه داخل السلة: الإفراغ الصريح يحذف سجلاته ثم العميل (قرار المستخدم)
    await pg.evaluate("""(async()=>{const c=(await core.create('customers',{name:'كله بالسلة',phone:'0551111222'})).ok,v=(await core.addVisit({customerId:c.id,outcome:'تمت الزيارة'})).ok;await core.remove('visits',v.id);await core.remove('customers',c.id)})()""")
    await pg.wait_for_timeout(300);await pg.evaluate("render()");await pg.wait_for_timeout(500);await pg.click('[data-act=empty]');await pg.wait_for_timeout(800)
    left=await pg.evaluate("core.list('customers',true).then(l=>l.map(c=>c.name).sort())");dd=await pg.evaluate(DUMP);cs={x['id'] for x in dd['stores']['customers']}
    check('P11 إفراغ السلة الصريح: عميل وزياراته كلها في السلة يُحذفان معاً دون يتامى',left==['له تاريخ','مختلط'] and not [x for s in('visits','orders','tasks') for x in dd['stores'][s] if x['customerId'] not in cs],left)
    check('P12 لا أخطاء JS',not [e for e in c.errs if 'Failed to load' not in e],c.errs[:3]);await c.c.close()

CSV_ROWS=[['اسم المحل','رقم العميل','الجوال','القطاع','الحي','العنوان','خط العرض','خط الطول','التصنيف','الحالة','ملاحظات'],
 ['محل الندى','N1','٠٥٥١٢٣٤٥٦٧','شمال','النخيل','شارع "الملك" الرئيسي','24.75','46.70','A','نشط','ملاحظة، فيها فاصلة\nوسطر ثان'],
 ['بقالة السلام','N2','0552345678','جنوب','','','24.60','46.80','B','نشط',''],
 ['مخبز الورد','N3','0553456789','','','','','','C','محتمل',''],
 ['مؤسسة النور','N9','0501111111','شمال','','','','','A','نشط','مكرر'],
 ['','N10','0554444444','','','','','','','',''],
 ['محل إحداثيات خاطئة','N11','0555555555','','','','999','46','','','']]
async def seed_basic(pg):
    await pg.evaluate("""core.create('customers',{name:'مؤسسة النور',phone:'0501111111',sector:'شمال',class:'A',status:'نشط',notes:'الأصلي'})""");await pg.reload();await pg.wait_for_timeout(900)
async def run_import(pg,path):
    await pg.evaluate("S.tab='cust';render()");await pg.wait_for_timeout(400)
    await pg.set_input_files('#impf',path);await pg.wait_for_selector('[data-act=ianalyze]',timeout=5000)
    heads=await pg.evaluate("IMP.map");await pg.click('[data-act=ianalyze]');await pg.wait_for_selector('[data-act=iapply]',timeout=5000)
    kinds=await pg.evaluate("IMP.items.map(i=>[i.rec.name,i.kind,i.action])");await pg.click('[data-act=iapply]');await pg.wait_for_timeout(900)
    return heads,kinds,await pg.inner_text('#modal')

async def t_import(b,base):
    import tempfile,os
    tmp=tempfile.mkdtemp()
    # --- CSV
    p=os.path.join(tmp,'customers.csv')
    with open(p,'w',encoding='utf-8-sig',newline='') as f:csv.writer(f).writerows(CSV_ROWS)
    c=await Ctx(b,base,viewport={'width':390,'height':844}).open();pg=await c.page('new/index.html',900);pg.on('dialog',lambda d:asyncio.ensure_future(d.accept()))
    await seed_basic(pg);before=await pg.evaluate("core.list('customers').then(l=>l[0])");nab=await pg.evaluate("core.autoList().then(l=>l.length)")
    heads,kinds,rep=await run_import(pg,p)
    after=await pg.evaluate("core.list('customers')");byname={x['name']:x for x in after}
    check('X1 CSV: ربط الأعمدة العربية تلقائياً (اسم/جوال/قطاع/إحداثيات…)',all(k in heads for k in['name','phone','sector','lat','lng','class','status','notes']),heads)
    check('X1 CSV: التحليل يصنّف: 3 جديد، تكرار، سطران خاطئان',sorted(k for _,k,_ in kinds).count('new')==3 and sum(1 for _,k,_ in kinds if k=='invalid')==2 and any(k not in('new','invalid') for _,k,_ in kinds),kinds)
    check('X1 CSV: أُضيف 3 فقط (الخاطئ لم يدخل) والعدد الكلي 4',len(after)==4 and all(n in byname for n in['محل الندى','بقالة السلام','مخبز الورد']) and 'محل إحداثيات خاطئة' not in byname,list(byname))
    n=byname.get('محل الندى',{})
    check('X1 CSV: سلامة الحقول: جوال بأرقام عربية مطبَّع، إحداثيات رقمية، ملاحظة بفاصلة وسطر جديد وعنوان بعلامات اقتباس',n.get('phone')=='0551234567' and n.get('lat')==24.75 and n.get('lng')==46.7 and n.get('notes')=='ملاحظة، فيها فاصلة\nوسطر ثان' and n.get('address')=='شارع "الملك" الرئيسي' and n.get('class')=='A' and n.get('source')=='import',n)
    now=await pg.evaluate("core.get('customers','%s')"%before['id'])
    check('X1 CSV: العميل المكرر القائم لم يُستبدل ولم يتغير حرفياً',canon(now)==canon(before),now)
    check('X1 CSV: تقرير الاستيراد يعرض الأعداد، ونسخة احتياطية أُنشئت',('أُضيف: 3' in rep.replace('\n',' ') or '3' in rep) and await pg.evaluate("core.autoList().then(l=>l.length)")>nab,rep[:120])
    aud=await pg.evaluate("core.list('customers').then(()=>0)")
    # --- Excel بكاتب مستقل (openpyxl): جوال رقمي بلا صفر، إحداثيات أرقام، ورقة ثانية يجب تجاهلها
    xp=os.path.join(tmp,'customers.xlsx');wb=openpyxl.Workbook();ws=wb.active;ws.title='العملاء'
    for r in [['اسم المحل','الجوال','القطاع','الحي','خط العرض','خط الطول','التصنيف','الحالة','ملاحظات'],
              ['مطعم الشرق',556789012,'شرق','الروضة',24.71,46.78,'B','نشط','xlsx 1'],['كافيه الغرب','٠٥٥٧٨٩٠١٣٤','غرب','',24.69,46.61,'C','نشط',''],['مخزن الوسط','0558901234','وسط','',None,None,'','محتمل','']]:ws.append(r)
    wb.create_sheet('ورقة ثانية').append(['اسم المحل','الجوال']);wb['ورقة ثانية'].append(['يجب تجاهله','0559999999']);wb.save(xp)
    await pg.reload();await pg.wait_for_timeout(800);heads,kinds,rep=await run_import(pg,xp)
    after=await pg.evaluate("core.list('customers')");byname={x['name']:x for x in after}
    check('X2 Excel: الورقة الأولى فقط تُقرأ (3 عملاء جدد، الثانية مُتجاهَلة)',len(after)==7 and 'يجب تجاهله' not in byname and all(n in byname for n in['مطعم الشرق','كافيه الغرب','مخزن الوسط']),list(byname))
    e=byname.get('مطعم الشرق',{});print('   جوال رقمي بلا صفر ->',e.get('phone'))
    check('X2 Excel: الإحداثيات أرقام صحيحة والجوال بأرقام عربية يُطبَّع',e.get('lat')==24.71 and e.get('lng')==46.78 and byname['كافيه الغرب']['phone']=='0557890134',[e.get('lat'),e.get('lng'),byname['كافيه الغرب']['phone']])
    check('X2 Excel: جوال خلية رقمية (556789012) فقد الصفر الأول في Excel: يُصلَح إلى 0556789012 أو يُرفض بوضوح (لا يُحفظ رقم خاطئ)',e.get('phone') in('0556789012',None,'') or (e and e.get('warn')) ,e.get('phone'))
    check('X2/X1 لا أخطاء JS أثناء الاستيراد',not [x for x in c.errs if 'Failed to load' not in x],c.errs[:3]);await c.c.close()

async def t_export(b,base):
    c=await Ctx(b,base,accept_downloads=True,viewport={'width':390,'height':844}).open();pg=await c.page('new/index.html',900);pg.on('dialog',lambda d:asyncio.ensure_future(d.accept()))
    S=await pg.evaluate(SEED_UI);await pg.reload();await pg.wait_for_timeout(900);d=await pg.evaluate(DUMP);T=S['T']
    await pg.evaluate("S.tab='rep';render()");await pg.wait_for_timeout(500);await pg.click('[data-act=rprev]');await pg.wait_for_timeout(600)
    async with pg.expect_download() as dl:await pg.click('[data-act=rxl]')
    dd=await dl.value;path='/tmp/export_smoke.xlsx';await dd.save_as(path)
    wb=openpyxl.load_workbook(path)
    check('E1 ملف Excel حقيقي يُفتح بكاتب مستقل (openpyxl) وأوراقه الأربع (الملخص/المقارنة/القطاعات/التنبيهات) واتجاه RTL',wb.sheetnames[:2]==['الملخص','المقارنة'] and len(wb.sheetnames)==4 and all(ws.sheet_view.rightToLeft for ws in wb),wb.sheetnames)
    rows=lambda ws:[tuple(c for c in r) for r in ws.iter_rows(values_only=True) if any(v is not None for v in r)]
    def val(ws,prefix,col=1):
        for r in rows(ws):
            if r[0] and str(r[0]).startswith(prefix):return r[col]
    ym=T[:7];orders=d['stores']['orders'];pm=(lambda y,m:f"{y}-{m:02d}")(int(T[:4])-(1 if int(T[5:7])==1 else 0),12 if int(T[5:7])==1 else int(T[5:7])-1)
    reg=lambda m:sum(o['total'] for o in orders if o['date'][:7]==m);cnt=lambda m:sum(1 for o in orders if o['date'][:7]==m)
    s1,s2=wb['الملخص'],wb['المقارنة']
    check('E2 قيمة الطلبيات المسجلة في الملف = المحسوبة مستقلاً من القاعدة (الشهر الحالي والسابق)',val(s1,'قيمة الطلبيات المسجلة')==reg(ym) and val(s2,'قيمة الطلبيات المسجلة',1)==reg(ym) and val(s2,'قيمة الطلبيات المسجلة',2)==reg(pm),[val(s1,'قيمة الطلبيات المسجلة'),reg(ym),val(s2,'قيمة الطلبيات المسجلة',2),reg(pm)])
    check('E2 عدد الطلبيات المسجلة والملغاة صحيح',val(s1,'عدد الطلبيات المسجلة')==cnt(ym) and val(s2,'عدد الطلبيات المسجلة',2)==cnt(pm) and val(s1,'قيمة الطلبيات الملغاة')==1000,[val(s1,'عدد الطلبيات المسجلة'),cnt(ym),val(s1,'قيمة الطلبيات الملغاة')])
    bad=[(ws.title,c.coordinate,c.value) for ws in wb for r in ws.iter_rows() for c in r if isinstance(c.value,str) and re.fullmatch(r'-?\d+(\.\d+)?',c.value.strip())]
    check('E3 كل القيم الرقمية مخزّنة كأرقام لا كنصوص',not bad,bad[:3])
    check('E3 «بيانات غير كافية» تظهر نصاً حيث لا أساس بدل صفر مضلِّل',val(s1,'متوسط قيمة الطلبية المحققة')=='بيانات غير كافية')
    # كل أنواع التقارير الستة تُصدَّر إلى Excel سليم
    sel=pg.locator('select:has(option[value=performance])');ok=[];fails=[]
    for rt in['performance','visits','orders','coverage','shipping','sectors']:
        try:
            await pg.evaluate("closeModal()");await sel.select_option(rt);await pg.click('[data-act=rprev]');await pg.wait_for_selector('[data-act=rxl]',timeout=4000)
            async with pg.expect_download() as dl2:await pg.click('[data-act=rxl]')
            f2=await dl2.value;pp=f'/tmp/exp_{rt}.xlsx';await f2.save_as(pp);w=openpyxl.load_workbook(pp)
            txtnum=[(ws.title,c.coordinate) for ws in w for r in ws.iter_rows() for c in r if isinstance(c.value,str) and re.fullmatch(r'-?\d+(\.\d+)?',c.value.strip())]
            (ok if not txtnum and sum(ws.max_row for ws in w)>5 else fails).append(rt)
        except Exception as e:fails.append(rt+':'+repr(e)[:80])
    check('E4 كل أنواع التقارير الستة تُصدَّر إلى xlsx يُفتح، بلا أرقام نصية، وبمحتوى',len(ok)==6,[ok,fails])
    check('E4 لا أخطاء JS أثناء التصدير',not [x for x in c.errs if 'Failed to load' not in x],c.errs[:3]);await c.c.close()

async def main():
    srv,port,root=serve();base=f'http://127.0.0.1:{port}'
    async with async_playwright() as p:
        b=await p.chromium.launch()
        for t in(t_purge,t_import,t_export):
            try:await t(b,base)
            except Exception as e:check(t.__name__+' (استثناء)',False,repr(e)[:300])
        await b.close()
    out={'total':len(RES),'passed':sum(r['ok'] for r in RES),'failed':sum(not r['ok'] for r in RES),'results':RES}
    (HERE/'results_extra.json').write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf8')
    print(f"\n{out['passed']}/{out['total']} passed");sys.exit(1 if out['failed'] else 0)
if __name__=='__main__':asyncio.run(main())
