/* الدفعة 4.5: اختبارات محرك المسار (دوال نقية) في Node. تشغيل: node tests/run_batch5_engine_tests.js <مجلد نسخة 4.4 المرجعية>
   تكتب النتائج في tests/results_batch5_engine.json */
const fs=require('fs'),vm=require('vm'),path=require('path');
const load=dir=>{const ctx=vm.createContext({console,Math,Date,Number,Array,Object,Map,Set,JSON,isFinite,String,parseFloat});
 vm.runInContext(fs.readFileSync(path.join(dir,'logic.js'),'utf8')+';this.__x={optimizeRoute,routeLenM,routeStats,dist,geoOk,ROADF'+(/function routeLegs/.test(fs.readFileSync(path.join(dir,'logic.js'),'utf8'))?'  ,routeLegs,routeStartCheck,llOk,gpsFresh,bestGps,GPSMAX':'')+'};',ctx);return ctx.__x};
const NEW=load(path.join(__dirname,'..')),OLD=load(process.argv[2]);
const {optimizeRoute,routeLenM,routeLegs,routeStats,routeStartCheck,llOk,gpsFresh,bestGps,GPSMAX,dist,ROADF}=NEW;
let seed=20261115;const rnd=()=>{seed=(seed*1664525+1013904223)>>>0;return seed/4294967296};const ri=(a,b)=>a+Math.floor(rnd()*(b-a+1));
const RES=[];const check=(id,name,ok,detail)=>{RES.push({id,name,ok:!!ok,detail:detail===undefined?'':String(detail)});if(!ok)console.log('FAIL',id,name,detail||'')};
const hav=(a,b)=>{const R=6371000,r=Math.PI/180,dl=(b[0]-a[0])*r,dg=(b[1]-a[1])*r,h=Math.sin(dl/2)**2+Math.cos(a[0]*r)*Math.cos(b[0]*r)*Math.sin(dg/2)**2;return 2*R*Math.asin(Math.sqrt(h))};
/* مولّد خطة: items={customerId,lat,lng,done,noloc} */
let uid=0;
function plan(n,{pDone=.2,pNo=.15,center=[24.7,46.7],spread=.15}={}){const it=[];for(let i=0;i<n;i++){const noloc=rnd()<pNo;it.push({customerId:'c'+(++uid),lat:noloc?(rnd()<.5?null:0):center[0]+(rnd()-.5)*spread,lng:noloc?(rnd()<.5?'':0):center[1]+(rnd()-.5)*spread,done:rnd()<pDone})}return it}
const geo=x=>NEW.geoOk(x)?[+x.lat,+x.lng]:null,done=x=>!!x.done,ids=a=>a.map(x=>x.customerId);
const gpsPt=()=>[24.7+(rnd()-.5)*.15,46.7+(rnd()-.5)*.15];
const NOW=1760000000000;   /* 4.5-fix: انطلاق GPS للمسار المغلق يلزمه startT/now؛ الاختبارات القديمة تمررهما افتراضياً (حديثاً) ما لم تحدّدهما صراحةً */
const OPT=(items,o)=>{o=Object.assign({geo,isDone:done},o);if(o.start&&o.end==='return'&&!('startT' in o)){o.startT=NOW-1000;o.now=NOW}return optimizeRoute(items,o)},OOPT=(items,o)=>OLD.optimizeRoute(items,Object.assign({geo,isDone:done},o));

