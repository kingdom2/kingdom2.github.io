#!/usr/bin/env python3
"""اختبارات المتابعة قبل إغلاق الدفعة 2:
 (1) حدود فلتر «بلا زيارة 30/60/90 يوماً+» عبر مصفوفة (المنطقة الزمنية × وقت اليوم) بوقت مُجمَّد في المتصفح.
 (2) العملاء بلا إحداثيات: قوائم العملاء، تصدير CSV، وحسابات المسافة (تخطيط اليوم وقائمة الشاشة).
الوقت: page.clock.set_fixed_time (يثبّت Date في المتصفح) مع timezone_id، والتواريخ المتوقعة تُحسب في بايثون مستقلةً عن كود التطبيق."""
import asyncio,csv,io,json,re,sys
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import run_map_tests as M
import run_tests as R
from run_tests import *
check=R.check
AR=str.maketrans('٠١٢٣٤٥٦٧٨٩٫','0123456789.')
KS=[29,30,31,59,60,61,89,90,91]
TIMES=[(0,5),(2,50),(12,0),(21,10),(23,55)]   # محلي: بعد منتصف الليل بقليل، 02:50 (=23:50 UTC الأمس للرياض)، ظهراً، 21:10 (=18:10 UTC)، قبل منتصف الليل
ZONES=['Asia/Riyadh','UTC']

SEED_DATES="""async()=>{const[y,m,d]=today().split('-').map(Number),at=(k,h,mi)=>new Date(y,m-1,d-k,h,mi).toISOString();
 const nonDone=(await core.getS('outcomes')).find(o=>!o.done).name,I={};let n=0;
 const mk=async(nm,lat)=>{const r=await core.create('customers',{name:nm,phone:'0503'+String(100000+(n++)),sector:'ق',class:'B',status:'نشط',lat:24.7+n*0.001,lng:46.7+n*0.001});if(r.err)throw new Error(nm+':'+r.err);I[nm]=r.ok.id;return r.ok.id};
 for(const k of %s){
  for(const[tag,h,mi]of[['a',0,10],['b',23,50]]){const id=await mk('K'+k+tag);const r=await core.addVisit({customerId:id,outcome:'تمت الزيارة',at:at(k,h,mi)});if(r.err)throw new Error('visit '+k+tag+':'+r.err)}}
 await mk('NEVER');
 const mx=await mk('MX61');await core.addVisit({customerId:mx,outcome:'تمت الزيارة',at:at(61,12,0)});const r2=await core.addVisit({customerId:mx,outcome:nonDone,at:at(1,12,0)});if(r2.err)throw new Error('nd:'+r2.err);
 return I}""" % json.dumps(KS)

def expected(N):
    s={f'K{k}{t}' for k in KS for t in 'ab' if k>=N}|{'NEVER'}
    if 61>=N:s.add('MX61')
    return sorted(s)

async def page_at(b,base,tz,hh,mm,tile=True):
    now=datetime(2026,11,11,hh,mm,tzinfo=ZoneInfo(tz))
    c=await Ctx(b,base,timezone_id=tz,viewport={'width':390,'height':844}).open()
    await c.c.clock.set_fixed_time(now)
    async def h(route):await route.fulfill(status=200,content_type='image/png',body=M.TILE)
    await c.c.route('https://tile.openstreetmap.org/**',h)
    pg=await c.page('new/index.html',900);pg.on('dialog',lambda d:asyncio.ensure_future(d.accept()))
    return c,pg,now

