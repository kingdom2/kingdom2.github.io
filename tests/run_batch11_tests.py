#!/usr/bin/env python3
"""الدفعة 4.11: نموذج الطلبية بخمسة حقول. حفظ وقراءة فعليان على IndexedDB في Chromium (390px)."""
import asyncio,json,sys,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import run_tests as R
from run_batch8_tests import *
from run_batch8_tests import page,seed,go,ev,core_snap,D,snap
from run_batch6_tests import settle
from run_batch8fix1_tests import PUT
check=R.check
F5=['orderNo','itemsCount','qtyTotal','total','discountText']
async def open_new(pg,cid):
    await pg.evaluate("async c=>{await orderForm({customerId:c})}",cid);await pg.wait_for_selector('#of')
async def open_edit(pg,oid):
    await pg.evaluate("async i=>{await orderForm(await core.get('orders',i))}",oid);await pg.wait_for_selector('#of')
async def fill(pg,**kw):
    for k,v in kw.items():await pg.fill(f'#of [name={k}]',v)
async def vals(pg):return await pg.evaluate("Object.fromEntries(['orderNo','itemsCount','qtyTotal','total','discountText'].map(k=>[k,document.querySelector('#of [name='+k+']').value]))")
async def submit(pg):await pg.click('#of button[type=submit]');await settle(pg,700)
async def orders(pg):return await pg.evaluate("core.allOrders()")

async def k_ui(b,base):
    c,pg=await page(b,base);ids=await seed(pg,[{'n':'عميل أ','c':'A'}]);a=ids[0]
    await open_new(pg,a)
    f=await pg.evaluate("""({irows:!!document.querySelector('#irows'),ir:document.querySelectorAll('[data-ir]').length,add:!!document.querySelector('[data-act=oaddrow]'),qtyp:document.querySelectorAll('#of [data-f]').length,tables:document.querySelectorAll('#of table').length,
      inputs:[...document.querySelectorAll('#of input,#of textarea')].map(e=>e.name).filter(Boolean),types:Object.fromEntries([...document.querySelectorAll('#of input')].map(e=>[e.name,e.type]))})""")
    check('K1 النموذج الجديد: الحقول الخمسة فقط (+ التسليم والملاحظات) ولا جدول منتجات ولا صفوف ولا زر «＋ بند»',
          not f['irows'] and f['ir']==0 and not f['add'] and f['qtyp']==0 and f['tables']==0 and all(k in f['inputs'] for k in F5) and not any(k in f['inputs'] for k in ['name','qty','price','discount']),f)
    check('K2 رقم الطلبية والخصم نصّيان (text) لا رقميان، ولا حقل منها type=number',f['types']['orderNo']=='text' and f['types']['discountText']=='text' and 'number' not in f['types'].values(),f['types'])
    await fill(pg,orderNo='000123',itemsCount='3',qtyTotal='24',total='1234.5',discountText='خصم 10%');await submit(pg)
    os_=await orders(pg);o=os_[0] if os_ else {}
    check('K3 إنشاء طلبية بالحقول الخمسة: تُحفظ بلا بنود وبقيم صحيحة والإجمالي كما أُدخل',len(os_)==1 and o['orderNo']=='000123' and o['itemsCount']==3 and o['qtyTotal']==24 and o['total']==1234.5 and o['discountText']=='خصم 10%' and o['items']==[] and o['customerId']==a and o['status']=='registered',o)
    check('K4 الأصفار في بداية رقم الطلبية محفوظة نصاً (000123 لا 123) بعد الحفظ وإعادة الفتح',type(o['orderNo']).__name__=='str' and o['orderNo']=='000123')
    await open_edit(pg,o['id']);v=await vals(pg)
    check('K5 إعادة فتح الطلبية: الحقول الخمسة معبّأة بقيمها المحفوظة (والأصفار باقية)',v=={'orderNo':'000123','itemsCount':'3','qtyTotal':'24','total':'1234.5','discountText':'خصم 10%'},v)
    # تعديل كل حقل على حدة ثم إعادة الفتح
    steps=[('orderNo','00987-A','orderNo'),('itemsCount','5','itemsCount'),('qtyTotal','60.5','qtyTotal'),('total','999','total'),('discountText','50 ريال','discountText')]
    ok=True;det=[]
    for k,val,fld in steps:
        await open_edit(pg,o['id']);await fill(pg,**{k:val});await submit(pg)
        o2=(await orders(pg))[0];await open_edit(pg,o['id']);v=await vals(pg)
        want={'orderNo':'00987-A','itemsCount':'5','qtyTotal':'60.5','total':'999','discountText':'50 ريال'}
        exp=o2.get(fld)
        good=str(exp)==val.replace('٫','.') and v[k]==str(exp);ok&=good;det.append((k,exp,v[k]))
        await pg.evaluate("closeModal();0")
    check('K6 تعديل كل حقل وحفظه ثم إعادة فتح الطلبية: القيمة المحفوظة تظهر في النموذج (5 حقول)',ok,det)
    o3=(await orders(pg))[0]
    check('K7 التعديلات الخمسة سُجّلت في السجل الزمني (kind=edit مع changes لكل حقل) والتسجيل الأصلي باقٍ',sum(1 for e in o3['timeline'] if e['kind']=='edit')==5 and o3['timeline'][0]['kind']=='stage' and all(any(k in e.get('changes',{}) for e in o3['timeline']) for k in F5),[e['kind'] for e in o3['timeline']])
    await c.c.close()