/* ---- E1: عدم تغيير السلوك عند إطفاء الخيارات الجديدة (مقارنة مباشرة مع منطق 4.4) ---- */
var E1sumNew=0,E1sumOld=0;
{let bad=0,n=0,extra=0;for(let t=0;t<300;t++){const items=plan(ri(1,14)),gps=rnd()<.5?gpsPt():null,fixEnd=rnd()<.8?undefined:false,o=gps?{start:gps}:{};if(fixEnd===false)o.fixEnd=false;
  const a=OPT(items,o),b=OOPT(items,o);n++;/* إصلاح المسار (بعد 4.9): لم يعد مطلوباً تطابق الترتيب حرفياً مع 4.4 (كان يثبّت آخر محطة ويبدأ من ترتيب الأولوية)؛ المطلوب: نفس المحطات، نفس قيمة «قبل» ونفس البداية، وبعد ≤ قبل، والتكلفة الإجمالية لا تزيد عن 4.4 */ const same=[...ids(a.order)].sort().join()===[...ids(b.order)].sort().join()&&a.before===b.before&&a.after<=a.before+1e-6&&a.start===b.start;if(!same)bad++;E1sumNew+=a.after;E1sumOld+=b.after;
  if(Object.keys(a).some(k=>!['order','before','after','saved','changed','start','kept'].includes(k)))extra++;
  const sa=routeStats(items,{start:gps,geo}),sb=OLD.routeStats(items,{start:gps,geo});if(sa.estKm!==sb.estKm||sa.totalMin!==sb.totalMin)bad++;
  if(routeLenM(items,gps,geo)!==OLD.routeLenM(items,gps,geo))bad++}
 check('E1','300 حالة (محدَّث لإصلاح المسار): نفس المحطات و«قبل» والبداية، بعد ≤ قبل، مجموع التكلفة لا يزيد عن 4.4، وrouteStats/routeLenM مطابقة تماماً لـ4.4',bad===0&&E1sumNew<=E1sumOld+1e-6,bad+' فروق من '+n+'؛ مجموع كم 4.4='+(E1sumOld/1000).toFixed(1)+' والآن='+(E1sumNew/1000).toFixed(1));
 check('E1b','لا مفاتيح جديدة في ناتج الوضع الافتراضي',extra===0,extra);
 const a=OPT(plan(6),{end:'last'}),b=OPT(plan(6),{end:undefined});check('E1c','end:last صريحة تعمل كالافتراضي (بلا مفتاح end)',a.end===undefined&&b.end===undefined)}

/* ---- أدوات القوة الغاشمة ---- */
const perms=a=>a.length<=1?[a]:a.flatMap((x,i)=>perms(a.slice(0,i).concat(a.slice(i+1))).map(p=>[x].concat(p)));
/* الأمثل ضمن القيود: المنفّذة ثابتة، بلا الموقع في آخر الفتحات الحرة، pf/pe كما يحددها المحرك */
function brute(items,{start,closed,endId,firstPin}){const n=items.length,res=new Array(n).fill(null),mov=[],nl=[];items.forEach((x,i)=>{if(done(x))res[i]=x;else if(geo(x))mov.push({x,i});else nl.push(x)});
 const free=[];for(let i=0;i<n;i++)if(res[i]===null)free.push(i);nl.forEach((x,k)=>{res[free[free.length-nl.length+k]]=x});const slots=free.slice(0,mov.length);
 let fixedFirst=null,fixedLast=null;if(!start&&mov.length&&mov[0].i===0)fixedFirst=mov[0];if(endId!=null)fixedLast=mov.find(m=>m.x.customerId===endId);
 const M=mov.filter(m=>m!==fixedFirst&&m!==fixedLast),S=slots.filter((_,k)=>!(fixedFirst&&k===0)&&!(fixedLast&&k===slots.length-1));
 if(fixedFirst)res[slots[0]]=fixedFirst.x;if(fixedLast)res[slots[slots.length-1]]=fixedLast.x;let best=Infinity;
 for(const p of perms(M)){p.forEach((m,k)=>{res[S[k]]=m.x});const c=routeLenM(res,start,geo,closed);if(c<best)best=c}return best}

/* ---- E2: مقارنة بالأمثل للمسار المغلق (≤8 نقاط حرة) ---- */
function bruteStudy(id,label,mk,runs){let opt=0,gaps=[],worse=0,done_=0,kept=0;for(let t=0;t<runs;t++){const c=mk();if(!c)continue;const r=OPT(c.items,c.o);if(r.err){worse++;continue}done_++;const b=brute(c.items,c.bo),g=b>0?(r.after-b)/b:0;if(r.kept){kept++;continue}if(r.after<b-1e-6)worse++;/* أقل من الأمثل مستحيل (ما عدا kept: الأصل غير ممثَّل في النموذج) */ if(g<1e-9)opt++;gaps.push(g)}
 const mean=gaps.reduce((s,x)=>s+x,0)/(gaps.length||1),mx=Math.max(0,...gaps);check(id,label+': لا نتيجة أقل من الأمثل المحسوب (سلامة) والفجوة المتوسطة <3%',worse===0&&mean<.03,`حالات ${done_} (kept ${kept})؛ أمثل ${opt}/${done_}؛ متوسط الفجوة ${(mean*100).toFixed(2)}%؛ أقصى ${(mx*100).toFixed(2)}%؛ شاذ ${worse}`);return{opt,n:done_,mean,mx}}