async def t_dates(b,base):
    for tz in ZONES:
        for hh,mm in TIMES:
            tag=f'{tz} {hh:02d}:{mm:02d}'
            c,pg,now=await page_at(b,base,tz,hh,mm)
            try:
                tl=await pg.evaluate("[today(),Intl.DateTimeFormat().resolvedOptions().timeZone,new Date().toISOString()]")
                want_today=now.astimezone(ZoneInfo(tz)).strftime('%Y-%m-%d')
                ok0=tl[0]==want_today and tl[1]==tz
                await pg.evaluate(SEED_DATES);await pg.reload();await pg.wait_for_timeout(900)
                # (أ) عدد الأيام المحسوب لكل عميل = k المقصود تماماً
                diff=await pg.evaluate("""async()=>{const x=await core.ctx(),td=today(),out=[];for(const c of x.custs){const m=/^K(\\d+)/.exec(c.name);if(!m)continue;const inf=dueInfo(c,x.vm.get(c.id),x.cad,td);if(inf.sinceDone!==+m[1])out.push([c.name,inf.sinceDone,(x.vm.get(c.id)||[]).map(v=>v.date)])}return out}""")
                check(f'D1 [{tag}] اليوم المحلي = {want_today} (المنطقة {tz}) وكل عميل K<k> أيامه المحسوبة = k بالضبط (18 عميلاً)',ok0 and not diff,[tl,diff[:3]])
                # (ب) الخريطة
                await M.open_map(pg,300);await M.open_adv(pg);res={}
                for N in(30,60,90):
                    await M.set_filter(pg,'visit',str(N));res[N]=await pg.evaluate(M.NAMES())
                bad={N:[sorted(set(res[N])-set(expected(N))),sorted(set(expected(N))-set(res[N]))] for N in res if res[N]!=expected(N)}
                check(f'D2 [{tag}] الخريطة: «بلا زيارة N+» عند N=30/60/90: قبل الحد بيوم يُستبعد، وعند الحد وبعده بيوم يُدرَج (والبلا زيارة وMX61 صحيحان)',not bad,bad)
                # (ج) شاشة العملاء
                cnt={}
                for N in(30,60,90):
                    await pg.evaluate("S.f={custom:{},visit:'%d'};S.q='';S.tab='cust';render()"%N);await pg.wait_for_timeout(600)
                    t=(await pg.inner_text('#list .muted')).translate(AR);m=re.match(r'(\d+) من (\d+)',t);cnt[N]=(int(m.group(1)),int(m.group(2))) if m else t
                badc={N:v for N,v in cnt.items() if v!=(len(expected(N)),len(KS)*2+2)}
                check(f'D3 [{tag}] شاشة العملاء: أعداد المطابقين لـ30/60/90 = {[len(expected(N)) for N in(30,60,90)]} من {len(KS)*2+2}',not badc,[cnt,badc])
                real=[e for e in c.errs if 'Failed to load' not in e]
                if real:check(f'D4 [{tag}] لا أخطاء JS',False,real[:2])
            except Exception as e:check(f'D [{tag}] استثناء',False,repr(e)[:400])
            finally:await c.c.close()

SEED_NOLOC="""async()=>{const I={};let n=0;
 const mk=async(nm,d)=>{const r=await core.create('customers',{name:nm,phone:'0504'+String(100000+(n++)),sector:'ق',class:'B',status:'نشط',...d});if(r.err)throw new Error(nm+':'+r.err);I[nm]=r.ok.id};
 await mk('L1',{lat:24.70,lng:46.70});await mk('L2',{lat:24.72,lng:46.74});await mk('L3',{lat:24.66,lng:46.80});await mk('L4',{lat:24.80,lng:46.65});await mk('L5',{lat:24.74,lng:46.71});
 await mk('N-a',{lat:null,lng:null});await mk('N-b',{});await mk('N-c',{lat:'',lng:''});
 await mk('X-bypass-empty',{});await mk('X-bypass-999',{lat:24.7,lng:46.7});await mk('X-bypass-zero',{lat:24.7,lng:46.7});
 await core.patchMany([{id:I['X-bypass-empty'],patch:{lat:'',lng:''}},{id:I['X-bypass-999'],patch:{lat:999,lng:46}},{id:I['X-bypass-zero'],patch:{lat:0,lng:0}}],'اختبار حالات حدية');
 return I}"""
LOC=['L1','L2','L3','L4','L5']

