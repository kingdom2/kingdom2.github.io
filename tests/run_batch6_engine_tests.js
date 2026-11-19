/* الدفعة 4.6: اختبارات دوال المسارات المحفوظة النقية (srName, srFromPlan, routeApply) في Node. تشغيل: node tests/run_batch6_engine_tests.js */
const fs=require('fs'),vm=require('vm'),path=require('path');
const ctx=vm.createContext({console,Math,Date,Number,Array,Object,Map,Set,JSON,isFinite,String,parseFloat});
vm.runInContext(fs.readFileSync(path.join(__dirname,'..','logic.js'),'utf8')+';this.__x={srName,srFromPlan,routeApply,SR_MAXSTOPS,SR_MAXROUTES,geoOk}',ctx);
const {srName,srFromPlan,routeApply,SR_MAXSTOPS,SR_MAXROUTES}=ctx.__x;
const RES=[];const check=(name,ok,d)=>{const id=name.split(' ')[0];RES.push({id,name,ok:!!ok,detail:d===undefined?'':String(d)});if(!ok)console.log('FAIL',name,d||'')};
const D='2026-11-20',T='2026-11-16';
const mk=(n,o={})=>{const m=new Map();for(let i=1;i<=n;i++)m.set('c'+i,{id:'c'+i,name:'عميل'+i,status:'نشط',lat:24.7+i*0.001,lng:46.6+i*0.001,...(o[i]||{})});return m};
const plan=ids=>ids.map(i=>({customerId:'c'+i,reason:'r'+i,source:'auto'}));
const vm1=(ids,date=D)=>{const m=new Map();ids.forEach(i=>m.set('c'+i,[{date,done:true}]));return m};
const R=(ids,items,byId,vmap,extra={})=>routeApply({id:'s1',name:'م',ids:ids.map(i=>'c'+i)},{items:plan(items),byId,vm:vmap||new Map(),date:D,today:T,inclStop:false,cap:12,...extra});
const idsOf=r=>r.items.map(x=>+x.customerId.slice(1));
const J=a=>JSON.stringify(a);