bruteStudy('E2a','مغلق بـGPS',()=>{const items=plan(ri(4,8),{pDone:.1,pNo:.1});const gps=gpsPt();return{items,o:{end:'return',start:gps},bo:{start:gps,closed:true}}},120);
bruteStudy('E2b','مغلق بأول عميل',()=>{const items=plan(ri(4,8),{pDone:.1,pNo:.1});items[0].done=false;if(!geo(items[0])){items[0].lat=24.7;items[0].lng=46.7}return{items,o:{end:'return'},bo:{closed:true}}},120);
bruteStudy('E2c','نهاية عميل محدد بـGPS',()=>{const items=plan(ri(4,8),{pDone:.1,pNo:.1});const c=items.filter(x=>!done(x)&&geo(x));if(c.length<2)return null;const e=c[ri(0,c.length-1)].customerId,gps=gpsPt();return{items,o:{end:'customer',endId:e,start:gps},bo:{start:gps,endId:e}}},120);
bruteStudy('E2d','نهاية عميل محدد بأول عميل',()=>{const items=plan(ri(4,8),{pDone:.1,pNo:.1});items[0].done=false;if(!geo(items[0])){items[0].lat=24.7;items[0].lng=46.7}const c=items.filter((x,i)=>i>0&&!done(x)&&geo(x));if(c.length<1)return null;const e=c[ri(0,c.length-1)].customerId;return{items,o:{end:'customer',endId:e},bo:{endId:e}}},120);

/* ---- E3: خصائص عشوائية على ≥500 خطة ---- */
{let N=0,bad={};const flag=k=>bad[k]=(bad[k]||0)+1;
 for(let t=0;t<600;t++){const items=plan(ri(2,16)),useGps=rnd()<.5,gps=useGps?gpsPt():null,modes=['last','customer','return'],mode=modes[t%3];
  const o={};if(gps)o.start=gps;if(mode!=='last')o.end=mode;let endId=null;
  if(mode==='customer'){const c=items.filter(x=>!done(x)&&geo(x));if(!c.length)continue;endId=c[ri(0,c.length-1)].customerId;o.endId=endId}
  if(mode==='return'){const chk=routeStartCheck(items,{source:useGps?'gps':'first',gps,geo,isDone:done});if(!chk.ok){const r=OPT(items,o);if(!r.err)flag('return-invalid-accepted');continue}}
  const r=OPT(items,o);if(r.err){if(mode==='customer'&&!useGps&&items[0].customerId===endId)continue;flag('unexpected-err:'+r.err);continue}N++;
  const out=r.order;const kept=!!r.kept;
  if(out.length!==items.length||new Set(ids(out)).size!==items.length||ids(out).slice().sort().join()!==ids(items).slice().sort().join())flag('loss-dup');
  items.forEach((x,i)=>{if(done(x)&&out[i]!==x)flag('done-moved')});
  /* بلا الموقع (غير منفّذة) في آخر المواضع الحرة */
  const freeIdx=[];items.forEach((x,i)=>{if(!done(x))freeIdx.push(i)});const nl=items.filter(x=>!done(x)&&!geo(x)).length;
  if(!kept)freeIdx.slice(freeIdx.length-nl).forEach(i=>{if(done(out[i])||geo(out[i]))flag('noloc-not-trailing')});
  const locSlots=freeIdx.slice(0,freeIdx.length-nl);
  if(mode==='customer'){if(!locSlots.length||out[locSlots[locSlots.length-1]].customerId!==endId)flag('end-not-last-free');
   const ls=locSlots[locSlots.length-1],doneAfter=items.some((x,i)=>i>ls&&done(x));if(!!r.endNotLast!==doneAfter)flag('endNotLast-wrong');
   /* ≤ خط الأساس المقيَّد: الترتيب الأصلي مع نقل العميل المحدد لآخر موضع حر ذي موقع */
   const base=out.slice();const mv=items.filter(x=>!done(x)&&geo(x)&&x.customerId!==endId);const bo=items.slice();let k=0;locSlots.forEach((si,j)=>{bo[si]=j===locSlots.length-1?items.find(x=>x.customerId===endId):mv[k++]});
   freeIdx.slice(freeIdx.length-nl).forEach(i=>{bo[i]=out[i]});if(r.after>routeLenM(bo,gps,geo,false)+1e-6)flag('longer-than-constrained-baseline')}
  else if(r.after>r.before+1e-6)flag('longer-than-original');
  if(mode==='last'&&r.end!==undefined)flag('last-has-end-key');
  if(Math.abs(r.after-routeLenM(out,gps,geo,mode==='return'))>1e-6)flag('after-not-objective');
  if(mode!=='return'&&r.kept!==true&&Math.abs(r.before-routeLenM(items,gps,geo,false))>1e-6)flag('before-wrong')}
 check('E3','خصائص عشوائية على '+N+' خطة (≥500): المنفّذة في فهارسها، بلا فقد/تكرار، بلا الموقع في الآخر، العميل المحدد في آخر موضع حر، endNotLast صحيح، لا أطول من الأصل/الأساس، after = دالة الهدف',N>=500&&Object.keys(bad).length===0,'N='+N+' '+JSON.stringify(bad))}

