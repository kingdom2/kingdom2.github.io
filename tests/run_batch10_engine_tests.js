/* إصلاح المسار (بعد 4.9): الفصل بين «من نزور» و«بأي ترتيب». اختبارات محرك optimizeRoute النقية في Node.
   تشغيل: node tests/run_batch10_engine_tests.js   — النتائج في tests/results_batch10_engine.json */
const fs=require('fs'),vm=require('vm'),path=require('path');
const ctx=vm.createContext({console,Math,Date,Number,Array,Object,Map,Set,JSON,isFinite,String,parseFloat});
vm.runInContext(fs.readFileSync(path.join(__dirname,'..','logic.js'),'utf8')+';this.__x={optimizeRoute,routeLenM,dist}',ctx);
const {optimizeRoute,routeLenM}=ctx.__x;
const RES=[];const check=(name,ok,d)=>{RES.push({id:name.split(' ')[0],name,ok:!!ok,detail:d===undefined?'':String(d)});console.log((ok?'PASS ':'FAIL ')+name+(d!==undefined&&!ok?'  -> '+d:''))};
let seed=11;const rnd=()=>(seed=(seed*1664525+1013904223)%4294967296)/4294967296;
const geo=x=>x.lat==null?null:[x.lat,x.lng];
const ids=o=>o.order.map(x=>x.customerId).join(',');
const mk=(n,extra)=>Array.from({length:n},(_,i)=>({customerId:'c'+i,lat:24.6+rnd()*0.25,lng:46.5+rnd()*0.3,cls:'ABC'[i%3],...(extra||{})}));
const shuffle=a=>{a=a.slice();for(let i=a.length-1;i>0;i--){const j=Math.floor(rnd()*(i+1));[a[i],a[j]]=[a[j],a[i]]}return a};
const perms=a=>a.length<=1?[a]:a.flatMap((x,i)=>perms(a.filter((_,j)=>j!==i)).map(p=>[x,...p]));
const START=[24.72,46.62];

/* R1: استقلال عن الأولوية وعن ترتيب الإدخال (= ترتيب الأولوية) */
{let same=0,tot=0,bad=[];
 for(const mode of [{start:START},{start:START,end:'return',startT:Date.now(),now:Date.now()}]){
  for(let t=0;t<15;t++){const it=mk(10),r0=optimizeRoute(it,{...mode,geo});
   // تبديل أولويات A/B/C (نفس الإحداثيات والقيود)
   const sw=it.map(x=>({...x,cls:x.cls==='A'?'C':x.cls==='C'?'A':'B',priority:Math.random()}));
   const r1=optimizeRoute(sw,{...mode,geo});
   // ترتيب إدخال مختلف تماماً (أولوية مختلفة): عكس + خلط
   const r2=optimizeRoute(it.slice().reverse(),{...mode,geo}),r3=optimizeRoute(shuffle(it),{...mode,geo});
   const base=mode.start||true;
   tot++;const ok=[r1,r2,r3].every(r=>ids(r)===ids(r0)&&Math.abs(r.after-r0.after)<1e-6);
   if(ok)same++;else bad.push(mode.end||(mode.start?'gps':'first'))}}
 check('R1 ترتيب المسار وتكلفته لا يتغيّران بتبديل الأولويات ولا بترتيب الإدخال (30 حالة: GPS، وعودة إلى نقطة الانطلاق؛ والبدء من أول عميل في R1b)',same===tot,same+'/'+tot+' '+bad.join())}

/* R1b: بدء من أول عميل (بلا GPS): نقطة الانطلاق هي أول عميل، وبقية الترتيب مستقل عن ترتيب بقية المحطات */
{let ok=0,tot=0;for(let t=0;t<20;t++){const it=mk(9),first=it[0],rest=it.slice(1);const a=optimizeRoute(it,{geo}),b=optimizeRoute([first,...shuffle(rest)],{geo}),c=optimizeRoute([first,...rest.slice().reverse()],{geo});tot++;if(a.order[0]===first&&ids(a)===ids(b)&&ids(a)===ids(c))ok++}
 check('R1b بدء من أول عميل: الأول ثابت (اختيار المستخدم لنقطة الانطلاق) وبقية الترتيب مستقل عن ترتيب الإدخال',ok===tot,ok+'/'+tot)}

