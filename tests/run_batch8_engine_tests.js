/* الدفعة 4.8: اختبارات المنطق النقي للمتابعة والأولوية (rYmd/rToday/fuState/fuLive/fuLastVisit/fuLimit/fuCenter) في Node.
   تشغيل: node tests/run_batch8_engine_tests.js */
const fs=require('fs'),vm=require('vm'),path=require('path');
const ctx=vm.createContext({console,Math,Date,Number,Array,Object,Map,Set,JSON,isFinite,String,parseFloat});
vm.runInContext(fs.readFileSync(path.join(__dirname,'..','logic.js'),'utf8')+';this.__x={rYmd,rToday,fuState,fuLive,fuLastVisit,fuLimit,fuCenter,fuDays,addDays}',ctx);
const {rYmd,rToday,fuState,fuLive,fuLastVisit,fuLimit,fuCenter,fuDays,addDays}=ctx.__x;
const RES=[];const check=(name,ok,d)=>{RES.push({id:name.split(' ')[0],name,ok:!!ok,detail:d===undefined?'':String(d)});if(!ok)console.log('FAIL',name,d||'')};
const TD='2026-11-17',CAD={A:{days:7,w:30},B:{days:14,w:20},C:{days:28,w:10}};
const mk=(i,o={})=>({id:'c'+i,name:'عميل'+String(i).padStart(4,'0'),code:'00'+i,district:'ح'+(i%7),class:'A',status:'نشط',lat:24.7+i*0.0001,lng:46.6+i*0.0001,...o});
const V=(cid,date,o={})=>({id:'v'+Math.random(),customerId:cid,date,at:date+'T09:00:00.000Z',outcome:'تمت',done:true,...o});
const R=(id,cid,due,o={})=>({id,customerId:cid,title:'سبب '+id,due,status:'open',createdAt:'2026-11-01T00:00:00Z',...o});
const run=(custs,rems,visits,o={})=>fuCenter({custs,rems,visits,cad:CAD,classes:['A','B','C'],...o},TD);
// ---- توقيت الرياض
check('E1 rYmd: 20:59:59 UTC = 23:59:59 الرياض (نفس اليوم)',rYmd(Date.UTC(2026,10,17,20,59,59))==='2026-11-17');
check('E2 rYmd: 21:00:00 UTC = 00:00:00 الرياض (اليوم التالي)',rYmd(Date.UTC(2026,10,17,21,0,0))==='2026-11-18');
check('E3 rYmd: 00:00:00 UTC = 03:00 الرياض نفس اليوم؛ 23:59:59 UTC = 02:59 اليوم التالي',rYmd(Date.UTC(2026,10,17,0,0,0))==='2026-11-17'&&rYmd(Date.UTC(2026,10,17,23,59,59))==='2026-11-18');
check('E4 حدود الشهر/السنة: 2026-12-31 21:00 UTC = 2027-01-01',rYmd(Date.UTC(2026,11,31,21,0,0))==='2027-01-01'&&rYmd(Date.UTC(2028,1,28,21,0,0))==='2028-02-29');
const _n=Date.now;Date.now=()=>Date.UTC(2026,10,17,21,30);const t1=ctx.__x.rToday();Date.now=()=>Date.UTC(2026,10,17,20,30);const t2=ctx.__x.rToday();Date.now=_n;
check('E5 rToday تتبع Date.now (21:30 UTC ⇒ 18، 20:30 UTC ⇒ 17)',t1==='2026-11-18'&&t2==='2026-11-17',[t1,t2]);
// ---- الحالات
check('E6 fuState: قبل اليوم=متأخرة، اليوم=مستحقة، بعده=قادمة',fuState({status:'open',due:'2026-11-16'},TD)==='overdue'&&fuState({status:'open',due:TD},TD)==='due'&&fuState({status:'open',due:'2026-11-18'},TD)==='upcoming');
check('E7 fuState: done/cancelled/postponed تُعرض كما هي بغض النظر عن الموعد',fuState({status:'done',due:'2020-01-01'},TD)==='completed'&&fuState({status:'cancelled',due:'2030-01-01'},TD)==='cancelled'&&fuState({status:'postponed',due:'2020-01-01'},TD)==='postponed');
check('E8 موعد غير صالح لا يصنَّف متأخراً/قادماً (invalid)',fuState({status:'open',due:''},TD)==='invalid'&&fuState({status:'open',due:'abc'},TD)==='invalid');
check('E9 حدّ منتصف الليل: موعد 17 يصبح متأخراً عند 18 (توقيت الرياض)',fuState({status:'open',due:'2026-11-17'},'2026-11-17')==='due'&&fuState({status:'open',due:'2026-11-17'},'2026-11-18')==='overdue');
// ---- fuLive
const L1=fuLive([R('a','c1','2026-11-20',{prevId:null}),R('b','c1','2026-11-25',{prevId:'a'}),R('d','c2','2026-11-20',{deletedAt:'x'})]);
check('E10 fuLive: تُخفى المحذوفة والمفتوحة التي حلّت محلها متابعة مؤجَّلة (حماية من التكرار)',L1.map(r=>r.id).join()==='b',L1.map(r=>r.id));
const L2=fuLive([R('a','c1','2026-11-20',{status:'postponed',postponedTo:'b'}),R('b','c1','2026-11-25',{prevId:'a'})]);
check('E11 fuLive: السجل المؤجَّل يبقى في السجل (لا حذف) والجديد مفتوح',L2.map(r=>r.id).join()==='a,b');
// ---- آخر زيارة فعلية
const lv=fuLastVisit([V('c1','2026-11-10'),V('c1','2026-11-14',{done:false,outcome:'مغلق'}),V('c1','2026-11-12',{cancelled:true}),V('c1','2026-11-30')],TD);
check('E12 آخر زيارة فعلية: تتجاهل الملغاة وغير المنفّذة والمستقبلية',lv.last==='2026-11-10'&&lv.since===7&&!lv.attempt,JSON.stringify(lv));
const lv2=fuLastVisit([V('c1','2026-11-14',{done:false,outcome:'مغلق'})],TD);
check('E13 زيارات غير منفّذة فقط: لا زيارة فعلية (last=null) مع ذكر آخر محاولة',lv2.last===null&&lv2.since===null&&lv2.attempt&&lv2.attempt.date==='2026-11-14'&&lv2.attempt.outcome==='مغلق');
check('E14 بلا زيارات: last=null و since=null (لا تاريخ مخترع)',fuLastVisit([],TD).last===null&&fuLastVisit(undefined,TD).since===null);
// ---- حدّ التأخر
check('E15 fuLimit: الإعداد ثم دورية العميل ثم دورية التصنيف ثم لا شيء (لا قيمة ثابتة)',fuLimit({class:'A'},CAD,10).days===10&&fuLimit({class:'A',freq:5},CAD,null).days===5&&fuLimit({class:'B'},CAD,'').days===14&&fuLimit({class:'Z'},CAD,null).days===null&&fuLimit({},{},0).src==='none');
// ---- القوائم والترتيب
const cs=[mk(1,{class:'C'}),mk(2,{class:'A'}),mk(3,{class:'B'}),mk(4,{class:'A'}),mk(5,{class:'B'}),mk(6,{class:'A'})];
const rems=[R('r1','c1','2026-11-14'),R('r2','c2','2026-11-10'),R('r3','c3','2026-11-17'),R('r4','c4','2026-11-17'),R('r5','c5','2026-11-18'),R('r6','c6','2026-12-30'),R('r7','c2','2026-11-17'),R('rx','c3','2026-11-12',{status:'done'}),R('ry','c3','2026-11-11',{status:'cancelled'}),R('rz','c3','2026-11-12',{status:'postponed'})];
const D=run(cs,rems,[]);
check('E16 المتأخرة: بحسب التاريخ تصاعدياً (الأقدم أولاً)',D.overdue.map(w=>w.r.id).join()==='r2,r1',D.overdue.map(w=>w.r.id));
check('E17 المستحقة اليوم تشمل متابعة العميل ذي المتأخرة أيضاً (r7) ومرتبة A ثم B',D.due.map(w=>w.r.id).join()==='r4,r7,r3'||D.due.map(w=>w.r.id).join()==='r7,r4,r3',D.due.map(w=>w.r.id));
check('E18 القادمة: بحسب التاريخ (r5 ثم r6) والمكتملة/الملغاة/المؤجلة لا تظهر في أي قائمة',D.upcoming.map(w=>w.r.id).join()==='r5,r6'&&![...D.overdue,...D.due,...D.upcoming].some(w=>['rx','ry','rz'].includes(w.r.id)));
check('E19 أيام التأخر والقادمة محسوبة (r1: 3 أيام، r5: بعد يوم، r6: بعد 43 يوماً)',D.overdue.find(w=>w.r.id==='r1').days===3&&D.upcoming[0].days===1&&D.upcoming[1].days===43);
check('E20 «بلا موعد متابعة»: العميل الذي لديه مفتوحة (حتى متأخرة) لا يظهر؛ المكتملة وحدها لا تعني موعداً',D.none.length===0);
const D2=run([mk(1),mk(2)],[R('k','c1','2026-11-20',{status:'done'})],[]);
check('E21 عميل بمتابعة مكتملة فقط يُعدّ «بلا موعد»',D2.none.map(w=>w.id).sort().join()==='c1,c2');
// ---- الأولوية
const P=D.priority;
check('E22 الأولوية: المتأخرة أولاً ثم المستحقة ثم الباقي؛ داخل المتأخرة A قبل C',P[0].tier===0&&P[0].id==='c2'&&P[1].id==='c1'&&P.slice(2).every(x=>x.tier>=1)&&P[1].tier===0,P.map(x=>x.id+':'+x.tier));
check('E23 بعد المتأخرة تأتي المستحقة اليوم: c4 (A) قبل c3 (B)، ولا تتكرر العملاء',P.map(x=>x.id).join().startsWith('c2,c1,c4,c3')&&new Set(P.map(x=>x.id)).size===P.length,P.map(x=>x.id));
check('E24 سبب المتأخرة نصّي ومفهوم: «متابعة متأخرة منذ 7 أيام»',/متابعة متأخرة منذ 7 أيام/.test(P[0].reason),P[0].reason);
check('E25 العميل c2 له متأخرة ومستحقة: يُعرض سبب الأقدم ويظهر مرة واحدة',P.filter(x=>x.id==='c2').length===1);
// الفئة الثالثة: بلا متابعة، متأخر عن الزيارة
const cs3=[mk(1,{class:'B'}),mk(2,{class:'A'}),mk(3,{class:'A'}),mk(4,{class:'C'}),mk(5,{class:'A'}),mk(6,{class:''})];
const vis3=[V('c1','2026-10-01'),V('c2','2026-10-20'),V('c3','2026-10-10'),V('c4','2026-09-01'),V('c5','2026-11-16')];
const D3=run(cs3,[],vis3);
check('E26 عند غياب المتابعات: A ثم B ثم C ثم بلا تصنيف؛ داخل A الأقدم زيارة أولاً (c3 قبل c2)',D3.priority.map(x=>x.id).join()==='c3,c2,c1,c4,c6',D3.priority.map(x=>x.id+':'+x.since));
check('E27 العميل الذي زيارته أحدث من حدّه (c5: قبل يوم) لا يُقترح',!D3.priority.some(x=>x.id==='c5')&&!D3.stale.some(x=>x.id==='c5'));
check('E28 سبب نصّي: «عميل A لم تتم زيارته منذ 38 يوماً» + الحد',/عميل A لم تتم زيارته منذ 38 يوماً/.test(D3.priority.find(x=>x.id==='c3').reason),D3.priority.find(x=>x.id==='c3').reason);
check('E29 عميل بلا زيارة فعلية يُقترح بسبب صريح «لا توجد زيارة فعلية مسجلة» (لا يُعدّ مزوراً) والترتيب: أقدم = الذي بلا زيارة أولاً داخل نفس التصنيف',D3.priority.find(x=>x.id==='c6').never===true&&/لا توجد زيارة فعلية مسجلة/.test(D3.priority.find(x=>x.id==='c6').reason));
const D4=run([mk(1),mk(2),mk(3)],[],[V('c1','2026-10-01'),V('c3','2026-11-01',{done:false,outcome:'مغلق'})]);
check('E30 داخل نفس التصنيف: بلا زيارة فعلية قبل ذي الزيارة القديمة (c2 ثم c3 ثم c1 بحسب الاسم)',D4.priority.map(x=>x.id).join()==='c2,c3,c1',D4.priority.map(x=>x.id));
check('E31 زيارة مغلق/غير موجود لا تُحتسب فعلية: c3 never=true وسببه يذكر آخر محاولة',D4.priority.find(x=>x.id==='c3').never&&/آخر محاولة 2026-11-01/.test(D4.priority.find(x=>x.id==='c3').reason),D4.priority.find(x=>x.id==='c3').reason);
// بلا مدة معروفة
const D5=run([mk(1,{class:'Z'}),mk(2,{class:'Z'})],[],[V('c1','2026-01-01')]);
check('E32 تصنيف بلا دورية ولا إعداد: لا يُفترض حدّ ثابت؛ العميل المزار لا يُقترح، والذي بلا زيارة يُقترح',D5.priority.map(x=>x.id).join()==='c2',D5.priority.map(x=>x.id));
const D6=run([mk(1,{class:'Z'})],[],[V('c1','2026-11-01')],{staleDays:10});
check('E33 إعداد staleDays=10 يُطبَّق على الجميع (16 يوماً > 10)',D6.priority.length===1&&D6.priority[0].limit===undefined&&D6.stale[0].limit===10&&D6.stale[0].limitSrc==='setting');
const D7=run([mk(1,{class:'A',freq:30})],[],[V('c1','2026-10-25')]);
check('E34 دورية العميل (freq=30) تتقدم على دورية التصنيف A (7): 23 يوماً ⇒ لا يُقترح',D7.priority.length===0);
// متوقف
const D8=run([mk(1,{status:'متوقف'}),mk(2,{status:'متوقف'})],[R('s','c1','2026-11-10')],[]);
check('E35 «متوقف» لا يُقترح تلقائياً إلا إن له متابعة مستحقة/متأخرة (c1) أو فُعّل inclStop',D8.priority.map(x=>x.id).join()==='c1'&&run([mk(2,{status:'متوقف'})],[],[],{inclStop:true}).priority.length===1);
check('E36 العميل المحذوف لا يظهر في أي قائمة ومتابعته لا تظهر',run([mk(1,{deletedAt:'x'})],[R('q','c1','2026-11-10')],[]).overdue.length===0);
check('E37 متابعة عميل غير موجود (يتيمة) لا تُعرض ولا تكسر الحساب',run([mk(1)],[R('q','zzz','2026-11-10')],[]).overdue.length===0);
// المسافة كعامل مساعد فقط
const near=mk(1,{lat:24.7001,lng:46.6001,name:'ب'}),far=mk(2,{lat:25.5,lng:46.6,name:'أ'});
const D9=run([far,near],[],[V('c1','2026-10-01'),V('c2','2026-10-01')],{from:[24.7,46.6]});
check('E38 عند تساوي كل العوامل: الأقرب من موقعي أولاً (رغم أن اسمه لاحق أبجدياً)',D9.priority.map(x=>x.id).join()==='c1,c2'&&D9.priority[0].km<D9.priority[1].km);
const D10=run([far,near],[],[V('c1','2026-10-05'),V('c2','2026-10-01')],{from:[24.7,46.6]});
check('E39 المسافة لا تتجاوز عاملاً أعلى: الأقدم زيارةً (c2 البعيد) قبل الأقرب',D10.priority[0].id==='c2');
const D11=run([mk(9,{lat:null,lng:null,name:'ا'}),near],[],[V('c9','2026-10-01'),V('c1','2026-10-01')],{from:[24.7,46.6]});
check('E40 بلا إحداثيات: يُقترح ويُوسم hasGeo=false ويُرتَّب بعد من له مسافة عند التساوي (رغم أن اسمه أسبق)',D11.priority[0].id==='c1'&&D11.priority[1].id==='c9'&&D11.priority[1].hasGeo===false,D11.priority.map(x=>x.id));
// الحقول المطلوبة
const w=D.overdue[0];
check('E41 الصف يحمل: الاسم والرقم والحي والتصنيف والحالة وآخر زيارة فعلية وموعد المتابعة',['name','code','district','class','status','last','r'].every(k=>k in w)&&w.r.due==='2026-11-10');
check('E42 next = أقرب موعد مفتوح للعميل في صفوف الأولوية/المتأخرين عن الزيارة',D.priority.find(x=>x.id==='c2').next==='2026-11-10');
// نصوص
check('E43 fuDays: يوم واحد/يومين/3 أيام/11 يوماً',fuDays(1)==='يوم واحد'&&fuDays(2)==='يومين'&&fuDays(3)==='3 أيام'&&fuDays(11)==='11 يوماً'&&fuDays(25)==='25 يوماً');
// 1000 عميل
const big=[],bigR=[],bigV=[];for(let i=0;i<1000;i++){big.push(mk(i,{class:['A','B','C',''][i%4],lat:24.5+(i%40)*0.01,lng:46.5+(Math.floor(i/40))*0.01}));if(i%3===0)bigR.push(R('b'+i,'c'+i,addDays(TD,(i%11)-5)));if(i%5)bigV.push(V('c'+i,addDays(TD,-(i%60))))}
const t0=Date.now(),B=run(big,bigR,bigV,{from:[24.7,46.7]}),ms=Date.now()-t0;
check('E44 1000 عميل: الحساب كامل خلال أقل من ثانية',ms<1000,ms+'ms');
const ids=B.priority.map(x=>x.id);check('E45 1000 عميل: لا تكرار في الأولوية ولا فقد: كل ذي متابعة متأخرة/مستحقة موجود',new Set(ids).size===ids.length&&bigR.filter(r=>r.due<=TD).every(r=>ids.includes(r.customerId)));
let mono=true;for(let i=1;i<B.priority.length;i++){const a=B.priority[i-1],b=B.priority[i];if(a.tier>b.tier)mono=false;if(a.tier===b.tier){const ra=['A','B','C'].indexOf(a.class),rb=['A','B','C'].indexOf(b.class),x=ra<0?3:ra,y=rb<0?3:rb;if(x>y)mono=false;if(x===y&&a.age<b.age)mono=false}}
check('E46 1000 عميل: الترتيب رتيب بحسب (الفئة، التصنيف، الأقدم) دون استثناء',mono);
check('E47 1000 عميل: المتأخرة+المستحقة+القادمة = عدد المتابعات المفتوحة الصحيحة',B.overdue.length+B.due.length+B.upcoming.length===bigR.length,[B.overdue.length,B.due.length,B.upcoming.length,bigR.length]);
// المدخلات لا تتغير
const csC=JSON.stringify(cs),rmC=JSON.stringify(rems);run(cs,rems,[]);check('E48 fuCenter لا يعدّل مدخلاته',JSON.stringify(cs)===csC&&JSON.stringify(rems)===rmC);
const bad=RES.filter(r=>!r.ok);fs.writeFileSync(path.join(__dirname,'results_batch8_engine.json'),JSON.stringify({total:RES.length,passed:RES.length-bad.length,failed:bad.length,results:RES},null,1));
console.log(`${RES.length-bad.length}/${RES.length} passed`);process.exit(bad.length?1:0);