/* ---- E4: الرفض ---- */
{const base=()=>{const it=plan(6,{pDone:0,pNo:0});return it};
 const rej=(id,name,items,o)=>{const snap=JSON.stringify(items),r=OPT(items,o);check(id,name,!!r.err&&r.order===undefined&&JSON.stringify(items)===snap,r.err||'لم يُرفض')};
 let it=base();it[2].done=true;rej('E4a','نهاية منفّذة',it,{end:'customer',endId:it[2].customerId,start:gpsPt()});
 it=base();it[2].lat=null;it[2].lng=null;rej('E4b','نهاية بلا إحداثيات',it,{end:'customer',endId:it[2].customerId,start:gpsPt()});
 it=base();it[2].lat=0;it[2].lng=0;rej('E4b2','نهاية عند (0,0)',it,{end:'customer',endId:it[2].customerId,start:gpsPt()});
 it=base();rej('E4c','نهاية غير موجودة في الخطة',it,{end:'customer',endId:'zzz',start:gpsPt()});
 it=base();rej('E4c2','نهاية بلا endId',it,{end:'customer',start:gpsPt()});
 it=base();rej('E4d','نهاية = أول عميل في وضع «أول عميل»',it,{end:'customer',endId:it[0].customerId});
 const okGpsSame=OPT(base(),{end:'customer',endId:null,start:gpsPt()});
 it=base();let r=OPT(it,{end:'customer',endId:it[0].customerId,start:gpsPt()});check('E4d2','نهاية = أول عميل مع انطلاق GPS مقبولة (الأول ليس نقطة انطلاق)',!r.err&&r.order[r.order.length-1].customerId===it[0].customerId,r.err);
 for(const [nm,pt] of [['NaN',[NaN,46]],['(0,0)',[0,0]],['خارج النطاق',[95,46]],['خارج النطاق lng',[24,200]],['نص',['a','b']],['ناقص',[24]]]){it=base();rej('E4e','عودة بـGPS '+nm,it,{end:'return',start:pt})}
 it=base();it[0].done=true;rej('E4f','عودة وأول عميل منفّذ (بلا GPS)',it,{end:'return'});
 it=base();it[0].lat=null;it[0].lng=null;rej('E4g','عودة وأول عميل بلا موقع (بلا GPS)',it,{end:'return'});
 rej('E4h','عودة وقائمة فارغة',[],{end:'return'});
 it=base();it[0].done=true;r=OPT(it,{end:'return',start:gpsPt()});check('E4i','عودة بـGPS صالح تُقبل رغم أول عميل منفّذ (المصدر المختار هو GPS)',!r.err,r.err);
 it=base();it[0].done=true;let c=routeStartCheck(it,{source:'first',gps:gpsPt(),geo,isDone:done});check('E4j','فحص المصدر: first لا يقبل بديلاً صالحاً (GPS صالح لا يكفي)',c.ok===false);
 c=routeStartCheck(base(),{source:'gps',gps:null,geo,isDone:done});check('E4k','فحص المصدر: gps بلا موقع مرفوض حتى لو أول عميل صالح',c.ok===false);
 c=routeStartCheck(base(),{source:'first',geo,isDone:done});check('E4l','فحص المصدر: first صالح مقبول',c.ok===true&&c.start===null);
 c=routeStartCheck(base(),{source:'gps',gps:[24.7,46.7],geo,isDone:done});check('E4m','فحص المصدر: gps صالح مقبول',c.ok===true&&c.start[0]===24.7)}

