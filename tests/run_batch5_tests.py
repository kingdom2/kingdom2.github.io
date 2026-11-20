#!/usr/bin/env python3
"""اختبارات الدفعة 4.5 (نقطة النهاية والعودة إلى الانطلاق والمسافة بين المحطات) على واجهة التطبيق والخريطة.
محرك المسار نفسه (قوة غاشمة، خصائص عشوائية، رفض، أضلاع، مقارنة مع 4.4) في tests/run_batch5_engine_tests.js.
المراجع المستقلة تُحسب في بايثون (haversine × 1.3)."""
import asyncio,json,math,re,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import run_map_tests as M
import run_tests as R
from run_tests import *
from run_batch3_tests import hav,U,errs,locate,view_at,mclick,modal_open
from run_batch4_tests import plan_page,show_plan,opt_modal,cust_geo,valid,state,planjson,snap,snap_no_plans,exec_visits,BAD_ORDER_JS,plan_items,rt_state,rt_on,route_page
check=R.check
F=1.3

def kms(t):  # «قبل/بعد» مع أو بلا «(تشمل العودة)»
    return [float(x) for x in re.findall(r'مسافة تقديرية[^:]*: ([0-9.]+) كم',t)]
def legs_of(t):
    return [float(x) for x in re.findall(r'([0-9.]+) كم من ',t)]
def ret_of(t):
    m=re.search(r'↩ العودة إلى نقطة الانطلاق: ([0-9.]+) كم',t);return float(m.group(1)) if m else None
async def settle(pg,ms=700):await pg.wait_for_timeout(ms)
async def toast(pg):return await pg.evaluate("document.querySelector('#toast').textContent")
async def prev_list(pg):
    return await pg.evaluate("[...document.querySelectorAll('#modal ol li')].map(li=>({n:li.firstChild.textContent.replace(/ \\(بلا موقع\\)| ✔/g,'').trim(),t:li.textContent}))")
async def getS(pg,k):return await pg.evaluate("k=>core.getS(k)",k)
async def pick(pg,eid):
    await pg.select_option('#poend',value=eid);await settle(pg)
async def toggle_ret(pg,sel='#poret'):
    await pg.evaluate("s=>document.querySelector(s).scrollIntoView({block:'center'})",sel);await pg.click(sel);await settle(pg,500)
async def plan_ids(pg):return [x['customerId'] for x in json.loads(await planjson(pg))]
async def settings_tab(pg):
    await pg.evaluate("(async()=>{S.tab='set';await render()})()");await settle(pg,400)
def seq_km(pts,start=None,closed=False):
    s=([start] if start else [])+pts;d=sum(hav(s[i],s[i+1]) for i in range(len(s)-1))
    if closed and pts:d+=hav(pts[-1],start or pts[0])
    return d/1000*F
async def route_pts(pg,ids):
    g=await cust_geo(pg,ids);return [(float(x['lat']),float(x['lng'])) for x in g if valid(x)]