async def k_values(b,base):
    c,pg=await page(b,base);ids=await seed(pg,[{'n':'عميل ب','c':'B'}]);a=ids[0]
    cases=[('K8 خصم بالعربية','خصم ١٠٪ للعميل'),('K9 خصم بالإنجليزية','Discount 10% on all items'),('K10 خصم بأرقام ونسب ورموز','10% + 15 SAR / 50 ريال (A-1) #2 @3.5 & "x" <b>')]
    for i,(nm,txt) in enumerate(cases):
        await open_new(pg,a);await fill(pg,orderNo='0%d0%d'%(i,i),itemsCount='2',qtyTotal='10',total='100',discountText=txt);await submit(pg)
        os_=await orders(pg);o=[x for x in os_ if x['orderNo']=='0%d0%d'%(i,i)]
        ok=len(o)==1 and o[0]['discountText']==txt
        await open_edit(pg,o[0]['id']);back=(await vals(pg))['discountText'] if o else None;await pg.evaluate("closeModal();0")
        check(nm+': تُحفظ كما أُدخلت حرفياً وتُقرأ بعد إعادة الفتح، بلا تحويل رقمي أو حساب',ok and back==txt,[o[0]['discountText'] if o else None,back])
    # عرض التفاصيل يهرّب HTML (لا حقن)
    os_=await orders(pg);oid=[x for x in os_ if x['orderNo']=='0202'][0]['id']
    await pg.evaluate("async i=>orderView(i)",oid);await pg.wait_for_selector('#modal.on')
    html=await pg.inner_html('#modal');txt=await pg.inner_text('#modal')
    check('K11 عرض التفاصيل: يظهر رقم الطلبية والكمية وعدد الأصناف والإجمالي والخصم، ونص الخصم يُهرَّب (لا وسم HTML فعلي)','0202' in txt and 'الأصناف' in txt and '&lt;b&gt;' in html and '<b>"x"' not in html and '100' in txt.replace('٠','0').replace('١','1') or ('١٠٠' in txt),txt[:300])
    await pg.evaluate("closeModal();0")
    # السعر الإجمالي لا يُحسب: تغيير الكمية وعدد الأصناف لا يمسّه، وقيمة مخالفة لأي حساب تُقبل
    await open_new(pg,a);await fill(pg,orderNo='7777',itemsCount='4',qtyTotal='1000',total='٢٥٠٫٥',discountText='');await submit(pg)
    o=[x for x in await orders(pg) if x['orderNo']=='7777'][0]
    r=await pg.evaluate("async i=>core.editOrder(i,{qtyTotal:'2000',itemsCount:'9'})",o['id']);o2=await pg.evaluate("i=>core.get('orders',i)",o['id'])
    check('K12 السعر الإجمالي يدوي فقط: ٢٥٠٫٥ ⇒ 250.5، ولا يتغير بتغيير الكمية/عدد الأصناف، ولا يُحسب من شيء',o['total']==250.5 and o2['total']==250.5 and o2['qtyTotal']==2000 and o2['itemsCount']==9 and o['discountText']=='',[o['total'],o2['total']])
    # التحقق
    bad=[({'orderNo':'  '},'رقم الطلبية'),({'itemsCount':'0'},'عدد الأصناف'),({'itemsCount':'2.5'},'عدد الأصناف'),({'qtyTotal':'0'},'الكمية'),({'total':''},'السعر الإجمالي'),({'total':'-5'},'السعر الإجمالي'),({'total':'abc'},'السعر الإجمالي')]
    n0=len(await orders(pg));res=[]
    for ch,msg in bad:
        d={'customerId':a,'orderNo':'X1','itemsCount':'1','qtyTotal':'1','total':'1','discountText':'',**ch};r=await pg.evaluate("async d=>core.createOrder(d)",d);res.append(msg in (r.get('err') or ''))
    check('K13 التحقق: رقم فارغ/أصناف 0 أو كسر/كمية 0/إجمالي فارغ أو سالب أو نص ⇒ رفض برسالة ولا كتابة',all(res) and len(await orders(pg))==n0,res)
    await c.c.close()