/* ---- E5: الأضلاع والمجموع ---- */
{let bad={},N=0;for(let t=0;t<500;t++){const items=plan(ri(1,15)),gps=rnd()<.5?gpsPt():null,closed=rnd()<.5;
  const L=routeLegs(items,{start:gps,closed,geo}),total=routeLenM(items,gps,geo,closed);N++;
  let s=0;L.legs.forEach(l=>{s+=l.m});if(s!==L.totalM)bad.sum=(bad.sum||0)+1;if(Math.abs(s-L.totalM)>1e-6)bad.sum6=(bad.sum6||0)+1;
  if(L.totalM!==total)bad.total=(bad.total||0)+1;
  const st=routeStats(items,{start:gps,geo,closed});if(Math.abs(st.estKm-L.totalM/1000*ROADF)>1e-9)bad.stats=(bad.stats||0)+1;
  /* haversine مستقل: فروق تقريب dist الخطية فقط */
  const loc=items.filter(x=>geo(x)).map(geo),pts=(gps?[gps]:[]).concat(loc);let hs=0;for(let i=1;i<pts.length;i++)hs+=hav(pts[i-1],pts[i]);
  if(closed&&loc.length){hs+=hav(loc[loc.length-1],gps||loc[0])}
  if(L.totalM>0&&Math.abs(hs-L.totalM)/L.totalM>.005)bad.hav=(bad.hav||0)+1;
  const ret=L.legs.filter(l=>l.kind==='return');if(closed&&loc.length){if(ret.length!==1)bad.ret=(bad.ret||0)+1}else if(ret.length)bad.retOpen=(bad.retOpen||0)+1;
  const exp=Math.max(0,loc.length-(gps?0:1))+(closed&&loc.length?1:0);if(L.legs.length!==exp)bad.count=(bad.count||0)+1;
  L.legs.forEach(l=>{if(Math.abs(l.km-l.m/1000*ROADF)>1e-12)bad.km=(bad.km||0)+1})}
 check('E5','أضلاع المسار على '+N+' خطة: مجموعها = الإجمالي (تطابق تام وبفارق <1e-6 م) = routeLenM = routeStats، ومطابقة haversine مستقل <0.5%، وضلع العودة في المغلق فقط، وعدد الأضلاع صحيح',N>=500&&Object.keys(bad).length===0,JSON.stringify(bad))}