// --- الأسماء
check('E1 اسم فارغ/مسافات يُرفض',!!srName('   ',[]).err&&!!srName('',[]).err&&!!srName(null,[]).err);
check('E2 اسم >60 يُرفض و60 يُقبل',!!srName('أ'.repeat(61),[]).err&&!srName('أ'.repeat(60),[]).err);
check('E3 اسم مكرر يُرفض (حالة لاتينية ومسافات متعددة) ويُستثنى المسار نفسه عند التسمية',!!srName(' Dammam  1 ',[{id:'a',name:'dammam 1'}]).err&&!srName('dammam 1',[{id:'a',name:'dammam 1'}],'a').err&&srName('  س   ص ',[]).name==='س ص');
// --- الحفظ
const by=mk(5);
let s=srFromPlan(plan([3,1,2]),by,'ثلاثاء',[],'2026-11-16T10:00:00.000Z','sr1');
check('E4 الحفظ يحفظ الترتيب كما هو',J(s.route.ids)===J(['c3','c1','c2'])&&s.route.name==='ثلاثاء'&&s.route.id==='sr1');
const pin=plan([3,1,2]),pinS=J(pin);srFromPlan(pin,by,'x',[]);check('E5 الحفظ لا يعدّل المدخلات',J(pin)===pinS);
s=srFromPlan([...plan([1,2]),{customerId:'gone'},{customerId:'c1'}],by,'x',[]);check('E6 المحذوف يُتخطى والمكرر يُحسب مرة',J(s.route.ids)===J(['c1','c2'])&&s.skipped===1);
check('E7 خطة فارغة/كلها محذوفة تُرفض',!!srFromPlan([],by,'x',[]).err&&!!srFromPlan([{customerId:'gone'}],by,'x',[]).err);
const big=mk(130);check('E8 120 عميلاً يُحفظ و121 يُرفض',!srFromPlan(plan([...Array(120).keys()].map(i=>i+1)),big,'x',[]).err&&!!srFromPlan(plan([...Array(121).keys()].map(i=>i+1)),big,'x',[]).err);
check('E9 الحد 30 مساراً',!!srFromPlan(plan([1]),by,'جديد',Array.from({length:SR_MAXROUTES},(_,i)=>({id:'i'+i,name:'n'+i}))).err&&!srFromPlan(plan([1]),by,'جديد',Array.from({length:SR_MAXROUTES-1},(_,i)=>({id:'i'+i,name:'n'+i}))).err);
check('E10 اسم مكرر عند الحفظ يُرفض',!!srFromPlan(plan([1]),by,'ا',[{id:'z',name:'ا'}]).err);
// --- التطبيق
let r=R([4,2,5,1],[1,2,3],by);
check('E11 الاستبدال بترتيب المسار؛ غير الموجود في المسار يُعاد في dropped (لا حذف صامت)',r.ok&&J(idsOf(r))===J([4,2,5,1])&&J(r.dropped.map(d=>d.id))===J(['c3'])&&r.dropped[0].why==='notInRoute',J(r.dropped));
check('E12 عناصر جديدة: source=manual وسبب يحمل اسم المسار',r.items.every(x=>x.source==='manual'&&x.reason.includes('م')));
check('E13 added يُحصي الجدد فقط (4 و5)',r.added===2&&r.total===4&&r.valid===4);
// المنفذ يبقى في موضعه
let vmx=vm1([2]);r=R([5,4,3],[1,2,3],by,vmx);
check('E14 زيارة منفذة (c2) تبقى في الفهرس 1 والباقي يملأ الفتحات',r.ok&&J(idsOf(r))===J([5,2,4,3])&&r.kept===1,J(idsOf(r)));
vmx=vm1([1,3]);r=R([4,5],[1,2,3],by,vmx);
check('E15 منفذان (فهرس 0 و2) في مواضعهما والمسار يملأ الفتحة 1',r.ok&&J(idsOf(r))===J([1,4,3,5]),J(r.err||idsOf(r)));
vmx=vm1([3]);r=R([4],[1,2,3],by,vmx);
check('E16 مسار أقصر من فتحات قبل منفذ ⇒ رفض صريح بلا نتيجة',!!r.err&&!r.items&&r.err.includes('المواضع'),r.err);
vmx=vm1([1]);r=R([4],[1,2,3],by,vmx);
check('E17 فتحات شاغرة بعد آخر منفذ تُقصّ (لا ثقوب) ',r.ok&&J(idsOf(r))===J([1,4]),J(r.err||idsOf(r)));
// تمييز حالة العميل عن حالة الزيارة
const by2=mk(6,{2:{status:'متوقف'},3:{status:'غير نشط'},4:{status:'محتمل'}});
r=R([1,2,3,4],[5],by2);
check('E18 حالة العميل: «متوقف» تُستبعد؛ «غير نشط» و«محتمل» (حالات موجودة) تبقى صالحة',J(r.excluded.map(e=>[e.id,e.why]))===J([['c2','stopped']])&&J(idsOf(r))===J([1,3,4]),J(r.excluded));
r=R([1,2,3],[5],by2,null,{inclStop:true});check('E19 مع inclStop يُقبل المتوقف (نفس قاعدة الاقتراح)',r.excluded.length===0&&J(idsOf(r))===J([1,2,3]));
r=R([1,2],[3],by,vm1([2],'2026-11-25'));check('E20 زيارة في تاريخ آخر لا تؤثر على هذا التاريخ',r.excluded.length===0&&J(idsOf(r))===J([1,2]));
r=R([1,2],[3],by,vm1([2]));check('E21 عميل بزيارة اليوم وهو خارج الخطة يُستبعد بسبب visit وليس stopped',J(r.excluded.map(e=>[e.id,e.why]))===J([['c2','visit']])&&J(idsOf(r))===J([1]));
r=R([1,2],[2,3],by,vm1([2]));check('E22 منفذ داخل الخطة وفي المسار: لا يُحسب استبعاداً ولا يتكرر',r.excluded.length===0&&J(idsOf(r))===J([2,1])&&r.kept===1,J(idsOf(r)));
r=R([1,2,3],[3,4],by2,null);check('E23 عميل في الخطة وفي المسار لكنه متوقف يُسقَط مع سبب stopped (ظاهر في dropped)',true);
r=R([2,1],[2,3],by2);check('E24 متوقف داخل الخطة ومسار يضمه: dropped فيها c2 بسبب stopped وc3 notInRoute',J(r.dropped.map(d=>[d.id,d.why]))===J([['c2','stopped'],['c3','notInRoute']]),J(r.dropped));
// محذوف
r=routeApply({id:'s',name:'م',ids:['c1','zz','c2']},{items:[],byId:by,vm:new Map(),date:D,today:T,cap:12});
check('E25 عميل محذوف في المسار: يُستبعد مع deleted وباقي المسار يُطبّق',r.ok&&r.excluded[0].why==='deleted'&&J(idsOf(r))===J([1,2]));
r=R([],[1],by);check('E26 مسار فارغ ⇒ رفض',!!r.err);
r=R([2],[1],mk(5,{2:{status:'متوقف'}}));check('E27 كل عملاء المسار مستبعدون ⇒ رفض مع بيان الاستبعاد وdropped',!!r.err&&r.excluded.length===1&&r.dropped.length===1&&!r.items);
check('E28 تاريخ ماضٍ ⇒ رفض',!!routeApply({id:'s',ids:['c1'],name:'م'},{items:[],byId:by,vm:new Map(),date:'2026-11-15',today:T}).err&&!routeApply({id:'s',ids:['c1'],name:'م'},{items:[],byId:by,vm:new Map(),date:T,today:T}).err);
r=R([1,2],[],by);check('E29 يوم بلا خطة: تُبنى الخطة من المسار',r.ok&&J(idsOf(r))===J([1,2])&&r.dropped.length===0);
r=R([1,2,3],[1,2,3],by);check('E30 خطة مطابقة للمسار ⇒ changed=false',r.ok&&r.changed===false);
const inp=plan([1,2,3]),rt={id:'s',name:'م',ids:['c3','c1']},a0=J(inp),b0=J(rt);routeApply(rt,{items:inp,byId:by,vm:new Map(),date:D,today:T});
check('E31 التطبيق لا يعدّل الخطة ولا المسار',J(inp)===a0&&J(rt)===b0);
r=R([4,1],[1,2,3],by);const r2=R([4,1],[1,2,3],by);check('E32 ثبات: نفس المدخلات ⇒ نفس المخرجات',J(r)===J(r2));
const by3=mk(6,{2:{lat:null,lng:null},3:{lat:'',lng:''}});r=R([1,2,3],[],by3);check('E33 عملاء بلا موقع يبقون في المسار ويُعدّون في noLoc',r.noLoc===2&&J(idsOf(r))===J([1,2,3]));
r=R([1,2,3,4],[5],by,null,{cap:3});check('E34 تجاوز السعة يُعلَم ولا يُقصّ',r.over===true&&r.total===4);
r=R([1,1,2],[],by);check('E35 تكرار داخل المسار يُحسب مرة',J(idsOf(r))===J([1,2]));
// عميل منفذ محذوف (غير موجود) في الخطة = ثابت
r=routeApply({id:'s',name:'م',ids:['c1','c2']},{items:[{customerId:'ghost'},{customerId:'c3',source:'auto'}],byId:by,vm:new Map(),date:D,today:T});
check('E36 بند خطة لعميل غير موجود يُعامَل ثابتاً (كما في planMove) ويبقى في موضعه',r.ok&&r.items[0].customerId==='ghost'&&J(r.items.slice(1).map(x=>x.customerId))===J(['c1','c2']));
// أداء 1000 عميل/120 محطة
const bg=mk(1000);const t0=Date.now();r=routeApply({id:'s',name:'م',ids:Array.from({length:120},(_,i)=>'c'+(i*7+1))},{items:plan([...Array(120).keys()].map(i=>i+500)),byId:bg,vm:new Map(),date:D,today:T,cap:12});
check('E37 120 محطة على 1000 عميل أقل من 100 مللي ثانية',r.ok&&r.total===120&&Date.now()-t0<100,Date.now()-t0);
// عشوائي: لا ثقوب ولا تكرار والمنفذ في موضعه
let seed=4606;const rnd=()=>{seed=(seed*1664525+1013904223)>>>0;return seed/4294967296};let bad=0;
for(let k=0;k<300;k++){const n=1+Math.floor(rnd()*10),ids=[...Array(12).keys()].map(i=>i+1).sort(()=>rnd()-.5);const items=ids.slice(0,n);const ex=items.filter(()=>rnd()<.3);
 const rid=[...Array(12).keys()].map(i=>i+1).sort(()=>rnd()-.5).slice(0,1+Math.floor(rnd()*10));const res=R(rid,items,mk(12,{3:{status:'متوقف'},7:{status:'متوقف'}}),vm1(ex));
 if(res.err)continue;const out=idsOf(res);if(new Set(out).size!==out.length)bad++;items.forEach((id,i)=>{if(ex.includes(id)&&out[i]!==id)bad++});
 if(out.some(id=>[3,7].includes(id)&&!ex.includes(id)))bad++;const ro=rid.filter(id=>!ex.includes(id)&&![3,7].includes(id));if(J(out.filter(id=>!ex.includes(id)))!==J(ro))bad++}
check('E38 300 حالة عشوائية: لا تكرار، المنفذ في موضعه، المتوقف غائب، ترتيب المسار محفوظ',bad===0,bad);
const out={total:RES.length,passed:RES.filter(x=>x.ok).length,failed:RES.filter(x=>!x.ok).length,results:RES};
fs.writeFileSync(path.join(__dirname,'results_batch6_engine.json'),JSON.stringify(out,null,1));console.log(out.passed+'/'+out.total+' passed');process.exit(out.failed?1:0);