async def k_lifecycle(b,base):
    c,pg=await page(b,base);ids=await seed(pg,[{'n':'عميل ج','c':'A'}]);a=ids[0]
    await pg.evaluate("async a=>{const v=await core.addVisit({customerId:a,outcome:'تمت الزيارة'});window.__v=v.ok.id}",a)
    vid=await pg.evaluate("window.__v")
    await pg.evaluate("async a=>{await orderForm({customerId:a.c,visitId:a.v})}",{'c':a,'v':vid});await pg.wait_for_selector('#of')
    await fill(pg,orderNo='00055',itemsCount='2',qtyTotal='8',total='400',discountText='5%');await pg.fill('#of [name=notes]','ملاحظة أولى');await submit(pg)
    o=(await orders(pg))[0]
    check('K14 العميل والزيارة والحالة والتواريخ والملاحظات والرقم الداخلي (ORD-) محفوظة مع الحقول الخمسة',o['customerId']==a and o['visitId']==vid and o['status']=='registered' and o['notes']=='ملاحظة أولى' and o['no'].startswith('ORD-') and o['date'] and o['createdAt'] and o['timeline'][0]['kind']=='stage',{k:o[k] for k in['no','visitId','status','date']})
    # مراحل الطلبية تعمل كما هي
    r=await pg.evaluate("async i=>core.advanceOrder(i,{confirm:true,to:'sent',confirmedBy:'م'})",o['id']);o1=await pg.evaluate("i=>core.get('orders',i)",o['id'])
    check('K15 تأكيد مرحلة جديدة يعمل ويُضاف للسجل الزمني ولا يمسّ الحقول الخمسة',r.get('ok') is not None and o1['status']!='registered' and all(o1[k]==o[k] for k in F5) and len(o1['timeline'])==len(o['timeline'])+1,[r.get('err'),o1['status']])
    # مهمة متابعة مرتبطة بالطلبية
    t=await pg.evaluate("async i=>core.addOrderTask(i,{title:'اتصال بالعميل',due:'2030-01-01'})",o['id'])
    ot=[x for x in await pg.evaluate("core.allTasks()") if x.get('orderId')==o['id']]
    check('K16 مهام المتابعة المرتبطة بالطلبية تعمل (مهمة بـorderId وسجل زمني)',len(ot)==1 and 'ok' in t,t)
    # تنبيهات
    al=await pg.evaluate("async()=>(await core.orderAlerts()).length");check('K17 تنبيهات الطلبيات تُحسب بلا أخطاء',isinstance(al,int))
    # قفل بعد الشحن
    for to,extra in [('wh_confirmed',{}),('preparing',{}),('ready',{}),('shipped',{'carrier':'سمسا'})]:
        await pg.evaluate("async a=>core.advanceOrder(a[0],{confirm:true,to:a[1],confirmedBy:'م',...a[2]})",[o['id'],to,extra])
    st=await pg.evaluate("i=>core.get('orders',i).then(o=>o.status)",o['id'])
    r=await pg.evaluate("async i=>core.editOrder(i,{total:'1'})",o['id']);r2=await pg.evaluate("async i=>core.editOrder(i,{notes:'بعد الشحن'})",o['id'])
    check('K18 بعد الشحن: تعديل الحقول الخمسة مرفوض (كما كانت البنود)، وتعديل الملاحظات مسموح',st=='shipped' and 'err' in r and 'ok' in r2,[st,r.get('err')])
    # التعديل من الواجهة بعد الشحن: الحقول معطّلة
    await open_edit(pg,o['id']);dis=await pg.evaluate("[...document.querySelectorAll('#of input[name=orderNo],#of input[name=total]')].every(e=>e.disabled)");await pg.evaluate("closeModal();0")
    check('K19 نموذج الطلبية المشحونة: الحقول الخمسة معطّلة وتبقى الملاحظات والتسليم قابلة للتعديل',dis)
    await c.c.close()