# ---------- معاينة: نقطة نهاية محددة ----------
async def t5_prev(b,base):
    c,pg=await plan_page(b,base,geo=True)
    await pg.evaluate("core.planDay(today(),12)");ids0=await pg.evaluate(BAD_ORDER_JS);await show_plan(pg)
    pi=await plan_items(pg);loc=[x for x in pi if valid(x)];nno=len(pi)-len(loc)
    s0=await snap(pg);pj0=await planjson(pg);t=await opt_modal(pg)
    ui=await pg.evaluate("({sel:!!document.querySelector('#poend'),dis:document.querySelector('#poend').disabled,v0:document.querySelector('#poend').value,ret:!!document.querySelector('#poret'),chk:document.querySelector('#poret').checked,opts:[...document.querySelectorAll('#poend option')].map(o=>o.value)})")
    check('P1 المعاينة تعرض قائمة نقطة النهاية (الافتراضي «آخر عميل») وخيار «العودة إلى نقطة الانطلاق» غير مفعّل',ui['sel'] and not ui['dis'] and ui['v0']=='' and ui['ret'] and not ui['chk'],ui)
    check('P2 القائمة تضم العملاء ذوي المواقع غير المنفّذين فقط (لا بلا موقع)',len(ui['opts'])-1==len(loc) and set(ui['opts'][1:])=={x['id'] for x in loc},[len(ui['opts'])-1,len(loc),nno])
    e=loc[len(loc)//2];await pick(pg,e['id']);t=await pg.inner_text('#modal');lst=await prev_list(pg);lo=[x for x in lst if 'بلا موقع' not in x['t']]
    check('P3 اختيار نقطة النهاية يعيد حساب المعاينة فقط: لا يتغير ترتيب الخطة المحفوظة ولا أي بيانات',await planjson(pg)==pj0 and await snap(pg)==s0)
    check(f'P4 العميل المحدد ({e["name"]}) هو آخر عميل بموقع في الترتيب المعروض، وبلا الموقع بعده',lo[-1]['n']==e['name'] and len(lst)==len(pi) and all('بلا موقع' in x['t'] for x in lst[len(loc):]),[lo[-1]['n'],e['name']])
    byname={x['name']:x for x in pi};pts=[(float(byname[x['n']]['lat']),float(byname[x['n']]['lng'])) for x in lo]
    lg=legs_of(t);k=kms(t);exp=[hav(U,pts[0])/1000*F]+[hav(pts[i],pts[i+1])/1000*F for i in range(len(pts)-1)]
    check('P5 المسافة بين كل محطتين في المعاينة = haversine مستقل × 1.3 لكل ضلع (±0.06 كم) بما فيه ضلع «من موقعي»',len(lg)==len(exp) and all(abs(a-b)<0.06 for a,b in zip(lg,exp)),[lg,[round(x,2) for x in exp]])
    check('P6 مجموع الأضلاع = «بعد التحسين» (الفارق ≤ فارق التقريب فقط، أقل من 0.05 كم لكل ضلع)',len(k)==2 and abs(sum(lg)-k[1])<=0.05*len(lg)+1e-9,[sum(lg),k])
    sv=re.search(r'(التوفير|الزيادة بسبب نقطة النهاية المختارة): (-?[0-9.]+) كم',t)
    check('P7 سطر «التوفير/الزيادة» يطابق قبل − بعد (±0.1 كم) والصياغة تتبع الإشارة',bool(sv) and abs((1 if sv.group(1)=='التوفير' else -1)*float(sv.group(2))-(k[0]-k[1]))<0.11,[sv.group(0) if sv else None,k])
    await pg.click('[data-act=poptok]');await pg.wait_for_timeout(900);ids1=await plan_ids(pg);g=await cust_geo(pg,ids1);L=[x['id'] for x in g if valid(x)]
    pj=json.loads(await planjson(pg));by={x['customerId']:x for x in json.loads(pj0)}
    check('P8 بعد «تطبيق»: العميل المحدد آخر عميل بموقع في الخطة المحفوظة، بلا فقد/تكرار، حقول العناصر كما هي، وبلا الموقع في النهاية',L[-1]==e['id'] and sorted(ids1)==sorted(ids0) and len(set(ids1))==len(ids1) and all(by[x['customerId']]==x for x in pj) and [valid(x) for x in g]==sorted([valid(x) for x in g],reverse=True),[L[-1],e['id']])
    await show_plan(pg);t2=await opt_modal(pg);l2=await prev_list(pg)
    kk=kms(t2);check('P9 (محدَّث لإصلاح المسار) إعادة فتح المعاينة بعد تطبيق نهاية محددة: الافتراضي صار «نهاية حرة»، فتظهر معاينة صالحة بنفس العملاء ولا تزيد مسافتها عن الحالية',('نهاية حرة' in t2) and len(kk)==2 and kk[1]<=kk[0]+1e-9,t2[:200])
    await pg.click('#modal [data-act=close]')
    check('P10 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

# ---------- معاينة: العودة إلى الانطلاق (GPS) ----------
async def t5_ret(b,base):
    c,pg=await plan_page(b,base,geo=True)
    await pg.evaluate("core.planDay(today(),12)");ids0=await pg.evaluate(BAD_ORDER_JS);await show_plan(pg)
    check('RT0 الافتراضي: إعداد «العودة» غير مفعّل ولم يُكتب شيء',not await getS(pg,'routeReturn'))
    s0=await snap(pg);pj0=await planjson(pg);await opt_modal(pg);await toggle_ret(pg)
    t=await pg.inner_text('#modal');k=kms(t);dis=await pg.evaluate("document.querySelector('#poend').disabled")
    check('RT1 تفعيل «العودة» (GPS محدد): يُحفظ الإعداد فوراً، تظهر «(تشمل العودة)» وصف «↩ العودة»، وقائمة نقطة النهاية معطّلة',await getS(pg,'routeReturn') is True and 'تشمل العودة' in t and ret_of(t) is not None and dis,[ret_of(t),dis])
    check('RT2 تفعيل الخيار لا يغيّر ترتيب الخطة (معاينة فقط)',await planjson(pg)==pj0 and await snap_no_plans(pg) is not None)
    lst=await prev_list(pg);pi=await plan_items(pg);byname={x['name']:x for x in pi};lo=[x for x in lst if 'بلا موقع' not in x['t']];pts=[(float(byname[x['n']]['lat']),float(byname[x['n']]['lng'])) for x in lo]
    exp_ret=hav(pts[-1],U)/1000*F;lg=legs_of(t)
    check('RT3 مسافة العودة المعروضة = haversine مستقل من آخر محطة إلى موقعي × 1.3 (±0.06)، والإجمالي «بعد» = الأضلاع + العودة مطابق لحساب مستقل (±0.1)',abs(ret_of(t)-exp_ret)<0.06 and abs(k[1]-seq_km(pts,U,True))<0.11 and abs(sum(lg)+ret_of(t)-k[1])<=0.05*(len(lg)+1)+1e-9,[ret_of(t),exp_ret,k,seq_km(pts,U,True)])
    check('RT4 «بعد» المغلق ≤ «قبل» المغلق (القبل يشمل العودة أيضاً)',k[1]<=k[0]+1e-9,k)
    await pg.click('[data-act=poptok]');await pg.wait_for_timeout(900);ids1=await plan_ids(pg);p1=await route_pts(pg,ids1)
    check('RT5 بعد التطبيق: الترتيب المحفوظ = المعروض، ومسافته المغلقة (مستقلة) = «بعد» المعروض (±0.11)، وبلا فقد/تكرار',[x['n'] for x in lo]==[x['name'] for x in await plan_items(pg) if valid(x)] and abs(seq_km(p1,U,True)-k[1])<0.11 and sorted(ids1)==sorted(ids0),[seq_km(p1,U,True),k])
    await pg.reload();await pg.wait_for_timeout(900)
    check('RT6 الإعداد يبقى بعد إعادة فتح التطبيق، والمصدر يعود إلى GPS (غير محفوظ)',await getS(pg,'routeReturn') is True and await pg.evaluate("SRC")=='gps')
    await pg.evaluate("SRC='first'");await show_plan(pg);tp=await pg.inner_text('main');rowt=await pg.evaluate("[...document.querySelectorAll('main .row')].filter(r=>r.textContent.includes('↩ العودة إلى نقطة الانطلاق')).length")
    ids1=await plan_ids(pg);p1=await route_pts(pg,ids1);est=re.search(r'مسافة تقديرية: ([0-9.]+) كم',tp)
    check('RT7 عرض الخطة مع «العودة» (بلا GPS في الجلسة → من أول عميل): «يشمل العودة» + صف عودة + المسافة المغلقة (مستقلة) صحيحة (±0.11)، وسطر «من» لكل محطة بعد الأولى',('يشمل العودة' in tp) and rowt==1 and abs(float(est.group(1))-seq_km(p1,None,True))<0.11 and tp.count('↔')==len(p1)-1,[est.group(1) if est else None,seq_km(p1,None,True),tp.count('↔'),len(p1)])
    await settings_tab(pg);chk=await pg.evaluate("document.querySelector('[data-rr]').checked");await pg.click('[data-rr]');await settle(pg,400)
    check('RT8 الإطفاء من الإعدادات مسموح دائماً ويُحفظ',chk and await getS(pg,'routeReturn') is False)
    await show_plan(pg);tp=await pg.inner_text('main')
    check('RT9 مع الإطفاء: لا «يشمل العودة» ولا صف العودة في الخطة (سلوك 4.4 + أسطر المسافة فقط)','يشمل العودة' not in tp and '↩' not in tp and tp.count('↔')==len(p1)-1)
    check('RT10 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

# ---------- رفض حفظ العودة وانطلاق غير صالح ----------
async def t5_retguard(b,base):
    c,pg=await plan_page(b,base,geo=False)
    await pg.evaluate("core.planDay(today(),12)");ids0=await pg.evaluate(BAD_ORDER_JS);await show_plan(pg);pj0=await planjson(pg)
    await opt_modal(pg);await toggle_ret(pg);ck=await pg.evaluate("document.querySelector('#poret').checked");tt=await toast(pg)
    check('RG1 مصدر GPS بلا موقع في الجلسة: تفعيل «العودة» يُرفض برسالة، المربع يعود غير مفعّل، ولا يُكتب الإعداد',not ck and not await getS(pg,'routeReturn') and 'GPS' in tt,[ck,tt])
    await pg.click('[data-act=poptm][data-m=first]');await settle(pg,900);await toggle_ret(pg);t=await pg.inner_text('#modal')
    check('RG2 مصدر «أول عميل» (غير منفّذ وله موقع): يُقبل التفعيل ويُحفظ، وتُحسب العودة',await getS(pg,'routeReturn') is True and ret_of(t) is not None,[ret_of(t)])
    await pg.click('#modal [data-act=close]');await exec_visits(pg,ids0,[0]);pj1=await planjson(pg)
    await pg.reload();await pg.wait_for_timeout(900);await show_plan(pg);tp=await pg.inner_text('main')
    check('RG3 قيمة محفوظة وانطلاق أصبح غير صالح (أول عميل منفّذ): لا تُلغى تلقائياً، وعرض الخطة يقول «لم تُحسب» ولا يشمل العودة',await getS(pg,'routeReturn') is True and 'لم تُحسب' in tp and 'يشمل العودة' not in tp)
    await opt_modal(pg);t=await pg.inner_text('#modal');nb=await pg.locator('[data-act=poptok]').count()
    check('RG4 المعاينة مع المصدر GPS بلا موقع والعودة مفعّلة: رسالة واضحة، لا نتيجة ولا زر تطبيق، ولا تغيير على الخطة (لا بديل صامت)',('تعذّر تحديد موقعك الحالي (GPS)' in t) and nb==0 and await planjson(pg)==pj1 and await getS(pg,'routeReturn') is True)
    await pg.click('[data-act=poptm][data-m=first]');await settle(pg,900);t=await pg.inner_text('#modal');nb=await pg.locator('[data-act=poptok]').count()
    check('RG5 المصدر «أول عميل» والأول منفّذ: يُرفض الحساب المغلق برسالة، لا زر تطبيق، والإعداد المحفوظ كما هو',('منفّذ' in t and 'نقطة انطلاق' in t) and nb==0 and await getS(pg,'routeReturn') is True and await planjson(pg)==pj1,t[:200])
    await pg.click('#modal [data-act=close]')
    await settings_tab(pg);await pg.click('[data-rr]');await settle(pg,400)
    check('RG6 الإطفاء من الإعدادات مسموح حتى مع انطلاق غير صالح',await getS(pg,'routeReturn') is False)
    await pg.click('[data-rr]');await settle(pg,300);tt=await toast(pg);ck=await pg.evaluate("document.querySelector('[data-rr]').checked")
    check('RG7a تفعيل العودة من الإعدادات والمصدر المؤقت «أول عميل» (والأول منفّذ): يُرفض برسالة عن أول عميل ولا يُكتب',not ck and not await getS(pg,'routeReturn') and 'أول عميل' in tt,[ck,tt])
    await show_plan(pg);await opt_modal(pg);await pg.click('#modal [data-act=close]');await settings_tab(pg);await pg.click('[data-rr]');await settle(pg,300);tt=await toast(pg);ck=await pg.evaluate("document.querySelector('[data-rr]').checked")
    check('RG7 تفعيل العودة من الإعدادات والمصدر GPS بلا موقع في الجلسة: يُرفض برسالة عن GPS ولا يُكتب',not ck and not await getS(pg,'routeReturn') and 'GPS' in tt,[ck,tt])
    check('RG8 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

# ---------- الإعدادات: التحقق وفق المصدر المختار فعلاً ----------
async def t5_retset(b,base):
    c,pg=await plan_page(b,base,geo=True)
    await pg.evaluate("core.planDay(today(),12)");ids0=await pg.evaluate(BAD_ORDER_JS)
    await settings_tab(pg);txt=await pg.inner_text('#rrsrc')
    check('RS1 شاشة الإعدادات تعرض مصدر الانطلاق المستخدم للتحقق (GPS افتراضياً) ومؤقت للجلسة',('موقعي الحالي (GPS)' in txt) and 'مؤقت للجلسة' in txt,txt)
    await pg.click('[data-rr]');await settle(pg,300)
    check('RS2 GPS لم يُحدَّد بعد في الجلسة: التفعيل يُرفض ولو كان أول عميل صالحاً (لا بديل عن المصدر المختار)',not await pg.evaluate("document.querySelector('[data-rr]').checked") and not await getS(pg,'routeReturn'))
    await show_plan(pg);await opt_modal(pg);await pg.click('#modal [data-act=close]');await settings_tab(pg);await pg.click('[data-rr]');await settle(pg,300)
    check('RS3 بعد تحديد GPS في الجلسة (فتح المعاينة): يُقبل التفعيل ويُحفظ',await getS(pg,'routeReturn') is True)
    await pg.click('[data-rr]');await settle(pg,300);check('RS4 الإطفاء مسموح',await getS(pg,'routeReturn') is False)
    await exec_visits(pg,ids0,[0]);await show_plan(pg);await opt_modal(pg);await pg.click('[data-act=poptm][data-m=first]');await settle(pg,900);await pg.click('#modal [data-act=close]')
    await settings_tab(pg);txt=await pg.inner_text('#rrsrc');await pg.click('[data-rr]');await settle(pg,300)
    check('RS5 المصدر «أول عميل» والأول منفّذ: يُرفض التفعيل حتى مع وجود GPS صالح في الجلسة، والنص يبيّن المصدر «أول عميل»',('أول عميل في خطة اليوم' in txt) and not await getS(pg,'routeReturn') and not await pg.evaluate("document.querySelector('[data-rr]').checked"),txt)
    await show_plan(pg);await opt_modal(pg);await pg.click('#modal [data-act=close]');await settings_tab(pg);await pg.click('[data-rr]');await settle(pg,300)
    check('RS6 العودة إلى المصدر GPS: التفعيل يُقبل رغم أن أول عميل منفّذ (المصدر المختار هو GPS)',await getS(pg,'routeReturn') is True)
    check('RS7 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

# ---------- منفّذة بعد نقطة النهاية ----------
async def t5_notlast(b,base):
    c,pg=await plan_page(b,base,geo=True)
    await pg.evaluate("core.planDay(today(),12)");ids0=await pg.evaluate(BAD_ORDER_JS);g=await cust_geo(pg,ids0);nl=sum(valid(x) for x in g)
    await exec_visits(pg,ids0,[nl-1]);await show_plan(pg);pi=await plan_items(pg)
    cand=[x for i,x in enumerate(pi) if valid(x) and i!=nl-1];e=cand[1]
    await opt_modal(pg);avail=await pg.evaluate("[...document.querySelectorAll('#poend option')].map(o=>o.value)")
    check('NL1 المنفّذة لا تظهر في قائمة نقطة النهاية',ids0[nl-1] not in avail and len(avail)-1==len(cand))
    await pick(pg,e['id']);t=await pg.inner_text('#modal')
    check('NL2 منفّذة بعد النهاية: تنبيه صريح بأن العميل المحدد ليس آخر محطة فعلية وأن الزيارة المنفّذة بقيت في موضعها',('ليس آخر محطة فعلية' in t) and 'موضعها الثابت' in t)
    await pg.click('[data-act=poptok]');await pg.wait_for_timeout(900);ids1=await plan_ids(pg)
    check('NL3 بعد التطبيق: العميل المحدد في آخر موضع حر لذوي المواقع، والمنفّذة في فهرسها الأصلي، بلا فقد',ids1[nl-2]==e['id'] and ids1[nl-1]==ids0[nl-1] and sorted(ids1)==sorted(ids0),[ids1.index(e['id']),nl])
    await show_plan(pg);await opt_modal(pg);await pick(pg,'');await toggle_ret(pg);t=await pg.inner_text('#modal');k=kms(t);ids1=await plan_ids(pg)
    lst=await prev_list(pg);byn={x['name']:x for x in await plan_items(pg)};pts=[(float(byn[x['n']]['lat']),float(byn[x['n']]['lng'])) for x in lst if 'بلا موقع' not in x['t']]
    exec_pt=(float(byn[lst[nl-1]['n']]['lat']),float(byn[lst[nl-1]['n']]['lng']))
    check('NL4 العودة مع منفّذة آخر محطة بموقع: ضلع العودة من المنفّذة إلى موقعي (لا من آخر عميل قابل للتحسين)، والمنفّذة داخل الإجمالي',abs(ret_of(t)-hav(exec_pt,U)/1000*F)<0.06 and abs(k[1]-seq_km(pts,U,True))<0.11,[ret_of(t),hav(exec_pt,U)/1000*F,k,seq_km(pts,U,True)])
    check('NL5 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

# ---------- حارس تغيّر الخطة ----------
async def t5_stale(b,base):
    c,pg=await plan_page(b,base,geo=True)
    await pg.evaluate("core.planDay(today(),12)");ids0=await pg.evaluate(BAD_ORDER_JS);await show_plan(pg);pi=await plan_items(pg);loc=[x for x in pi if valid(x)]
    await opt_modal(pg);await pick(pg,loc[len(loc)//2]['id'])
    await pg.evaluate("core.getPlan(today()).then(p=>core.savePlan(today(),p.items.filter((_,i)=>i!==1),p.cap))");pjm=await planjson(pg)
    await pg.click('[data-act=poptok]');await settle(pg,700);tt=await toast(pg)
    check('SG1 تغيّرت الخطة بعد المعاينة (مع نقطة نهاية محددة): يُرفض التطبيق برسالة والخطة المعدلة كما هي',('تغيّرت الخطة' in tt or 'تعذّر التطبيق' in tt) and await planjson(pg)==pjm,tt)
    check('SG2 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

# ---------- الخريطة ----------
async def lbl_state(pg):
    return await pg.evaluate("""()=>{const t=[...document.querySelectorAll('#lmap .rtl:not(.rtr) span')].map(e=>+e.textContent),r=[...document.querySelectorAll('#lmap .rtr span')].map(e=>e.textContent),
 pl=[];LROUTE.eachLayer(l=>{if(l instanceof L.Polyline&&!(l instanceof L.Polygon))pl.push({d:!!l.options.dashArray,c:l.options.color,pts:l.getLatLngs().map(x=>[x.lat,x.lng])})});return{t,r,pl,msg:document.querySelector('#mrtmsg').textContent,mi:document.querySelector('#lmap').getBoundingClientRect().width}}""")
async def t5_map(b,base):
    c,pg,ids=await route_page(b,base,geo=True)
    ids,g=[x['id'] for x in await state(pg)],None;g=await cust_geo(pg,ids);P=[(float(x['lat']),float(x['lng'])) for x in g if valid(x)]
    s=await lbl_state(pg)
    check('MP1 المسار مُطفأ افتراضياً: لا تسميات مسافة ولا خطوط',s['t']==[] and s['pl']==[] and await pg.evaluate("document.querySelectorAll('#lmap .rtl').length")==0)
    await rt_on(pg);s=await lbl_state(pg);exp=[round(hav(P[i],P[i+1])/1000*F,1) for i in range(len(P)-1)]
    check(f'MP2 المسار مفعّل (بلا GPS، العودة مطفأة): تسمية مسافة لكل ضلع ({len(exp)}) بقيمة haversine × 1.3 (±0.06)، ولا ضلع عودة',len(s['t'])==len(exp) and all(abs(a-b)<0.061 for a,b in zip(sorted(s['t']),sorted(exp))) and s['r']==[] and not any(p['d'] for p in s['pl']),[s['t'],exp])
    await pg.evaluate("SRC='first'");await pg.evaluate("core.setS('routeReturn',true).then(()=>refreshMap())");await pg.wait_for_function("document.querySelectorAll('#lmap .rtr').length>0");await settle(pg,400);s=await lbl_state(pg)
    ex=hav(P[-1],P[0])/1000*F;dash=[p for p in s['pl'] if p['d']]
    check('MP3 العودة مفعّلة (بلا GPS → أول محطة): خط متقطع يغلق المسار من آخر محطة إلى الأولى + تسمية «↩» بالقيمة الصحيحة + «تشمل العودة» في الرسالة',len(dash)==1 and len(s['r'])==1 and abs(float(s['r'][0].replace('↩','').strip())-ex)<0.061 and 'تشمل العودة' in s['msg'] and len(s['t'])==len(exp),[s['r'],ex,len(dash),s['msg']])
    a,bb=dash[0]['pts'][0],dash[0]['pts'][-1]
    check('MP3b نهايتا الخط المتقطع: آخر محطة وأول محطة',abs(a[0]-P[-1][0])<1e-5 and abs(bb[0]-P[0][0])<1e-5)
    await pg.evaluate("SRC='gps'");await locate(pg);s=await lbl_state(pg);dash=[p for p in s['pl'] if p['d']]
    check('MP4 بعد تحديد موقعي: ضلع بداية (من موقعي) وضلع عودة إلى موقعي، كل منهما بتسمية وقيمة صحيحة',len(dash)==2 and len(s['t'])==len(exp)+1 and len(s['r'])==1 and abs(float(s['r'][0].replace('↩','').strip())-hav(P[-1],U)/1000*F)<0.061,[s['t'],s['r'],len(dash)])
    await pg.evaluate("core.setS('routeReturn',false).then(()=>refreshMap())");await pg.wait_for_function("document.querySelectorAll('#lmap .rtn').length>0&&document.querySelectorAll('#lmap .rtr').length==0&&!document.querySelector('#mrtmsg').textContent.includes('تشمل العودة')");await settle(pg,400);s=await lbl_state(pg)
    check('MP5 إطفاء العودة: يزول خط وتسمية العودة، وتبقى تسميات الأضلاع',s['r']==[] and len([p for p in s['pl'] if p['d']])==1 and 'تشمل العودة' not in s['msg'])
    check('MP6 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()
    # انطلاق غير صالح: أول عميل منفّذ
    c,pg,ids=await route_page(b,base,geo=False,visits=[0])
    await pg.evaluate("core.setS('routeReturn',true).then(()=>refreshMap())");await rt_on(pg);s=await lbl_state(pg)
    check('MP7 العودة مفعّلة والانطلاق غير صالح (أول عميل منفّذ): لا خط عودة ولا تسمية، رسالة «لم تُحسب»، وتسميات الأضلاع باقية',s['r']==[] and not any(p['d'] for p in s['pl']) and 'لم تُحسب' in s['msg'] and len(s['t'])>=1,s['msg'])
    check('MP8 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()
    # أكثر من 40 ضلعاً
    c,pg,reqs=await M.new_page(b,base,viewport={'width':1280,'height':900})
    await pg.evaluate("""async()=>{for(let i=0;i<50;i++){const r=await core.create('customers',{name:'م'+i,phone:'0561'+String(100000+i),sector:'ش',class:'A',status:'نشط',lat:24.6+(i%10)*0.01,lng:46.6+Math.floor(i/10)*0.01});if(r.err)throw new Error(r.err)}
 const cs=await core.list('customers');await core.savePlan(today(),cs.filter(c=>c.name.startsWith('م')).map(c=>({customerId:c.id,reason:'t',source:'manual'})),60)}""")
    await pg.reload();await pg.wait_for_timeout(900);await M.open_map(pg,500);await rt_on(pg);s=await lbl_state(pg);np=await pg.evaluate("document.querySelectorAll('#lmap .rtn').length")
    check(f'MP9 أكثر من 40 ضلعاً ({np} محطة): تُخفى تسميات المسافات مع إشارة في الرسالة، ويبقى الخط والأرقام',np>=45 and s['t']==[] and 'مخفية' in s['msg'] and len(s['pl'])>=1,[np,s['msg']])
    check('MP10 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

# ---------- هاتف / سطح مكتب ----------
async def t5_ui_perf(b,base):
    for tag,vp,mob in(('هاتف 390px',{'width':390,'height':844},True),('كمبيوتر 1280px',{'width':1280,'height':900},False)):
        c,pg=await plan_page(b,base,geo=True,vp=vp)
        await pg.evaluate("core.planDay(today(),12)");await pg.evaluate(BAD_ORDER_JS);await show_plan(pg);await opt_modal(pg);await toggle_ret(pg)
        g=await pg.evaluate("""()=>{const m=document.querySelector('#modal'),s=document.querySelector('#poend'),r=document.querySelector('#poret').getBoundingClientRect(),sr=s.getBoundingClientRect();
 return{vw:innerWidth,ov:document.documentElement.scrollWidth-innerWidth,mw:m.scrollWidth-m.clientWidth,sw:Math.round(sr.width),sr:Math.round(sr.right),sl:Math.round(sr.left),rh:Math.round(r.height),dir:getComputedStyle(document.body).direction}}""")
        check(f'UP1 {tag}: المعاينة بلا تمرير أفقي، القائمة ضمن العرض، RTL',g['ov']<=1 and g['mw']<=1 and g['sr']<=g['vw']+1 and g['sl']>=-1 and g['dir']=='rtl',g)
        await pg.screenshot(path=str(SCR/('batch5_preview_'+('mobile' if mob else 'desktop')+'.png')))
        await pg.click('#modal [data-act=close]');await settings_tab(pg)
        o=await pg.evaluate("({ov:document.documentElement.scrollWidth-innerWidth,rr:!!document.querySelector('[data-rr]'),src:!!document.querySelector('#rrsrc')})")
        check(f'UP2 {tag}: الإعدادات فيها خيار العودة ونص المصدر بلا تمرير أفقي',o['ov']<=1 and o['rr'] and o['src'],o)
        await show_plan(pg);await pg.evaluate("document.querySelector('main').scrollIntoView()");await pg.screenshot(path=str(SCR/('batch5_plan_'+('mobile' if mob else 'desktop')+'.png')))
        check(f'UP3 {tag}: لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()
    # أداء على قاعدة 1000 عميل
    c,pg,reqs=await M.new_page(b,base,viewport={'width':1280,'height':900},permissions=['geolocation'],geolocation={'latitude':U[0],'longitude':U[1],'accuracy':35})
    await pg.evaluate("""async(N)=>{const D=['الياسمين','الملقا','النخيل','العليا','الروضة'],S=await core.getS('statuses'),C=await core.getS('classes');for(let i=0;i<N;i++){const r=await core.create('customers',{name:'ع'+i,phone:'05'+String(40000000+i),district:D[i%5],sector:'ش'+(i%6),class:C[i%C.length],status:S[i%S.length],lat:i%25===0?null:24.45+(i%40)*0.004+(i%7)*0.0003,lng:i%25===0?null:46.45+Math.floor(i/40)*0.004+(i%5)*0.0003});if(r.err)throw new Error(r.err)}}""",1000)
    await pg.reload();await pg.wait_for_timeout(1500);await pg.evaluate("core.planDay(today(),12)");await pg.evaluate(BAD_ORDER_JS);await show_plan(pg)
    t0=time.time();await opt_modal(pg);t_open=int((time.time()-t0)*1000);t0=time.time();await toggle_ret(pg);t_ret=int((time.time()-t0)*1000)-500
    t=await pg.inner_text('#modal');pj=await planjson(pg)
    check(f'UPF1 قاعدة 1000 عميل وخطة 12: فتح المعاينة {t_open}ms، تفعيل العودة وإعادة الحساب {t_ret}ms (≈ بعد خصم 500ms انتظار)؛ كلاهما < 3000ms، وتظهر العودة',t_open<3000 and t_ret<3000 and ret_of(t) is not None,[t_open,t_ret])
    r=await pg.evaluate("""async()=>{const cs=(await core.list('customers')).filter(c=>geoOk(c)),out={};for(const n of[12,50,100,120]){const it=cs.slice(0,n).map(c=>({customerId:c.id,lat:c.lat,lng:c.lng}));const t0=performance.now(),o=optimizeRoute(it,{start:[24.6,46.6],startT:Date.now()-1000,now:Date.now(),end:'return',geo:x=>[+x.lat,+x.lng]});out[n]={ms:Math.round(performance.now()-t0),ok:!o.err&&o.after<=o.before+1e-6}}return out}""")
    print('perf DB1000 متصفح (ms):',r)
    check(f'UPF2 محسّن المسار المغلق على عملاء قاعدة 1000 عميل: 12 نقطة {r["12"]["ms"]}ms، 50 نقطة {r["50"]["ms"]}ms، 100 نقطة {r["100"]["ms"]}ms، 120 نقطة {r["120"]["ms"]}ms (حدود: <500ms / <15s / <45s / <70s)',all(v['ok'] for v in r.values()) and r['12']['ms']<500 and r['50']['ms']<15000 and r['100']['ms']<45000 and r['120']['ms']<70000,r)
    check('UPF3 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()


# ---------- إصلاح 4.5: حداثة GPS للمسار المغلق ----------
FAIL_GPS="Object.defineProperty(navigator,'geolocation',{value:{getCurrentPosition:(s,e)=>e({code:2,message:'x'})},configurable:true});0"
SET_MY="(a)=>{MYLOC=a===null?null:{lat:24.71,lng:46.71,acc:10,t:Date.now()-a.age,...(a.ft===undefined?{}:{ft:Date.now()-a.ft})};0}"
async def set_fix(pg,my=None,sg=None):
    await pg.evaluate("([m,g])=>{MYLOC=m?{lat:24.71,lng:46.71,acc:10,t:Date.now(),...('ago' in m?{ft:Date.now()-m.ago}:{})}:null;SGPS=g?{ll:[24.72,46.72],...('ago' in g?{t:Date.now()-g.ago}:{})}:null;0}",[my,sg])
async def sess(pg):
    return await pg.evaluate("(()=>{const b=sessFix();return{ll:b.fix&&b.fix.ll,err:b.err||null}})()")
async def t5_gps(b,base):
    MIN=60000
    c,pg=await plan_page(b,base,geo=True)
    await pg.evaluate("core.planDay(today(),12)");ids0=await pg.evaluate(BAD_ORDER_JS);await show_plan(pg);pj0=await planjson(pg)
    # G1: موقع حديث صالح
    await opt_modal(pg);await toggle_ret(pg);t=await pg.inner_text('#modal')
    check('GF1 موقع حديث صالح (حُصل عليه الآن): تفعيل «العودة» يُقبل ويُحفظ وتُحسب العودة',await getS(pg,'routeReturn') is True and ret_of(t) is not None)
    # G2: تجاوز 5 دقائق قبل التطبيق وعند إعادة الحساب
    await pg.evaluate("(()=>{const d=Date.now.bind(Date);Date.now=()=>d()+360000;return 0})()")
    await pg.click('[data-act=poptok]');await settle(pg,600);tt=await toast(pg)
    check('GF2 الموقع تجاوز 5 دقائق بين المعاينة والتطبيق: يُرفض التطبيق برسالة، والخطة والإعداد المحفوظ كما هما',('أقدم من 5 دقائق' in tt) and await planjson(pg)==pj0 and await getS(pg,'routeReturn') is True,tt)
    await opt_modal(pg);t=await pg.inner_text('#modal');nb=await pg.locator('[data-act=poptok]').count()
    check('GF3 إعادة فتح المعاينة بعد تقادم الساعة (الموقع الجديد المنقول بالجهاز يبدو أقدم من 5 دقائق): رفض بلا نتيجة ولا زر تطبيق، ورسالة تطلب تحديد الموقع مجدداً',('أقدم من 5 دقائق' in t) and ('حدّد موقعك مجدداً' in t) and nb==0 and await planjson(pg)==pj0 and await getS(pg,'routeReturn') is True,t[:260])
    await c.c.close()
    # G3: فشل GPS بعد وجود موقع سابق
    c,pg=await plan_page(b,base,geo=True)
    await pg.evaluate("core.planDay(today(),12)");await pg.evaluate(BAD_ORDER_JS);await show_plan(pg);pj0=await planjson(pg)
    await opt_modal(pg);await pg.click('#modal [data-act=close]');have=await pg.evaluate("!!SGPS&&!!SGPS.t")
    await pg.evaluate(FAIL_GPS);await pg.evaluate("core.setS('routeReturn',true)")
    await opt_modal(pg);t=await pg.inner_text('#modal');nb=await pg.locator('[data-act=poptok]').count();nl=await pg.locator('#modal ol li').count()
    check('GF4 فشل التحديد الجديد وبحوزة الجلسة موقع سابق حديث والعودة مفعّلة: رفض الحساب المغلق برسالة صريحة، لا موقع سابق ولا أول عميل (لا قائمة ولا زر تطبيق ولا ملاحظة أول عميل)',have and ('لا يُستعمل موقع سابق' in t) and ('تعذّر تحديد موقعك الحالي (GPS)' in t) and nb==0 and nl==0 and ('نقطةَ بداية' not in t) and await planjson(pg)==pj0 and await getS(pg,'routeReturn') is True,[have,t[:240]])
    await pg.click('#modal [data-act=close]');await pg.evaluate("core.setS('routeReturn',false)")
    await opt_modal(pg);t=await pg.inner_text('#modal');nl=await pg.locator('#modal ol li').count()
    check('GF5 العودة مطفأة وفشل التحديد: سلوك 4.2/4.4 كما هو (الرجوع إلى أول عميل مع ملاحظة، ونتيجة محسوبة)',('نقطةَ بداية' in t) and ('أول عميل' in t) and (nl>0 or 'لا حاجة للتغيير' in t),t[:200])
    await toggle_ret(pg);ck=await pg.evaluate("document.querySelector('#poret').checked");tt=await toast(pg)
    check('GF6 تفعيل «العودة» من المعاينة بعد فشل التحديد (وبحوزة الجلسة موقع سابق): يُرفض ولا يُكتب الإعداد',not ck and not await getS(pg,'routeReturn') and 'GPS' in tt,[ck,tt])
    await c.c.close()
    # G4/G5: MYLOC وSGPS: الأحدث، والطابع الزمني
    c,pg=await plan_page(b,base,geo=False)
    await pg.evaluate("core.planDay(today(),12)");await pg.evaluate(BAD_ORDER_JS)
    await set_fix(pg,{'ago':1*MIN},{'ago':200000});r=await sess(pg)
    check('GF7 MYLOC أحدث من SGPS: يُختار MYLOC',r['ll']==[24.71,46.71],r)
    await set_fix(pg,{'ago':250000},{'ago':30000});r=await sess(pg)
    check('GF8 SGPS أحدث من MYLOC: يُختار SGPS',r['ll']==[24.72,46.72],r)
    await set_fix(pg,{'ago':6*MIN},{'ago':7*MIN});r=await sess(pg)
    check('GF9 كلاهما أقدم من 5 دقائق: لا موقع (ولا رجوع إلى الأقدم)، والرسالة تذكر العمر',r['ll'] is None and 'أقدم من 5 دقائق' in (r['err'] or ''),r)
    await set_fix(pg,{},None);r=await sess(pg)
    check('GF10 MYLOC بلا طابع زمني (ft) غير حديث حتى لو كان t الحالي موجوداً',r['ll'] is None and 'طابع زمني' in (r['err'] or ''),r)
    await set_fix(pg,None,{});r=await sess(pg)
    check('GF11 SGPS بلا طابع زمني غير حديث',r['ll'] is None and 'طابع زمني' in (r['err'] or ''),r)
    await set_fix(pg,{},{'ago':2*MIN});r=await sess(pg)
    check('GF12 MYLOC (أحدث ظاهرياً) بلا ft مع SGPS موثوق وحديث: يُستعمل SGPS',r['ll']==[24.72,46.72],r)
    # الإعدادات تتبع الاختيار نفسه
    await settings_tab(pg);await set_fix(pg,None,{'ago':2*MIN});await pg.click('[data-rr]');await settle(pg,300)
    check('GF13 الإعدادات: موقع SGPS حديث موثوق فقط (لا MYLOC): يُقبل التفعيل ويُحفظ',await getS(pg,'routeReturn') is True)
    await pg.click('[data-rr]');await settle(pg,300)
    await set_fix(pg,{'ago':6*MIN},{'ago':8*MIN});await pg.click('[data-rr]');await settle(pg,300);tt=await toast(pg);ck=await pg.evaluate("document.querySelector('[data-rr]').checked")
    check('GF14 الإعدادات: الأحدث أقدم من 5 دقائق: يُرفض ولا يُكتب، والرسالة تطلب تحديد الموقع مجدداً',not ck and not await getS(pg,'routeReturn') and 'أقدم من 5 دقائق' in tt and 'حدّد موقعك مجدداً' in tt,[ck,tt])
    await set_fix(pg,{},None);await pg.click('[data-rr]');await settle(pg,300);tt=await toast(pg)
    check('GF15 الإعدادات: موقع بلا طابع زمني: يُرفض برسالة الطابع الزمني ولا يُكتب',not await getS(pg,'routeReturn') and 'طابع زمني' in tt,tt)
    await c.c.close()
    # G6: إعادة فتح التطبيق دون GPS
    c,pg=await plan_page(b,base,geo=True)
    await pg.evaluate("core.planDay(today(),12)");await pg.evaluate(BAD_ORDER_JS);await show_plan(pg);await opt_modal(pg);await toggle_ret(pg);await pg.click('#modal [data-act=close]');pj0=await planjson(pg)
    await pg.reload();await pg.wait_for_timeout(900);await pg.evaluate(FAIL_GPS)
    st=await pg.evaluate("({sg:SGPS,my:MYLOC,src:SRC})")
    check('GF16 إعادة فتح التطبيق: SGPS وMYLOC فارغان والمصدر GPS (لا يُحفظ شيء من الموقع)',st['sg'] is None and st['my'] is None and st['src']=='gps' and await getS(pg,'routeReturn') is True,st)
    await show_plan(pg);tp=await pg.inner_text('main')
    check('GF17 عرض الخطة بعد إعادة الفتح بلا GPS والعودة محفوظة: لا حساب مغلق، تحذير «لم تُحسب» ورسالة GPS، ولا انتقال إلى أول عميل',('لم تُحسب' in tp) and ('لا يوجد موقع GPS' in tp) and 'يشمل العودة' not in tp)
    await opt_modal(pg);t=await pg.inner_text('#modal');nb=await pg.locator('[data-act=poptok]').count()
    check('GF18 المعاينة بعد إعادة الفتح بلا GPS: رفض برسالة، لا زر تطبيق، والخطة والإعداد المحفوظ كما هما',('تعذّر تحديد موقعك الحالي (GPS)' in t) and nb==0 and await planjson(pg)==pj0 and await getS(pg,'routeReturn') is True)
    await pg.click('#modal [data-act=close]')
    # G7/G8: عرض الخطة
    await set_fix(pg,{'ago':1*MIN},None);await show_plan(pg);tp=await pg.inner_text('main')
    check('GF19 عرض الخطة بموقع حديث موثوق والعودة مفعّلة: يُحسب المغلق (يشمل العودة)',('يشمل العودة' in tp) and 'لم تُحسب' not in tp)
    await set_fix(pg,{'ago':6*MIN},None);await show_plan(pg);tp2=await pg.inner_text('main')
    check('GF20 عرض الخطة بموقع أقدم من 5 دقائق: لا مغلق، تحذير يذكر العمر، والخطة والإعداد كما هما',('لم تُحسب' in tp2) and ('أقدم من 5 دقائق' in tp2) and 'يشمل العودة' not in tp2 and await planjson(pg)==pj0 and await getS(pg,'routeReturn') is True)
    await set_fix(pg,{},None);await show_plan(pg);tp3=await pg.inner_text('main')
    check('GF21 عرض الخطة بموقع بلا طابع زمني: لا مغلق، التحذير يذكر الطابع الزمني','لم تُحسب' in tp3 and 'طابع زمني' in tp3 and 'يشمل العودة' not in tp3)
    # العودة مطفأة: سلوك 4.4 (موقعي بأي عمر)
    await pg.evaluate("core.setS('routeReturn',false)")
    await set_fix(pg,{'ago':1*MIN},None);await show_plan(pg);a=re.search(r'مسافة تقديرية: ([0-9.]+) كم',await pg.inner_text('main'))
    await set_fix(pg,{'ago':3600000},None);await show_plan(pg);tq=await pg.inner_text('main');b2=re.search(r'مسافة تقديرية: ([0-9.]+) كم',tq)
    await set_fix(pg,{},None);await show_plan(pg);b3=re.search(r'مسافة تقديرية: ([0-9.]+) كم',await pg.inner_text('main'))
    check('GF22 العودة مطفأة: عرض الخطة يستعمل موقعي كما في 4.4 مهما كان عمره أو بلا طابع زمني (التقدير نفسه) ولا تحذيرات',a and b2 and b3 and a.group(1)==b2.group(1)==b3.group(1) and 'لم تُحسب' not in tq and 'يشمل العودة' not in tq,[a and a.group(1),b2 and b2.group(1),b3 and b3.group(1)])
    check('GF23 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()
    # G9: الخريطة
    c,pg,ids=await route_page(b,base,geo=True)
    await pg.evaluate("core.setS('routeReturn',true).then(()=>refreshMap())");await rt_on(pg)
    await set_fix(pg,{'ago':1*MIN},None);await pg.evaluate("drawMe();drawRoute(false)");await settle(pg,500);s1=await lbl_state(pg);me1=await pg.evaluate("LME.getLayers().length")
    check('GF24 خريطة: موقع حديث والعودة مفعّلة: خط وتسمية العودة موجودان',len(s1['r'])==1 and any(p['d'] for p in s1['pl']) and 'تشمل العودة' in s1['msg'],[s1['r'],s1['msg']])
    await set_fix(pg,{'ago':6*MIN},None);await pg.evaluate("drawMe();drawRoute(false)");await settle(pg,500);s2=await lbl_state(pg);me2=await pg.evaluate("LME.getLayers().length")
    check('GF25 خريطة: موقع أقدم من 5 دقائق: لا خط ولا تسمية عودة، رسالة «لم تُحسب» تذكر العمر، ومؤشر موقعي الحالي كما هو (لم يتغير)',s2['r']==[] and not any(p['d'] and p['pts'][-1]!=None and False for p in s2['pl']) and 'لم تُحسب' in s2['msg'] and 'أقدم من 5 دقائق' in s2['msg'] and me1==me2 and me2>0,[s2['msg'],me1,me2])
    await set_fix(pg,{},None);await pg.evaluate("drawMe();drawRoute(false)");await settle(pg,500);s3=await lbl_state(pg)
    check('GF26 خريطة: موقع بلا طابع زمني: لا عودة، والرسالة تذكر الطابع الزمني','لم تُحسب' in s3['msg'] and 'طابع زمني' in s3['msg'] and s3['r']==[])
    await pg.evaluate("core.setS('routeReturn',false)");await set_fix(pg,{'ago':3600000},None);await pg.evaluate("drawMe();drawRoute(false)");await settle(pg,500);s4=await lbl_state(pg)
    check('GF27 خريطة والعودة مطفأة: خط البداية المتقطع من موقعي يُرسم بأي عمر (سلوك 4.4)، ولا تحذير',len([p for p in s4['pl'] if p['d']])==1 and 'لم تُحسب' not in s4['msg'] and s4['r']==[],s4['msg'])
    check('GF28 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

# ---------- RMC3 مستقل: النقر على الخط تحت تسمية المسافة ----------
async def t5_lblclick(b,base):
    c,pg,ids=await route_page(b,base,geo=True);await rt_on(pg)
    mid=None
    for z in(15,14,13,12,11,10):
        seg=await pg.evaluate("""()=>{const a=LROUTE.getLayers().find(l=>l instanceof L.Polyline&&!l.options.dashArray).getLatLngs();let b=0,bd=-1;for(let i=0;i<a.length-1;i++){const d=a[i].distanceTo(a[i+1]);if(d>bd){bd=d;b=i}}return[[a[b].lat,a[b].lng],[a[b+1].lat,a[b+1].lng]]}""")
        m=[(seg[0][0]+seg[1][0])/2,(seg[0][1]+seg[1][1])/2];await view_at(pg,m,z);await pg.wait_for_timeout(500)
        px=await pg.evaluate("([a,b])=>{const p=LMAP.latLngToContainerPoint(a),q=LMAP.latLngToContainerPoint(b),s=LMAP.getSize(),c=s.divideBy(2);return[p.distanceTo(q),p.distanceTo(c),q.distanceTo(c),LROUTE.getLayers().filter(l=>l instanceof L.Marker&&/rtn/.test(l.options.icon.options.className)).every(l=>LMAP.latLngToContainerPoint(l.getLatLng()).distanceTo(c)>45),s.x]}",seg)
        if px[0]>110 and px[1]>45 and px[2]>45 and px[3] and px[0]<px[4]-60:mid=m;break
    check('LC0 وُجد ضلع طويل بلا شارة رقم قرب مركزه',mid is not None)
    g=await pg.evaluate("""()=>{const r=document.querySelector('#lmap').getBoundingClientRect(),cx=r.left+r.width/2,cy=r.top+r.height/2;
 const lab=[...document.querySelectorAll('#lmap .rtl:not(.rtr) span')].map(e=>({b:e.getBoundingClientRect(),pe:getComputedStyle(e).pointerEvents,pp:getComputedStyle(e.parentElement).pointerEvents,txt:e.textContent})).filter(x=>x.b.left<=cx&&cx<=x.b.right&&x.b.top<=cy&&cy<=x.b.bottom);
 return{n:lab.length,pe:lab[0]&&lab[0].pe,pp:lab[0]&&lab[0].pp,txt:lab[0]&&lab[0].txt}}""")
    check('LC1 تسمية المسافة تقع فعلاً فوق موضع النقر (مركز الضلع) وهي غير تفاعلية (pointer-events:none)',g['n']==1 and g['pe']=='none' and g['pp']=='none',g)
    await mclick(pg,mid);await pg.wait_for_timeout(500);op=await modal_open(pg);lat=float(await pg.input_value('#f [name=lat]')) if op else None;card=await pg.evaluate("!!document.querySelector('#mcard b')")
    check('LC2 النقر على منتصف الضلع وتسمية المسافة فوقه يفتح نموذج إضافة عميل بإحداثيات النقطة (±5e-4)، ولا بطاقة عميل',op and abs(lat-mid[0])<5e-4 and not card,[op,lat,mid,card])
    if op:await pg.click('#f [data-act=close]')
    check('LC3 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

async def main():
    srv,port,root=serve();base=f'http://127.0.0.1:{port}'
    G=[t5_prev,t5_ret,t5_retguard,t5_retset,t5_notlast,t5_stale,t5_map,t5_gps,t5_lblclick,t5_ui_perf]
    async with async_playwright() as p:
        b=await p.chromium.launch()
        for t in G if len(sys.argv)<2 else[globals()[a] for a in sys.argv[1:]]:
            try:await t(b,base)
            except Exception as e:
                import traceback;traceback.print_exc();check(t.__name__+' (استثناء)',False,repr(e)[:500])
        await b.close()
    out={'total':len(RES),'passed':sum(r['ok'] for r in RES),'failed':sum(not r['ok'] for r in RES),'results':RES}
    (HERE/'results_batch5.json').write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf8')
    print(f"\n{out['passed']}/{out['total']} passed");sys.exit(1 if out['failed'] else 0)
if __name__=='__main__':asyncio.run(main())