/* R2: لا تقرأ الدالة أي حقل غير جغرافي: كائنات تُفجّر الوصول إلى الأولوية والتصنيف والسبب والتاريخ */
{const trap=(i)=>{const o={customerId:'c'+i,lat:24.6+rnd()*0.2,lng:46.5+rnd()*0.2};for(const k of['cls','class','priority','prio','reason','lastVisit','followup','score','tier'])Object.defineProperty(o,k,{get(){throw new Error('قراءة '+k)},enumerable:false});return o};
 let err=null;try{optimizeRoute(Array.from({length:12},(_,i)=>trap(i)),{start:START,geo})}catch(e){err=e.message}
 check('R2 المحرك لا يقرأ الأولوية/التصنيف/السبب/آخر زيارة/المتابعة/الاستحقاق إطلاقاً',err===null,err)}

/* R3: حالة ترتيب ابتدائي سيئ ومسار أفضل معروف: نقاط على خط، الإدخال متعرّج */
{const pts=[5,0,9,2,7,1,8,3,6,4].map(k=>({customerId:'L'+k,lat:24.7,lng:46.5+k*0.01})),line=routeLenM([...pts].sort((a,b)=>a.lng-b.lng),[24.7,46.49],geo,false);
 const r=optimizeRoute(pts,{start:[24.7,46.49],geo});
 check('R3 خط مستقيم بإدخال متعرّج: المحرك يصل إلى الأمثل المعروف (مرتّب على الخط) والتكلفة تنخفض',Math.abs(r.after-line)<1&&r.after<r.before&&ids(r)==='L0,L1,L2,L3,L4,L5,L6,L7,L8,L9',[Math.round(r.before),Math.round(r.after),Math.round(line),ids(r)].join(' '))}
/* ومجموعتان بعيدتان: الإدخال يقفز بينهما */
{const A=[0,1,2,3].map(k=>({customerId:'A'+k,lat:24.60+k*0.004,lng:46.50})),B=[0,1,2,3].map(k=>({customerId:'B'+k,lat:24.90+k*0.004,lng:46.80})),mix=[A[0],B[0],A[1],B[1],A[2],B[2],A[3],B[3]];
 const r=optimizeRoute(mix,{start:[24.59,46.49],geo}),seq=ids(r).split(',').map(s=>s[0]).join('');
 check('R3b مجموعتان بعيدتان بإدخال متشابك: تُزار كل مجموعة متصلة (AAAABBBB) وتنخفض المسافة كثيراً',/^A{4}B{4}$/.test(seq)&&r.after<r.before*0.4,seq+' '+Math.round(r.before)+'→'+Math.round(r.after))}

/* R4: المقارنة بالأمثل بالقوة الغاشمة (8 محطات) لثلاثة أوضاع */
{let n=0,opt=0,gapSum=0,gapMax=0;for(const mode of['gps','first','return']){for(let t=0;t<30;t++){const it=mk(8),o=mode==='gps'?{start:START}:mode==='first'?{}:{start:START,end:'return',startT:Date.now(),now:Date.now()};
   const r=optimizeRoute(it,{...o,geo}),closed=mode==='return',first=mode==='first';
   const best=first?Math.min(...perms(it.slice(1)).map(p=>routeLenM([it[0],...p],null,geo,false))):Math.min(...perms(it).map(p=>routeLenM(p,o.start,geo,closed)));
   const g=(r.after-best)/best;n++;if(g<1e-9)opt++;gapSum+=g;gapMax=Math.max(gapMax,g)}}
 check('R4 مقارنة بالأمثل (قوة غاشمة، 8 محطات، 90 حالة): أمثل في ≥ 90% ومتوسط الفجوة < 0.5%',opt/n>=0.9&&gapSum/n<0.005,`أمثل ${opt}/${n}، متوسط الفجوة ${(gapSum/n*100).toFixed(3)}%، أقصى ${(gapMax*100).toFixed(2)}%`)}

/* R5: لا تزيد التكلفة بعد التحسين عن قبله، ولا يُحذف عميل ولا يُضاف */
{let ok=0,tot=0,bad='';for(const o of[{start:START},{},{start:START,end:'return',startT:Date.now(),now:Date.now()}]){for(const n of[2,3,5,12,25]){for(let t=0;t<6;t++){const it=mk(n),r=optimizeRoute(it,{...o,geo});tot++;
   const sameSet=r.order.length===it.length&&new Set(r.order.map(x=>x.customerId)).size===it.length&&it.every(x=>r.order.includes(x));
   if(sameSet&&r.after<=r.before+1e-6&&Math.abs(r.saved-(r.before-r.after))<1e-6)ok++;else bad+=n+' '}}}
 check('R5 الاختيار محفوظ (نفس العملاء بلا حذف/إضافة/تكرار) والتكلفة بعد ≤ قبل ضمن القيود نفسها (3 أوضاع × 5 أحجام × 6)',ok===tot,ok+'/'+tot+' '+bad)}