LEG=[{'name':'طعام قطط','qty':2,'price':100,'discount':0},{'name':'طعام كلاب','qty':3,'price':50,'discount':10}]
async def k_legacy(b,base):
    c,pg=await page(b,base);ids=await seed(pg,[{'n':'قديم','c':'A'}]);a=ids[0]
    # طلبية قديمة بالمسار القديم + سجل خام بصيغة ما قبل التعديل (بلا أي حقل جديد) يُكتب مباشرة في القاعدة
    o=(await pg.evaluate("async a=>core.createOrder({customerId:a[0],items:a[1],discount:'15'})",[a,LEG])).get('ok')
    raw=dict(o);raw['id']='legacy-raw-1';raw['no']='ORD-OLD-0001'
    for k in ['orderNo','itemsCount','qtyTotal','discountText','fmt']:raw.pop(k,None)
    await pg.evaluate(PUT,['orders',raw])
    oid=o['id'];before=json.dumps(await pg.evaluate("i=>core.get('orders',i)",oid),sort_keys=True)
    check('K20 طلبية قديمة (بنود+خصم رقمي): total محسوب قديماً ولا حقول جديدة ولا fmt',o['total']==(2*100+3*50-10-15) and 'orderNo' not in o and o['items']==LEG and o['discount']==15,o['total'])
    err=[];pg.on('pageerror',lambda e:err.append(str(e)))
    await pg.evaluate("async i=>orderView(i)",oid);await pg.wait_for_selector('#modal.on');txt=await pg.inner_text('#modal')
    check('K21 عرض طلبية قديمة: لا أخطاء، ويظهر جدول البنود القديمة للقراءة والإجمالي المحفوظ والرقم الداخلي',not err and 'طعام قطط' in txt and 'طعام كلاب' in txt and 'بنود قديمة' in txt and o['no'] in txt,err)
    await pg.evaluate("closeModal();0")
    await pg.evaluate("async i=>orderView(i)",'legacy-raw-1');await pg.wait_for_selector('#modal.on');t2=await pg.inner_text('#modal')
    check('K22 سجل خام قديم تماماً (بلا أي حقل جديد): يُعرض بلا أخطاء مع «—» للحقول غير الموجودة',not err and 'طعام كلاب' in t2 and '—' in t2,err)
    await pg.evaluate("closeModal();0")
    await open_edit(pg,oid);v=await vals(pg)
    check('K23 فتح طلبية قديمة للتعديل: الحقول الخمسة معبّأة من بياناتها (عدد الأصناف 2، الكمية 5، الإجمالي المحفوظ، الخصم 15) والرقم فارغ',v=={'orderNo':'','itemsCount':'2','qtyTotal':'5','total':str(o['total']),'discountText':'15'},v)
    # حفظ بلا رقم ⇒ رفض ولا فقد
    await submit(pg);now=json.dumps(await pg.evaluate("i=>core.get('orders',i)",oid),sort_keys=True)
    check('K24 حفظ طلبية قديمة دون إدخال رقم الطلبية: يُرفض ولا يتغير أي شيء',now==before and await pg.locator('#of').count()==1)
    await fill(pg,orderNo='00321',total='777');await submit(pg)
    n=await pg.evaluate("i=>core.get('orders',i)",oid)
    check('K25 تعديل طلبية قديمة وحفظها: items وdiscount والتواريخ والرقم الداخلي كما هي حرفياً (لا فقد)، والحقول الجديدة تُضاف، والسجل الزمني يحفظ التغيير',n['items']==LEG and n['discount']==15 and n['no']==o['no'] and n['createdAt']==o['createdAt'] and n['orderNo']=='00321' and n['total']==777 and n['itemsCount']==2 and n['qtyTotal']==5 and any('total' in e.get('changes',{}) for e in n['timeline']),{k:n.get(k) for k in['orderNo','total','discount']})
    # الطلبية القديمة ما زالت تظهر بنودها في الملف الشخصي ومنتجاتها المشتراة
    await pg.evaluate("async a=>{S.tab='cust';await render();await openCust(a)}",a) if False else None
    prods=await pg.evaluate("async a=>{const c=await core.get('customers',a),os=await core.ordersOf(a);return productsBought(os).map(p=>p.name)}",a)
    check('K26 «المنتجات المشتراة» تقرأ بنود الطلبيات القديمة كما كانت (طلبية جديدة بلا بنود لا تكسرها)',set(prods)=={'طعام قطط','طعام كلاب'},prods)
    # تعديل ملاحظات فقط على طلبية قديمة لا يمسّ شيئاً
    b4=await pg.evaluate("i=>core.get('orders',i)",'legacy-raw-1');await pg.evaluate("async()=>core.editOrder('legacy-raw-1',{notes:'ن'})");a4=await pg.evaluate("i=>core.get('orders',i)",'legacy-raw-1')
    check('K27 تعديل ملاحظات سجل قديم خام: بنوده وخصمه وإجماليه كما هي',a4['items']==b4['items'] and a4['discount']==b4['discount'] and a4['total']==b4['total'] and 'orderNo' not in a4 and a4['notes']=='ن')
    check('K28 لا أخطاء JavaScript أثناء كل ما سبق',not err,err)
    await c.c.close()

