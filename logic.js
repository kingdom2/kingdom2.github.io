/* logic.js — منطق صرف بلا تخزين ولا واجهة: قراءة CSV/XLSX، كشف التكرار، الجغرافيا والتجميع، الاستحقاق والأولويات وبناء الخطة. قابل للاختبار وللنقل كما هو إلى أي بيئة. */
const rad=Math.PI/180,dist=(a,b)=>{const x=(b[1]-a[1])*rad*Math.cos((a[0]+b[0])/2*rad),y=(b[0]-a[0])*rad;return Math.hypot(x,y)*6371000};
const unx=s=>s.replace(/&#x([0-9a-f]+);/gi,(_,h)=>String.fromCharCode(parseInt(h,16))).replace(/&#(\d+);/g,(_,d)=>String.fromCharCode(+d)).replace(/&lt;/g,'<').replace(/&gt;/g,'>').replace(/&quot;/g,'"').replace(/&apos;/g,"'").replace(/&amp;/g,'&');
const normPhone=p=>{p=String(p??'').replace(/[٠-٩]/g,c=>c.charCodeAt(0)-1632).replace(/[۰-۹]/g,c=>c.charCodeAt(0)-1776).replace(/\D/g,'');if(/^9665\d{8}$/.test(p))p='0'+p.slice(3);else if(/^5\d{8}$/.test(p))p='0'+p;return p};
const nn=s=>String(s||'').toLowerCase().replace(/[\u064B-\u065F\u0640]/g,'').replace(/[أإآٱ]/g,'ا').replace(/ة/g,'ه').replace(/ى/g,'ي').replace(/[^\p{L}\p{N}]/gu,'');
function parseCSV(t){t=t.replace(/^\uFEFF/,'');const l=t.split(/\r?\n/)[0],cnt=c=>l.split(c).length-1,sep=[',',';','\t'].reduce((b,c)=>cnt(c)>cnt(b)?c:b);
 const rows=[];let r=[],f='',q=false;for(let i=0;i<t.length;i++){const c=t[i];
  if(q){if(c==='"'){if(t[i+1]==='"'){f+='"';i++}else q=false}else f+=c}
  else if(c==='"')q=true;else if(c===sep){r.push(f);f=''}
  else if(c==='\n'||c==='\r'){if(c==='\r'&&t[i+1]==='\n')i++;r.push(f);f='';if(r.some(x=>x.trim()))rows.push(r);r=[]}else f+=c}
 r.push(f);if(r.some(x=>x.trim()))rows.push(r);return rows}
async function xlsxRows(buf){const u=new Uint8Array(buf),dv=new DataView(buf),td=new TextDecoder();let e=u.length-22;
 while(e>=0&&dv.getUint32(e,true)!==0x06054b50)e--;if(e<0)throw Error('ملف Excel غير صالح');
 const n=dv.getUint16(e+10,true),files={};let p=dv.getUint32(e+16,true);
 for(let i=0;i<n;i++){const nl=dv.getUint16(p+28,true),xl=dv.getUint16(p+30,true),cl=dv.getUint16(p+32,true);
  files[td.decode(u.subarray(p+46,p+46+nl))]={m:dv.getUint16(p+10,true),cs:dv.getUint32(p+20,true),lo:dv.getUint32(p+42,true)};p+=46+nl+xl+cl}
 const read=async name=>{const f=files[name];if(!f)return null;const s=f.lo+30+dv.getUint16(f.lo+26,true)+dv.getUint16(f.lo+28,true),d=u.subarray(s,s+f.cs);
  if(f.m===0)return td.decode(d);const ds=new DecompressionStream('deflate-raw'),w=ds.writable.getWriter();w.write(d);w.close();return td.decode(await new Response(ds.readable).arrayBuffer())};
 const ss=[],sx=await read('xl/sharedStrings.xml');
 if(sx)for(const m of sx.matchAll(/<si\b[^>]*?(?:\/>|>([\s\S]*?)<\/si>)/g))ss.push(unx([...(m[1]||'').matchAll(/<t[^>]*>([\s\S]*?)<\/t>/g)].map(x=>x[1]).join('')));
 const names=Object.keys(files).filter(k=>/^xl\/worksheets\/sheet\d+\.xml$/.test(k)).sort((a,b)=>parseInt(a.match(/\d+/g).pop())-parseInt(b.match(/\d+/g).pop()));
 if(!names.length)throw Error('لا توجد ورقة بيانات');const xml=await read(names[0]),rows=[];
 for(const rm of xml.matchAll(/<row\b[^>]*?(?:\/>|>([\s\S]*?)<\/row>)/g)){const row=[];
  for(const cm of(rm[1]||'').matchAll(/<c\b([^>]*?)(?:\/>|>([\s\S]*?)<\/c>)/g)){const at=cm[1],ref=(at.match(/\br="([A-Z]+)\d+"/)||[])[1],t=(at.match(/\bt="(\w+)"/)||[])[1],b=cm[2]||'',vm=b.match(/<v>([\s\S]*?)<\/v>/);let v='';
   if(t==='s')v=ss[+vm[1]]??'';else if(t==='inlineStr')v=unx([...b.matchAll(/<t[^>]*>([\s\S]*?)<\/t>/g)].map(x=>x[1]).join(''));else if(vm)v=unx(vm[1]);
   if(ref){let ci=0;for(const ch of ref)ci=ci*26+ch.charCodeAt(0)-64;row[ci-1]=v}else row.push(v)}
  const r=Array.from(row,x=>x==null?'':String(x));if(r.some(x=>x.trim()))rows.push(r)}
 return rows}
const COLS={name:['اسم المحل','المحل','اسم العميل','العميل','الاسم','name','shop','customer'],code:['رقم العميل','كود العميل','كود','الرقم','code','id','customer id'],phone:['الجوال','جوال','رقم الجوال','الهاتف','هاتف','رقم الهاتف','موبايل','phone','mobile','tel'],sector:['القطاع','المنطقة','sector','region'],district:['الحي','district','neighborhood'],address:['العنوان','address'],lat:['خط العرض','العرض','lat','latitude'],lng:['خط الطول','الطول','lng','lon','long','longitude'],link:['رابط الخريطة','رابط','الموقع','map','link','url','location'],class:['التصنيف','الفئة','class','category'],status:['الحالة','status'],notes:['ملاحظات','notes','note']};
const FN={name:'اسم المحل',code:'رقم العميل',phone:'الجوال',sector:'القطاع',district:'الحي',address:'العنوان',lat:'خط العرض',lng:'خط الطول',link:'رابط الخريطة',class:'التصنيف',status:'الحالة',notes:'ملاحظات'};
const nh=s=>String(s||'').trim().toLowerCase().replace(/[\s_]+/g,' ');
function mapCols(h){const m={},used=new Set();h=h.map(nh);
 for(const[f,al]of Object.entries(COLS)){const i=h.findIndex((x,j)=>!used.has(j)&&al.includes(x));if(i>=0){m[f]=i;used.add(i)}}
 for(const[f,al]of Object.entries(COLS)){if(m[f]!=null)continue;const i=h.findIndex((x,j)=>!used.has(j)&&x&&al.some(a=>a.length>3&&x.includes(a)));if(i>=0){m[f]=i;used.add(i)}}return m}
function linkLatLng(s){s=String(s||'').trim();const m=s.match(/@(-?\d+\.\d+),(-?\d+\.\d+)/)||s.match(/[?&](?:q|query|ll|destination)=(-?\d+\.\d+)(?:,|%2C)(-?\d+\.\d+)/i)||s.match(/!3d(-?\d+\.\d+)!4d(-?\d+\.\d+)/)||s.match(/^(-?\d+\.\d+)\s*[,،]\s*(-?\d+\.\d+)$/);return m?[+m[1],+m[2]]:null}
const IF=['name','code','phone','sector','district','address','lat','lng','class','status','notes'],emp=v=>v===''||v==null;
function buildRec(row,map){const g=f=>map[f]==null?'':String(row[map[f]]??'').trim(),r={name:g('name'),code:g('code'),phone:g('phone'),sector:g('sector'),district:g('district'),address:g('address'),class:g('class'),status:g('status'),notes:g('notes')};
 let lat=g('lat'),lng=g('lng');
 if(!lat&&!lng&&g('link')){const ll=linkLatLng(g('link'));if(ll){lat=ll[0];lng=ll[1]}else r.warn='رابط الخريطة بلا إحداثيات (الروابط المختصرة لا تُحلّ دون إنترنت)'}
 const fx=v=>String(v).replace(/[٠-٩]/g,c=>c.charCodeAt(0)-1632).replace(/[٫,]/g,'.');r.lat=lat===''?'':fx(lat);r.lng=lng===''?'':fx(lng);return r}
function analyze(rows,map,existing,validate){const ex={code:new Map(),phone:new Map(),name:new Map()},seen={code:new Map(),phone:new Map(),name:new Map()},items=[];
 for(const c of existing){if(c.code)ex.code.set(String(c.code).trim(),c);if(c.phone)ex.phone.set(c.phone,c);const k=nn(c.name);if(!ex.name.has(k))ex.name.set(k,[]);ex.name.get(k).push(c)}
 const near=(a,b)=>!a.lat||!b.lat||dist([a.lat,a.lng],[b.lat,b.lng])<200||(a.district&&a.district===b.district);
 rows.forEach((row,i)=>{const rec=buildRec(row,map),it={i:i+2,rec,kind:'new',action:'add'},e=validate(rec);
  if(e){it.kind='invalid';it.why=e;it.action='skip';items.push(it);return}
  let m=rec.code&&ex.code.get(rec.code),why='رقم العميل';if(!m&&rec.phone){m=ex.phone.get(rec.phone);why='الجوال'}
  if(m){it.kind='exact';it.match=m;it.why=why}
  else{const sim=(ex.name.get(nn(rec.name))||[]).find(c=>near(rec,c));if(sim){it.kind='similar';it.match=sim;it.why='الاسم'}}
  if(it.match){it.action='skip';it.diff={};for(const f of IF)if(!emp(rec[f])&&String(it.match[f]??'')!==String(rec[f]))it.diff[f]=[it.match[f],rec[f]]}
  else{const k=nn(rec.name),dup=[['code',rec.code],['phone',rec.phone]].find(([t,v])=>v&&seen[t].has(v)),nd=(seen.name.get(k)||[]).find(o=>near(rec,o.rec));
   if(dup||nd){it.kind='filedup';it.action='skip';it.why='مكرر داخل الملف (سطر '+(dup?seen[dup[0]].get(dup[1]):nd.i)+')'}}
  if(rec.code&&!seen.code.has(rec.code))seen.code.set(rec.code,it.i);if(rec.phone&&!seen.phone.has(rec.phone))seen.phone.set(rec.phone,it.i);
  const k=nn(rec.name);if(!seen.name.has(k))seen.name.set(k,[]);seen.name.get(k).push(it);items.push(it)});return items}
function sectorFor(lat,lng,c,mid){if(dist([lat,lng],c)<mid*1000)return'وسط';const dx=(lng-c[1])*Math.cos(c[0]*rad),dy=lat-c[0];return Math.abs(dy)>=Math.abs(dx)?(dy>0?'شمال':'جنوب'):(dx>0?'شرق':'غرب')}
const P2=c=>[c.lat,c.lng];
/* الأقرب إلى نقطة: عناصر ضمن نصف قطر (متر) مرتبة بالمسافة. ll(x) يعيد [lat,lng]؛ ما ليس إحداثيين منتهيين يُتجاهل */
/* مضلع جغرافي (نقاط [lat,lng]): تُحسب الأضلاع مستقيمة في إسقاط Web Mercator (نفس ما يرسمه Leaflet على الشاشة) فيطابق التحديد ما يراه المستخدم. الحدود شاملة (نقطة على الضلع أو الرأس = داخل). */
const _mq=q=>[Math.log(Math.tan(Math.PI/4+q[0]*Math.PI/360))*180/Math.PI,q[1]];
const PEPS=1e-12;
function _cr(a,b,c){return(b[1]-a[1])*(c[0]-a[0])-(b[0]-a[0])*(c[1]-a[1])}
function _onSeg(a,b,p){return Math.abs(_cr(a,b,p))<=PEPS&&p[0]>=Math.min(a[0],b[0])-1e-9&&p[0]<=Math.max(a[0],b[0])+1e-9&&p[1]>=Math.min(a[1],b[1])-1e-9&&p[1]<=Math.max(a[1],b[1])+1e-9}
function inPoly(p,pts){if(!Array.isArray(pts)||pts.length<3||!p||!Number.isFinite(p[0])||!Number.isFinite(p[1])||Math.abs(p[0])>85||pts.some(q=>!Array.isArray(q)||!Number.isFinite(q[0])||Math.abs(q[0])>85))return false;
 p=_mq(p);pts=pts.map(_mq);let inside=false;for(let i=0,j=pts.length-1;i<pts.length;j=i++){const a=pts[i],b=pts[j];if(_onSeg(a,b,p))return true;
  if((a[0]>p[0])!==(b[0]>p[0])&&p[1]<(b[1]-a[1])*(p[0]-a[0])/(b[0]-a[0])+a[1])inside=!inside}return inside}
/* يعيد null إن صلح المضلع، وإلا رمز المشكلة: few (أقل من 3 نقاط) | bad (إحداثيات غير صالحة) | flat (بلا مساحة) | cross (أضلاع متقاطعة) */
function polyIssue(pts){if(!Array.isArray(pts)||pts.length<3)return'few';
 if(pts.some(q=>!Array.isArray(q)||!Number.isFinite(q[0])||!Number.isFinite(q[1])||Math.abs(q[0])>85||Math.abs(q[1])>180))return'bad';
 pts=pts.map(_mq);
 const n=pts.length,sgn=v=>Math.abs(v)<=PEPS?0:v>0?1:-1;
 for(let i=0;i<n;i++)for(let j=i+1;j<n;j++){if(j===i+1||(i===0&&j===n-1))continue;const a=pts[i],b=pts[(i+1)%n],c=pts[j],d=pts[(j+1)%n];
  const o1=sgn(_cr(a,b,c)),o2=sgn(_cr(a,b,d)),o3=sgn(_cr(c,d,a)),o4=sgn(_cr(c,d,b));
  if(o1!==o2&&o3!==o4)return'cross';if((o1===0&&_onSeg(a,b,c))||(o2===0&&_onSeg(a,b,d))||(o3===0&&_onSeg(c,d,a))||(o4===0&&_onSeg(c,d,b)))return'cross'}
 let A=0;for(let i=0,j=n-1;i<n;j=i++)A+=(pts[j][1]*pts[i][0])-(pts[i][1]*pts[j][0]);if(Math.abs(A/2)<1e-12)return'flat';
 return null}
function nearby(items,pt,radiusM,ll){ll=ll||(x=>[x.lat,x.lng]);const out=[];for(const x of items){const p=ll(x);if(!p||!Number.isFinite(p[0])||!Number.isFinite(p[1]))continue;const d=dist(pt,p);if(Number.isFinite(d)&&d<=radiusM)out.push({x,d})}return out.sort((a,b)=>a.d-b.d)}
/* موقع صالح للعمليات الجغرافية: رقمان منتهيان ضمن النطاق وليس (0,0). العميل بلا موقع/غير صالح يبقى في كل وظائف العملاء العامة ويُستبعد من الحسابات الجغرافية فقط */
const geoOk=c=>{const a=c.lat==null||c.lat===''?NaN:Number(c.lat),b=c.lng==null||c.lng===''?NaN:Number(c.lng);return Number.isFinite(a)&&Number.isFinite(b)&&Math.abs(a)<=90&&Math.abs(b)<=180&&!(a===0&&b===0)};
function order(list,start){const rest=[...list];if(!rest.length)return[];const cen=[rest.reduce((s,p)=>s+p.lat,0)/rest.length,rest.reduce((s,p)=>s+p.lng,0)/rest.length],
 cur=start?rest.reduce((b,p)=>dist(P2(p),start)<dist(P2(b),start)?p:b):rest.reduce((b,p)=>dist(P2(p),cen)>dist(P2(b),cen)?p:b),out=[cur];rest.splice(rest.indexOf(cur),1);
 let c=cur;while(rest.length){let bi=0;rest.forEach((p,i)=>{if(dist(P2(p),P2(c))<dist(P2(rest[bi]),P2(c)))bi=i});c=rest.splice(bi,1)[0];out.push(c)}return out}
const pathKm=l=>l.slice(1).reduce((s,p,i)=>s+dist(P2(l[i]),P2(p)),0)/1000;
/* 4.1: تحسين ترتيب مسار اليوم (أقرب جار ثم 2-opt/Or-opt) + تقدير المسافة والزمن. دوال نقية لا تلمس البيانات؛ التطبيق يقرّر متى يحفظ.
   قواعد: العناصر المنفّذة (isDone) تبقى في مواضعها المطلقة؛ نقطة البداية إما o.start (GPS، غير مخزّنة) أو أول عنصر بالقائمة؛ آخر عنصر قابل للنقل بموقع يبقى آخراً (fixEnd)؛ العناصر بلا موقع تنتقل لآخر المواضع الحرة ولا تدخل في المسافة. */
/* 4.3: هدف نقل ▲▼ اليدوي. fx={fixed(x)=منفّذ/غير ظاهر: موضعه مطلق، loc(x)=بموقع}. يرجع {j} أو {err}: يقفز فوق الثابتة، ولا يعبر حدّ «بموقع/بلا موقع». */
function planMoveTarget(items,i,dir,fx){const x=items[i];if(!x)return{err:'العميل ليس في الخطة'};if(fx.fixed(x))return{err:'زيارة منفّذة: موضعها ثابت'};
 let j=i+dir;while(j>=0&&j<items.length&&fx.fixed(items[j]))j+=dir;
 if(j<0||j>=items.length)return{err:'لا حركة ممكنة في هذا الاتجاه'};
 if(fx.loc(x)!==fx.loc(items[j]))return{err:fx.loc(x)?'العملاء بلا موقع يبقون في نهاية الخطة':'العميل بلا موقع يبقى في نهاية الخطة'};
 return{j}}
const ROADF=1.3,PLANDEF={driveKmh:40,visitMin:20};
const _geo=x=>geoOk(x)?[+x.lat,+x.lng]:null;
/* 4.5: دالة المشي الموحّدة: مصدر وحيد لطول المسار وللأضلاع (routeLenM وrouteLegs وrouteStats وoptimizeRoute كلها تمر بها فيتطابق المجموع حسابياً قبل أي تقريب).
   closed=true يضيف ضلع العودة من آخر محطة ذات موقع صالح في الترتيب الفعلي (منفّذة كانت أو لا) إلى نقطة الانطلاق (start أو أول محطة ذات موقع). legs اختياري يجمع الأضلاع. */
const llOk=p=>Array.isArray(p)&&p.length===2&&p[0]!==null&&p[1]!==null&&p[0]!==''&&p[1]!==''&&Number.isFinite(Number(p[0]))&&Number.isFinite(Number(p[1]))&&Math.abs(Number(p[0]))<=90&&Math.abs(Number(p[1]))<=180&&!(Number(p[0])===0&&Number(p[1])===0);
function _walk(items,start,geo,closed,legs){let s=0,p=start||null,first=null,lastQ=null,lastI=-1;
 for(let i=0;i<items.length;i++){const x=items[i],q=x&&geo(x);if(!q)continue;if(!first)first=q;if(p){const d=dist(p,q);s+=d;if(legs)legs.push({i,prev:lastI,kind:lastI<0?'start':'leg',m:d})}p=q;lastQ=q;lastI=i}
 if(closed&&lastQ){const a=start||first;if(a){const d=dist(lastQ,a);s+=d;if(legs)legs.push({i:-1,prev:lastI,kind:'return',m:d})}}
 return s}
function routeLenM(items,start,geo,closed){return _walk(items,start||null,geo||_geo,!!closed,null)}
/* أضلاع المسار بالمتر دون تقريب: {legs:[{i,prev,kind:'start'|'leg'|'return',m,km}],totalM,returnM,factor}. km = m/1000×معامل الطريق. */
function routeLegs(items,o){o=o||{};const f=o.factor||ROADF,legs=[],totalM=_walk(items,o.start||null,o.geo||_geo,!!o.closed,legs);let returnM=0;legs.forEach(l=>{l.km=l.m/1000*f;if(l.kind==='return')returnM=l.m});return{legs,totalM,returnM,factor:f}}
/* 4.5: صلاحية نقطة الانطلاق وفق المصدر المختار فعلاً: gps يلزمه موقع صالح؛ first يلزمه أول عميل غير منفّذ وله موقع صالح. لا بديل عن المصدر المختار. */
/* 4.5-fix: حداثة موقع GPS للمسار المغلق. fix={ll:[lat,lng],t:وقت الحصول على الموقع فعلاً (position.timestamp) بالميلي ثانية}. بلا طابع زمني رقمي موثوق = غير حديث. الحد 5 دقائق. */
const GPSMAX=300000;
function gpsFresh(fix,now,max){max=max||GPSMAX;now=now==null?Date.now():now;
 if(!fix||!llOk(fix.ll))return{ok:false,err:'لا يوجد موقع GPS صالح محدد في هذه الجلسة'};
 const t=fix.t;if(typeof t!=='number'||!Number.isFinite(t)||t<=0)return{ok:false,err:'موقع GPS بلا طابع زمني موثوق'};
 const age=now-t;if(age<-60000)return{ok:false,err:'الطابع الزمني لموقع GPS غير موثوق (في المستقبل)'};
 if(age>max)return{ok:false,err:'موقع GPS أقدم من '+Math.round(max/60000)+' دقائق',age};
 return{ok:true,age:Math.max(0,age)}}
/* الأحدث زمنياً بين المواقع ذات الطابع الموثوق، بشرط أن يكون حديثاً؛ وإلا {fix:null,err}. لا يُلجأ إلى موقع أقدم منه. */
function bestGps(fixes,now,max){now=now==null?Date.now():now;const L=(fixes||[]).filter(f=>f&&llOk(f.ll)),T=L.filter(f=>typeof f.t==='number'&&Number.isFinite(f.t)&&f.t>0&&now-f.t>=-60000);
 if(!T.length)return{fix:null,err:L.length?'موقع GPS بلا طابع زمني موثوق':'لا يوجد موقع GPS صالح محدد في هذه الجلسة'};
 const b=T.reduce((a,c)=>c.t>a.t?c:a),g=gpsFresh(b,now,max);return g.ok?{fix:b}:{fix:null,err:g.err}}
function routeStartCheck(items,o){o=o||{};const geo=o.geo||_geo,done=o.isDone||(()=>false),src=o.source==='first'?'first':'gps';
 if(src==='gps'){if(!llOk(o.gps))return{ok:false,source:src,err:'موقعك الحالي (GPS) غير محدد أو غير صالح في هذه الجلسة'};
  if(o.requireFresh){const g=gpsFresh({ll:o.gps,t:o.gpsT},o.now,o.maxAge);if(!g.ok)return{ok:false,source:src,err:g.err}}
  return{ok:true,source:src,start:[Number(o.gps[0]),Number(o.gps[1])]}}
 const f=items&&items[0];if(!f)return{ok:false,source:src,err:'لا توجد محطات في الخطة'};
 if(done(f))return{ok:false,source:src,err:'أول عميل في الخطة منفّذ: لا يصلح نقطة انطلاق'};
 const q=geo(f);if(!q||!llOk(q))return{ok:false,source:src,err:'أول عميل في الخطة بلا موقع صالح: لا يصلح نقطة انطلاق'};
 return{ok:true,source:src,start:null}}
/* 4.5: o.end = 'last' (الافتراضي = سلوك 4.4 حرفياً) | 'customer' (+o.endId: يُثبَّت في آخر موضع حر لذوي المواقع) | 'return' (مسار مغلق: ضلع العودة داخل دالة الهدف، بلا تثبيت لآخر عميل).
   يرجع {err} دون أي ترتيب عند خيار غير صالح. في وضع customer لا يوجد رجوع للترتيب الأصلي (القيد من المستخدم)، وقد يزيد الطول: saved سالب. */
function optimizeRoute(items,o){o=o||{};const n=items.length,geo=o.geo||_geo,done=o.isDone||(()=>false),start=o.start||null,mode=o.end==='customer'||o.end==='return'?o.end:'last',closed=mode==='return',fixEnd=mode==='last'&&o.fixEnd===true;   /* إصلاح المسار: النهاية حرة افتراضياً؛ تثبيت آخر محطة لا يكون إلا بطلب صريح fixEnd:true (كان الافتراضي يثبّت آخر محطة في ترتيب الخطة المشتق من الأولوية) */
 if(closed){const c=routeStartCheck(items,{source:start?'gps':'first',gps:start,gpsT:o.startT,now:o.now,requireFresh:!!start,geo,isDone:done});if(!c.ok)return{err:c.err}}   /* 4.5-fix: انطلاق GPS للمغلق يلزمه طابع زمني موثوق وعمر ≤5 دقائق (startT = وقت الحصول على الموقع، now = وقت الحساب) */
 let ek=-1;if(mode==='customer'){const idOf=o.idOf||(x=>x&&x.customerId);ek=o.endId==null?-1:items.findIndex(x=>idOf(x)===o.endId);
  if(ek<0)return{err:'العميل المحدد ليس في الخطة'};if(done(items[ek]))return{err:'زيارة منفّذة: موضعها ثابت ولا تصلح نقطة نهاية'};if(!geo(items[ek]))return{err:'بلا موقع: لا يمكن أن يكون نقطة نهاية'}}
 const before=routeLenM(items,start,geo,closed);
 const res=new Array(n).fill(null),mov=[],nl=[];items.forEach((x,i)=>{if(done(x))res[i]=x;else if(geo(x))mov.push({x,i});else nl.push(x)});
 const free=[];for(let i=0;i<n;i++)if(res[i]===null)free.push(i);
 nl.forEach((x,k)=>{res[free[free.length-nl.length+k]]=x});
 const slots=free.slice(0,mov.length);let pf=null,pe=null;
 if(!start&&mov.length&&mov[0].i===0)pf=mov[0];                       /* أول عميل = نقطة البداية */
 if(fixEnd&&mov.length>=2){const l=mov[mov.length-1];if(l!==pf)pe=l}        /* النهاية ثابتة */
 if(mode==='customer'){pe=mov.find(m=>m.i===ek);if(!pe)return{err:'العميل المحدد ليس في الخطة'};if(pe===pf)return{err:'العميل المحدد هو نقطة الانطلاق (أول عميل): استعمل خيار «العودة إلى نقطة الانطلاق»'}}
 const M=mov.filter(m=>m!==pf&&m!==pe),S=slots.filter((_,k)=>!(pf&&k===0)&&!(pe&&k===slots.length-1));
 if(pf)res[slots[0]]=pf.x;if(pe)res[slots[slots.length-1]]=pe.x;
 const cost=perm=>{perm.forEach((m,k)=>{res[S[k]]=m.x});return routeLenM(res,start,geo,closed)};
 /* إصلاح المسار: الأولوية تحدد من يُزار لا ترتيبه. الترتيب الابتدائي هنا جغرافي بحت ومستقل عن ترتيب الخطة الحالي: المحطات تُرتَّب قانونياً (خط العرض/الطول ثم المعرّف) ثم تُبنى عدة جولات ابتدائية (أقرب جار من نقطة الانطلاق أو من أطراف المجموعة، أقرب جار عكسي، الإدراج الأرخص، المسح الزاوي بالاتجاهين)، ويُحسَّن كلٌّ منها بـ2-opt وOr-opt نفسيهما ويُختار الأقصر. ترتيب الخطة لا يدخل إلا حارساً أخيراً: إن لم يتحسن عليه المسار يبقى كما هو (سطر kept أدناه). */
 const idOf2=o.idOf||(x=>x&&x.customerId),P=m=>geo(m.x),dm=(a,b)=>dist(P(a),P(b)),dp=(q,m)=>dist(q,P(m));
 const Mc=M.slice().sort((a,b)=>{const p=P(a),q=P(b);return p[0]-q[0]||p[1]-q[1]||String(idOf2(a.x)).localeCompare(String(idOf2(b.x)))});
 const f0=n&&geo(items[0]),anchor=start||(f0&&(pf||done(items[0]))?f0:null);
 const cen=Mc.length?[Mc.reduce((a,m)=>a+P(m)[0],0)/Mc.length,Mc.reduce((a,m)=>a+P(m)[1],0)/Mc.length]:null,ref=anchor||cen;
 const farFrom=(q,L)=>{let b=null;L.forEach(m=>{if(!b||dp(q,m)>dp(q,b)+1e-9)b=m});return b};
 const nnFrom=(cur,rest)=>{rest=rest.slice();const out=[];while(rest.length){let b=0;rest.forEach((m,i)=>{if(dp(cur,m)<dp(cur,rest[b])-1e-9)b=i});const m=rest.splice(b,1)[0];out.push(m);cur=P(m)}return out};
 const pl=perm=>routeLenM([].concat(pf?[pf.x]:[],perm.map(m=>m.x),pe?[pe.x]:[]),start,geo,closed);
 const cheapest=seed=>{let path=[seed],rest=Mc.filter(m=>m!==seed);while(rest.length){let bm=-1,bk=0,bc=Infinity;rest.forEach((m,i)=>{for(let k=0;k<=path.length;k++){const c=pl(path.slice(0,k).concat(m,path.slice(k)));if(c<bc-1e-9){bc=c;bm=i;bk=k}}});const m=rest.splice(bm,1)[0];path=path.slice(0,bk).concat(m,path.slice(bk))}return path};
 const sweep=()=>{if(!ref)return[];const ang=m=>Math.atan2(P(m)[0]-ref[0],P(m)[1]-ref[1]),L=Mc.slice().sort((a,b)=>ang(a)-ang(b)||dp(ref,a)-dp(ref,b));let gi=0,gm=-1;L.forEach((m,i)=>{const nx=L[(i+1)%L.length];let g=ang(nx)-ang(m);if(i===L.length-1)g+=2*Math.PI;if(g>gm+1e-12){gm=g;gi=(i+1)%L.length}});return L.slice(gi).concat(L.slice(0,gi))};
 const starts=[];
 if(Mc.length>1){
  if(anchor){starts.push(nnFrom(anchor,Mc));const fa=farFrom(anchor,Mc);starts.push([fa].concat(nnFrom(P(fa),Mc.filter(m=>m!==fa))).reverse());starts.push(cheapest(fa))}
  else{const ex=[farFrom(cen,Mc)],ks=[m=>P(m)[0],m=>-P(m)[0],m=>P(m)[1],m=>-P(m)[1]];ks.forEach(f=>{const b=Mc.reduce((a,m)=>f(m)<f(a)-1e-12?m:a,Mc[0]);if(!ex.includes(b))ex.push(b)});ex.forEach(e=>starts.push([e].concat(nnFrom(P(e),Mc.filter(m=>m!==e)))));starts.push(cheapest(ex[0]))}
  const sw=sweep();starts.push(sw);starts.push(sw.slice().reverse())}
 else starts.push(Mc.slice());
 const improve=perm=>{let best=cost(perm),m=perm.length;for(let pass=0;pass<60;pass++){let any=false;
   for(let i=0;i<m-1;i++)for(let j=i+1;j<m;j++){const t=perm.slice(0,i).concat(perm.slice(i,j+1).reverse(),perm.slice(j+1)),c=cost(t);if(c<best-1e-6){perm=t;best=c;any=true}}
   for(let L=1;L<=3;L++)for(let i=0;i+L<=m;i++){const seg=perm.slice(i,i+L),rest=perm.slice(0,i).concat(perm.slice(i+L));for(let k=0;k<=rest.length;k++){if(k===i)continue;const t=rest.slice(0,k).concat(seg,rest.slice(k)),c=cost(t);if(c<best-1e-6){perm=t;best=c;any=true;break}}}
   if(!any)break}return{perm,c:best}};
 let cand=starts.filter((sp,i)=>starts.findIndex(t=>t.length===sp.length&&t.every((m,k)=>m===sp[k]))===i);
 if(cand.length>(Mc.length>60?1:3)&&Mc.length>30)cand=cand.map((sp,i)=>({sp,i,c:cost(sp)})).sort((a,b)=>a.c-b.c||a.i-b.i).slice(0,Mc.length>60?1:3).sort((a,b)=>a.i-b.i).map(x=>x.sp);   /* خطط كبيرة (>30 محطة): يُحسَّن أفضل 3 جولات ابتدائية فقط (وأفضل واحدة فوق 60 محطة) حفاظاً على زمن الاستجابة على الهاتف */
 let w=null;cand.forEach(sp=>{const r=improve(sp);if(!w||r.c<w.c-1e-6)w=r});
 cost(w.perm);const after=routeLenM(res,start,geo,closed),st=start?'gps':(pf?'first':'none');
 if(mode!=='customer'&&after>before+1e-6)return Object.assign({order:items.slice(),before,after:before,saved:0,changed:false,start:st,kept:true},closed?{end:mode}:{});   /* لا تحسّن قابل للتمثيل (مثلاً بلا موقع في الوسط بين منفّذة): يبقى الترتيب كما هو */
 const out={order:res.slice(),before,after,saved:before-after,changed:!items.every((x,i)=>x===res[i]),start:st};
 if(mode!=='last')out.end=mode;
 if(mode==='customer'){const ls=slots[slots.length-1];for(let i=ls+1;i<n;i++)if(done(items[i])){out.endNotLast=true;out.doneAfterIdx=i;break}}   /* زيارة منفّذة بعد آخر موضع حر لذوي المواقع: العميل المحدد ليس آخر محطة فعلية */
 return out}
function routeStats(items,o){o=o||{};const geo=o.geo||_geo,kmh=Number(o.driveKmh)>0?Number(o.driveKmh):PLANDEF.driveKmh,vm=Number(o.visitMin)>=0&&o.visitMin!==''&&o.visitMin!=null?Number(o.visitMin):PLANDEF.visitMin,f=o.factor||ROADF;
 const nLoc=items.filter(x=>geo(x)).length,straight=routeLenM(items,o.start||null,geo,!!o.closed)/1000,km=straight*f,drive=km/kmh*60,visits=items.length*vm;
 return{n:items.length,nLoc,nNoLoc:items.length-nLoc,straightKm:straight,estKm:km,driveMin:drive,visitsMin:visits,totalMin:drive+visits,kmh,visitMin:vm,factor:f}}
function cluster(pts,per,start){const n=pts.length;if(!n)return[];const k=Math.ceil(n/per),P=pts.map(P2),cen=[P.reduce((s,p)=>s+p[0],0)/n,P.reduce((s,p)=>s+p[1],0)/n];
 let far=0;P.forEach((p,i)=>{if(dist(p,cen)>dist(P[far],cen))far=i});const seeds=[P[far]];
 while(seeds.length<k){let bi=0,bd=-1;P.forEach((p,i)=>{const d=Math.min(...seeds.map(s=>dist(p,s)));if(d>bd){bd=d;bi=i}});seeds.push(P[bi])}
 let cs=seeds,g;for(let it=0;it<12;it++){const pr=[];P.forEach((p,i)=>cs.forEach((c,j)=>pr.push([dist(p,c),i,j])));pr.sort((a,b)=>a[0]-b[0]);
  g=cs.map(()=>[]);const done=new Array(n).fill(false);for(const[,i,j]of pr)if(!done[i]&&g[j].length<per){g[j].push(i);done[i]=true}
  cs=g.map((m,j)=>m.length?[m.reduce((s,i)=>s+P[i][0],0)/m.length,m.reduce((s,i)=>s+P[i][1],0)/m.length]:cs[j])}
 return g.map((m,j)=>({m,a:Math.atan2(cs[j][0]-cen[0],cs[j][1]-cen[1])})).filter(x=>x.m.length).sort((x,y)=>x.a-y.a).map(x=>order(x.m.map(i=>pts[i]),start))}
function routeUrls(list){const out=[];for(let i=0;i<list.length;i+=10){const g=list.slice(i,i+10).map(c=>c.lat+','+c.lng),w=g.slice(0,-1);
 out.push('https://www.google.com/maps/dir/?api=1&travelmode=driving'+(i?'&origin='+list[i-1].lat+','+list[i-1].lng:'')+'&destination='+g[g.length-1]+(w.length?'&waypoints='+w.join('%7C'):''))}return out}
const gmUrl=c=>`https://www.google.com/maps/search/?api=1&query=${c.lat},${c.lng}`;
const OUT0=[{name:'تمت الزيارة',done:1},{name:'طلبية جديدة',done:1,sale:1},{name:'يحتاج إلى متابعة',done:1,follow:1},{name:'العميل مغلق'},{name:'العميل غير موجود'},{name:'رفض الطلب',done:1},{name:'تأجيل الزيارة',post:1}];
const ymd=d=>{d=d instanceof Date?d:new Date(d);return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0')};
const addDays=(s,n)=>{const d=new Date(s+'T12:00:00');d.setDate(d.getDate()+n);return ymd(d)};
const dbt=(a,b)=>Math.round((new Date(b+'T12:00:00')-new Date(a+'T12:00:00'))/864e5);
const okDate=s=>/^\d{4}-\d{2}-\d{2}$/.test(s||'')&&!isNaN(new Date(s+'T12:00:00'));
function vmap(visits){const m=new Map();for(const v of visits){if(v.cancelled||v.deletedAt)continue;if(!m.has(v.customerId))m.set(v.customerId,[]);m.get(v.customerId).push(v)}m.forEach(l=>l.sort((x,y)=>y.at.localeCompare(x.at)));return m}
const cadDays=(c,cad)=>c.freq>0?c.freq:((cad&&cad[c.class])||{days:28}).days;
function dueInfo(c,vs,cad,today){vs=vs||[];const days=cadDays(c,cad),done=vs.find(v=>v.done),last=vs[0];let due,kind;
 if(last&&last.nextDate){due=last.nextDate;kind='scheduled'}else if(done){due=addDays(done.date,days);kind='cycle'}else if(last){due=last.date;kind='retry'}else{due=today;kind='never'}
 return{due,kind,days,today,late:Math.max(0,dbt(due,today)),lastDone:done?done.date:null,sinceDone:done?dbt(done.date,today):null}}
const ordInfo=(l,today)=>{if(!l||!l.length)return null;const last=l.map(o=>o.date||ymd(o.createdAt)).sort().pop();return{last,count:l.length,days:dbt(last,today)}};
const DEFW={late:40,never:25,cls:1,sales:15,orderAge:15,outcomes:10,follow:40,near:3};
const ordVal=(l,date)=>(l||[]).reduce((s,o)=>{const d=o.date||ymd(o.createdAt);return d<=date&&d>=addDays(date,-180)?s+(+o.total||0):s},0);
function scoreOf(c,inf,vs,cad,oi,task,W,val,maxVal){W=W||DEFW;const R=[],cl=(cad&&cad[c.class])||{w:10};let s=cl.w*W.cls;if(c.class)R.push('تصنيف '+c.class);
 if(inf.kind==='never'){s+=W.never;R.push('لم تُزَر بعد')}
 else if(inf.late>0){s+=Math.min(1.5,inf.late/Math.max(1,inf.days))*W.late+W.late*.3;R.push('متأخر '+inf.late+' يوماً عن '+(inf.kind==='scheduled'?'موعد محدد':'دورية '+inf.days+' يوماً'))}
 else{s+=W.late*.3;R.push('موعده اليوم')}
 if(task){s+=W.follow;R.push('متابعة مستحقة')}
 const rc=vs.filter(v=>v.done).slice(0,5);if(rc.length){const n=rc.filter(v=>v.sale).length;s+=n/rc.length*W.outcomes;R.push('بيع في '+n+' من آخر '+rc.length+' زيارات')}
 if(inf.kind==='retry'){s+=W.outcomes*.5;R.push('زيارة سابقة لم تكتمل (مغلق/غير موجود)')}
 if(oi){s+=Math.min(1,oi.days/inf.days)*W.orderAge;R.push('آخر طلبية قبل '+oi.days+' يوماً')}
 if(val>0&&maxVal>0){s+=W.sales*val/maxVal;R.push('مشتريات 180 يوماً: '+Math.round(val))}
 if(inf.sinceDone!=null)R.push('آخر زيارة قبل '+inf.sinceDone+' يوماً');return{s,reason:R.join(' · ')}}
function candidates(ctx,date,taken){const out=[],tk=new Map(),W=ctx.W||DEFW;ctx.tasks.filter(t=>t.status==='open'&&t.due<=date).forEach(t=>tk.set(t.customerId,t));
 const vals=new Map();let mx=0;ctx.om.forEach((l,id)=>{const v=ordVal(l,date);vals.set(id,v);if(v>mx)mx=v});
 for(const c of ctx.custs){if(taken.has(c.id))continue;if(c.status==='متوقف'&&!ctx.inclStop&&!tk.has(c.id))continue;const vs=ctx.vm.get(c.id)||[];if(vs.some(v=>v.date===date&&v.done))continue;
  const inf=dueInfo(c,vs,ctx.cad,date);if(inf.due>date&&!tk.has(c.id))continue;const{s,reason}=scoreOf(c,inf,vs,ctx.cad,ordInfo(ctx.om.get(c.id),date),tk.get(c.id),W,vals.get(c.id),mx);
  out.push({c,score:s,reason,src:tk.has(c.id)?'followup':'auto'})}return out.sort((a,b)=>b.score-a.score)}
function pickDay(cands,cap,k){k=k??3;const pool=cands.slice(0,cap*4),first=pool.find(x=>geoOk(x.c));if(!first)return pool.slice(0,cap);const sel=[first],rest=pool.filter(x=>x!==first);
 while(sel.length<cap&&rest.length){const L=sel.filter(x=>geoOk(x.c)),cen=[L.reduce((s,x)=>s+x.c.lat,0)/L.length,L.reduce((s,x)=>s+x.c.lng,0)/L.length];let bi=0,bv=-1e9;
  rest.forEach((x,i)=>{const km=geoOk(x.c)?dist([x.c.lat,x.c.lng],cen)/1000:15,v=x.score-k*km;if(v>bv){bv=v;bi=i}});sel.push(rest.splice(bi,1)[0])}return sel}
function buildDay(ctx,date,cap,taken,start){const sel=pickDay(candidates(ctx,date,taken),cap,(ctx.W||DEFW).near),loc=sel.filter(x=>geoOk(x.c)),no=sel.filter(x=>!geoOk(x.c));
 const cen=loc.length?[loc.reduce((s,x)=>s+x.c.lat,0)/loc.length,loc.reduce((s,x)=>s+x.c.lng,0)/loc.length]:null;
 return[...order(loc.map(x=>({...x.c,_x:x})),start).map(p=>p._x),...no].map(x=>({customerId:x.c.id,source:x.src,reason:x.reason+(cen&&geoOk(x.c)?' · يبعد '+(dist([x.c.lat,x.c.lng],cen)/1000).toFixed(1)+' كم عن مركز مسار اليوم':(!geoOk(x.c)?' · بلا موقع':''))}))}
function dayStats(items,vm,date){let processed=0,done=0,sold=0,nb=0;for(const it of items){const v=(vm.get(it.customerId)||[]).find(v=>v.date===date);if(!v)continue;processed++;if(v.done){done++;v.sale?sold++:nb++}}
 const planned=items.length;return{planned,processed,done,sold,notBought:nb,remaining:planned-processed,pct:planned?Math.round(processed/planned*100):null}}
function avgDaily(visits,today){const from=addDays(today,-14),by={};visits.filter(v=>!v.cancelled&&v.done&&v.date>=from&&v.date<=today).forEach(v=>by[v.date]=(by[v.date]||0)+1);const k=Object.keys(by);return k.length?k.reduce((s,d)=>s+by[d],0)/k.length:null}

/* ---------- المرحلة 4: الطلبيات (منطق صرف) ---------- */
const STAGES=[{k:'registered',n:'سُجّلت في الرياض'},{k:'sent',n:'أُرسلت إلى مستودع جدة'},{k:'wh_confirmed',n:'استلام المستودع مؤكد'},{k:'preparing',n:'قيد التجهيز'},{k:'ready',n:'جاهزة للشحن'},{k:'shipped',n:'شُحنت من جدة'},{k:'arrived',n:'وصلت الرياض'},{k:'out',n:'خرجت للتسليم'},{k:'delivered',n:'سُلّمت للعميل'}];
const ACT=['','إرسال الطلبية إلى مستودع جدة','استلام المستودع للطلبية','بدء تجهيز الطلبية','جاهزية الطلبية للشحن','شحن الطلبية من جدة إلى الرياض','وصول الشحنة إلى الرياض','خروج الطلبية للتسليم','تسليم الطلبية للعميل'];
const TERMINAL=['delivered','cancelled','returned'],DEFOT={send:1,confirm:1,prep:3,transit:3,deliver:1};
const stIdx=k=>STAGES.findIndex(s=>s.k===k),stName=k=>({cancelled:'ملغاة',returned:'مرتجعة'}[k]||(STAGES[stIdx(k)]||{}).n||k||'—');
const round2=x=>Math.round(x*100)/100;
function calcTotals(items,discount){let sub=0,ld=0;for(const i of items){sub+=i.qty*i.price;ld+=i.discount||0}const od=Number(discount)||0;return{sub:round2(sub),lineDisc:round2(ld),discount:od,total:round2(sub-ld-od)}}
function checkItems(items,discount){if(!Array.isArray(items)||!items.length)return'أضف بنداً واحداً على الأقل';
 for(const i of items){if(!String(i.name||'').trim())return'اسم المنتج مطلوب في كل بند';if(!(i.qty>0))return'الكمية يجب أن تكون أكبر من صفر';if(!(i.price>=0))return'سعر الوحدة غير صالح';if(!((i.discount||0)>=0)||(i.discount||0)>i.qty*i.price)return'خصم البند غير صالح'}
 if(!((Number(discount)||0)>=0))return'الخصم غير صالح';if(calcTotals(items,discount).total<0)return'الخصم أكبر من إجمالي الطلبية';return null}
/* 4.11: الطلبية سجل واحد بخمسة حقول من نظام الشركة (بلا بنود). orderNo نص (تُحفظ الأصفار)، total يدخله المستخدم ولا يُحسب. الطلبيات القديمة (items[]) تبقى كما هي. */
const ordNo=o=>o&&o.orderNo?String(o.orderNo):(o?o.no:'');
const _dg=s=>String(s??'').replace(/[٠-٩]/g,c=>c.charCodeAt(0)-1632).replace(/[۰-۹]/g,c=>c.charCodeAt(0)-1776).replace(/[٫,]/g,'.').trim();
function checkSimple(p){const orderNo=String(p.orderNo??'').trim();if(!orderNo)return{err:'رقم الطلبية مطلوب'};
 const ic=_dg(p.itemsCount),q=_dg(p.qtyTotal),t=_dg(p.total),dt=String(p.discountText??'').trim();
 if(ic===''||!(Number(ic)>=1)||!Number.isInteger(Number(ic)))return{err:'عدد الأصناف يجب أن يكون عدداً صحيحاً أكبر من صفر'};
 if(q===''||!(Number(q)>0))return{err:'الكمية يجب أن تكون أكبر من صفر'};
 if(t===''||!(Number(t)>=0))return{err:'السعر الإجمالي مطلوب ويجب أن يكون رقماً غير سالب'};
 if(dt.length>200)return{err:'نص الخصم طويل (الحد 200 حرفاً)'};
 return{ok:{orderNo,itemsCount:Number(ic),qtyTotal:Number(q),total:Number(t),discountText:dt}}}
const normItems=items=>(items||[]).map(i=>({name:String(i.name||'').trim(),qty:Number(i.qty),price:Number(i.price),discount:Number(i.discount)||0}));
function orderAlerts(o,today,th){th={...DEFOT,...th};const out=[];if(TERMINAL.includes(o.status))return out;
 const last=k=>{const e=[...(o.timeline||[])].reverse().find(e=>e.to===k&&(e.kind==='stage'||e.kind==='rollback'));return e?ymd(e.at):null},age=k=>{const d=last(k);return d?dbt(d,today):0},i=stIdx(o.status),A=(key,text)=>out.push({key,text});
 if(o.status==='registered'&&age('registered')>th.send)A('notsent','لم تُرسل إلى مستودع جدة منذ '+age('registered')+' يوم');
 if(o.status==='sent'&&age('sent')>th.confirm)A('unconfirmed','لم يؤكد المستودع الاستلام منذ '+age('sent')+' يوم');
 if(i>=2&&i<=4&&age('wh_confirmed')>th.prep)A('prep_late','متأخرة في التجهيز: '+age('wh_confirmed')+' يوم منذ تأكيد المستودع');
 if(o.status==='shipped'){if(o.expectedArrival){if(today>o.expectedArrival)A('ship_late','تجاوزت موعد وصول الشحنة المتوقع ('+o.expectedArrival+')')}else if(age('shipped')>th.transit)A('ship_late','شُحنت منذ '+age('shipped')+' يوم ولم تصل (لا موعد وصول مسجّل)')}
 if((o.status==='arrived'||o.status==='out')&&age('arrived')>th.deliver)A('undelivered','وصلت إلى الرياض ولم تُسلّم منذ '+age('arrived')+' يوم');
 if(o.expectedDate&&today>o.expectedDate)A('overdue','تجاوزت موعد التسليم المتوقع ('+o.expectedDate+')');
 if(o.stalled)A('stalled','متعثرة: '+(o.stalledReason||''));return out}

/* ===== الدفعة 4.6: المسارات المحفوظة (دوال نقية؛ التخزين في الإعدادات savedRoutes) ===== */
const SR_MAXSTOPS=120,SR_MAXROUTES=30,SR_NAME=60;
const srNorm=n=>String(n==null?'':n).trim().replace(/\s+/g,' ');
/* التحقق من الاسم: غير فارغ، ≤60، غير مكرر (دون حساس لحالة الأحرف اللاتينية) */
function srName(name,routes,exceptId){const n=srNorm(name);if(!n)return{err:'اكتب اسماً للمسار'};if(n.length>SR_NAME)return{err:'الاسم أطول من '+SR_NAME+' حرفاً'};
 if((routes||[]).some(r=>r&&r.id!==exceptId&&String(r.name).toLowerCase()===n.toLowerCase()))return{err:'يوجد مسار بهذا الاسم'};return{name:n}}
/* بناء مسار من بنود خطة بترتيبها الحالي. العميل غير الموجود (محذوف) يُتخطى؛ التكرار يُحسب مرة. لا يعدّل المدخلات. */
function srFromPlan(items,byId,name,routes,nowIso,id){const rs=Array.isArray(routes)?routes:[];if(rs.length>=SR_MAXROUTES)return{err:'بلغت الحد الأقصى ('+SR_MAXROUTES+' مساراً)؛ احذف مساراً أولاً'};
 const nm=srName(name,rs);if(nm.err)return nm;const seen=new Set(),ids=[];let skipped=0;
 for(const it of items||[]){if(!it||!byId.get(it.customerId)){skipped++;continue}if(seen.has(it.customerId))continue;seen.add(it.customerId);ids.push(it.customerId)}
 if(!ids.length)return{err:'لا عملاء صالحون في الخطة لحفظهم'};if(ids.length>SR_MAXSTOPS)return{err:'المسار أكبر من '+SR_MAXSTOPS+' عميلاً'};
 return{route:{id:id||'sr'+Date.parse(nowIso||new Date().toISOString())+Math.random().toString(36).slice(2,6),name:nm.name,ids,createdAt:nowIso||new Date().toISOString()},skipped}}
/* تطبيق مسار محفوظ على خطة تاريخ. o={items,byId,vm,date,today,inclStop,cap}. لا كتابة هنا؛ يُرجع النتيجة للمعاينة.
   - منفَّذ = عميل غير موجود أو له زيارة غير ملغاة في ذلك التاريخ (نفس تعريف planMove)؛ يبقى في موضعه المطلق.
   - حالة العميل (متوقف ما لم تُفعَّل inclStop) منفصلة عن حالة زيارته في التاريخ.
   - المتبقي غير المنفَّذ يُستبدل بعملاء المسار الصالحين بترتيبه المحفوظ؛ ما كان في الخطة وخرج يُعاد في dropped (لا حذف صامت). */
function routeApply(route,o){o=o||{};const items=o.items||[],byId=o.byId,vm=o.vm||new Map(),date=o.date;
 if(!route||!Array.isArray(route.ids))return{err:'مسار غير صالح'};
 if(o.today&&date<o.today)return{err:'لا يمكن تطبيق مسار على تاريخ ماضٍ'};
 const hasVisit=id=>(vm.get(id)||[]).some(v=>v.date===date),fixed=x=>!byId.get(x.customerId)||hasVisit(x.customerId);
 const inPlan=new Set(items.map(x=>x.customerId)),nm=id=>{const c=byId.get(id);return c?c.name:'—'};
 const valid=[],excluded=[],seen=new Set();
 for(const id of route.ids){if(seen.has(id))continue;seen.add(id);const c=byId.get(id);
  if(!c){excluded.push({id,name:'(عميل محذوف)',why:'deleted'});continue}
  if(hasVisit(id)){if(!inPlan.has(id))excluded.push({id,name:c.name,why:'visit'});continue}   /* منفَّذ داخل الخطة: يبقى في موضعه ولا يُعدّ استبعاداً */
  if(c.status==='متوقف'&&!o.inclStop){excluded.push({id,name:c.name,why:'stopped'});continue}
  valid.push(c)}
 const vset=new Set(valid.map(c=>c.id)),stoppedIds=new Set(excluded.filter(e=>e.why==='stopped').map(e=>e.id));
 const dropped=items.filter(x=>!fixed(x)&&!vset.has(x.customerId)).map(x=>({id:x.customerId,name:nm(x.customerId),why:stoppedIds.has(x.customerId)?'stopped':'notInRoute'}));
 if(!valid.length)return{err:'لا عميل صالحاً في هذا المسار لهذا التاريخ',excluded,dropped,valid:0};
 const out=[];let vi=0,hole=false;const lastFixed=items.reduce((m,x,i)=>fixed(x)?i:m,-1);
 for(let i=0;i<items.length;i++){const x=items[i];if(fixed(x)){out.push(x);continue}
  if(vi<valid.length){out.push({customerId:valid[vi].id,reason:'من مسار محفوظ: '+route.name,source:'manual'});vi++}
  else{if(i<lastFixed){hole=true;break}else break}}
 if(hole)return{err:'المسار أقصر من المواضع المتاحة قبل زيارة منفَّذة؛ لا يمكن تثبيت الزيارات المنفَّذة في مواضعها',excluded,dropped,valid:valid.length};
 while(vi<valid.length){out.push({customerId:valid[vi].id,reason:'من مسار محفوظ: '+route.name,source:'manual'});vi++}
 const before=items.map(x=>x.customerId),after=out.map(x=>x.customerId);
 return{ok:1,items:out,valid:valid.length,excluded,dropped,added:after.filter(id=>!inPlan.has(id)).length,noLoc:valid.filter(c=>!geoOk(c)).length,kept:items.filter(fixed).length,
  changed:before.join()!==after.join(),over:o.cap!=null&&out.length>o.cap,total:out.length}}

/* ===== الدفعة 4.7: تصدير الخطة والمسارات المحفوظة (دوال نقية؛ لا كتابة ولا تحسين: الترتيب كما هو) ===== */
/* خلية CSV (4.7، مُحدَّثة في الإصلاح):
   • حقن الصيغ: أي قيمة تبدأ (بعد أي مسافات/محارف تحكم/مسافات يونيكود) بـ = + - @ ، أو تبدأ بـ Tab/CR، تُسبق بفاصلة عليا (النص الأصلي كاملاً بعدها).
   • الاقتباس عند الفاصلة/الاقتباس/السطر الجديد.
   • asText (عمود رقم العميل فقط): المعرّف نصي. إن كان Excel قد يحوّله (أصفار بادئة، أرقام عربية-هندية، 10-20، 1/2، 1.0، مسافات، علمي، تاريخ، TRUE، #…، أو يبدأ برمز صيغة)
     يُكتب كنص حرفي داخل صيغة ="…" بعد مضاعفة علامات الاقتباس؛ محتواه يبقى حرفاً نصياً فلا يُنفَّذ أبداً. الأرقام العادية (1–11 رقماً بلا صفر بادئ) والقيم الحرفية الصرفة (A001) تبقى بلا تغيير.
     قيمة فيها محارف تحكم أو أطول من 250 لا تُلفّ (حد 255 لنص الصيغة في Excel) وتمر بالمسار العام. */
const XP_LEAD=/^[\x00-\x20\x7f\xa0\u1680\u2000-\u200f\u2028-\u202f\u205f\u3000\ufeff]*[=+\-@]/,XP_CTL=/[\x00-\x1f\x7f]/;
const xpCsvQ=s=>/[",\n\r]/.test(s)?'"'+s.replace(/"/g,'""')+'"':s;
function xpCodeText(v){if(v===''||XP_CTL.test(v)||v.length>250||/^[1-9][0-9]{0,10}$/.test(v))return false;
 return !/\p{L}/u.test(v)||/^[\s\d.,]*[eE][+-]?\d+\s*$/.test(v)||/^\s*(true|false)\s*$/i.test(v)||/^\s*\d{1,2}[-\/ .][A-Za-z]{3,9}\.?\s*$|^\s*[A-Za-z]{3,9}\.?[-\/ .]\d{1,4}\s*$/.test(v)||/^\s*#/.test(v)||XP_LEAD.test(v)}
function xpCell(v,asText){v=String(v==null?'':v);
 if(asText&&xpCodeText(v)){const f='="'+v.replace(/"/g,'""')+'"';return '"'+f.replace(/"/g,'""')+'"'}
 if(/^[\t\r]/.test(v)||XP_LEAD.test(v))v="'"+v;return xpCsvQ(v)}
const XP_KM=x=>x==null||x===''?'':(Math.round(x*100)/100).toFixed(2);
/* نموذج التصدير. o={kind:'plan'|'route',title,date,custs:[{c,visited}],start,closed,kmh,visitMin,startLabel,retNote,missing,withVisit,withTime}
   المسافات من routeLegs/routeStats نفسيهما (معامل الطريق ROADF) فتطابق الشاشة؛ العميل بلا موقع يبقى صفاً بلا مسافة. لا إحداثيات في المخرجات. */
function routeExport(o){const cs=o.custs.map(x=>x.c),closed=!!o.closed,start=o.start||null,RL=routeLegs(cs,{start,closed}),RS=routeStats(cs,{start,driveKmh:o.kmh,visitMin:o.visitMin,closed}),
 legAt=new Map(RL.legs.filter(l=>l.kind!=='return').map(l=>[l.i,l])),ret=RL.legs.find(l=>l.kind==='return'),startLabel=o.startLabel||'نقطة الانطلاق',wv=!!o.withVisit;
 const header=['الترتيب','اسم العميل','رقم العميل','القطاع','الحي','التصنيف','حالة العميل',...(wv?['حالة الزيارة']:[]),'الموقع الجغرافي','المحطة السابقة','المسافة من المحطة السابقة (كم)','المسافة التراكمية (كم)'];
 const rows=[];let cum=0,lastLoc=null,firstLoc=null,nNoLoc=0,nDone=0;
 cs.forEach((c,i)=>{const loc=geoOk(c),l=legAt.get(i);if(!loc)nNoLoc++;if(o.custs[i].visited)nDone++;if(l)cum+=l.km;if(loc){lastLoc=c;if(!firstLoc)firstLoc=c}
  rows.push({kind:'stop',noLoc:!loc,cells:[String(i+1),c.name||'',c.code==null?'':String(c.code),c.sector||'',c.district||'',c.class||'',c.status||'',...(wv?[o.custs[i].visited?'منفذة':'غير منفذة']:[]),loc?'متوفر':'بلا موقع جغرافي',
   l?(l.prev<0?startLabel:cs[l.prev].name||''):'',l?XP_KM(l.km):'',loc?XP_KM(cum):'']})});
 if(ret){cum+=ret.km;const dest=start?(startLabel==='نقطة الانطلاق'?startLabel:startLabel+' (نقطة الانطلاق)'):(firstLoc?(firstLoc.name||'')+' (أول عميل)':'نقطة الانطلاق');rows.push({kind:'return',noLoc:false,cells:['','↩ العودة إلى '+dest,'','','','','',...(wv?['']:[]),'متوفر',lastLoc?lastLoc.name||'':'',XP_KM(ret.km),XP_KM(cum)]})}
 const sum=[['نوع التصدير',o.kind==='plan'?'خطة يوم':'مسار محفوظ'],[o.kind==='plan'?'التاريخ':'اسم المسار',o.kind==='plan'?o.date:o.title],['عدد المحطات',String(cs.length)]];
 if(wv)sum.push(['منفذة',String(nDone)],['غير منفذة',String(cs.length-nDone)]);
 sum.push(['عملاء بلا موقع جغرافي (غير محسوبين في المسافة)',String(nNoLoc)]);
 if(o.missing)sum.push(['بنود لعملاء محذوفين لم تُصدَّر',String(o.missing)]);
 sum.push(['نقطة الانطلاق',start?startLabel:(o.kind==='route'?'بلا نقطة انطلاق':'أول عميل بموقع (لا ضلع قبله)')],['نوع المسار',closed?'مغلق (يشمل العودة إلى نقطة الانطلاق)':'مفتوح']);
 if(o.retNote)sum.push(['العودة مفعّلة لكن لم تُحسب',o.retNote]);
 sum.push(['إجمالي مسافة المسار (كم)',XP_KM(RS.estKm)]);
 if(ret)sum.push(['منها ضلع العودة (كم)',XP_KM(ret.km)]);
 if(o.withTime!==false)sum.push(['زمن القيادة التقديري (دقيقة)',String(Math.round(RS.driveMin))],['مدة الزيارات التقديرية (دقيقة)',String(Math.round(RS.visitsMin))],['الإجمالي التقديري (دقيقة)',String(Math.round(RS.totalMin))],['أساس التقدير','المسافة المستقيمة × '+RS.factor+' · سرعة '+RS.kmh+' كم/س · زيارة '+RS.visitMin+' د']);
 return{header,rows,summary:sum,totalKm:RS.estKm,cumKm:cum,returnKm:ret?ret.km:0,nStops:cs.length,nNoLoc,nDone,closed,legSumKm:RL.legs.reduce((s,l)=>s+l.km,0)}}
/* CSV متوافق مع Excel: BOM + CRLF؛ الجدول ثم سطر فارغ ثم ملخص (مفتاح،قيمة). */
function routeExportCSV(m){const row=(a,tx)=>a.map((v,i)=>xpCell(v,tx&&i===tx)).join(','),ci=m.header.indexOf('رقم العميل');
 return '﻿'+[row(m.header),...m.rows.map(r=>row(r.cells,ci)),'',...m.summary.map(r=>row(r))].join('\r\n')+'\r\n'}
const xpEsc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
/* نسخة منسقة للعرض/الطباعة (HTML)؛ الصفوف بلا موقع مظللة، وصف العودة منفصل. */
function routeExportHTML(m,title){const th=m.header.map(h=>`<th>${xpEsc(h)}</th>`).join('');
 const body=m.rows.map(r=>`<tr class="${r.kind==='return'?'xr':r.noLoc?'xn':''}">${r.cells.map(c=>`<td>${xpEsc(c)}</td>`).join('')}</tr>`).join('');
 return `<div class=xpr dir=rtl><style>.xpr{font-family:inherit;color:#111}.xpr h1{font-size:18px;margin:0 0 8px}.xpr table{font-size:11px;width:100%;border-collapse:collapse}.xpr th,.xpr td{border:1px solid #ccc;padding:3px 5px;text-align:center}.xpr th{background:#e3ebe8}.xpr tr.xn td{background:#fde7c8}.xpr tr.xr td{background:#eef2ff;font-weight:700}.xpr .xs{margin-top:10px}.xpr .xs td:first-child{text-align:start;font-weight:700;width:55%}.xpr thead{display:table-header-group}.xpr tr{page-break-inside:avoid}</style><h1>${xpEsc(title)}</h1><table><thead><tr>${th}</tr></thead><tbody>${body}</tbody></table><table class=xs><tbody>${m.summary.map(r=>`<tr><td>${xpEsc(r[0])}</td><td>${xpEsc(r[1])}</td></tr>`).join('')}</tbody></table></div>`}

/* ===== 4.8: المتابعة الذكية وأولوية زيارة العملاء (منطق نقي بلا IndexedDB ولا DOM) =====
   التاريخ: «اليوم» للمتابعة بتوقيت الرياض (UTC+3 ثابت، لا توقيت صيفي) بصرف النظر عن منطقة الجهاز. */
const rYmd=ms=>new Date(Number(ms)+108e5).toISOString().slice(0,10);
const rToday=()=>rYmd(Date.now());
const fuDays=n=>n===0?'اليوم':n===1?'يوم واحد':n===2?'يومين':n<=10?n+' أيام':n+' يوماً';
const FU_SRC={reminder:'متابعة يدوية',visit:'مهمة ناتجة عن زيارة',order:'مهمة ناتجة عن طلبية',task:'مهمة آلية'};
const FU_ST={upcoming:'قادمة',due:'مستحقة اليوم',overdue:'متأخرة',completed:'مكتملة',cancelled:'ملغاة',postponed:'مؤجلة'};
/* الحالة المعروضة تُشتق من الحالة المخزّنة (open/done/cancelled/postponed) ومن موعدها مقابل اليوم؛ لا تُخزَّن */
function fuState(r,td){if(r.status==='done')return'completed';if(r.status==='cancelled')return'cancelled';if(r.status==='postponed')return'postponed';
 if(!okDate(r.due))return'invalid';return r.due<td?'overdue':r.due===td?'due':'upcoming'}
/* السجلات الحيّة: غير المحذوفة، وتُخفى المفتوحة التي حلّت محلها متابعة مؤجَّلة إليها (حماية من انقطاع بين كتابتي التأجيل) */
function fuLive(rems){const sup=new Set();(rems||[]).forEach(r=>{if(!r.deletedAt&&r.prevId)sup.add(r.prevId)});return(rems||[]).filter(r=>!r.deletedAt&&!(r.status==='open'&&sup.has(r.id)))}
/* آخر زيارة فعلية = أحدث زيارة غير ملغاة نتيجتها «منفّذة» (done) بتاريخ لا يتجاوز اليوم. بلا زيارات فعلية => null (وليس تاريخاً مخترعاً) */
function fuLastVisit(vs,td){const l=(vs||[]).filter(v=>!v.cancelled&&!v.deletedAt&&v.date<=td).sort((x,y)=>y.at.localeCompare(x.at)),d=l.find(v=>v.done),t=l.find(v=>!v.done);
 return{last:d?d.date:null,since:d?Math.max(0,dbt(d.date,td)):null,attempt:!d&&t?{date:t.date,outcome:t.outcome}:null,n:l.length}}
function fuLimit(c,cad,staleDays){const n=Number(staleDays);if(Number.isFinite(n)&&n>=1)return{days:Math.round(n),src:'setting'};
 if(c.freq>0)return{days:+c.freq,src:'freq'};const k=cad&&cad[c.class];return k&&k.days>0?{days:+k.days,src:'class'}:{days:null,src:'none'}}
const fuClsRank=(c,classes)=>{const i=(classes||['A','B','C']).indexOf(c.class);return i<0?(classes||['A','B','C']).length:i};
const fuCmpName=(a,b)=>String(a.name||'').localeCompare(String(b.name||''),'ar')||String(a.id).localeCompare(String(b.id));
/* ctx: {custs,rems,vm|visits,cad,staleDays,inclStop,classes,from:[lat,lng]|null}; td: yyyy-mm-dd (الرياض)
   يعيد قوائم: overdue/due/upcoming (صفوف متابعات) + stale/none (صفوف عملاء) + priority (ترتيب الزيارة المقترح بسبب مكتوب) */
function fuCenter(ctx,td){const cad=ctx.cad||{},classes=ctx.classes||['A','B','C'],vm=ctx.vm||vmap(ctx.visits||[]),live=fuLive(ctx.rems),from=ctx.from&&geoOk({lat:ctx.from[0],lng:ctx.from[1]})?ctx.from:null;
 const byC=new Map();(ctx.custs||[]).forEach(c=>{if(!c.deletedAt)byC.set(c.id,c)});
 /* fix1: المهام المفتوحة (tasks: ناتجة عن زيارة أو طلبية) تُقرأ هنا كمتابعات مفتوحة بلا نسخ ولا كتابة؛ المصدر في r.src */
 const tks=(ctx.tasks||[]).filter(t=>t.status==='open'&&!t.deletedAt).map(t=>({id:t.id,customerId:t.customerId,title:t.title||'متابعة',due:t.due,status:'open',note:t.note||'',createdAt:t.createdAt,src:t.visitId?'visit':t.orderId?'order':'task'}));
 const open=new Map();live.map(r=>({...r,src:'reminder'})).concat(tks).filter(r=>r.status==='open'&&byC.has(r.customerId)&&okDate(r.due)).forEach(r=>{if(!open.has(r.customerId))open.set(r.customerId,[]);open.get(r.customerId).push(r)});
 open.forEach(l=>l.sort((x,y)=>x.due.localeCompare(y.due)||(x.src==='reminder'?0:1)-(y.src==='reminder'?0:1)||String(x.createdAt||'').localeCompare(String(y.createdAt||''))||String(x.id).localeCompare(String(y.id))));
 const info=new Map(),inf=c=>{if(!info.has(c.id))info.set(c.id,fuLastVisit(vm.get(c.id),td));return info.get(c.id)};
 const base=c=>({id:c.id,name:c.name,code:c.code||'',district:c.district||'',class:c.class||'',status:c.status||'',hasGeo:geoOk(c),next:(open.get(c.id)||[]).length?open.get(c.id)[0].due:null,all:(open.get(c.id)||[]).map(r=>({id:r.id,due:r.due,title:r.title,src:r.src,state:fuState(r,td)}))});
 const frow=(r,c)=>{const v=inf(c),st=fuState(r,td);return{...base(c),c,r,state:st,days:st==='overdue'?dbt(r.due,td):st==='upcoming'?dbt(td,r.due):0,last:v.last,since:v.since,attempt:v.attempt}};
 const cmpC=(x,y)=>fuClsRank(x,classes)-fuClsRank(y,classes)||fuCmpName(x,y);
 const overdue=[],due=[],upcoming=[];
 open.forEach((l,id)=>{const c=byC.get(id);l.forEach(r=>{const w=frow(r,c);(w.state==='overdue'?overdue:w.state==='due'?due:upcoming).push(w)})});
 overdue.sort((x,y)=>x.r.due.localeCompare(y.r.due)||cmpC(x,y));due.sort(cmpC);upcoming.sort((x,y)=>x.r.due.localeCompare(y.r.due)||cmpC(x,y));
 const stale=[],none=[],prio=[];
 for(const c of byC.values()){const l=open.get(c.id)||[],v=inf(c),hasHot=l.some(r=>r.due<=td);
  if(c.status==='متوقف'&&!ctx.inclStop&&!hasHot)continue;
  const lim=fuLimit(c,cad,ctx.staleDays),never=v.last==null,isStale=never||(lim.days!=null&&v.since>lim.days);
  const lvTxt=never?(v.attempt?`لا توجد زيارة فعلية؛ آخر محاولة ${v.attempt.date} (${v.attempt.outcome||'بلا نتيجة'})`:'لا توجد زيارة فعلية مسجلة'):`آخر زيارة فعلية قبل ${fuDays(v.since)}`;
  const cl=c.class?'عميل '+c.class:'عميل بلا تصنيف';
  if(!l.length)none.push({...base(c),c,last:v.last,since:v.since,attempt:v.attempt});
  if(isStale)stale.push({...base(c),c,last:v.last,since:v.since,attempt:v.attempt,never,limit:lim.days,limitSrc:lim.src,
   reason:never?`${cl}: ${lvTxt}`:`${cl} لم تتم زيارته منذ ${fuDays(v.since)} (الحد ${fuDays(lim.days)})`});
  const od=l.filter(r=>r.due<td),dt=l.filter(r=>r.due===td);let tier=null,reason='';
  if(od.length){tier=0;const r=od[0],n=dbt(r.due,td);reason=`متابعة متأخرة منذ ${fuDays(n)}: ${r.title} (${FU_SRC[r.src]}) · ${lvTxt}`}
  else if(dt.length){tier=1;reason=`متابعة مستحقة اليوم: ${dt[0].title} (${FU_SRC[dt[0].src]}) · ${lvTxt}`}
  else if(isStale){tier=2;reason=never?`${cl}: ${lvTxt}`:`${cl} لم تتم زيارته منذ ${fuDays(v.since)} (الحد ${fuDays(lim.days)})`}
  if(tier!=null)prio.push({...base(c),c,tier,reason,last:v.last,since:v.since,attempt:v.attempt,never,fu:(od[0]||dt[0]||null),
   age:never?Infinity:v.since,km:from&&geoOk(c)?dist(from,[Number(c.lat),Number(c.lng)])/1000:null})}
 stale.sort((x,y)=>fuClsRank(x.c,classes)-fuClsRank(y.c,classes)||((y.never?1e9:y.since)-(x.never?1e9:x.since))||fuCmpName(x,y));none.sort(cmpC);
 prio.sort((x,y)=>x.tier-y.tier||fuClsRank(x.c,classes)-fuClsRank(y.c,classes)||(y.age===x.age?0:y.age>x.age?1:-1)||(x.km==null&&y.km==null?0:x.km==null?1:y.km==null?-1:x.km-y.km)||fuCmpName(x,y));
 return{overdue,due,upcoming,stale,none,priority:prio,today:td}}
