#!/usr/bin/env python3
"""اختبارات المرحلة 4 (تحسين المسارات). 4.1: محرك الترتيب (أقرب جار + 2-opt/Or-opt) وتقدير المسافة والزمن والإعدادات.
القيم المرجعية للمسافة تُحسب في بايثون (haversine) مستقلةً عن dist في التطبيق؛ والحل الأمثل بالقوة الغاشمة داخل الصفحة على منطق routeLenM نفسه (المقارنة تخص الترتيب لا المعايرة)."""
import asyncio,json,math,re,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import run_map_tests as M
import run_tests as R
from run_tests import *
from run_batch3_tests import hav,off,U,seed_js,PTS,errs,locate,view_at,mclick,set_area,A_names,near_names,exp_circle,modal_open,drag_pin,fill_form
check=R.check

JS_LIB="""
const rnd=s=>()=>{s|=0;s=s+0x6D2B79F5|0;let t=Math.imul(s^s>>>15,1|s);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296};
const perms=a=>a.length<=1?[a]:a.flatMap((x,i)=>perms(a.slice(0,i).concat(a.slice(i+1))).map(p=>[x,...p]));
const mkpts=(r,n)=>Array.from({length:n},(_,i)=>({id:i,lat:24.6+r()*0.2,lng:46.6+r()*0.2}));
"""

async def lib_page(b,base):
    c,pg,reqs=await M.new_page(b,base,viewport={'width':1280,'height':900});return c,pg