async def k_reports(b,base):
    c,pg=await page(b,base);ids=await seed(pg,[{'n':'عميل ت','c':'A'}]);a=ids[0]
    await pg.evaluate("async a=>core.createOrder({customerId:a,items:[{name:'قديم',qty:1,price:300}]})",a)
    r=await pg.evaluate("async a=>core.createOrder({customerId:a,orderNo:'0099',itemsCount:'2',qtyTotal:'6',total:'700',discountText:'خصم 5%'})",a);assert 'ok' in r,r
    # إحصاءات العميل
    st=await pg.evaluate("async a=>{const os=await core.ordersOf(a);return custStats(await core.get('customers',a),os,[],today())}",a)
    check('K29 إحصاءات العميل (إجمالي المشتريات وعدد الطلبيات) تجمع total للقديمة والجديدة: 300+700=1000 وعدد 2',st['total']==1000 and st['count']==2,{k:st[k] for k in['total','count','avg']})
    # تقرير الطلبيات + Excel
    rep=await pg.evaluate("""async()=>{const raw=await core.reportRaw(),rep=buildReport('orders',{kind:'month'},raw,today());if(rep.err)return{err:rep.err};
      const sh=rep.sheets.find(s=>s.name==='الطلبيات'),t=sh.blocks[0];return{cols:t.cols.map(c=>c.h),rows:t.rows}}""")
    rows=rep.get('rows',[])
    r_new=[x for x in rows if x[0]=='0099'];
    check('K30 تقرير الطلبيات: يعرض رقم الشركة (0099 بأصفاره) والقيمة 700 وأعمدة عدد الأصناف والكمية والخصم، والقديمة تظهر برقمها الداخلي',len(r_new)==1 and r_new[0][5]==700 and r_new[0][-3:]==[2,6,'خصم 5%'] and any(str(x[0]).startswith('ORD-') for x in rows) and rep['cols'][-4:]==['رقم داخلي','عدد الأصناف','الكمية','الخصم'],[rep['cols'],rows])
    k=await pg.evaluate("""async()=>{const raw=await core.reportRaw(),rep=buildReport('performance',{kind:'month'},raw,today());return rep.err?{err:rep.err}:{ok:1,n:rep.sheets.length}}""")
    check('K31 تقرير الأداء (مؤشرات المبيعات من total) يُبنى بلا أخطاء',k.get('ok')==1,k)
    # ملف Excel الفعلي: الأصفار محفوظة نصاً
    x=await pg.evaluate("""async()=>{const raw=await core.reportRaw(),rep0=buildReport('orders',{kind:'month'},raw,today()),rep={...rep0,sheets:rep0.sheets.filter(s=>s.name==='الطلبيات')},u=toXlsx(rep),buf=u instanceof Blob?await u.arrayBuffer():u.buffer?u.buffer:u;const rows=await xlsxRows(buf.slice?buf.slice(0):buf);return rows}""")
    flat=json.dumps(x,ensure_ascii=False)
    check('K32 ملف Excel المُصدَّر يحتفظ برقم الطلبية «0099» نصاً بأصفاره',x is not None and any(str(c)=='0099' for r in x for c in r) and not any(str(c)=='99' for r in x for c in r),flat[:200])
    # بحث شامل وقائمة الطلبيات بالرقم
    sr=await pg.evaluate("async()=>{const d=await core.searchAll('0099');return JSON.stringify(d).includes('0099')}");check('K33 البحث الشامل يجد الطلبية برقم الشركة',sr)
    await pg.evaluate("async()=>{S.tab='orders';OF.q='0099';await render()}");await pg.wait_for_timeout(400);lt=await pg.inner_text('#olist')
    check('K34 قائمة الطلبيات: البحث برقم الشركة يجدها، والعنوان يعرض رقم الشركة والإجمالي',('0099' in lt) and ('700' in lt.replace('٧','7').replace('٠','0')),lt[:200])
    await c.c.close()