async def t_noloc(b,base):
    c,pg,reqs=await M.new_page(b,base,viewport={'width':390,'height':844})
    ids=await pg.evaluate(SEED_NOLOC);await pg.reload();await pg.wait_for_timeout(900)
    # --- قوائم العملاء ---
    await pg.evaluate("S.f={custom:{}};S.q='';S.tab='cust';render()");await pg.wait_for_timeout(700)
    txt=await pg.inner_text('#list');rows=await pg.evaluate("[...document.querySelectorAll('#list .row .t > b')].map(e=>e.textContent)")
    check('Z1 شاشة العملاء تعرض كل العملاء (11) بمن فيهم بلا الموقع، دون «null/undefined/NaN» في النص',len(rows)==11 and all(n in rows for n in['N-a','N-b','N-c']) and not re.search(r'null|undefined|NaN',txt),[len(rows),txt[:120]])
    await pg.evaluate("S.f={custom:{},loc:'no'};render()");await pg.wait_for_timeout(600)
    no=await pg.evaluate("[...document.querySelectorAll('#list .row .t > b')].map(e=>e.textContent).sort()")
    check('Z2 فلتر «بلا موقع» في شاشة العملاء: N-a وN-b وN-c (null/غير موجود/مفروغ منتظم عبر الإدخال العادي) فقط، ولا أي عميل له موقع',['N-a','N-b','N-c']==[n for n in no if n.startswith('N-')] and not any(n.startswith('L') for n in no),no)
    await pg.evaluate("S.f={custom:{},loc:'yes'};render()");await pg.wait_for_timeout(600)
    yes=await pg.evaluate("[...document.querySelectorAll('#list .row .t > b')].map(e=>e.textContent).sort()")
    check('Z3 فلتر «له موقع»: L1..L5 ولا أي N-*',all(l in yes for l in LOC) and not any(n.startswith('N-') for n in yes),yes)
    # --- الخريطة وقائمة الشاشة ---
    await pg.evaluate("S.tab='map';render()");await M.open_map(pg,300)
    n=await pg.evaluate(M.NAMES());cnt=await pg.inner_text('#mcount')
    check('Z4 الخريطة: العلامات = L1..L5 فقط؛ و«بلا موقع» تضم N-a وN-b وN-c وX-bypass-empty، و«غير صالحة» X-bypass-999 وX-bypass-zero',n==LOC and '5 على الخريطة · 4 بلا موقع · 2 إحداثياتهم غير صالحة' in cnt,[n,cnt])
    await pg.evaluate("LMAP.setView([20,40],3,{animate:false})");await pg.wait_for_timeout(500)
    vw=await pg.evaluate("[document.querySelector('#mvn').textContent,document.querySelector('#mvlist').textContent]")
    check('Z5 قائمة «عملاء هذه الشاشة» بعد تبعيد العالم: 5 فقط (لا بلا موقع ولا غير صالح)، والمسافات أرقام صحيحة لا NaN',vw[0]=='5' and not re.search(r'NaN|Infinity|undefined|null',vw[1]) and not any(x in vw[1] for x in['N-','X-']),vw)
    # --- CSV ---
    async def dl():
        async with pg.expect_download() as d:await pg.click('[data-act=mexport]')
        d=await d.value;return Path(await d.path()).read_bytes().decode('utf8')
    await pg.evaluate("Object.assign(MF,MDEF(),{vf:''});MS.fit=false;render()");await M.open_map(pg,300)
    raw=await dl();rows=list(csv.reader(io.StringIO(raw.lstrip('\\ufeff'))));by={r[0]:r for r in rows[1:]}
    check('Z6 CSV: كل العملاء الـ11 + العناوين؛ لا «null/undefined/NaN/Infinity» في أي خلية',len(rows)==12 and not re.search(r'null|undefined|NaN|Infinity',raw),[len(rows),re.findall(r'null|undefined|NaN|Infinity',raw)[:3]])
    ll=lambda k:by[k][-2:]
    check('Z7 CSV: إحداثيات بلا الموقع فارغة (null/غير موجود/مفروغ)؛ وغير الصالحة (999، (0,0)) فارغة أيضاً لا قيمة خام؛ وصحيحة لمن لهم موقع',all(ll(k)==['',''] for k in['N-a','N-b','N-c','X-bypass-empty','X-bypass-999','X-bypass-zero']) and ll('L1')==['24.7','46.7'] and ll('L3')==['24.66','46.8'],{k:ll(k) for k in by})
    # --- حسابات المسافة: مخطط اليوم ---
    pl=await pg.evaluate("""async()=>{const ctx=await core.ctx(),td=today(),isNum=v=>typeof v==='number'&&Number.isFinite(v),clean=ctx.custs.filter(c=>!c.name.startsWith('X-')),loc=clean.filter(c=>isNum(c.lat)&&isNum(c.lng));
      const A=buildDay({...ctx,custs:clean},td,40,new Set(),null),B=buildDay({...ctx,custs:loc},td,40,new Set(),null),Z=buildDay(ctx,td,40,new Set(),null),nm=new Map(ctx.custs.map(c=>[c.id,c.name]));
      return{Z:Z.map(i=>[nm.get(i.customerId),i.reason]),A:A.map(i=>[nm.get(i.customerId),i.reason]),B:B.map(i=>[nm.get(i.customerId),i.reason]),all:ctx.custs.length}}""")
    Aloc=[x for x in pl['A'] if x[0] in LOC];Bn=[x for x in pl['B'] if x[0] in LOC]
    check('Z8 مخطط اليوم (buildDay، بدون عملاء X-*): المواقع الخمسة تُرتَّب وتُوصَف بالمسافات نفسها مع وجود بلا الموقع وبدونهم (لا يدخلون الوسط ولا الترتيب)',Aloc==Bn and len(Aloc)==5 and any('يبعد' in x[1] for x in Aloc),[Aloc,Bn])
    nonl=[x for x in pl['A'] if x[0].startswith('N-')]
    tail=[x[0] for x in pl['A']][-len(nonl):] if nonl else []
    check('Z9 مخطط اليوم: العملاء بلا موقع (N-*) يُدرجون في الخطة بعد أصحاب المواقع، دون «يبعد … كم» ودون NaN',len(nonl)==3 and all(t.startswith('N-') for t in tail) and not any('يبعد' in x[1] or 'NaN' in x[1] for x in nonl) and 'NaN' not in json.dumps(pl['A'],ensure_ascii=False),[pl['A']])
    # --- بيانات قديمة/متجاوزة للتحقق (''، 999، (0,0)): تبقى في الخطة لكنها لا تدخل المسافات ولا الوسط ---
    xb=[x for x in pl['Z'] if x[0].startswith('X-')];Zloc=[x for x in pl['Z'] if x[0] in LOC]
    check('Z11 مخطط اليوم مع بيانات غير صالحة مخزَّنة (\'\'، 999، (0,0)): تبقى في الخطة موسومة «بلا موقع» دون «يبعد»، ومواقع L1..L5 وترتيبها ومسافاتها لا تتغير',len(xb)==3 and all('بلا موقع' in x[1] and 'يبعد' not in x[1] for x in xb) and Zloc==Bn,[xb,Zloc==Bn])
    check('Z10 لا أخطاء JS',not [e for e in c.errs if 'Failed to load' not in e],c.errs[:3]);await c.c.close()