async def t_route_unit(b,base):
    c,pg=await lib_page(b,base)
    # 1) مقارنة بالحل الأمثل (قوة غاشمة) على 6-8 نقاط، ثلاث أوضاع
    r=await pg.evaluate("(()=>{"+JS_LIB+"""
 const out={};const modes=['gps_free','gps_fixend','first_fixend'];
 for(const mode of modes){const R=rnd(mode.length*977+5),gaps=[];let opt=0,worse=0,N=0;
  for(let k=0;k<120;k++){const n=6+(k%3),pts=mkpts(R,n),start=mode.startsWith('gps')?[24.6+R()*0.2,46.6+R()*0.2]:null;
   const o=optimizeRoute(pts,{start,fixEnd:mode!=='gps_free'});
   let best=1e18;
   if(mode==='gps_free')for(const p of perms(pts)){const l=routeLenM(p,start);if(l<best)best=l}
   else if(mode==='gps_fixend'){const last=pts[n-1];for(const p of perms(pts.slice(0,n-1))){const l=routeLenM([...p,last],start);if(l<best)best=l}}
   else{const f=pts[0],last=pts[n-1];for(const p of perms(pts.slice(1,n-1))){const l=routeLenM([f,...p,last],null);if(l<best)best=l}}
   const gap=(o.after-best)/best;gaps.push(gap);N++;if(gap<1e-9)opt++;if(o.after>o.before+1e-6)worse++;if(o.after<best-1e-6)throw new Error('after<optimum '+mode)}
  out[mode]={N,opt,worse,mean:gaps.reduce((a,b)=>a+b,0)/N,max:Math.max(...gaps)}}
 return out})()""")
    for m,v in r.items():
        check(f'RU1 {m}: 2-opt/Or-opt مقابل الأمثل بالقوة الغاشمة (6–8 نقاط، {v["N"]} حالة): أمثل في {v["opt"]}، متوسط الفجوة {v["mean"]*100:.2f}%، أقصى {v["max"]*100:.1f}%، ولا نتيجة أسوأ من الأصل',v['worse']==0 and v['mean']<0.01 and v['max']<0.15 and v['opt']/v['N']>=0.8,v)
    # 2) ثوابت: لا فقد/تكرار، المنفَّذة في مواضعها، البداية والنهاية، بلا الموقع في آخر الأماكن الحرة
    r=await pg.evaluate("(()=>{"+JS_LIB+"""
 const R=rnd(4242),bad=[];let tot=0,chg=0,kept=0;
 for(let k=0;k<500;k++){const n=1+Math.floor(R()*16),pts=mkpts(R,n);
  pts.forEach(p=>{const u=R();p.done=u<0.15;if(u>=0.15&&u<0.3){if(R()<0.5){p.lat=null;p.lng=null}else if(R()<0.5){p.lat=0;p.lng=0}else{p.lat='';p.lng=''}}});
  const start=R()<0.5?[24.6+R()*0.2,46.6+R()*0.2]:null,fixEnd=R()<0.7;
  const o=optimizeRoute(pts,{start,fixEnd,isDone:x=>x.done});tot++;if(o.changed)chg++;if(o.kept)kept++;const res=o.order,why=[];
  if(res.length!==n||new Set(res.map(x=>x.id)).size!==n||!res.every(x=>pts.includes(x)))why.push('fold/dup');
  pts.forEach((p,i)=>{if(p.done&&res[i]!==p)why.push('done moved '+i)});
  if(o.kept){if(!res.every((x,i)=>x===pts[i])||o.after!==o.before)why.push('kept!=orig');if(why.length)bad.push([k,n,why.join(',')]);continue}
  const free=[];for(let i=0;i<n;i++)if(!pts[i].done)free.push(i);
  const mov=pts.filter(x=>!x.done&&geoOk(x)),nl=pts.filter(x=>!x.done&&!geoOk(x));
  nl.forEach((x,k)=>{if(res[free[free.length-nl.length+k]]!==x)why.push('noloc not trailing')});
  const slots=free.slice(0,mov.length);
  if(!start&&mov.length&&pts.indexOf(mov[0])===0&&res[0]!==mov[0])why.push('first moved');
  const pf=(!start&&mov.length&&pts.indexOf(mov[0])===0)?mov[0]:null,l=mov[mov.length-1];
  if(fixEnd&&mov.length>=2&&l!==pf&&res[slots[slots.length-1]]!==l)why.push('end moved');
  if(o.after>o.before+1e-6)why.push('worse');if(Math.abs(o.after-routeLenM(res,start))>1e-6)why.push('after mismatch');
  if(why.length)bad.push([k,n,why.join(',')])}
 return{tot,chg,kept,bad:bad.slice(0,5),nbad:bad.length}})()""")
    check(f'RU2 ثوابت على 500 حالة عشوائية (عناصر منفّذة وبلا موقع و(0,0) وبداية GPS/أول عميل ونهاية ثابتة): لا فقد ولا تكرار، المنفّذة في مواضعها، البداية والنهاية ثابتتان، بلا الموقع في آخر الأماكن الحرة، والمسافة لا تزيد ({r["chg"]} حالة تغيّر ترتيبها، و{r["kept"]} حالة أُبقي ترتيبها الأصلي لأن المحسّن لم يجد ترتيباً أقصر قابلاً للتمثيل)',r['nbad']==0 and r['chg']>50,r)
    # 3) حالات حدّية
    r=await pg.evaluate("(()=>{"+JS_LIB+"""
 const E=optimizeRoute([],{}),one=optimizeRoute([{id:1,lat:24.7,lng:46.7}],{}),allnl=optimizeRoute([{id:1},{id:2,lat:0,lng:0}],{}),R=rnd(7),p=mkpts(R,5),alld=optimizeRoute(p,{isDone:()=>true});
 const z=optimizeRoute([{id:1,lat:0,lng:0},{id:2,lat:24.7,lng:46.7},{id:3,lat:24.8,lng:46.8}],{});
 return{E:[E.order.length,E.before,E.after,E.changed],one:[one.order.length,one.changed],allnl:[allnl.order.map(x=>x.id),allnl.changed,allnl.before],alld:[alld.changed,alld.order.every((x,i)=>x===p[i])],z:z.order.map(x=>x.id)}})()""")
    check('RU3 حالات حدّية: قائمة فارغة، عنصر واحد، الكل بلا موقع، الكل منفّذ (لا تغيير)، و(0,0) يُعامل كبلا موقع ويذهب للنهاية',r['E']==[0,0,0,False] and r['one']==[1,False] and r['allnl'][0]==[1,2] and not r['allnl'][1] and r['allnl'][2]==0 and r['alld']==[False,True] and r['z'][-1]==1,r)
    # 4) التقدير مقابل haversine مستقل
    pts=[(24.60,46.60),(24.65,46.70),(24.72,46.66),(24.70,46.80)];start=(24.58,46.58)
    js="(P)=>{const it=P.map((p,i)=>({id:i,lat:p[0],lng:p[1]}));it.push({id:9},{id:10,lat:0,lng:0});return routeStats(it,{start:[24.58,46.58],driveKmh:50,visitMin:15})}"
    s=await pg.evaluate(js,pts)
    seq=[start]+pts;km=sum(hav(seq[i],seq[i+1]) for i in range(len(seq)-1))/1000
    check('RU4 التقدير: المسافة التقديرية = المسافة المستقيمة (haversine مستقل) × 1.3 (±0.5%)، العميلان بلا الموقع و(0,0) خارج المسافة',abs(s['estKm']-km*1.3)/(km*1.3)<0.005 and s['nLoc']==4 and s['nNoLoc']==2,[s['estKm'],km*1.3,s['nLoc'],s['nNoLoc']])
    check('RU5 زمن القيادة = المسافة/السرعة، ومدة الزيارات = كل الزيارات (6) × المدة (تشمل بلا الموقع)، والإجمالي = مجموعهما',abs(s['driveMin']-s['estKm']/50*60)<1e-6 and s['visitsMin']==6*15 and abs(s['totalMin']-(s['driveMin']+90))<1e-6,s)
    d=await pg.evaluate("[routeStats([{lat:24.7,lng:46.7},{lat:24.8,lng:46.8}],{}),routeStats([{lat:24.7,lng:46.7},{lat:24.8,lng:46.8}],{driveKmh:0,visitMin:'x'}),routeStats([],{}),routeStats([{lat:24.7,lng:46.7}],{visitMin:0})]")
    check('RU6 افتراضيات 40 كم/س و20 دقيقة، وقيم غير صالحة (0 أو نص) تعود للافتراضي، والزيارة بدقيقة 0 مسموحة، والقائمة الفارغة صفر',d[0]['kmh']==40 and d[0]['visitMin']==20 and d[1]['kmh']==40 and d[1]['visitMin']==20 and d[2]['totalMin']==0 and d[3]['visitsMin']==0 and d[3]['estKm']==0,d)
    # 5) أداء المحرك
    t=await pg.evaluate("(()=>{"+JS_LIB+"""
 const R=rnd(99),o={};for(const n of[12,50,100]){const p=mkpts(R,n),t0=performance.now(),r=optimizeRoute(p,{start:[24.7,46.7]});o[n]=[Math.round(performance.now()-t0),Math.round(r.before),Math.round(r.after)]}return o})()""")
    check(f'RU7 أداء المحرك: 12 نقطة {t["12"][0]}ms، 50 نقطة {t["50"][0]}ms، 100 نقطة {t["100"][0]}ms (الحد اليومي الافتراضي 12)',t['12'][0]<200 and t['50'][0]<3000 and t['100'][0]<15000 and all(v[2]<=v[1] for v in t.values()),t)
    check('RU8 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

async def plan_page(b,base,geo=False,vp=None):
    kw={'viewport':vp or {'width':1280,'height':900}}
    if geo:kw.update(permissions=['geolocation'],geolocation={'latitude':U[0],'longitude':U[1],'accuracy':35})
    c,pg,reqs=await M.new_page(b,base,**kw);js,rows=seed_js('0506',True);await pg.evaluate(js,rows);await pg.reload();await pg.wait_for_timeout(900);return c,pg
async def snap(pg):
    x=await pg.evaluate("core.snapshot().then(s=>JSON.stringify(s))");return re.sub(r'"createdAt":"[^"]*"','',x)
async def show_plan(pg):
    await pg.evaluate("(async()=>{S.tab='plan';S.pd=today();S.pm='day';await render()})()");await pg.wait_for_timeout(500)
def num(t,lab):
    m=re.search(lab+r'[^0-9]*([0-9.]+)',t);return float(m.group(1)) if m else None
def valid(x):
    try:a,b=float(x['lat']),float(x['lng'])
    except (TypeError,ValueError):return False
    return abs(a)<=90 and abs(b)<=180 and not(a==0 and b==0)
async def plan_items(pg):
    return await pg.evaluate("core.getPlan(today()).then(p=>Promise.all(p.items.map(i=>core.get('customers',i.customerId).then(c=>({id:c.id,name:c.name,lat:c.lat??null,lng:c.lng??null})))))")

async def t_route_ui(b,base):
    c,pg=await plan_page(b,base)
    await pg.evaluate("core.planDay(today(),12)");items=await plan_items(pg);s0=await snap(pg);await show_plan(pg)
    t=await pg.inner_text('main')
    seq=[(float(x['lat']),float(x['lng'])) for x in items if valid(x)]
    km=sum(hav(seq[i],seq[i+1]) for i in range(len(seq)-1))/1000*1.3;nno=len(items)-len(seq)
    est=num(t,'مسافة تقديرية');dr=re.search(r'زمن قيادة تقديري: ([^·]+)·',t).group(1).strip()
    check('RUI1 الخطة تعرض «مسافة تقديرية» و«زمن قيادة تقديري» و«مدة الزيارات» و«الإجمالي التقديري» والمسافة = haversine مستقل × 1.3 (±0.1 كم)',all(k in t for k in['مسافة تقديرية','زمن قيادة تقديري','مدة الزيارات','الإجمالي التقديري']) and est is not None and abs(est-km)<0.11,[est,km,t[t.find('تقدير المسار'):][:260]])
    check('RUI2 الافتراضيات: 40 كم/س و20 دقيقة للزيارة، وزمن القيادة منفصل عن مدة الزيارات (مدة الزيارات = عدد الزيارات × 20)',f'{len(items)} × 20 د' in t and '40 كم/س' in t and dr!='' ,[len(items),dr])
    rows=await pg.evaluate("[...document.querySelectorAll('main .row')].filter(r=>/^\\d+\\./.test(r.textContent.trim())).map(r=>[r.textContent.includes('بلا موقع'),getComputedStyle(r).borderInlineStartWidth])")
    flags=[x[0] for x in rows]
    check(f'RUI3 العملاء بلا موقع ({nno}) ميّزهم شارة «بلا موقع» وحد جانبي، وهم في نهاية القائمة، ولا يدخلون المسافة والقيادة (نُصّ عليهم)',nno>=1 and sum(flags)==nno and flags==sorted(flags) and rows[-1][0] and all(r[1]=='4px' for r in rows if r[0]) and f'{nno} عميل بلا موقع غير محسوبين' in t,[flags,nno,rows[-1]])
    check('RUI4 عرض الخطة وتقديرها لا يغيّر أي بيانات (لقطة قبل/بعد)',await snap(pg)==s0)
    # الإعدادات
    await pg.evaluate("(async()=>{S.tab='set';await render()})()");await pg.wait_for_timeout(400)
    lab=await pg.inner_text('main')
    await pg.fill('[data-s=driveKmh]','60');await pg.dispatch_event('[data-s=driveKmh]','change');await pg.fill('[data-s=visitMin]','10');await pg.dispatch_event('[data-s=visitMin]','change');await pg.wait_for_timeout(300)
    v=await pg.evaluate("Promise.all([core.getS('driveKmh'),core.getS('visitMin')])")
    await show_plan(pg);t2=await pg.inner_text('main');e2=num(t2,'مسافة تقديرية');mins=re.search(r'زمن قيادة تقديري: ([0-9]+) (س|د)(?: ([0-9]+) د)?',t2)
    drv=int(mins.group(1))*(60 if mins.group(2)=='س' else 1)+(int(mins.group(3)) if mins.group(3) else 0)
    check('RUI5 الإعدادات: حقلان لسرعة القيادة ومدة الزيارة، تُحفظ (60/10)، وتنعكس في الخطة: القيادة = المسافة/60 كم/س (±1 د) ومدة الزيارات n×10',('متوسط سرعة القيادة' in lab and 'مدة الزيارة الواحدة' in lab) and v==[60,10] and abs(drv-e2/60*60)<=1 and f'{len(items)} × 10 د' in t2,[v,drv,e2])
    await pg.evaluate("(async()=>{S.tab='set';await render()})()");await pg.wait_for_timeout(300);res=[]
    for k,val in[('driveKmh','0'),('driveKmh','500'),('driveKmh',''),('visitMin','-5'),('visitMin',''),('visitMin','999')]:
        await pg.fill(f'[data-s={k}]',val);await pg.dispatch_event(f'[data-s={k}]','change');await pg.wait_for_timeout(200);res.append((k,val,await pg.evaluate("k=>core.getS(k)",k)))
    check('RUI6 تحقق الإعدادات: السرعة 0/فارغ→40، 500→120؛ المدة -5→0، فارغ→20، 999→240',[x[2] for x in res]==[40,120,40,0,20,240],res)
    check('RUI7 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

async def t_route_gps_ui(b,base):
    c,pg=await plan_page(b,base,geo=True)
    await pg.evaluate("core.planDay(today(),12)");items=await plan_items(pg);await show_plan(pg);t0=await pg.inner_text('main');e0=num(t0,'مسافة تقديرية')
    check('RUG1 دون GPS: التقدير يبدأ من أول عميل',e0 is not None and 'تبدأ من أول عميل' in t0,t0[t0.find('المسافة المستقيمة'):][:120])
    await pg.evaluate("(async()=>{S.tab='map';await render()})()");await M.ready(pg);await pg.wait_for_timeout(600);await locate(pg);s1=await snap(pg)
    await show_plan(pg);t1=await pg.inner_text('main');e1=num(t1,'مسافة تقديرية')
    seq=[U]+[(float(x['lat']),float(x['lng'])) for x in items if valid(x)]
    km=sum(hav(seq[i],seq[i+1]) for i in range(len(seq)-1))/1000*1.3
    check('RUG2 بعد تحديد موقعي (GPS): يبدأ التقدير من «موقعي الحالي» (haversine مستقل ±0.1 كم) ويكون ≥ التقدير من أول عميل',('تبدأ من موقعي الحالي' in t1) and abs(e1-km)<0.11 and e1>=e0-0.05,[e0,e1,km])
    check('RUG3 إحداثيات GPS لا تُحفظ في بيانات العملاء ولا قاعدة البيانات (لا أثر لها في اللقطة)',str(U[0])[:9] not in s1 and str(U[1])[:9] not in s1 and str(U[0])[:9] not in await snap(pg),[])
    check('RUG4 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

async def t_route_perf(b,base):
    c,pg,reqs=await M.new_page(b,base,viewport={'width':1280,'height':900});N=1000
    await pg.evaluate("""async(N)=>{const D=['الياسمين','الملقا','النخيل','العليا','الروضة'],S=await core.getS('statuses'),C=await core.getS('classes');for(let i=0;i<N;i++){const r=await core.create('customers',{name:'ع'+i,phone:'05'+String(40000000+i),district:D[i%5],sector:'ش'+(i%6),class:C[i%C.length],status:S[i%S.length],lat:i%25===0?null:24.45+(i%40)*0.004+(i%7)*0.0003,lng:i%25===0?null:46.45+Math.floor(i/40)*0.004+(i%5)*0.0003});if(r.err)throw new Error(r.err)}}""",N)
    await pg.reload();await pg.wait_for_timeout(1500)
    t0=time.time();await pg.evaluate("core.planDay(today(),12)");tp=int((time.time()-t0)*1000);items=await plan_items(pg)
    t0=time.time();await show_plan(pg);tv=int((time.time()-t0)*1000);t=await pg.inner_text('main')
    r=await pg.evaluate("(async()=>{const p=await core.getPlan(today()),cs=await Promise.all(p.items.map(i=>core.get('customers',i.customerId)));const t0=performance.now();const o=optimizeRoute(cs,{start:null});const st=routeStats(o.order,{});return{n:cs.length,ms:performance.now()-t0,b:o.before,a:o.after,ids:new Set(o.order.map(x=>x.id)).size,uniq:new Set(cs.map(x=>x.id)).size}})()")
    check(f'RP1 قاعدة 1000 عميل: بناء خطة اليوم {tp}ms وفتح تبويب الخطة مع التقدير {tv}ms، حجم الخطة {len(items)} ≤ 12',len(items)<=12 and len(items)>0 and 'مسافة تقديرية' in t and tp<8000 and tv<4000,[tp,tv,len(items)])
    check(f'RP2 المحسّن على خطة اليوم من قاعدة 1000: {r["ms"]:.1f}ms، لا فقد ولا تكرار ({r["ids"]}={r["uniq"]}={r["n"]})، والمسافة {r["b"]:.0f}م→{r["a"]:.0f}م لا تزيد',r['ids']==r['uniq']==r['n'] and r['a']<=r['b']+1e-6 and r['ms']<500,r)
    check('RP3 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

BAD_ORDER_JS="""async()=>{const T=today(),p=await core.getPlan(T);const cs=await Promise.all(p.items.map(i=>core.get('customers',i.customerId)));
 const loc=p.items.filter((i,k)=>geoOk(cs[k])),no=p.items.filter((i,k)=>!geoOk(cs[k]));
 /* ترتيب سيئ عمداً: بالتناوب بين الأطراف */
 const L=loc.slice().sort((a,b)=>{const ca=cs[p.items.indexOf(a)],cb=cs[p.items.indexOf(b)];return (ca.lat*7.3+ca.lng*3.1)%1-((cb.lat*7.3+cb.lng*3.1)%1)});
 await core.savePlan(T,[...L,...no],p.cap);return(await core.getPlan(T)).items.map(i=>i.customerId)}"""
async def planjson(pg):return await pg.evaluate("core.getPlan(today()).then(p=>JSON.stringify(p.items))")
async def snap_no_plans(pg):
    return await pg.evaluate("core.snapshot().then(s=>{const o={...s,data:{...s.data},counts:{...s.counts}};delete o.data.plans;delete o.counts.plans;delete o.checksum;delete o.createdAt;return JSON.stringify(o)})")
async def opt_modal(pg):
    await pg.click('[data-act=popt]');await pg.wait_for_function("document.querySelector('#modal').className==='on'&&!document.querySelector('#modal').textContent.includes('جارٍ الحساب')");await pg.wait_for_timeout(200)
    return await pg.inner_text('#modal')
def kms(t):
    return [float(x) for x in re.findall(r'مسافة تقديرية: ([0-9.]+) كم',t)]
async def cust_geo(pg,ids):
    return await pg.evaluate("ids=>Promise.all(ids.map(i=>core.get('customers',i).then(c=>({id:c.id,lat:c.lat??null,lng:c.lng??null}))))",ids)

async def t_opt_flow(b,base):
    c,pg=await plan_page(b,base,geo=True)
    await pg.evaluate("core.planDay(today(),12)");ids0=await pg.evaluate(BAD_ORDER_JS)
    await show_plan(pg);n=len(ids0)
    check('OP1 زر «حسّن المسار» ظاهر في تبويب الخطة عند وجود عميلين فأكثر',await pg.locator('[data-act=popt]').count()==1 and 'حسّن المسار' in await pg.inner_text('[data-act=popt]'),[n])
    s0=await snap(pg);pj0=await planjson(pg);t=await opt_modal(pg);k=kms(t)
    items=await cust_geo(pg,ids0);seq=[U]+[(float(x['lat']),float(x['lng'])) for x in items if valid(x)]
    kb=sum(hav(seq[i],seq[i+1]) for i in range(len(seq)-1))/1000*1.3
    check('OP2 المعاينة: تعرض «قبل التحسين» و«بعد التحسين» و«التوفير»، والمسافة قبل = haversine مستقل × 1.3 من موقعي (±0.1 كم)، والبعد ≤ القبل',len(k)==2 and 'قبل التحسين' in t and 'بعد التحسين' in t and 'التوفير' in t and abs(k[0]-kb)<0.11 and k[1]<k[0] and 'تطبيق الترتيب الجديد' in t,[k,kb,t[:200]])
    check('OP3 أثناء المعاينة لا يتغير ترتيب الخطة ولا أي بيانات (الخطة والبيانات كما هي)',await planjson(pg)==pj0 and await snap(pg)==s0)
    await pg.click('#modal [data-act=close]');await pg.wait_for_timeout(300)
    check('OP4 «إلغاء»: يُغلق ولا يتغير ترتيب الخطة ولا البيانات',await pg.evaluate("document.querySelector('#modal').className")!='on' and await planjson(pg)==pj0 and await snap(pg)==s0)
    snp=await snap_no_plans(pg);await opt_modal(pg);await pg.click('[data-act=poptok]');await pg.wait_for_timeout(900)
    pj1=await planjson(pg);new=[x['customerId'] for x in json.loads(pj1)];old=[x['customerId'] for x in json.loads(pj0)]
    check('OP5 «تطبيق»: الترتيب يتغير فعلاً بنفس العملاء تماماً (بلا فقد ولا تكرار)، ويُغلق المحرر، وتظهر رسالة',new!=old and sorted(new)==sorted(old) and len(set(new))==len(old) and await pg.evaluate("document.querySelector('#modal').className")!='on' and 'تم تطبيق' in await pg.inner_text('#toast'),[len(new)])
    a=json.loads(pj1);b0=json.loads(pj0);by={x['customerId']:x for x in b0}
    check('OP6 حقول عناصر الخطة (السبب/المصدر) محفوظة، ولا تتغير أي بيانات خارج الخطة (لقطة بلا plans)',all(by[x['customerId']]==x for x in a) and await snap_no_plans(pg)==snp and len(snp)>2000)
    items=await cust_geo(pg,new);loc=[x for x in items if valid(x)];flags=[valid(x) for x in items]
    seq=[U]+[(float(x['lat']),float(x['lng'])) for x in loc];ka=sum(hav(seq[i],seq[i+1]) for i in range(len(seq)-1))/1000*1.3
    check('OP7 المسافة الفعلية للترتيب المحفوظ (haversine مستقل) = «بعد التحسين» المعروض (±0.1 كم)، وأقل من قبل، والعملاء بلا موقع في النهاية (محدَّث لإصلاح المسار: النهاية حرة فلا يُشترط بقاء آخر عميل)',abs(ka-k[1])<0.11 and ka<kb and flags==sorted(flags,reverse=True),[ka,k,kb])
    await show_plan(pg);t2=await opt_modal(pg)
    check('OP8 إعادة التحسين بعد التطبيق: لا تغيير مطلوب (لا يظهر زر التطبيق)، وهو مستقر',('لا حاجة للتغيير' in t2) and 'تطبيق الترتيب الجديد' not in t2,t2[:160])
    await pg.click('#modal [data-act=close]')
    check('OP9 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

async def t_opt_frozen(b,base):
    c,pg=await plan_page(b,base,geo=True)
    await pg.evaluate("core.planDay(today(),12)");ids0=await pg.evaluate(BAD_ORDER_JS)
    # زيارات منفّذة: العنصر 1 والعنصر 3 (الترتيب الفهرسي)
    r=await pg.evaluate("""async(ids)=>{const oc=(await core.getS('outcomes'))[0].name,o=[];for(const k of[1,3]){const x=await core.addVisit({customerId:ids[k],date:today(),outcome:oc});o.push(x.err||'ok')}return o}""",ids0)
    await show_plan(pg);pj0=json.loads(await planjson(pg));await opt_modal(pg);await pg.click('[data-act=poptok]');await pg.wait_for_timeout(900)
    pj1=json.loads(await planjson(pg));o0=[x['customerId'] for x in pj0];o1=[x['customerId'] for x in pj1]
    check('OPF1 الزيارات المنفّذة (مواضع 2 و4) تبقى في مكانها المطلق بعد التطبيق، ولا فقد ولا تكرار',r==['ok','ok'] and o1[1]==o0[1] and o1[3]==o0[3] and sorted(o0)==sorted(o1) and o0!=o1,[r,o0[:5],o1[:5]])
    items=await cust_geo(pg,o0);last=[x['id'] for x in items if valid(x)][-1]
    items1=await cust_geo(pg,o1)
    check('OPF2 (محدَّث لإصلاح المسار: النهاية حرة) العملاء بلا موقع في النهاية، ولا فقد ولا تكرار',sorted(o0)==sorted(o1) and [valid(x) for x in items1]==sorted([valid(x) for x in items1],reverse=True))
    # وضع «أول عميل»: يبقى الأول في مكانه
    await pg.evaluate(BAD_ORDER_JS)  # يعيد ترتيب سيئاً (المنفّذة تبقى كما هي فعلياً بحسب موضعها)
    pj2=json.loads(await planjson(pg));await show_plan(pg);await opt_modal(pg);await pg.click('[data-act=poptm][data-m=first]');await pg.wait_for_function("document.querySelector('#modal').textContent.includes('أول عميل في الخطة')||true");await pg.wait_for_timeout(600)
    tt=await pg.inner_text('#modal');st=await pg.evaluate("POPT&&POPT.start")
    if 'تطبيق الترتيب الجديد' in tt:await pg.click('[data-act=poptok]');await pg.wait_for_timeout(900)
    pj3=json.loads(await planjson(pg))
    check('OPF3 «البدء من أول عميل»: لا نقطة GPS، والعميل الأول في الخطة يبقى أول، وكل شيء آخر ثابت كما سبق',st is None and pj3[0]['customerId']==pj2[0]['customerId'] and sorted(x['customerId'] for x in pj3)==sorted(x['customerId'] for x in pj2),[st])
    check('OPF4 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

async def t_opt_guards(b,base):
    c,pg=await plan_page(b,base,geo=True)
    await pg.evaluate("core.planDay(today(),12)");await pg.evaluate(BAD_ORDER_JS);await show_plan(pg)
    # خطة متغيرة بعد المعاينة
    # (محدَّث لإصلاح المسار) المحرك صار مستقلاً عن ترتيب الإدخال: إعادة ترتيب يدوي بعد المعاينة لا يغيّر الناتج، فيُطبَّق الترتيب المعروض نفسه بالضبط؛ أما تغيير العضوية فيُرفض
    await opt_modal(pg);ids=await pg.evaluate("POPT.ids");await pg.evaluate("(async()=>{for(const i of POPT.ids){const r=await core.planMove(today(),i,1);if(!r||!r.err)break}})()");await pg.wait_for_timeout(300)
    await pg.click('[data-act=poptok]');await pg.wait_for_timeout(700);now_ids=[x['id'] for x in await plan_items(pg)]
    check('OPG1a إعادة ترتيب يدوي بعد المعاينة: يُطبَّق الترتيب المعروض نفسه بالضبط (الناتج مستقل عن ترتيب الإدخال)',now_ids==ids,[])
    await show_plan(pg);await pg.evaluate("core.planDay(today(),12)");await pg.evaluate(BAD_ORDER_JS);await show_plan(pg)
    await opt_modal(pg);ids=await pg.evaluate("POPT.ids");await pg.evaluate("core.planRemove(today(),POPT.ids[POPT.ids.length-1])");await pg.wait_for_timeout(300)
    pj=await planjson(pg);await pg.click('[data-act=poptok]');await pg.wait_for_timeout(700)
    check('OPG1 إن تغيّرت عضوية الخطة بعد المعاينة: يُرفض التطبيق برسالة، ولا تُستبدل الخطة المعدلة',await planjson(pg)==pj and 'تغيّرت الخطة' in await pg.inner_text('#toast'),[])
    # فشل الحفظ
    await show_plan(pg);await opt_modal(pg);await pg.evaluate("window.__sp=core.savePlan;core.savePlan=async()=>{throw new Error('فشل مُحاكى')};0");pj=await planjson(pg)
    await pg.click('[data-act=poptok]');await pg.wait_for_timeout(600)
    mo=await pg.evaluate("document.querySelector('#modal').className");tm=await pg.inner_text('#toast');await pg.evaluate("core.savePlan=window.__sp;0")
    check('OPG2 فشل الحفظ: الخطة لا تتغير، رسالة «تعذر حفظ الترتيب» مع السبب، ويبقى المحرر مفتوحاً لإعادة المحاولة',await planjson(pg)==pj and 'تعذر حفظ الترتيب' in tm and 'فشل مُحاكى' in tm and mo=='on',[tm,mo])
    await pg.click('[data-act=poptok]');await pg.wait_for_timeout(800)
    check('OPG3 إعادة المحاولة بعد زوال العطل تنجح',await planjson(pg)!=pj and 'تم تطبيق' in await pg.inner_text('#toast'))
    # خطة بعنصر واحد: لا زر
    await pg.evaluate("(async()=>{const T=today(),p=await core.getPlan(T);await core.savePlan(T,p.items.slice(0,1),p.cap)})()");await show_plan(pg)
    check('OPG4 خطة بعنصر واحد: لا يظهر الزر',await pg.locator('[data-act=popt]').count()==0)
    check('OPG5 لا أخطاء JS',not [e for e in errs(c) if 'فشل مُحاكى' not in e],errs(c)[:3]);await c.c.close()

async def t_opt_nogps(b,base):
    c,pg=await plan_page(b,base,geo=False)
    await pg.evaluate("core.planDay(today(),12)");await pg.evaluate(BAD_ORDER_JS);await show_plan(pg);s0=await snap(pg)
    t=await opt_modal(pg);st=await pg.evaluate("POPT.start")
    check('OPN1 بلا إذن GPS: تظهر رسالة «تعذّر تحديد موقعك» ويُستعمل أول عميل، دون خطأ، ويمكن المتابعة',st is None and 'تعذّر تحديد موقعك' in t and len(kms(t))==2,[t[:200]])
    check('OPN2 لا بيانات تُغيَّر ولا إحداثيات GPS تُحفظ (قبل/بعد التطبيق)',await snap(pg)==s0)
    await pg.click('[data-act=poptok]') if 'تطبيق الترتيب الجديد' in t else None;await pg.wait_for_timeout(800)
    check('OPN3 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

async def t_opt_ui_perf(b,base):
    c,pg=await plan_page(b,base,geo=True,vp={'width':390,'height':844})
    await pg.evaluate("core.planDay(today(),12)");await pg.evaluate(BAD_ORDER_JS);await show_plan(pg);await opt_modal(pg)
    g=await pg.evaluate("""()=>{const m=document.querySelector('#modal > div').getBoundingClientRect();return{w:Math.round(m.width),vw:innerWidth,ov:document.documentElement.scrollWidth-innerWidth,btn:[...document.querySelectorAll('#modal button')].map(b=>Math.round(b.getBoundingClientRect().height)),dir:getComputedStyle(document.querySelector('#modal > div')).direction}}""")
    check('OPU1 الهاتف 390px: المعاينة ضمن العرض، RTL، أزرار ≥36px، بلا تمرير أفقي',g['w']<=g['vw'] and g['ov']<=1 and all(h>=36 for h in g['btn']) and g['dir']=='rtl',g)
    await pg.screenshot(path=str(SCR/'optimize_mobile.png'));await c.c.close()
    c,pg,reqs=await M.new_page(b,base,viewport={'width':1280,'height':900},permissions=['geolocation'],geolocation={'latitude':24.7,'longitude':46.7,'accuracy':30})
    await pg.evaluate("""async(N)=>{const D=['الياسمين','الملقا','النخيل','العليا','الروضة'],S=await core.getS('statuses'),C=await core.getS('classes');for(let i=0;i<N;i++){const r=await core.create('customers',{name:'ع'+i,phone:'05'+String(40000000+i),district:D[i%5],sector:'ش'+(i%6),class:C[i%C.length],status:S[i%S.length],lat:i%25===0?null:24.45+(i%40)*0.004+(i%7)*0.0003,lng:i%25===0?null:46.45+Math.floor(i/40)*0.004+(i%5)*0.0003});if(r.err)throw new Error(r.err)}}""",1000)
    await pg.reload();await pg.wait_for_timeout(1500);await pg.evaluate("core.planDay(today(),12)");await pg.evaluate(BAD_ORDER_JS);await show_plan(pg)
    t0=time.time();await pg.click('[data-act=popt]');await pg.wait_for_function("document.querySelector('#modal').className==='on'&&!document.querySelector('#modal').textContent.includes('جارٍ الحساب')");tm=int((time.time()-t0)*1000)
    n=await pg.evaluate("POPT.ids.length");t0=time.time();await pg.click('[data-act=poptok]');await pg.wait_for_function("document.querySelector('#modal').className!=='on'");ta=int((time.time()-t0)*1000)
    check(f'OPP1 قاعدة 1000 عميل وخطة {n} عميلاً: من الضغط إلى المعاينة {tm}ms، ومن «تطبيق» إلى الحفظ {ta}ms',n<=12 and tm<4000 and ta<3000,[tm,ta,n])
    check('OPP2 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

# ======================= 4.3: ▲▼ اليدوي =======================
async def exec_visits(pg,ids,idxs):
    return await pg.evaluate("""async([ids,ix])=>{const oc=(await core.getS('outcomes'))[0].name,o=[];for(const k of ix){const x=await core.addVisit({customerId:ids[k],date:today(),outcome:oc});o.push(x.err||'ok')}return o}""",[ids,idxs])
async def state(pg):
    return await pg.evaluate("""(async()=>{const T=today(),p=await core.getPlan(T),ctx=await core.ctx(),by=new Map(ctx.custs.map(c=>[c.id,c]));
 return p.items.map(i=>({id:i.customerId,item:JSON.stringify(i),done:(ctx.vm.get(i.customerId)||[]).some(v=>v.date===T),loc:!!(by.get(i.customerId)&&geoOk(by.get(i.customerId)))}))})()""")
def inv_ok(a,b):
    """ثوابت: نفس العناصر بحقولها، المنفّذة في مواضعها، تسلسل (بموقع/بلا موقع) لم يتغير"""
    why=[]
    if sorted(x['item'] for x in a)!=sorted(x['item'] for x in b):why.append('items changed')
    if len({x['id'] for x in b})!=len(b):why.append('dup')
    for i,x in enumerate(a):
        if x['done'] and b[i]['id']!=x['id']:why.append(f'done moved {i}')
    if [x['loc'] for x in a]!=[x['loc'] for x in b]:why.append('loc sequence changed')
    return why

async def t_move_unit(b,base):
    c,pg=await plan_page(b,base)
    await pg.evaluate("core.planDay(today(),12)");ids=await pg.evaluate(BAD_ORDER_JS);r=await exec_visits(pg,ids,[1,3])
    # نموذج مستقل لهدف النقل
    import random;rnd=random.Random(2026);bad=[];moves=ok=err=0;errs_seen=set()
    for k in range(300):
        st=await state(pg);i=rnd.randrange(len(st));d=rnd.choice([-1,1]);pj=await planjson(pg)
        # المتوقع (مستقل): أقرب جار غير منفّذ، دون عبور حدّ بموقع/بلا موقع
        exp=None
        if not st[i]['done']:
            j=i+d
            while 0<=j<len(st) and st[j]['done']:j+=d
            if 0<=j<len(st) and st[j]['loc']==st[i]['loc']:exp=j
        res=await pg.evaluate("([id,d])=>core.planMove(today(),id,d)",[st[i]['id'],d]);after=await state(pg);moves+=1
        if exp is None:
            err+=1;errs_seen.add(res.get('err') if isinstance(res,dict) else None)
            if not(isinstance(res,dict) and res.get('err')) or await planjson(pg)!=pj:bad.append((k,'reject wrote/no err',res))
        else:
            ok+=1;want=[x['id'] for x in st];want[i],want[exp]=want[exp],want[i]
            if not(isinstance(res,dict) and res.get('ok')) or [x['id'] for x in after]!=want:bad.append((k,'wrong target',res))
            w=inv_ok(st,after)
            if w:bad.append((k,w))
    check(f'MU1 خاصية عشوائية: 300 محاولة نقل (منفّذان عند 2 و4، وبلا موقع في النهاية): {ok} نقلة نُفّذت مطابقة تماماً لنموذج مستقل (أقرب جار غير منفّذ)، و{err} رفضاً بلا كتابة وبرسالة؛ المنفّذة ثابتة، حقول العناصر كما هي، لا فقد/تكرار، تسلسل بموقع/بلا موقع ثابت',r==['ok','ok'] and not bad and ok>60 and err>30,[bad[:3],ok,err])
    check('MU2 رسائل الرفض واضحة (منفّذ ثابت/لا حركة/بلا موقع في النهاية)',len(errs_seen)>=2 and all(isinstance(m,str) and len(m)>8 for m in errs_seen),sorted(map(str,errs_seen)))
    st=await state(pg);ex=[x for x in st if x['done']][0]
    res=await pg.evaluate("id=>core.planMove(today(),id,1)",ex['id']);ghost=await pg.evaluate("core.planMove(today(),'nope',1)");nop=await pg.evaluate("core.planMove('2001-01-01','x',1)")
    check('MU3 نقل عميل منفّذ أو غير موجود في الخطة أو يوم بلا خطة: يُرفض برسالة ولا كتابة',all(isinstance(x,dict) and x.get('err') for x in(res,ghost,nop)) and [x['item'] for x in await state(pg)]==[x['item'] for x in st],[res,ghost,nop])
    # أول وآخر عميل مسموح تحريكهما
    st=await state(pg);free=[k for k,x in enumerate(st) if not x['done'] and x['loc']]
    f,l=free[0],free[-1];r1=await pg.evaluate("id=>core.planMove(today(),id,1)",st[f]['id']);st2=await state(pg);r2=await pg.evaluate("id=>core.planMove(today(),id,-1)",st2[l]['id']);st3=await state(pg)
    check('MU4 يُسمح بتحريك أول وآخر عميل (بموقع) يدوياً',r1.get('ok')==1 and r2.get('ok')==1 and st2[f]['id']!=st[f]['id'] and st3[l]['id']!=st2[l]['id'],[r1,r2])
    check('MU5 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

async def t_move_ui(b,base):
    c,pg=await plan_page(b,base)
    await pg.evaluate("core.planDay(today(),12)");ids=await pg.evaluate(BAD_ORDER_JS);await exec_visits(pg,ids,[1,3]);await show_plan(pg)
    st=await state(pg);n=len(st)
    btn=await pg.evaluate("""()=>[...document.querySelectorAll('main .row')].filter(r=>/^\\d+\\./.test(r.textContent.trim())).map(r=>{const u=r.querySelector('[data-act=pmv][data-d="-1"]'),d=r.querySelector('[data-act=pmv][data-d="1"]');return[!!u,u?u.disabled:null,!!d,d?d.disabled:null]})""")
    mov=[k for k,x in enumerate(st) if not x['done']]
    # توقعات مستقلة
    def can(i,d):
        j=i+d
        while 0<=j<n and st[j]['done']:j+=d
        return 0<=j<n and st[j]['loc']==st[i]['loc']
    exp=[[not x['done'],(not can(k,-1)) if not x['done'] else None,not x['done'],(not can(k,1)) if not x['done'] else None] for k,x in enumerate(st)]
    check('MUI1 حالة الأزرار: المنفّذ بلا ▲▼ أصلاً؛ ▲ معطّل للأول وفوق حدّ بموقع/بلا موقع، و▼ معطّل للأخير وللأخير بموقع؛ تطابق نموذجاً مستقلاً لكل صف',btn==exp and any(r[1] for r in btn if r[1] is not None) and any(r[3] for r in btn if r[3] is not None),[btn,exp])
    s0=await planjson(pg)
    nclick=await pg.evaluate("""()=>{const d=[...document.querySelectorAll('[data-act=pmv][disabled]')];let n=0;d.forEach(b=>{b.click()});return d.length}""");await pg.wait_for_timeout(400)
    check(f'MUI2 النقر على الأزرار المعطّلة ({nclick}) لا يفعل شيئاً: الخطة كما هي، ولا عملية شكلية',nclick>=3 and await planjson(pg)==s0,[nclick])
    # القفز فوق المنفّذ: العنصر 0 ▼ → يتبدل مع 2 (المنفّذ عند 1 ثابت)
    id0=st[0]['id'];await pg.click(f'[data-act=pmv][data-id="{id0}"][data-d="1"]');await pg.wait_for_timeout(500)
    st1=await state(pg)
    check('MUI3 ▼ على العنصر الأول (الجار منفّذ): يقفز فوقه ويتبدل مع أقرب غير منفّذ؛ المنفّذان في مكانيهما؛ لا تغيير في حقول العناصر',st1[2]['id']==id0 and st1[0]['id']==st[2]['id'] and st1[1]['id']==st[1]['id'] and st1[3]['id']==st[3]['id'] and not inv_ok(st,st1),[[x['id'][:4] for x in st1][:5]])
    # إعادة حساب المسافة بعد النقل مقابل haversine مستقل
    t=await pg.inner_text('main');km=num(t,'مسافة تقديرية');items=await cust_geo(pg,[x['id'] for x in st1])
    seq=[(float(x['lat']),float(x['lng'])) for x in items if valid(x)];ek=sum(hav(seq[i],seq[i+1]) for i in range(len(seq)-1))/1000*1.3
    check('MUI4 بعد كل نقل تُعاد حسابات المسافة والزمن في الشاشة: «مسافة تقديرية» = haversine مستقل × 1.3 للترتيب الجديد (±0.1 كم)',km is not None and abs(km-ek)<0.11,[km,ek])
    # بلا موقع: إعادة ترتيبهم فيما بينهم فقط
    nl=[k for k,x in enumerate(st1) if not x['loc'] and not x['done']]
    a,b2=nl[0],nl[1] if len(nl)>1 else None
    if b2 is not None:
        idb=st1[b2]['id'];await pg.click(f'[data-act=pmv][data-id="{idb}"][data-d="-1"]');await pg.wait_for_timeout(500);st2=await state(pg)
        check('MUI5 عميلان بلا موقع: يمكن تبديلهما فيما بينهما، ويبقى تسلسل بموقع/بلا موقع كما هو (كلهم في النهاية)',st2[a]['id']==idb and [x['loc'] for x in st2]==[x['loc'] for x in st1] and [x['loc'] for x in st2]==sorted([x['loc'] for x in st2],reverse=True),[a,b2])
    else:check('MUI5 (يلزم عميلان بلا موقع)',False)
    st2=await state(pg);first_nl=[k for k,x in enumerate(st2) if not x['loc'] and not x['done']][0]
    check('MUI6 أول عميل بلا موقع: ▲ معطّل (لا يعبر إلى العملاء بمواقع)، وآخر عميل بموقع: ▼ معطّل',await pg.evaluate("id=>document.querySelector(`[data-act=pmv][data-id=\"${id}\"][data-d=\"-1\"]`).disabled",st2[first_nl]['id']) and await pg.evaluate("id=>document.querySelector(`[data-act=pmv][data-id=\"${id}\"][data-d=\"1\"]`).disabled",[x for x in st2 if x['loc'] and not x['done']][-1]['id']))
    # رفض عند تغيّر الحالة بعد الرسم (الزر كان مفعّلاً)
    st=await state(pg);mv=[k for k,x in enumerate(st) if not x['done'] and x['loc']];tgt=st[mv[1]]['id']
    en=await pg.evaluate("id=>!document.querySelector(`[data-act=pmv][data-id=\"${id}\"][data-d=\"-1\"]`).disabled",tgt)
    await exec_visits(pg,[x['id'] for x in st],[mv[0]])   # الآن لا جار غير منفّذ فوقه
    pj=await planjson(pg);await pg.click(f'[data-act=pmv][data-id="{tgt}"][data-d="-1"]');await pg.wait_for_timeout(500)
    check('MUI7 زر كان مفعّلاً ثم تغيّرت الحالة قبل النقر: يُرفض برسالة واضحة «لا حركة ممكنة»، دون كتابة',en and 'لا حركة ممكنة' in await pg.inner_text('#toast') and await planjson(pg)==pj,[en])
    check('MUI8 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

async def t_move_conc(b,base):
    c,pg=await plan_page(b,base)
    await pg.evaluate("core.planDay(today(),12)");ids=await pg.evaluate(BAD_ORDER_JS);await show_plan(pg);st=await state(pg)
    tid=st[2]['id']
    await pg.evaluate("window.__n=0;window.__o=core.planMove;core.planMove=async(...a)=>{__n++;await new Promise(r=>setTimeout(r,600));return __o(...a)};0")
    await pg.click(f'[data-act=pmv][data-id="{tid}"][data-d="1"]');await pg.evaluate("document.querySelector('[data-act=pmv][data-id=\"%s\"][data-d=\"1\"]').click()"%tid);await pg.wait_for_timeout(1400)
    n=await pg.evaluate("__n");st1=await state(pg);await pg.evaluate("core.planMove=__o;0")
    check('MCC1 نقرتان متزامنتان أثناء الحفظ: تُنفَّذ نقلة واحدة فقط (استدعاء واحد)، والنتيجة نقلة واحدة',n==1 and st1[3]['id']==tid and [x['id'] for x in st1][2]==st[3]['id'],[n])
    await pg.evaluate("window.__sp=core.savePlan;core.savePlan=async()=>{throw new Error('فشل مُحاكى')};0");pj=await planjson(pg)
    await pg.click(f'[data-act=pmv][data-id="{tid}"][data-d="1"]');await pg.wait_for_timeout(500);tm=await pg.inner_text('#toast')
    check('MCC2 فشل الحفظ: رسالة «تعذر حفظ الترتيب» مع السبب، والخطة كما هي',await planjson(pg)==pj and 'تعذر حفظ الترتيب' in tm and 'فشل مُحاكى' in tm,[tm])
    await pg.evaluate("core.savePlan=__sp;0");await pg.click(f'[data-act=pmv][data-id="{tid}"][data-d="-1"]');await pg.wait_for_timeout(500)
    check('MCC3 بعد الفشل تعمل الأزرار من جديد (لا قفل عالق)',(await state(pg))[2]['id']==tid)
    check('MCC4 لا أخطاء JS',not [e for e in errs(c) if 'فشل مُحاكى' not in e],errs(c)[:3]);await c.c.close()

async def t_move_opt(b,base):
    c,pg=await plan_page(b,base,geo=True)
    await pg.evaluate("core.planDay(today(),12)");ids=await pg.evaluate(BAD_ORDER_JS);await exec_visits(pg,ids,[1,3]);await show_plan(pg)
    st=await state(pg);loc_free=[k for k,x in enumerate(st) if not x['done'] and x['loc']]
    # حرّك الأول والآخر (بموقع) يدوياً ثم حسّن
    await pg.evaluate("id=>core.planMove(today(),id,1)",st[loc_free[0]]['id']);s1=await state(pg)
    await pg.evaluate("id=>core.planMove(today(),id,-1)",s1[loc_free[-1]]['id']);s2=await state(pg)
    last_loc=[x['id'] for k,x in enumerate(s2) if not x['done'] and x['loc']][-1]
    await show_plan(pg);await opt_modal(pg);t=await pg.inner_text('#modal')
    if 'تطبيق الترتيب الجديد' in t:await pg.click('[data-act=poptok]');await pg.wait_for_timeout(900)
    s3=await state(pg)
    check('MO1 نقل يدوي لأول وآخر عميل ثم «حسّن المسار»: المنفّذة ثابتة، حقول العناصر كما هي، بلا موقع في النهاية (محدَّث لإصلاح المسار: النهاية حرة فلا يُشترط بقاء آخر عميل منقول يدوياً)',not inv_ok(s2,s3),[inv_ok(s2,s3)])
    await show_plan(pg);t2=await opt_modal(pg)
    check('MO2 استقرار: إعادة التحسين مباشرة بعد التطبيق لا تقترح تغييراً',('لا حاجة للتغيير' in t2) and 'تطبيق الترتيب الجديد' not in t2);await pg.click('#modal [data-act=close]')
    # نقل بعد التحسين ثم تحسين من جديد
    await show_plan(pg);s4=await state(pg);k0=[k for k,x in enumerate(s4) if not x['done'] and x['loc']][0]
    await pg.evaluate("id=>core.planMove(today(),id,1)",s4[k0]['id']);s5=await state(pg)
    await show_plan(pg);await opt_modal(pg);
    if 'تطبيق الترتيب الجديد' in await pg.inner_text('#modal'):await pg.click('[data-act=poptok]');await pg.wait_for_timeout(900)
    s6=await state(pg)
    check('MO3 تحسين ← نقل يدوي ← تحسين: الثوابت محفوظة في كل خطوة',not inv_ok(s4,s5) and not inv_ok(s5,s6),[inv_ok(s4,s5),inv_ok(s5,s6)])
    # نقل مبرمج بين المعاينة والتطبيق → يُرفض التطبيق
    await pg.evaluate(BAD_ORDER_JS);await show_plan(pg);await opt_modal(pg);cur=await state(pg);m=[k for k,x in enumerate(cur) if not x['done'] and x['loc']][1]
    prev=await pg.evaluate("POPT.ids");await pg.evaluate("id=>core.planMove(today(),id,-1)",cur[m]['id']);pj=await planjson(pg);await pg.click('[data-act=poptok]');await pg.wait_for_timeout(700)
    fin=[x['id'] for x in await state(pg)];tt=await pg.inner_text('#toast');refused=(await planjson(pg)==pj and 'تغيّرت الخطة' in tt);applied=(fin==prev and 'تم تطبيق' in tt)
    check('MO4 نقل يدوي بين المعاينة والتطبيق: النتيجة إما رفض برسالة وبقاء الخطة المعدلة، أو تطبيق الترتيب المعاين نفسه تماماً (حين يصل المحسّن إلى نفس الترتيب)؛ لا حالة ثالثة'+(' [حدث: رفض]' if refused else ' [حدث: تطبيق الترتيب المعاين نفسه]'),refused or applied,[tt])
    # تتابع عشوائي مختلط
    import random;rnd=random.Random(77);bad=[];ops=[0,0]
    for k in range(60):
        await show_plan(pg);a=await state(pg)
        if rnd.random()<0.65:
            i=rnd.randrange(len(a));await pg.evaluate("([id,d])=>core.planMove(today(),id,d)",[a[i]['id'],rnd.choice([-1,1])]);ops[0]+=1
        else:
            mode=rnd.choice(['gps','first']);await pg.evaluate("m=>poptShow(m)",mode);await pg.wait_for_function("!document.querySelector('#modal').textContent.includes('جارٍ الحساب')")
            if await pg.evaluate("POPT&&POPT.changed"):await pg.evaluate("EXT.poptok()");ops[1]+=1
            await pg.evaluate("closeModal()")
        w=inv_ok(a,await state(pg))
        if w:bad.append((k,w))
    check(f'MO5 تتابع عشوائي مختلط (60 عملية: {ops[0]} نقل يدوي و{ops[1]} تحسيناً مُطبَّقاً): المنفّذة ثابتة دائماً، لا فقد/تكرار، حقول العناصر كما هي، بلا موقع في النهاية',not bad,bad[:3])
    check('MO6 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

async def t_move_perf(b,base):
    c,pg,reqs=await M.new_page(b,base,viewport={'width':1280,'height':900})
    await pg.evaluate("""async(N)=>{const D=['الياسمين','الملقا','النخيل','العليا','الروضة'],S=await core.getS('statuses'),C=await core.getS('classes');for(let i=0;i<N;i++){const r=await core.create('customers',{name:'ع'+i,phone:'05'+String(40000000+i),district:D[i%5],sector:'ش'+(i%6),class:C[i%C.length],status:S[i%S.length],lat:i%25===0?null:24.45+(i%40)*0.004+(i%7)*0.0003,lng:i%25===0?null:46.45+Math.floor(i/40)*0.004+(i%5)*0.0003});if(r.err)throw new Error(r.err)}}""",1000)
    await pg.reload();await pg.wait_for_timeout(1500);await pg.evaluate("core.planDay(today(),12)");await pg.evaluate(BAD_ORDER_JS);await show_plan(pg);st=await state(pg)
    tid=[x['id'] for x in st if x['loc']][2];ts=[]
    for k in range(6):
        t0=time.time();await pg.click(f'[data-act=pmv][data-id="{tid}"][data-d="{1 if k%2==0 else -1}"]');await pg.wait_for_function("(id)=>!!document.querySelector(`[data-act=pmv][data-id=\"${id}\"]`)",arg=tid);await pg.wait_for_timeout(50);ts.append(int((time.time()-t0)*1000))
    check(f'MP1 قاعدة 1000 عميل وخطة {len(st)}: زمن النقلة الواحدة (نقر→حفظ→إعادة رسم) {min(ts)}–{max(ts)}ms',len(st)<=12 and max(ts)<1500,ts)
    check('MP2 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

# ======================= 4.4: خط المسار على الخريطة =======================
async def route_page(b,base,geo=False,vp=None,visits=None):
    c,pg=await plan_page(b,base,geo=geo,vp=vp)
    await pg.evaluate("core.planDay(today(),12)");ids=await pg.evaluate(BAD_ORDER_JS)
    if visits:await exec_visits(pg,ids,visits)
    await M.open_map(pg,500);return c,pg,ids
async def rt_state(pg):
    return await pg.evaluate("""()=>{const L_=[];LROUTE.eachLayer(l=>L_.push(l));const pl=L_.filter(l=>l instanceof L.Polyline&&!(l instanceof L.Polygon)),mk=L_.filter(l=>l instanceof L.Marker);
 return{n:L_.length,solid:pl.filter(l=>!l.options.dashArray).map(l=>l.getLatLngs().map(x=>[x.lat,x.lng])),dash:pl.filter(l=>l.options.dashArray).map(l=>l.getLatLngs().map(x=>[x.lat,x.lng])),
  nums:[...document.querySelectorAll('#lmap .rtn span')].map(e=>+e.textContent),done:[...document.querySelectorAll('#lmap .rtn.rtd span')].map(e=>+e.textContent),
  msg:document.querySelector('#mrtmsg').textContent,btn:document.querySelector('#mrt').textContent,pressed:document.querySelector('#mrt').getAttribute('aria-pressed'),RT:RTON}}""")
async def rt_on(pg):
    await pg.evaluate("document.querySelector('#mrt').scrollIntoView({block:'center'})");await pg.click('#mrt');await pg.wait_for_function("document.querySelector('#mrtmsg').textContent!==''");await pg.wait_for_timeout(300)
async def plan_geo(pg):
    ids=[x['id'] for x in await state(pg)];g=await cust_geo(pg,ids);return ids,g
def exp_route(g):
    return [(float(x['lat']),float(x['lng'])) for x in g if valid(x)],[i+1 for i,x in enumerate(g) if valid(x)]

async def t_route_map(b,base):
    c,pg,ids=await route_page(b,base,visits=[1,3]);ids,g=await plan_geo(pg);pts,nums=exp_route(g);nno=len(g)-len(pts)
    s0=await snap(pg);r0=await rt_state(pg)
    check('RM1 افتراضياً مُطفأ: لا خط ولا أرقام ولا رسالة في الخريطة، الزر «إظهار مسار خطة اليوم» وaria-pressed=false',r0['n']==0 and r0['nums']==[] and r0['msg']=='' and r0['btn']=='إظهار مسار خطة اليوم' and r0['pressed']=='false' and not r0['RT'],r0)
    await rt_on(pg);r=await rt_state(pg)
    line=r['solid'][0] if r['solid'] else []
    check('RM2 بعد التفعيل: خط واحد بنقاط الخطة بمواقع بنفس ترتيب الخطة تماماً (±1e-6)، بلا خط متقطع (لا GPS)',len(r['solid'])==1 and len(line)==len(pts) and all(abs(a[0]-b2[0])<1e-6 and abs(a[1]-b2[1])<1e-6 for a,b2 in zip(line,pts)) and r['dash']==[],[len(line),len(pts)])
    check('RM3 شارات أرقام التسلسل = أرقام الخطة (i+1) للعملاء بمواقع فقط وبترتيبها، والمنفّذة (2 و4) بلون مختلف',r['nums']==nums and r['done']==[2,4],[r['nums'],nums,r['done']])
    seq=[x for x in pts];km=sum(hav(seq[i],seq[i+1]) for i in range(len(seq)-1))/1000*1.3;mk=num(r['msg'],'مسافة تقديرية')
    check(f'RM4 السطر: عدد النقاط ({len(pts)}) ومسافة تقديرية = haversine مستقل × 1.3 (±0.1 كم) وذكر {nno} عملاء بلا موقع غير مرسومين، وزر «إخفاء مسار الخطة»',f'{len(pts)} نقطة' in r['msg'] and mk is not None and abs(mk-km)<0.11 and f'{nno} بلا موقع' in r['msg'] and r['btn']=='إخفاء مسار الخطة' and r['pressed']=='true',[r['msg'],km])
    check('RM5 التفعيل لا يغيّر أي بيانات (لقطة)',await snap(pg)==s0)
    await pg.click('#mrt');await pg.wait_for_timeout(300);r=await rt_state(pg)
    check('RM6 الإطفاء: يختفي الخط والأرقام والرسالة، والزر يعود',r['n']==0 and r['nums']==[] and r['msg']=='' and r['btn']=='إظهار مسار خطة اليوم' and not r['RT'],r)
    await rt_on(pg);await pg.evaluate("S.tab='plan';render()");await pg.wait_for_timeout(500);await pg.evaluate("S.tab='map';render()");await M.ready(pg);await pg.wait_for_timeout(1200)
    r=await rt_state(pg)
    check('RM7 التفعيل يبقى بعد التنقل بين التبويبات (الخط يُعاد رسمه)',r['RT'] and len(r['solid'])==1 and r['nums']==nums,[r['RT'],r['nums']])
    check('RM8 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

async def t_route_noplan(b,base):
    c,pg,reqs=await M.new_page(b,base,viewport={'width':1280,'height':900});js,rows=seed_js('0506',False);await pg.evaluate(js,rows);await pg.reload();await pg.wait_for_timeout(900);await M.open_map(pg,500)
    await rt_on(pg);r=await rt_state(pg)
    check('RMN1 بلا خطة لليوم: رسالة «لا خطة لهذا اليوم»، ولا طبقات، ولا خطأ',r['n']==0 and 'لا خطة لهذا اليوم' in r['msg'],r['msg'])
    await pg.evaluate("core.savePlan(today(),[],12)");await pg.click('#mrt');await pg.click('#mrt');await pg.wait_for_function("document.querySelector('#mrtmsg').textContent!==''");r=await rt_state(pg)
    check('RMN2 خطة فارغة: نفس الرسالة بلا طبقات',r['n']==0 and 'لا خطة' in r['msg'],r['msg'])
    check('RMN3 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

async def t_route_gps(b,base):
    c,pg,ids=await route_page(b,base,geo=True);ids,g=await plan_geo(pg);pts,nums=exp_route(g)
    await locate(pg);s1=await snap(pg);await rt_on(pg);r=await rt_state(pg)
    km=sum(hav(x,y) for x,y in zip([U]+pts,pts))/1000*1.3
    check('RMG1 مع موقعي: خط متقطع من موقعي إلى أول نقطة، والخط الأساسي كما هو، والمسافة تشمل ضلع موقعي (haversine مستقل)',len(r['dash'])==1 and abs(r['dash'][0][0][0]-U[0])<1e-6 and abs(r['dash'][0][1][0]-pts[0][0])<1e-6 and len(r['solid'][0])==len(pts) and '(من موقعي)' in r['msg'] and abs(num(r['msg'],'مسافة تقديرية')-km)<0.11,[r['msg'],km])
    check('RMG2 إحداثيات GPS لا تُحفظ في أي بيانات',str(U[0])[:9] not in s1 and str(U[0])[:9] not in await snap(pg))
    check('RMG3 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

async def t_route_coexist(b,base):
    c,pg,ids=await route_page(b,base,geo=True);ids,g=await plan_geo(pg);pts,nums=exp_route(g)
    await rt_on(pg);mv0=await pg.evaluate("MV.length")
    # تجميع: تقريب بعيد يُظهر مجموعات والخط باقٍ؛ المجموعات تقرّب ولا تفتح نموذجاً
    await view_at(pg,pts[0],9);await pg.wait_for_timeout(1200)
    ncl=await pg.evaluate("document.querySelectorAll('#lmap .marker-cluster').length");lay=await pg.evaluate("[LGRP.getLayers().length,MARK.size,MV.length]");r=await rt_state(pg)
    check('RMC1 التجميع يعمل والخط ظاهر: مجموعات ظاهرة، كل العلامات في المجموعة (لا تأثير على MARK/MV)، والخط والأرقام قائمة',ncl>=1 and lay[0]==lay[1]==lay[2]==mv0 and len(r['solid'])==1 and r['nums']==nums,[ncl,lay,r['nums']])
    if ncl:
        z0=await pg.evaluate("LMAP.getZoom()");cp=await pg.evaluate("(()=>{document.querySelector('#lmap').scrollIntoView({block:'center'});const e=document.querySelector('#lmap .marker-cluster'),r=e.getBoundingClientRect();return[r.left+r.width/2,r.top+r.height/2]})()")
        await pg.mouse.click(cp[0],cp[1]);await pg.wait_for_timeout(1200)
        check('RMC2 النقر على مجموعة والخط ظاهر: يقرّب ولا يفتح نموذج الإضافة',await pg.evaluate("LMAP.getZoom()")>z0 and not await modal_open(pg))
    # النقر على الخط نفسه وعلى شارة رقم
    mid=None
    for z in(14,13,12,11,10,9):
        seg=await pg.evaluate("""()=>{const a=LROUTE.getLayers().find(l=>l instanceof L.Polyline&&!l.options.dashArray).getLatLngs();let b=0,bd=-1;for(let i=0;i<a.length-1;i++){const d=a[i].distanceTo(a[i+1]);if(d>bd){bd=d;b=i}}return[[a[b].lat,a[b].lng],[a[b+1].lat,a[b+1].lng]]}""")
        m=[(seg[0][0]+seg[1][0])/2,(seg[0][1]+seg[1][1])/2];await view_at(pg,m,z);await pg.wait_for_timeout(500)
        px=await pg.evaluate("([a,b])=>{const p=LMAP.latLngToContainerPoint(a),q=LMAP.latLngToContainerPoint(b),s=LMAP.getSize(),c=s.divideBy(2);return[p.distanceTo(q),p.distanceTo(c),q.distanceTo(c),LROUTE.getLayers().filter(l=>l instanceof L.Marker&&/rtn/.test(l.options.icon.options.className)).every(l=>LMAP.latLngToContainerPoint(l.getLatLng()).distanceTo(c)>45),s.x]}",seg)
        if px[0]>110 and px[1]>45 and px[2]>45 and px[3] and px[0]<px[4]-60:mid=m;break
    if mid:
        await mclick(pg,mid);await pg.wait_for_timeout(500);op=await modal_open(pg);lat=float(await pg.input_value('#f [name=lat]')) if op else None
        check('RMC3 النقر على الخط (على فراغ) يفتح نموذج الإضافة كالمعتاد: الخط لا يعترض النقر',op and abs(lat-mid[0])<5e-4,[op,lat,mid]);await pg.click('#f [data-act=close]')
    else:check('RMC3 (لا توجد نقطة وسط مناسبة)',False)
    p0=await M.pt(pg,ids[0]) if False else None
    await view_at(pg,pts[0],17);await pg.wait_for_timeout(900);cid=[i for i,x in zip(ids,g) if valid(x)][0];p=await M.pt(pg,cid);await pg.mouse.click(p[0],p[1]);await pg.wait_for_timeout(400)
    check('RMC4 النقر على موقع عميل عليه شارة رقم: تُفتح بطاقة العميل (الشارة لا تحجب النقر) ولا نموذج إضافة',await pg.evaluate("!!document.querySelector('#mcard b')&&SELID")==cid and not await modal_open(pg),[]);await pg.evaluate("deselect()")
    # دائرة ومضلع وأقرب مني والخط ظاهر (مراجع مستقلة بـhaversine وWeb Mercator)
    allp=await pg.evaluate("MV.map(c=>({name:c.name,lat:c._lat,lng:c._lng}))")
    cc=list(PTS['A'][0]);await view_at(pg,cc,12);await set_area(pg,{'type':'circle','c':cc,'r':12000});nm=sorted(await A_names(pg))
    expn=sorted(x['name'] for x in allp if hav(cc,(x['lat'],x['lng']))<=12000)
    check('RMC5 الدائرة تعمل والخط ظاهر: العملاء داخل الدائرة = haversine مستقل، والخط باقٍ',nm==expn and len(nm)>=2 and len((await rt_state(pg))['solid'])==1,[nm,expn])
    from run_batch3_tests import pip
    tri=[list(off(pts[0],north=-1500,east=-1500)),list(off(pts[0],north=-1500,east=4000)),list(off(pts[0],north=4000,east=1000))]
    await set_area(pg,{'type':'poly','pts':tri});nm=sorted(await A_names(pg));expn=sorted(x['name'] for x in allp if pip((x['lat'],x['lng']),tri))
    check('RMC6 المضلع يعمل والخط ظاهر: العملاء داخل المضلع = اختبار نقطة-في-مضلع المستقل، والخط باقٍ',nm==expn and len(nm)>=1 and len((await rt_state(pg))['solid'])==1,[nm,expn])
    await pg.evaluate("AREA=null;drawArea();updateArea()")
    await locate(pg);near=await near_names(pg);expn=[k for k,d in sorted(((x['name'],hav(U,(x['lat'],x['lng']))) for x in allp),key=lambda y:y[1]) if d<=5000]
    r=await rt_state(pg)
    check('RMC7 GPS و«الأقرب مني» يعملان والخط ظاهر: القائمة مرتبة بالمسافة (haversine مستقل) ويظهر خط موقعي المتقطع',near==expn and len(near)>=2 and len(r['dash'])==1,[near,expn,len(r['dash'])])
    check('RMC8 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

async def t_route_update(b,base):
    c,pg,ids=await route_page(b,base);ids,g=await plan_geo(pg);pts,nums=exp_route(g);await pg.evaluate("window.__m=LMAP;window.__g=LGRP");await rt_on(pg)
    # إضافة عميل بالنقر على فراغ: لا يدخل الخطة فلا يتغير الخط، والخريطة نفسها
    E=off(pts[0],north=-9000,east=-9000);await view_at(pg,E,13);await pg.wait_for_timeout(500);await mclick(pg,E);await pg.wait_for_timeout(500)
    await fill_form(pg,name='خارج-الخطة',phone='0509990001');await pg.click('#f button[type=submit]');await pg.wait_for_timeout(1000);r=await rt_state(pg)
    check('RMU1 إضافة عميل بالنقر (ليس في الخطة) والمسار مفعّل: يبقى الخط والأرقام كما هي، ونفس الخريطة',r['nums']==nums and len(r['solid'][0])==len(pts) and await pg.evaluate("LMAP===window.__m&&LGRP===window.__g&&MV.length")==len(pts)+1,[r['nums']])
    # سحب عميل من الخطة وحفظ الموقع الجديد: يتحرك رأس الخط
    tgt=[i for i,x in zip(ids,g) if valid(x)][2];pos=await pg.evaluate("id=>{const m=MARK.get(id).getLatLng();return[m.lat,m.lng]}",tgt);await view_at(pg,pos,17);await pg.wait_for_timeout(900)
    p=await M.pt(pg,tgt);await pg.mouse.click(p[0],p[1]);await pg.wait_for_timeout(300)
    from run_batch3_tests import drag_pin
    await drag_pin(pg,120,-60);new=await pg.evaluate("DRAG.ll");await pg.click('[data-act=dsave]');await pg.wait_for_timeout(1500)
    r=await rt_state(pg);line=r['solid'][0]
    check('RMU2 حفظ موقع عميل من الخطة بالسحب: يتحرك رأس الخط إلى الموقع الجديد (±1e-6) وتبقى الأرقام والترتيب، ونفس الخريطة',abs(line[2][0]-new[0])<1e-6 and abs(line[2][1]-new[1])<1e-6 and r['nums']==nums and len(line)==len(pts) and await pg.evaluate("LMAP===window.__m")==True,[line[2],new])
    # تغيير ترتيب الخطة ثم العودة: الخط يتبع الترتيب
    await pg.evaluate("S.tab='plan';render()");await pg.wait_for_timeout(500)
    sx=await state(pg);mv=[k for k,x in enumerate(sx) if x['loc'] and not x['done']]
    await pg.evaluate("id=>core.planMove(today(),id,1)",sx[mv[0]]['id']);await pg.evaluate("S.tab='map';render()");await M.ready(pg);await pg.wait_for_timeout(1300)
    ids2,g2=await plan_geo(pg);pts2,nums2=exp_route(g2);r=await rt_state(pg)
    check('RMU3 بعد تغيير ترتيب الخطة (▼ يدوي) والعودة للخريطة: الخط يتبع الترتيب الجديد (رؤوسه بترتيب الخطة الجديد، مختلفة عن السابق) والأرقام = ترقيم الخطة',r['nums']==nums2 and pts2!=pts and all(abs(a[0]-b2[0])<1e-6 and abs(a[1]-b2[1])<1e-6 for a,b2 in zip(r['solid'][0],pts2)),[nums,nums2,pts2==pts])
    # فلتر
    await pg.evaluate("document.querySelector('#mfn').closest('details').open=true");cl=await pg.evaluate("core.getS('classes')");await pg.select_option('[data-mf=class]',cl[1]);await pg.wait_for_timeout(900);r=await rt_state(pg);mv=await pg.evaluate("MV.length")
    check('RMU4 فلتر على الخريطة: يقلّ عدد العلامات (MV) بينما الخط يعرض الخطة كاملة (سلوك موثّق)',mv<len(pts)+1 and r['nums']==nums2 and len(r['solid'][0])==len(pts2),[mv,r['nums']])
    check('RMU5 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

async def t_route_ui_perf(b,base):
    for tag,vp,touch in(('هاتف 390px',{'width':390,'height':844},True),('كمبيوتر 1280px',{'width':1280,'height':900},False)):
        c,pg=await plan_page(b,base,vp=vp)
        await pg.evaluate("core.planDay(today(),12)");await pg.evaluate(BAD_ORDER_JS);await M.open_map(pg,500);await rt_on(pg)
        g=await pg.evaluate("""()=>{const b=document.querySelector('#mrt').getBoundingClientRect(),m=document.querySelector('#mrtmsg').getBoundingClientRect();return{bh:Math.round(b.height),bw:Math.round(b.width),vw:innerWidth,ov:document.documentElement.scrollWidth-innerWidth,mr:Math.round(m.right),ml:Math.round(m.left),dir:getComputedStyle(document.querySelector('#mrtmsg')).direction,nm:document.querySelectorAll('#lmap .rtn').length}}""")
        check(f'RMUI {tag}: زر المسار ≥36px، الرسالة ضمن العرض، RTL، بلا تمرير أفقي، وشارات الأرقام ظاهرة ({g["nm"]})',g['bh']>=36 and g['mr']<=g['vw']+1 and g['ml']>=-1 and g['ov']<=1 and g['dir']=='rtl' and g['nm']>=5,g)
        await pg.evaluate("document.querySelector('#lmap').scrollIntoView({block:'center'})");await pg.screenshot(path=str(SCR/('route_'+('mobile' if touch else 'desktop')+'.png')))
        check(f'RMUI لا أخطاء JS ({tag})',not errs(c),errs(c)[:3]);await c.c.close()
    c,pg,reqs=await M.new_page(b,base,viewport={'width':1280,'height':900})
    await pg.evaluate("""async(N)=>{const D=['الياسمين','الملقا','النخيل','العليا','الروضة'],S=await core.getS('statuses'),C=await core.getS('classes');for(let i=0;i<N;i++){const r=await core.create('customers',{name:'ع'+i,phone:'05'+String(40000000+i),district:D[i%5],sector:'ش'+(i%6),class:C[i%C.length],status:S[i%S.length],lat:i%25===0?null:24.45+(i%40)*0.004+(i%7)*0.0003,lng:i%25===0?null:46.45+Math.floor(i/40)*0.004+(i%5)*0.0003});if(r.err)throw new Error(r.err)}}""",1000)
    await pg.reload();await pg.wait_for_timeout(1500);await pg.evaluate("core.planDay(today(),12)");await pg.evaluate(BAD_ORDER_JS);await M.open_map(pg,1500)
    t0=time.time();await pg.evaluate("document.querySelector('#mrt').scrollIntoView({block:'center'})");await pg.click('#mrt');await pg.wait_for_function("document.querySelector('#mrtmsg').textContent!==''");tm=int((time.time()-t0)*1000);r=await rt_state(pg)
    t0=time.time();await pg.evaluate("refreshMap()");await pg.wait_for_function("document.querySelector('#mrtmsg').textContent!==''&&document.querySelectorAll('#lmap .rtn').length>0");trf=int((time.time()-t0)*1000);r2=await rt_state(pg);mv=await pg.evaluate("[MV.length,MARK.size,LGRP.getLayers().length]")
    check(f'RMP1 قاعدة 1000 عميل وخطة 12: تفعيل المسار {tm}ms (يشمل نقر Playwright)، وإعادة رسم الخريطة مع المسار {trf}ms، بلا تكرار علامات ({mv})',len(r['nums'])>=5 and r2['nums']==r['nums'] and mv[0]==mv[1]==mv[2] and mv[0]>900 and tm<3000 and trf<4000,[tm,trf,mv])
    check('RMP2 لا أخطاء JS',not errs(c),errs(c)[:3]);await c.c.close()

async def main():
    srv,port,root=serve();base=f'http://127.0.0.1:{port}'
    G=[t_route_unit,t_route_ui,t_route_gps_ui,t_route_perf,t_opt_flow,t_opt_frozen,t_opt_guards,t_opt_nogps,t_opt_ui_perf,t_move_unit,t_move_ui,t_move_conc,t_move_opt,t_move_perf,t_route_map,t_route_noplan,t_route_gps,t_route_coexist,t_route_update,t_route_ui_perf]
    async with async_playwright() as p:
        b=await p.chromium.launch()
        for t in G if len(sys.argv)<2 else[globals()[a] for a in sys.argv[1:]]:
            try:await t(b,base)
            except Exception as e:
                import traceback;traceback.print_exc();check(t.__name__+' (استثناء)',False,repr(e)[:500])
        await b.close()
    out={'total':len(RES),'passed':sum(r['ok'] for r in RES),'failed':sum(not r['ok'] for r in RES),'results':RES}
    (HERE/'results_batch4.json').write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf8')
    print(f"\n{out['passed']}/{out['total']} passed");sys.exit(1 if out['failed'] else 0)
if __name__=='__main__':asyncio.run(main())