/* ---- E6: حالات حدية: العودة والمنفّذة بعد النهاية ---- */
{const P=(lat,lng,o={})=>Object.assign({customerId:'p'+(++uid),lat,lng,done:false},o);
 /* a: محطة واحدة */
 let it=[P(24.70,46.70)],gps=[24.60,46.60],L=routeLegs(it,{start:gps,closed:true,geo});check('E6a','محطة واحدة بـGPS: المسافة = ضِعف المسافة من الانطلاق',Math.abs(L.totalM-2*dist(gps,[24.70,46.70]))<1e-6&&L.legs.length===2,L.legs.length);
 L=routeLegs(it,{closed:true,geo});check('E6b','محطة واحدة وأول عميل: ضلع العودة صفر مقبول (لا خطأ)',L.totalM===0&&L.returnM===0);
 let r=OPT(it,{end:'return'});check('E6b2','المحسّن المغلق بمحطة واحدة (أول عميل) يعمل',!r.err&&r.order.length===1);
 /* c: منفّذة لها موقع بعد العميل المحدد: العودة منها */
 const a=P(24.70,46.70),b=P(24.72,46.72),e=P(24.74,46.74),dn=P(24.90,46.90,{done:true}),z=P(24.65,46.65);gps=[24.60,46.60];
 it=[a,b,e,dn];r=OPT(it,{end:'customer',endId:e.customerId,start:gps});check('E6c','منفّذة لها موقع بعد النهاية: العميل المحدد في آخر موضع حر + endNotLast',!r.err&&r.order[2]===e&&r.order[3]===dn&&r.endNotLast===true&&r.doneAfterIdx===3,JSON.stringify(r.err||r.endNotLast));
 const rl=routeLegs(r.order,{start:gps,closed:true,geo});const last=rl.legs[rl.legs.length-1];check('E6d','ضلع العودة يخرج من المنفّذة اللاحقة (آخر محطة فعلية ذات موقع) وليس من العميل المحدد',last.kind==='return'&&r.order[last.prev]===dn&&Math.abs(last.m-dist([24.90,46.90],gps))<1e-6,last.prev);
 check('E6e','المنفّذة اللاحقة داخل الإجمالي (تُحسب أضلاعها)',rl.legs.some(l=>l.kind==='leg'&&r.order[l.i]===dn)&&Math.abs(rl.totalM-routeLenM(r.order,gps,geo,true))<1e-9);
 /* f: منفّذة بلا موقع بعد النهاية: endNotLast صحيح لكن العودة من العميل المحدد */
 const dn2=P(null,null,{done:true});it=[a,b,e,dn2];r=OPT(it,{end:'customer',endId:e.customerId,start:gps});rl.legs;const L2=routeLegs(r.order,{start:gps,closed:true,geo});
 check('E6f','منفّذة بلا موقع بعد النهاية: تُنبَّه (endNotLast) ولا تدخل المسافة، والعودة من العميل المحدد',r.endNotLast===true&&r.order[3]===dn2&&r.order[L2.legs[L2.legs.length-1].prev]===e);
 /* g: المنفّذة آخر محطة ذات موقع: ضلع العودة ثابت بعد التحسين، المحسّن المغلق */
 const dn3=P(24.80,46.80,{done:true});it=[a,b,z,dn3];r=OPT(it,{end:'return',start:gps});const L3=routeLegs(r.order,{start:gps,closed:true,geo});
 check('E6g','المنفّذة آخر محطة ذات موقع: تبقى في فهرسها، وضلع العودة منها ثابت (= dist(المنفّذة، الانطلاق))',r.order[3]===dn3&&Math.abs(L3.returnM-dist([24.80,46.80],gps))<1e-6&&!r.err);
 /* h: كل الخطة منفّذة ما عدا العميل المحدد */
 const x1=P(24.71,46.71,{done:true}),x2=P(24.73,46.73,{done:true}),ee=P(24.75,46.75);it=[x1,ee,x2];r=OPT(it,{end:'customer',endId:ee.customerId,start:gps});
 check('E6h','كل المحطات منفّذة عدا العميل المحدد: يبقى مكانه (الفتحة الحرة الوحيدة) مع endNotLast',!r.err&&r.order[1]===ee&&r.order[0]===x1&&r.order[2]===x2&&r.endNotLast===true);
 /* i: منفّذة في آخر فهرس بين... لا شيء بعد النهاية */
 it=[a,b,e,P(null,null)];r=OPT(it,{end:'customer',endId:e.customerId,start:gps});check('E6i','بلا موقع غير منفّذ في الآخر ولا منفّذة بعد النهاية: endNotLast غير مفعّل',!r.err&&!r.endNotLast&&r.order[2]===e);
 /* j: منفّذة بين موضع النهاية وبلا الموقع */
 const nl=P(null,null),dn4=P(24.85,46.85,{done:true});it=[a,b,e,dn4,nl];r=OPT(it,{end:'customer',endId:e.customerId,start:gps});check('E6j','منفّذة بين موضع النهاية وبلا الموقع: النهاية في آخر موضع حر لذوي المواقع، المنفّذة ثابتة، بلا الموقع آخراً',!r.err&&r.order[2]===e&&r.order[3]===dn4&&r.order[4]===nl&&r.endNotLast===true);
 /* k: مسافة العودة المقاسة */
 check('E6k','before يشمل ضلع العودة في الوضع المغلق ويساوي routeLenM(الأصل،closed)',(()=>{const q=[a,b,z];const rr=OPT(q,{end:'return',start:gps});return Math.abs(rr.before-routeLenM(q,gps,geo,true))<1e-9&&rr.after<=rr.before+1e-9})())}