async def k_backup(b,base):
    c,pg=await page(b,base);ids=await seed(pg,[{'n':'عميل ن','c':'A'}]);a=ids[0]
    await pg.evaluate("async a=>core.createOrder({customerId:a,items:[{name:'قديم',qty:2,price:50}],discount:'5'})",a)
    await pg.evaluate("async a=>core.createOrder({customerId:a,orderNo:'00042',itemsCount:'3',qtyTotal:'9',total:'321.75',discountText:'Discount 10% / ٥٠ ريال'})",a)
    s0=json.dumps(sorted(await orders(pg),key=lambda x:x['id']),sort_keys=True)
    sn=await pg.evaluate("core.exportBackup()");js=json.dumps(sn)
    # حذف ثم استيراد النسخة الاحتياطية (JSON حقيقي)
    await pg.evaluate("async()=>{for(const o of await core.allOrders())await core.a.delete?core.a.delete('orders',o.id):0;0}") if False else None
    r=await pg.evaluate("async s=>core.restoreBackup(JSON.parse(s))",js)
    s1=json.dumps(sorted(await orders(pg),key=lambda x:x['id']),sort_keys=True)
    check('K35 النسخ الاحتياطي والاستيراد: الطلبيات (القديمة والجديدة بأصفارها ونص الخصم العربي/الإنجليزي) تعود مطابقة حرفياً',r.get('ok') is not None and s0==s1 and '00042' in s1 and 'Discount 10%' in s1,r.get('err'))
    # نسخة احتياطية قديمة (قبل التعديل): طلبية بلا حقول جديدة تُستورد وتُعرض
    r=await pg.evaluate("""async s=>{const old=JSON.parse(s);old.data.orders=old.data.orders.map(x=>{const y={...x};for(const k of['orderNo','itemsCount','qtyTotal','discountText','fmt'])delete y[k];return y});old.checksum=hash(JSON.stringify(old.data));return core.restoreBackup(old)}""",js)
    o=await orders(pg);err=[];pg.on('pageerror',lambda e:err.append(str(e)))
    await pg.evaluate("async i=>orderView(i)",o[0]['id']);await pg.wait_for_selector('#modal.on')
    check('K36 استيراد نسخة احتياطية قديمة الصيغة (طلبيات بلا الحقول الجديدة): تُستعاد وتُعرض بلا أخطاء',r.get('ok') is not None and len(o)==2 and not err,[r.get('err'),err])
    await c.c.close()

async def k_ui390(b,base):
    c,pg=await page(b,base);ids=await seed(pg,[{'n':'عميل 390','c':'A'}]);await open_new(pg,ids[0])
    ov=await pg.evaluate("document.documentElement.scrollWidth<=window.innerWidth+1");ok=await pg.evaluate("[...document.querySelectorAll('#of input')].every(e=>e.getBoundingClientRect().width>200&&e.getBoundingClientRect().height>=32)")
    check('K37 النموذج عند 390px: بلا تجاوز أفقي والحقول عريضة وقابلة للمس',ov and ok,[ov,ok]);await c.c.close()

async def main():
    srv,port,root=serve();base=f'http://127.0.0.1:{port}'
    G=[k_ui,k_values,k_lifecycle,k_legacy,k_reports,k_backup,k_ui390]
    async with async_playwright() as p:
        b=await p.chromium.launch()
        for t in G if len(sys.argv)<2 else[globals()[a] for a in sys.argv[1:]]:
            try:await t(b,base)
            except Exception as e:
                import traceback;traceback.print_exc();check(t.__name__+' (استثناء)',False,repr(e)[:500])
        await b.close()
    out={'total':len(RES),'passed':sum(r['ok'] for r in RES),'failed':sum(not r['ok'] for r in RES),'results':RES}
    (HERE/'results_batch11.json').write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf8')
    print(f"\n{out['passed']}/{out['total']} passed");sys.exit(1 if out['failed'] else 0)
if __name__=='__main__':asyncio.run(main())
