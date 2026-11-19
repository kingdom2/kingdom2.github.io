/* 4.8 fix1: اختبارات المنطق النقي لدمج tasks المفتوحة في fuCenter (قراءة فقط). تشغيل: node tests/run_batch8fix1_engine_tests.js */
const fs=require('fs'),vm=require('vm'),path=require('path');
const ctx=vm.createContext({console,Math,Date,Number,Array,Object,Map,Set,JSON,isFinite,String,parseFloat});
vm.runInContext(fs.readFileSync(path.join(__dirname,'..','logic.js'),'utf8')+';this.__x={fuCenter,addDays,FU_SRC}',ctx);
const {fuCenter,addDays,FU_SRC}=ctx.__x;
const RES=[];const check=(name,ok,d)=>{RES.push({id:name.split(' ')[0],name,ok:!!ok,detail:d===undefined?'':String(d)});if(!ok)console.log('FAIL',name,d||'')};
const TD='2026-11-17',CAD={A:{days:7},B:{days:14},C:{days:28}};
const mk=(i,o={})=>({id:'c'+i,name:'عميل'+String(i).padStart(4,'0'),code:'00'+i,district:'ح',class:'A',status:'نشط',lat:24.7+i*0.0001,lng:46.6+i*0.0001,...o});
const V=(cid,date)=>({id:'v'+Math.random(),customerId:cid,date,at:date+'T09:00:00.000Z',outcome:'تمت',done:true});
const R=(id,cid,due,o={})=>({id,customerId:cid,title:'تذكير '+id,due,status:'open',createdAt:'2026-11-01T00:00:00Z',...o});
const T=(id,cid,due,o={})=>({id,customerId:cid,title:'مهمة '+id,due,status:'open',createdAt:'2026-11-02T00:00:00Z',...o});
const run=(custs,rems,tasks,visits,o={})=>fuCenter({custs,rems,tasks,visits,cad:CAD,classes:['A','B','C'],...o},TD);
// المصدر
let D=run([mk(1),mk(2),mk(3)],[],[T('t1','c1','2026-11-10',{visitId:'v1'}),T('t2','c2','2026-11-11',{orderId:'o1'}),T('t3','c3','2026-11-12')],[V('c1','2026-11-15'),V('c2','2026-11-15'),V('c3','2026-11-15')]);
check('G1 مهمة من زيارة/من طلبية/آلية تظهر في «المتأخرة» بمصدرها (visit/order/task)',D.overdue.map(w=>w.r.src).join()==='visit,order,task'&&D.overdue.map(w=>w.r.id).join()==='t1,t2,t3',D.overdue.map(w=>w.r.src));
check('G2 تسميات المصدر: متابعة يدوية / مهمة ناتجة عن زيارة / مهمة ناتجة عن طلبية',FU_SRC.reminder==='متابعة يدوية'&&FU_SRC.visit==='مهمة ناتجة عن زيارة'&&FU_SRC.order==='مهمة ناتجة عن طلبية');
// الحالة الإلزامية: تذكير يدوي + مهمة آلية متأخرة للعميل نفسه
D=run([mk(1),mk(2)],[R('r1','c1','2026-11-12')],[T('t1','c1','2026-11-08',{visitId:'v1'})],[V('c1','2026-11-16'),V('c2','2026-11-16')]);
check('G3 عميل بتذكير يدوي ومهمة متأخرة: كلتاهما في «المتأخرة» (بندان) ولا تسقط أي منهما',D.overdue.length===2&&D.overdue.map(w=>w.r.id).join()==='t1,r1'&&new Set(D.overdue.map(w=>w.id)).size===1,D.overdue.map(w=>w.r.id));
check('G4 في الأولوية بطاقة واحدة للعميل، وسببها من الأقدم (المهمة منذ 9 أيام) بمصدرها',D.priority.filter(x=>x.id==='c1').length===1&&/متابعة متأخرة منذ 9 أيام: مهمة t1 \(مهمة ناتجة عن زيارة\)/.test(D.priority[0].reason),D.priority[0].reason);
const a1=D.priority[0].all;check('G5 تفاصيل العميل تعرض كل المواعيد ومصادرها (2): المهمة ثم التذكير',a1.length===2&&a1[0].src==='visit'&&a1[0].due==='2026-11-08'&&a1[1].src==='reminder'&&a1[1].due==='2026-11-12'&&a1.every(x=>x.state==='overdue'),JSON.stringify(a1));
// أولوية بالمواعيد الفعلية
D=run([mk(1,{class:'C'}),mk(2,{class:'A'})],[],[T('t1','c1','2026-11-07',{visitId:'v'})],[V('c1','2026-11-15'),V('c2','2026-11-16')]);
check('G6 مهمة متأخرة 10 أيام لعميل زاره قبل يومين (ليس متأخراً عن الزيارة): يظهر في الأولوية بالفئة 0',D.priority.length===1&&D.priority[0].id==='c1'&&D.priority[0].tier===0);
check('G7 العميل الذي له مهمة فقط ليس في «بلا موعد» وfu/next يعكسان المهمة',!D.none.some(w=>w.id==='c1')&&D.none.some(w=>w.id==='c2')&&D.priority[0].next==='2026-11-07');
// ترتيب 4.8 محفوظ
D=run([mk(1,{class:'C'}),mk(2,{class:'A'}),mk(3,{class:'B'}),mk(4,{class:'A'})],[R('r2','c2','2026-11-17')],[T('t1','c1','2026-11-16',{visitId:'v'}),T('t3','c3','2026-11-17',{orderId:'o'}),T('t4','c4','2026-11-10',{visitId:'v'})],[V('c1','2026-11-16'),V('c2','2026-11-16'),V('c3','2026-11-16'),V('c4','2026-11-16')]);
check('G8 قواعد الترتيب المعتمدة مع المهام: المتأخرة (c4 ثم c1) ثم اليوم بالتصنيف (c2 A قبل c3 B)',D.priority.map(x=>x.id).join()==='c4,c1,c2,c3',D.priority.map(x=>x.id+':'+x.tier));
D=run([mk(1)],[R('r1','c1','2026-11-17')],[T('t1','c1','2026-11-17',{visitId:'v'})],[V('c1','2026-11-16')]);
check('G9 تساوي الموعد في العميل نفسه: التذكير اليدوي قبل المهمة الآلية، والبطاقة واحدة في الأولوية',D.due.map(w=>w.r.src).join()==='reminder,visit'&&D.priority.length===1&&D.priority[0].all.length===2);
// الاستبعاد
D=run([mk(1),mk(2,{deletedAt:'x'})],[],[T('a','c1','2026-11-01',{status:'done'}),T('b','c1','2026-11-01',{status:'cancelled'}),T('c','c2','2026-11-01'),T('d','c1','',{}),T('e','zzz','2026-11-01'),T('f','c1','2026-11-01',{deletedAt:'x'})],[V('c1','2026-11-16')]);
check('G10 المهام المنجزة/الملغاة/المحذوفة/بلا موعد صالح/لعميل محذوف أو غير موجود لا تظهر',D.overdue.length+D.due.length+D.upcoming.length===0);
// عدم الكتابة وعدم التكرار
const tk=[T('t1','c1','2026-11-10',{visitId:'v'})],rm=[R('r1','c1','2026-11-12')],cs=[mk(1)],sj=JSON.stringify([tk,rm,cs]);run(cs,rm,tk,[]);
check('G11 fuCenter لا يعدّل المهام ولا التذكيرات ولا العملاء (لا نسخ ولا تغيير ملكية)',JSON.stringify([tk,rm,cs])===sj&&!('src' in tk[0])&&!('src' in rm[0]));
const D0=run([mk(1),mk(2)],[R('r1','c1','2026-11-12')],undefined,[V('c1','2026-11-16')]),D1=run([mk(1),mk(2)],[R('r1','c1','2026-11-12')],[],[V('c1','2026-11-16')]);
check('G12 بلا مهام (undefined أو []): النتيجة مطابقة لسلوك 4.8 السابق',JSON.stringify(D0.priority.map(x=>[x.id,x.tier,x.reason]))===JSON.stringify(D1.priority.map(x=>[x.id,x.tier,x.reason]))&&/متابعة متأخرة منذ 5 أيام: تذكير r1 \(متابعة يدوية\)/.test(D0.priority[0].reason));
// 1000 عميل
const big=[],bt=[],br=[],bv=[];for(let i=0;i<1000;i++){big.push(mk(i,{class:['A','B','C',''][i%4]}));if(i%3===0)bt.push(T('t'+i,'c'+i,addDays(TD,(i%11)-5),{visitId:'v'}));if(i%7===0)br.push(R('r'+i,'c'+i,addDays(TD,(i%9)-4)));bv.push(V('c'+i,addDays(TD,-(i%40))))}
const t0=Date.now();const B=run(big,br,bt,bv);const ms=Date.now()-t0,ids=B.priority.map(x=>x.id);
check('G13 1000 عميل (334 مهمة + 143 تذكيراً): أقل من ثانية',ms<1000,ms+'ms');
check('G14 1000 عميل: لا تكرار للعميل في الأولوية، وعدد البنود المفتوحة = مهام+تذكيرات صالحة',new Set(ids).size===ids.length&&B.overdue.length+B.due.length+B.upcoming.length===bt.length+br.length,[B.overdue.length+B.due.length+B.upcoming.length,bt.length+br.length]);
let ok=true;for(const w of B.priority)if(w.tier<2&&!w.all.some(x=>x.state==='overdue'||x.state==='due'))ok=false;for(const w of B.priority)if(w.tier===0&&!w.all.some(x=>x.state==='overdue'))ok=false;
check('G15 1000 عميل: كل صف فئة 0/1 فيه فعلاً بند متأخر/مستحق في تفاصيله',ok);
const bad=RES.filter(r=>!r.ok);fs.writeFileSync(path.join(__dirname,'results_batch8fix1_engine.json'),JSON.stringify({total:RES.length,passed:RES.length-bad.length,failed:bad.length,results:RES},null,1));
console.log(`${RES.length-bad.length}/${RES.length} passed`);process.exit(bad.length?1:0);