/* ---- E8 (إصلاح 4.5): حداثة موقع GPS للمسار المغلق ---- */
{const fx=(t,ll)=>({ll:ll||[24.7,46.7],t}),MIN=60000;
 check('E8a','موقع حديث صالح (عمره دقيقة) يُقبل',gpsFresh(fx(NOW-MIN),NOW).ok===true);
 check('E8b','الحد 5 دقائق بالضبط: 300000ms مقبول و300001ms مرفوض ومعه رسالة «أقدم من 5 دقائق»',gpsFresh(fx(NOW-300000),NOW).ok===true&&gpsFresh(fx(NOW-300001),NOW).ok===false&&/أقدم من 5 دقائق/.test(gpsFresh(fx(NOW-300001),NOW).err));
 check('E8c','موقع بلا طابع زمني (غائب/NaN/نص/صفر/سالب) غير حديث',[undefined,NaN,'1760000000000',0,-5,null].every(t=>{const r=gpsFresh({ll:[24.7,46.7],t},NOW);return r.ok===false&&/طابع زمني/.test(r.err)}));
 check('E8d','طابع زمني في المستقبل (>دقيقة) غير موثوق، وضمن دقيقة مسموح (انحراف ساعة)',gpsFresh(fx(NOW+120000),NOW).ok===false&&gpsFresh(fx(NOW+30000),NOW).ok===true);
 check('E8e','إحداثيات غير صالحة أو موقع غائب مرفوض حتى بطابع حديث',[null,{ll:[0,0],t:NOW},{ll:[95,0],t:NOW},{ll:[NaN,1],t:NOW}].every(f=>gpsFresh(f,NOW).ok===false));
 let b=bestGps([fx(NOW-2*MIN,[1,1]),fx(NOW-1*MIN,[2,2])],NOW);check('E8f','MYLOC أحدث من SGPS: يُختار الأحدث',b.fix&&b.fix.ll[0]===2);
 b=bestGps([fx(NOW-1*MIN,[2,2]),fx(NOW-4*MIN,[1,1])],NOW);check('E8g','SGPS أحدث من MYLOC (العكس): يُختار الأحدث',b.fix&&b.fix.ll[0]===2);
 b=bestGps([fx(NOW-6*MIN,[1,1]),fx(NOW-7*MIN,[2,2])],NOW);check('E8h','كلاهما أقدم من 5 دقائق: لا موقع، ولا رجوع إلى الأقدم',b.fix===null&&/أقدم/.test(b.err));
 b=bestGps([{ll:[3,3]},fx(NOW-4*MIN,[1,1])],NOW);check('E8i','موقع أحدث بلا طابع زمني يُتجاهل ويُستعمل الموثوق الأقدم الحديث',b.fix&&b.fix.ll[0]===1);
 b=bestGps([{ll:[3,3]},null],NOW);check('E8j','موقع بلا طابع زمني وحده: مرفوض برسالة الطابع الزمني',b.fix===null&&/طابع زمني/.test(b.err));
 b=bestGps([null,null],NOW);check('E8k','لا مواقع: لا موقع، رسالة «لا يوجد موقع GPS»',b.fix===null&&/لا يوجد موقع GPS/.test(b.err));
 b=bestGps([fx(NOW-1*MIN,[2,2]),fx(NOW-6*MIN,[1,1])],NOW);check('E8l','الأحدث حديث والأقدم متقادم: يُستعمل الأحدث فقط',b.fix&&b.fix.ll[0]===2);
 /* المحرك: المغلق بـGPS يتحقق من الحداثة نفسها */
 const items=plan(6,{pDone:0,pNo:0}),gps=gpsPt();let r;
 r=optimizeRoute(items,{geo,isDone:done,start:gps,end:'return',startT:NOW-MIN,now:NOW});check('E8m','المحرك: مسار مغلق بموقع حديث يُحسب',!r.err&&r.order.length===6,r.err);
 r=optimizeRoute(items,{geo,isDone:done,start:gps,end:'return',startT:NOW-301000,now:NOW});check('E8n','المحرك: موقع أقدم من 5 دقائق يُرفض بلا ترتيب',!!r.err&&r.order===undefined&&/أقدم/.test(r.err),r.err);
 r=optimizeRoute(items,{geo,isDone:done,start:gps,end:'return',now:NOW});check('E8o','المحرك: بلا startT يُرفض (لا يُعتبر حديثاً)',!!r.err&&r.order===undefined&&/طابع زمني/.test(r.err),r.err);
 r=optimizeRoute(items,{geo,isDone:done,start:gps,end:'return',startT:NOW+999999,now:NOW});check('E8p','المحرك: طابع في المستقبل يُرفض',!!r.err&&r.order===undefined);
 r=optimizeRoute(items,{geo,isDone:done,start:gps,end:'return',startT:NOW-MIN});check('E8q','المحرك: بلا now يُستعمل الوقت الحالي: طابع قديم جداً (2025) يُرفض',!!optimizeRoute(items,{geo,isDone:done,start:gps,end:'return',startT:1700000000000}).err&&true);
 /* المغلق بأول عميل لا يتأثر بالطابع الزمني */
 const it2=plan(5,{pDone:0,pNo:0});r=optimizeRoute(it2,{geo,isDone:done,end:'return'});check('E8r','المحرك: مغلق بأول عميل لا يحتاج طابعاً زمنياً (لا علاقة له بـGPS)',!r.err);
 /* العودة مطفأة: لا فحص عمر إطلاقاً (سلوك 4.4): انطلاق GPS بلا startT يعمل، ومطابق للنسخة القديمة */
 const o1=optimizeRoute(items,{geo,isDone:done,start:gps}),o2=OLD.optimizeRoute(items,{geo,isDone:done,start:gps});check('E8s','العودة مطفأة وانطلاق GPS بلا طابع زمني: لا فحص ومخرجات مطابقة لـ4.4',!o1.err&&ids(o1.order).join()===ids(o2.order).join()&&o1.after===o2.after);
 const oc=optimizeRoute(items,{geo,isDone:done,start:gps,end:'customer',endId:items[2].customerId});check('E8t','نقطة نهاية محددة بانطلاق GPS بلا طابع زمني: لا فحص عمر (ليست مغلقة)',!oc.err);
 check('E8u','GPSMAX = 5 دقائق',GPSMAX===300000)}