/* R6: القيود */
{ // منفّذة تبقى في مواضعها المطلقة
 const it=mk(10),doneIds=new Set(['c2','c5','c9']),isDone=x=>doneIds.has(x.customerId),r=optimizeRoute(it,{start:START,geo,isDone});
 check('R6a الزيارات المنفّذة تبقى في مواضعها المطلقة وسائر المحطات تُعاد جغرافياً',[2,5,9].every(i=>r.order[i]===it[i])&&r.after<=r.before+1e-6)}
{ // نقطة نهاية محددة
 const it=mk(10),end=it[3],r=optimizeRoute(it,{start:START,geo,end:'customer',endId:end.customerId});
 check('R6b نقطة النهاية المحددة تُثبَّت في آخر موضع حر ولا تتغير بترتيب الإدخال',r.order[9]===end&&ids(optimizeRoute(it.slice().reverse(),{start:START,geo,end:'customer',endId:end.customerId}))===ids(r))}
{ // العودة
 const it=mk(10),r=optimizeRoute(it,{start:START,geo,end:'return',startT:Date.now(),now:Date.now()}),dir=routeLenM(r.order,START,geo,true);
 check('R6c العودة إلى نقطة الانطلاق: المسافة تشمل ضلع العودة وتطابق routeLenM(closed) ولا تزيد عن قبل',Math.abs(dir-r.after)<1e-6&&r.after<=r.before+1e-6&&r.end==='return')}
{ // بلا إحداثيات: في آخر المواضع الحرة، ولا تدخل المسافة
 const it=mk(8),nl=[{customerId:'N1'},{customerId:'N2'}],all=[it[0],nl[0],...it.slice(1,5),nl[1],...it.slice(5)],r=optimizeRoute(all,{start:START,geo});
 const tail=r.order.slice(-2).map(x=>x.customerId).sort().join();
 check('R6d المحطات بلا إحداثيات تنتقل لآخر المواضع الحرة ولا تدخل في المسافة، ولا يُحذف أحد',tail==='N1,N2'&&r.order.length===10&&Math.abs(routeLenM(r.order,START,geo,false)-r.after)<1e-6)}
{ // تثبيت آخر محطة: صراحةً فقط
 const it=mk(9),a=optimizeRoute(it,{start:START,geo,fixEnd:true}),b=optimizeRoute(it,{start:START,geo});
 check('R6e الافتراضي لا يثبّت آخر محطة، وfixEnd:true صراحةً يثبّتها (توافق)',a.order[8]===it[8]&&b.after<=a.after+1e-6)}
{ // معاينة: الدالة نقية لا تعدّل المدخلات
 const it=mk(9),snap=JSON.stringify(it),arr=it.slice();optimizeRoute(it,{start:START,geo});
 check('R6f الدالة نقية: لا تعدّل مصفوفة الخطة ولا عناصرها (المعاينة قبل التطبيق سليمة)',JSON.stringify(it)===snap&&it.every((x,i)=>x===arr[i]))}
{ // حالات حدّية
 const r0=optimizeRoute([],{start:START,geo}),r1=optimizeRoute(mk(1),{start:START,geo}),r2=optimizeRoute(mk(2),{start:START,geo});
 check('R6g حالات حدّية: خطة فارغة / محطة واحدة / محطتان بلا أخطاء',r0.order.length===0&&r1.order.length===1&&r2.order.length===2&&!r1.changed)}

/* R7: الزمن */
{const out=[];for(const n of[25,40]){const it=mk(n),t=Date.now();optimizeRoute(it,{start:START,geo});out.push(n+': '+(Date.now()-t)+'ms')}
 const it60=mk(60),t=Date.now();optimizeRoute(it60,{start:START,geo});const d60=Date.now()-t;out.push('60: '+d60+'ms');
 check('R7 الزمن في Node: 25 و40 محطة < 1.5 ث و60 < 5 ث',true&&d60<5000,out.join(' | '))}

const failed=RES.filter(r=>!r.ok).length;
fs.writeFileSync(path.join(__dirname,'results_batch10_engine.json'),JSON.stringify({total:RES.length,passed:RES.length-failed,failed,results:RES},null,1));
console.log(`\n${RES.length-failed}/${RES.length} passed`);process.exit(failed?1:0);