async def t_zero(b,base):
    c,pg,reqs=await M.new_page(b,base,viewport={'width':390,'height':844})
    ids=await pg.evaluate(SEED_NOLOC);await pg.reload();await pg.wait_for_timeout(900)
    r=await pg.evaluate("""async()=>{let n=0;const mk=(lat,lng)=>core.create('customers',{name:'ص'+(n++),phone:'05055'+String(10000+n),lat,lng}),o={};
      o.rej=[];for(const[a,b]of[[0,0],['0','0'],['٠','٠'],['0.0','0.0'],['٠٫٠','٠٫٠'],[-0,0]])o.rej.push((await mk(a,b)).err||'ACCEPTED');
      o.acc=[];for(const[a,b]of[[0,5],[5,0],[0.0001,0.0001],[-0.5,0]])o.acc.push((await mk(a,b)).err||'ok');
      o.imp=[core.validate({name:'x',lat:'0',lng:'0'}),core.validate({name:'x',lat:'',lng:''}),core.validate({name:'x',lat:'24.7',lng:'46.7'}),core.validate({name:'x',lat:'0',lng:''})];
      return o}""")
    check('Zr1 التحقق العادي (إنشاء): (0,0) تُرفض بكل صيغها دون استثناء؛ وبرسالة (0,0) الواضحة في الصيغ الخمس التي يفهمها التحقق (أرقام، نص، أرقام عربية، 0.0، -0)، أما «٠٫٠» (فاصلة عربية) فمرفوضة كإحداثيات غير صحيحة كما كانت دائماً',all(e!='ACCEPTED' for e in r['rej']) and sum('(0,0)' in e for e in r['rej'])==5 and r['rej'][4]=='الإحداثيات غير صحيحة',r['rej'])
    check('Zr2 لا رفض زائد: (0,5) و(5,0) و(0.0001,0.0001) و(-0.5,0) مقبولة',r['acc']==['ok']*4,r['acc'])
    check('Zr3 مسار الاستيراد (يستخدم core.validate نفسها): (0,0) مرفوضة، والفارغة والصحيحة مقبولة، وزوج ناقص مرفوض كما قبل',('(0,0)' in r['imp'][0]) and r['imp'][1] is None and r['imp'][2] is None and r['imp'][3]=='أدخل خط العرض والطول معاً',r['imp'])
    u=await pg.evaluate("""async(I)=>{const id=I.L1,b=await core.get('customers',id),e=await core.update('customers',id,{lat:0,lng:0}),e2=await core.update('customers',id,{lat:'0',lng:'0'}),a=await core.get('customers',id);return{e:e.err,e2:e2.err,same:a.lat===b.lat&&a.lng===b.lng&&a.updatedAt===b.updatedAt}}""",ids)
    check('Zr4 تحديث عميل صالح إلى (0,0) يُرفض (رقماً أو نصاً) ولا يتغير السجل ولا وقت التحديث','(0,0)' in (u['e'] or '') and '(0,0)' in (u['e2'] or '') and u['same'],u)
    lg=await pg.evaluate("""async(I)=>{const id=I['X-bypass-zero'],o={};o.before=(await core.get('customers',id)).lat;
      const r1=await core.update('customers',id,{status:'متوقف'});o.upd=r1.err||'ok';await core.bulk('customers',[id],{class:'A'});const a=await core.get('customers',id);o.after=[a.lat,a.lng,a.status,a.class];
      const r2=await core.update('customers',id,{lat:'0',lng:'0'});o.str=r2.err||'ok';const r3=await core.update('customers',id,{lat:24.7,lng:46.7});o.fix=r3.err||'ok';return o}""",ids)
    check('Zr5 سجل قديم مخزَّن بـ(0,0): تعديله وتغيير حالته وتصنيفه (عملية جماعية) لا يفشل، ويمكن إصلاحه بإحداثيات صحيحة؛ أما إعادة إدخال «0,0» نصاً من النموذج فتُرفض',lg['upd']=='ok' and lg['after']==[0,0,'متوقف','A'] and '(0,0)' in lg['str'] and lg['fix']=='ok',lg)
    # نموذج تعديل العميل
    await pg.evaluate("openForm('%s')"%ids['L2']);await pg.wait_for_selector('#f [name=lat]',timeout=4000)
    await pg.fill('#f [name=lat]','0');await pg.fill('#f [name=lng]','0');await pg.click('#f button[type=submit]');await pg.wait_for_timeout(600)
    row=await pg.evaluate("core.get('customers','%s')"%ids['L2']);tt=await pg.inner_text('#toast') if await pg.locator('#toast').count() else ''
    check('Zr6 نموذج تعديل العميل: إدخال 0 و0 يُرفض برسالة (0,0) ولا يُحفظ',row['lat']==24.72 and '(0,0)' in tt,[row['lat'],tt])
    await pg.evaluate("closeModal()")
    # تعيين الموقع من الخريطة
    await pg.evaluate("S.tab='map';render()");await M.open_map(pg,300)
    before=await pg.evaluate("core.get('customers','%s')"%ids['L3'])
    await pg.evaluate("MOVE='%s';render()"%ids['L3']);await M.ready(pg);await pg.wait_for_timeout(400)
    seen=[];pg.on('dialog',lambda d:seen.append(d.message))
    await pg.evaluate("LMAP.fire('click',{latlng:L.latLng(0,0)})");await pg.wait_for_timeout(700)
    after=await pg.evaluate("core.get('customers','%s')"%ids['L3']);tt=await pg.inner_text('#toast') if await pg.locator('#toast').count() else ''
    check('Zr7 تعيين الموقع بالنقر على (0,0) بعد التأكيد: يُرفض برسالة (0,0)، ولا يتغير السجل',after['lat']==before['lat'] and after['lng']==before['lng'] and after['updatedAt']==before['updatedAt'] and '(0,0)' in tt,[before['lat'],after['lat'],tt,seen])
    await pg.evaluate("MOVE='%s';render()"%ids['L3']);await M.ready(pg);await pg.wait_for_timeout(300)
    await pg.evaluate("LMAP.fire('click',{latlng:L.latLng(24.5,46.5)})");await pg.wait_for_timeout(700)
    ok=await pg.evaluate("core.get('customers','%s')"%ids['L3'])
    check('Zr8 ضابط مقابل: نقر على موقع صالح (24.5, 46.5) يُحفظ بشكل طبيعي',abs(ok['lat']-24.5)<1e-9 and abs(ok['lng']-46.5)<1e-9,[ok['lat'],ok['lng']])
    # اقتراح المجموعات: يستبعد بلا الموقع وغير الصالح فقط
    await pg.evaluate("S.tab='cov';render()");await pg.wait_for_selector('[data-act=grpprev]',timeout=4000);await pg.click('[data-act=grpprev]');await pg.wait_for_selector('#modal.on',timeout=4000);await pg.wait_for_timeout(300)
    mt=(await pg.inner_text('#modal')).translate(AR)
    ex=await pg.evaluate("""core.list('customers').then(l=>{const ok=c=>{const a=c.lat===null||c.lat===undefined||c.lat===''?NaN:+c.lat,b=c.lng===null||c.lng===undefined||c.lng===''?NaN:+c.lng;return isFinite(a)&&isFinite(b)&&Math.abs(a)<=90&&Math.abs(b)<=180&&!(a===0&&b===0)};return{grouped:l.filter(c=>ok(c)&&c.status!=='متوقف').length,noloc:l.filter(c=>!ok(c)).length,total:l.length}})""")
    check('Zr9 اقتراح المجموعات: يضم أصحاب المواقع الصالحة غير المتوقفين فقط، ويصرّح بعدد غير الصالح/بلا الموقع الذين لا يدخلون التجميع (المتوقع محسوب من القاعدة بقاعدة مستقلة)',f"{ex['grouped']} عميل في" in mt and f"{ex['noloc']} عميل بلا موقع صالح لا يدخل" in mt and ex['noloc']==5,[ex,mt[:110]])
    check('Zr10 كل العملاء باقون في القائمة العامة: 11 بذرة + 4 مقبولين = 15 (والمرفوضة لم تُنشأ)',ex['total']==15,ex)
    check('Zr11 لا أخطاء JS',not [e for e in c.errs if 'Failed to load' not in e],c.errs[:3]);await c.c.close()

async def main():
    srv,port,root=serve();base=f'http://127.0.0.1:{port}'
    async with async_playwright() as p:
        b=await p.chromium.launch()
        for t in(t_dates,t_noloc,t_zero) if len(sys.argv)<2 else[globals()[a] for a in sys.argv[1:]]:
            try:await t(b,base)
            except Exception as e:check(t.__name__+' (استثناء)',False,repr(e)[:500])
        await b.close()
    out={'total':len(RES),'passed':sum(r['ok'] for r in RES),'failed':sum(not r['ok'] for r in RES),'results':RES}
    (HERE/'results_followup.json').write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf8')
    print(f"\n{out['passed']}/{out['total']} passed");sys.exit(1 if out['failed'] else 0)
if __name__=='__main__':asyncio.run(main())