/* ---- E7: أداء ---- */
{const T=(n,o,ds)=>{const items=plan(n,{pDone:0,pNo:0});const t0=process.hrtime.bigint();const r=OPT(items,Object.assign({start:gpsPt()},o(items)));return{ms:Number(process.hrtime.bigint()-t0)/1e6,err:r.err}};
 const rows=[];for(const n of [12,50,100,120]){const a=T(n,()=>({end:'return'})),b=T(n,it=>({end:'customer',endId:it[3].customerId})),c=T(n,()=>({}));rows.push({n,closed:Math.round(a.ms),customer:Math.round(b.ms),open:Math.round(c.ms),err:a.err||b.err||c.err||null})}
 console.log('perf(ms)',JSON.stringify(rows));fs.writeFileSync(path.join(__dirname,'perf_batch5_engine.json'),JSON.stringify(rows,null,1));
 const r12=rows[0],r120=rows[3];check('E7','أداء المحرك (ms): 12 نقطة مغلق<500، 50 نقطة مغلق<15000، 120 نقطة مغلق<60000 دون أخطاء',!rows.some(x=>x.err)&&r12.closed<500&&rows[1].closed<15000&&r120.closed<60000,JSON.stringify(rows))}

const pass=RES.filter(r=>r.ok).length;fs.writeFileSync(path.join(__dirname,'results_batch5_engine.json'),JSON.stringify({pass,total:RES.length,results:RES},null,1));
console.log(`المحرك 4.5: ${pass}/${RES.length}`);process.exit(pass===RES.length?0:1);
