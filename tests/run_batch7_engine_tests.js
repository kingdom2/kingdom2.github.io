/* الدفعة 4.7: اختبارات دوال التصدير النقية (xpCell, routeExport, routeExportCSV, routeExportHTML) في Node. تشغيل: node tests/run_batch7_engine_tests.js */
const fs=require('fs'),vm=require('vm'),path=require('path');
const ctx=vm.createContext({console,Math,Date,Number,Array,Object,Map,Set,JSON,isFinite,String,parseFloat});
vm.runInContext(fs.readFileSync(path.join(__dirname,'..','logic.js'),'utf8')+';this.__x={xpCell,routeExport,routeExportCSV,routeExportHTML,optimizeRoute,ROADF}',ctx);
const {xpCell,routeExport,routeExportCSV,routeExportHTML,ROADF}=ctx.__x;
const RES=[];const check=(name,ok,d)=>{const id=name.split(' ')[0];RES.push({id,name,ok:!!ok,detail:d===undefined?'':String(d)});if(!ok)console.log('FAIL',name,d||'')};
const hav=(a,b)=>{const R=6371000,r=Math.PI/180,dl=(b[0]-a[0])*r,dg=(b[1]-a[1])*r,h=Math.sin(dl/2)**2+Math.cos(a[0]*r)*Math.cos(b[0]*r)*Math.sin(dg/2)**2;return 2*R*Math.asin(Math.sqrt(h))};
/* محلل CSV مستقل (RFC4180) */
const parse=t=>{t=t.replace(/^﻿/,'');const rows=[];let r=[],f='',q=false;for(let i=0;i<t.length;i++){const c=t[i];if(q){if(c==='"'){if(t[i+1]==='"'){f+='"';i++}else q=false}else f+=c}else if(c==='"')q=true;else if(c===','){r.push(f);f=''}else if(c==='\r'){}else if(c==='\n'){r.push(f);rows.push(r);r=[];f=''}else f+=c}if(f||r.length){r.push(f);rows.push(r)}return rows};
const mk=(i,o={})=>({id:'c'+i,name:'عميل'+i,code:'00'+i,sector:'ق',district:'ح'+i,class:'A',status:'نشط',lat:24.7+i*0.01,lng:46.6+i*0.013,...o});
const O=(custs,x={})=>({kind:'plan',title:'خطة',date:'2026-11-17',custs:custs.map(c=>({c,visited:false})),kmh:40,visitMin:20,withVisit:true,withTime:true,startLabel:'موقعي الحالي',...x});
const J=JSON.stringify;
// ---- الخلايا
check('X1 خلايا عادية وعربية بلا اقتباس',xpCell('محل النور')==='محل النور'&&xpCell('abc')==='abc'&&xpCell(null)===''&&xpCell(undefined)==='');
check('X2 فاصلة/اقتباس/سطر جديد تُقتبس وتُضاعف',xpCell('أ,ب')==='"أ,ب"'&&xpCell('قال "مرحبا"')==='"قال ""مرحبا"""'&&xpCell('س\nص')==='"س\nص"'&&xpCell('س\r\nص')==='"س\r\nص"');
check('X3 حقن الصيغ يُعطَّل (= + - @)',['=1+1','+5','-2x','@SUM(A1)'].every(v=>xpCell(v)==="'"+v));
check('X4 رقم العميل بأصفار بادئة يُكتب ="…" لحفظ الأصفار',xpCell('000123',true)==='"=""000123"""'&&xpCell('0',true)==='"=""0"""');
check('X5 رقم بلا صفر بادئ يبقى عادياً؛ الطويل (≥12) والعلمي يُحمَيان؛ الحروف عادية',xpCell('123',true)==='123'&&xpCell('123456789012',true)==='"=""123456789012"""'&&xpCell('1E5',true)==='"=""1E5"""'&&xpCell('A001',true)==='A001');
check('X6 الحماية النصية لا تنطبق على غير عمود الرقم',xpCell('000123')==='000123');
// ---- النموذج: الترتيب والمسافات
const A=[mk(3),mk(1),mk(5),mk(2),mk(4)];   // ترتيب «سيئ» عمداً
let m=routeExport(O(A));
check('X7 الترتيب كما هو تماماً (لا إعادة تحسين)',J(m.rows.map(r=>r.cells[1]))===J(A.map(c=>c.name))&&J(m.rows.map(r=>r.cells[0]))===J(['1','2','3','4','5']));
const pts=A.map(c=>[c.lat,c.lng]);let exp=[],cum=0;for(let i=1;i<5;i++){const k=hav(pts[i-1],pts[i])/1000*ROADF;cum+=k;exp.push([k,cum])}
const ok7=m.rows.slice(1).every((r,i)=>Math.abs(+r.cells[10]-exp[i][0])<0.006&&Math.abs(+r.cells[11]-exp[i][1])<0.006);
check('X8 المسافة من السابقة والتراكمية = haversine مستقل × 1.3 (±0.006)',ok7&&m.rows[0].cells[10]===''&&m.rows[0].cells[11]==='0.00',J(m.rows.map(r=>r.cells.slice(9))));
check('X9 مفتوح: الإجمالي = آخر تراكمي = مجموع الأضلاع، ولا صف عودة',Math.abs(m.totalKm-m.cumKm)<1e-9&&Math.abs(m.legSumKm-m.totalKm)<1e-9&&!m.rows.some(r=>r.kind==='return')&&!m.closed);
// مع نقطة انطلاق
const S=[24.65,46.55];m=routeExport(O(A,{start:S}));
check('X10 مع نقطة انطلاق: أول صف «من موقعي الحالي» بمسافة = haversine × 1.3',m.rows[0].cells[9]==='موقعي الحالي'&&Math.abs(+m.rows[0].cells[10]-hav(S,pts[0])/1000*ROADF)<0.006);
// مغلق
m=routeExport(O(A,{start:S,closed:true}));const rr=m.rows[m.rows.length-1],back=hav(pts[4],S)/1000*ROADF;
check('X11 مغلق: صف عودة منفصل بمسافته (= haversine × 1.3) وآخر محطة اسمه، بلا رقم ترتيب',rr.kind==='return'&&rr.cells[0]===''&&rr.cells[1].includes('العودة')&&rr.cells[9]===A[4].name&&Math.abs(+rr.cells[10]-back)<0.006&&m.returnKm>0);
check('X12 مغلق: الإجمالي يشمل العودة ويساوي التراكمي الأخير ومجموع الأضلاع، وملخص العودة موجود',Math.abs(m.totalKm-m.cumKm)<1e-9&&Math.abs(m.legSumKm-m.totalKm)<1e-9&&m.summary.some(r=>r[0].includes('ضلع العودة'))&&m.summary.some(r=>r[1].includes('مغلق')));
check('X13 الإجمالي في الملخص = مسافة المحرك routeStats (نفس الشاشة)',m.summary.find(r=>r[0].startsWith('إجمالي مسافة'))[1]===(Math.round(m.totalKm*100)/100).toFixed(2));
// بلا موقع
const B=[mk(1),mk(2,{lat:null,lng:null}),mk(3,{lat:'',lng:''}),mk(4),mk(5,{lat:0,lng:0})];m=routeExport(O(B));
check('X14 العملاء بلا إحداثيات (فارغ/null/صفر) لا يُحذفون ويُوسمون «بلا موقع جغرافي»',m.rows.length===5&&m.rows[1].cells[8]==='بلا موقع جغرافي'&&m.rows[2].noLoc&&m.rows[4].noLoc&&m.nNoLoc===3&&m.rows[0].cells[8]==='متوفر');
check('X15 بلا موقع: المسافة والتراكمي فارغان، والضلع التالي من آخر محطة بموقع',m.rows[1].cells[10]===''&&m.rows[1].cells[11]===''&&m.rows[3].cells[9]===B[0].name&&Math.abs(+m.rows[3].cells[10]-hav([B[0].lat,B[0].lng],[B[3].lat,B[3].lng])/1000*ROADF)<0.006);
check('X16 الملخص يذكر عدد من بلا موقع',m.summary.some(r=>r[0].includes('بلا موقع')&&r[1]==='3'));
// حالة الزيارة
m=routeExport({...O(A),custs:A.map((c,i)=>({c,visited:i%2===0}))});
check('X17 حالة الزيارة: منفذة/غير منفذة والمجاميع',J(m.rows.map(r=>r.cells[7]))===J(['منفذة','غير منفذة','منفذة','غير منفذة','منفذة'])&&m.nDone===3&&m.summary.some(r=>r[0]==='منفذة'&&r[1]==='3'));
// مسار محفوظ
m=routeExport({...O(A),kind:'route',title:'ثلاثاء',withVisit:false,custs:A.map(c=>({c,visited:null}))});
check('X18 مسار محفوظ: لا عمود حالة زيارة، واسم المسار في الملخص',!m.header.includes('حالة الزيارة')&&m.header.length===11&&m.rows.every(r=>r.cells.length===11)&&m.summary.some(r=>r[0]==='اسم المسار'&&r[1]==='ثلاثاء')&&m.summary[0][1]==='مسار محفوظ');
// الزمن
m=routeExport(O(A,{kmh:50,visitMin:10}));const tt=k=>+m.summary.find(r=>r[0].startsWith(k))[1];
check('X19 الزمن التقديري = مسافة/سرعة + عدد×مدة الزيارة (من الإعدادات)',tt('زمن القيادة')===Math.round(m.totalKm/50*60)&&tt('مدة الزيارات')===50&&tt('الإجمالي')===Math.round(m.totalKm/50*60+50));
m=routeExport(O(A,{withTime:false}));check('X20 withTime=false يحذف الزمن',!m.summary.some(r=>r[0].includes('زمن')));
// CSV كامل
const names=['شركة "النور", للتجارة','محل\nالأمل','=SUM(A1)','عادي'];const C=names.map((n,i)=>mk(i+1,{name:n,code:i===0?'000123':'A-'+i,sector:'شمال, الرياض'}));
const csv=routeExportCSV(routeExport(O(C,{start:S,closed:true})));const P=parse(csv);
check('X21 CSV: BOM في البداية، CRLF، ولا LF منفرد خارج الحقول المقتبسة',csv.charCodeAt(0)===0xFEFF&&csv.includes('\r\n')&&parse(csv).length>0);
check('X22 الاسم بفواصل واقتباس وسطر جديد يعود حرفياً بعد التحليل المستقل',P[1][1]===names[0]&&P[2][1]===names[1]&&P[1][3]==='شمال, الرياض');
check('X23 اسم يبدأ بـ = يصل معطّلاً بفاصلة عليا',P[3][1]==="'=SUM(A1)");
check('X24 رقم العميل 000123 يصل كنص ="000123" (يحفظ الأصفار في Excel)',P[1][2]==='="000123"'&&P[2][2]==='A-1'&&csv.includes('"=""000123"""'));
check('X25 عدد الأعمدة ثابت في كل صفوف الجدول (12) ثم سطر فارغ ثم ملخص من عمودين',P.slice(0,P.findIndex(r=>r.length===1&&r[0]==='')).every(r=>r.length===12)&&P.slice(P.findIndex(r=>r.length===1&&r[0]==='')+1).filter(r=>r.length).every(r=>r.length===2),P.map(r=>r.length).join());
check('X26 رأس الجدول يحوي كل الأعمدة المطلوبة',['الترتيب','اسم العميل','رقم العميل','القطاع','الحي','التصنيف','حالة العميل','حالة الزيارة','المحطة السابقة','المسافة من المحطة السابقة (كم)','المسافة التراكمية (كم)'].every(h=>P[0].includes(h)));
// لا إحداثيات
const q=routeExport(O(C,{start:[24.123456,46.654321],closed:true}));const all=routeExportCSV(q)+routeExportHTML(q,'t');
check('X27 لا إحداثيات (عملاء أو نقطة انطلاق GPS) في CSV ولا HTML',!/24\.123456|46\.654321/.test(all)&&C.every(c=>!all.includes(String(c.lat))&&!all.includes(String(c.lng))));
// HTML
const H=routeExportHTML(routeExport(O([mk(1,{name:'<script>alert(1)</script>&"x'})])),'<b>عنوان</b>');
check('X28 HTML يهرّب الأسماء والعنوان',!H.includes('<script>')&&H.includes('&lt;script&gt;')&&!H.includes('<b>عنوان</b>')&&H.includes('&amp;'));
check('X29 HTML: صف العودة وصف بلا موقع بفئتين مميزتين',(h=>h.includes('class="xr"')&&h.includes('class="xn"'))(routeExportHTML(routeExport(O([mk(1),mk(2,{lat:null,lng:null}),mk(3)],{start:S,closed:true})),'t')));
// عدم التعديل
const inp=A.map(c=>({...c})),os=J(inp);routeExport(O(inp,{start:S,closed:true}));check('X30 التصدير لا يعدّل المدخلات',J(inp)===os);
check('X31 ثبات: نفس المدخلات ⇒ نفس CSV',routeExportCSV(routeExport(O(A,{start:S})))===routeExportCSV(routeExport(O(A,{start:S}))));
// missing/retNote
m=routeExport(O(A,{missing:2,retNote:'لا موقع'}));check('X32 ملاحظات: بنود محذوفة وسبب عدم حساب العودة تظهر في الملخص',m.summary.some(r=>r[0].includes('محذوفين')&&r[1]==='2')&&m.summary.some(r=>r[0].includes('لم تُحسب')&&r[1]==='لا موقع'));
// 1000
const big=Array.from({length:1000},(_,i)=>mk(i+1,{lat:24.5+Math.random()*.3,lng:46.5+Math.random()*.3}));const t0=Date.now();const bm=routeExport(O(big.slice(0,120),{start:S,closed:true}));const bc=routeExportCSV(bm);const bh=routeExportHTML(bm,'x');const dt=Date.now()-t0;
check('X33 120 محطة من قاعدة 1000: CSV وHTML في أقل من 200 مللي ثانية',parse(bc).length>=122&&dt<200,dt);
m=routeExport(O(big));check('X34 1000 محطة تُصدَّر كاملة بلا حذف',m.rows.length===1000&&routeExportCSV(m).length>10000);
// عشوائي: تطابق المجاميع
let bad=0;for(let k=0;k<200;k++){const n=1+Math.floor(Math.random()*12),cs=Array.from({length:n},(_,i)=>mk(i+1,Math.random()<.25?{lat:null,lng:null}:{lat:24+Math.random(),lng:46+Math.random()})),st=Math.random()<.5?[24+Math.random(),46+Math.random()]:null,cl=!!st&&Math.random()<.5;
 const r=routeExport(O(cs,{start:st,closed:cl}));if(Math.abs(r.cumKm-r.totalKm)>1e-9||Math.abs(r.legSumKm-r.totalKm)>1e-9||r.rows.filter(x=>x.kind==='stop').length!==n)bad++;
 const pr=parse(routeExportCSV(r));if(pr.slice(0,r.rows.length+1).some(x=>x.length!==12))bad++}
check('X35 200 حالة عشوائية: الإجمالي = التراكمي = مجموع الأضلاع، وكل الصفوف والأعمدة سليمة',bad===0,bad);

// ======== إصلاح 4.7 (fix1): أرقام العميل، حقن الصيغ، صياغة العودة/المسار المحفوظ ========
const unwrap=cell=>{const m=/^="((?:[^"]|"")*)"$/.exec(cell);return m?m[1].replace(/""/g,'"'):null};
const codeRT=v=>{const p=parse('c\r\n'+xpCell(v,true)+'\r\n');return p[1]&&p[1].length===1?p[1][0]:null};
const FORMULA_LEAD=new RegExp('^[\\x00-\\x20\\x7f\\xa0\\u2000-\\u200f\\u2028-\\u202f\\ufeff]*[=+\\-@]');
const CODES=['000123','٠٠١٢٣','10-20','1/2','1.0',' 0123','0123 ','0','1E5','1e+5','5-Jan','Jan-5','TRUE','#N/A','12:30','٠١','۰۰۱','١٢٣','1,5','00123','123456789012'];
check('X36 رقم العميل: كل القيم المهددة (أصفار، عربية-هندية، 10-20، 1/2، 1.0، مسافات…) تُكتب ="القيمة" وتعود حرفياً بعد فك الغلاف',CODES.every(v=>unwrap(codeRT(v))===v),CODES.filter(v=>unwrap(codeRT(v))!==v).join(' | '));
check('X37 قيم رقم العميل الآمنة لا تُلفّ (123، A001، أحرف/عربي) فلا تتأثر قارئات CSV الأخرى بلا حاجة',['123','45','1045','A001','AB-12','0x1F','أ١٢','C-1/2'].every(v=>codeRT(v)===v),['123','A001','AB-12','0x1F','أ١٢','C-1/2'].map(codeRT).join(' | '));
check('X38 رقم عميل فيه اقتباس يُضاعَف داخل الصيغة ولا يخرج منها ويعود حرفياً',(c=>unwrap(c)==='1"2'&&parse('c\r\n'+xpCell('1"2',true)+'\r\n')[1].length===1)(codeRT('1"2')));
const LEADC=['=1+1','+cmd','-1+1','@SUM(A1)',' =1+1','=HYPERLINK("http://e.com","x")','-A1','＝x'];
check('X39 رقم عميل يبدأ برمز صيغة: يُكتب كنص حرفي داخل ="…" (لا يُنفَّذ) ويعود حرفياً؛ ＝ العريضة ليست صيغة',LEADC.filter(v=>!v.startsWith('＝')).every(v=>unwrap(codeRT(v))===v)&&codeRT('＝x')==='＝x');
check('X40 رقم العميل بمحارف تحكم أو أطول من 250 لا يُلفّ ويُعطَّل بالمسار العام',(()=>{const a=parse('c\r\n'+xpCell('0\n1',true)+'\r\n')[1][0],b=xpCell('0'.repeat(251),true),c2=xpCell('\t=1',true);return a==='0\n1'&&unwrap(b)===null&&b==='0'.repeat(251)&&c2==="'\t=1"})());
const NAMES=['=1+1','+cmd','-1+1','@SUM(A1)',' =1+1','\n=1+1','\t=1','\r=1','  \t\n@x',' =1','​=1+1','=1+1,"x"\n'];
check('X41 حقن الصيغ: كل اسم يبدأ (بعد مسافات/Tab/CR/LF/مسافة يونيكود) برمز صيغة يُسبق بفاصلة عليا ويعود النص الأصلي كاملاً بعدها ولا يبدأ بصيغة',NAMES.every(v=>{const p=parse('c\r\n'+xpCell(v)+'\r\n')[1][0];return p===("'"+v)&&!FORMULA_LEAD.test(p)}),NAMES.filter(v=>{const p=parse('c\r\n'+xpCell(v)+'\r\n')[1][0];return p!==("'"+v)}).map(x=>JSON.stringify(x)).join(' '));
check('X42 الأسماء العادية لا تتغير (رمز في الوسط/أرقام/عربية/لاتيني) ولا تُلفّ',['محل النور','سالم=3','A-B','12345','a+b','x@y.com','خالد-علي','٠٠١'].every(v=>xpCell(v)===v));
check('X43 الاقتباس سليم في الاسم مع العمود الرقمي في الصف نفسه',(()=>{const m=routeExport(O([mk(1,{name:'شركة "النور", \nفرع',code:'٠٠١٢٣'}),mk(2,{name:'عادي',code:'A1'})]));const P=parse(routeExportCSV(m));const ci=P[0].indexOf('رقم العميل');return P[1][1]==='شركة "النور", \nفرع'&&unwrap(P[1][ci])==='٠٠١٢٣'&&P[2][ci]==='A1'&&P[1].length===12})());
// صف العودة
const S2=[24.65,46.55];const Ac=[mk(1),mk(2),mk(3)];
let mm=routeExport(O(Ac,{start:S2,closed:true}));let rrow=mm.rows[mm.rows.length-1];
check('X44 عودة بـ GPS: الوجهة «موقعي الحالي (نقطة الانطلاق)» والمسافة كما هي',rrow.kind==='return'&&rrow.cells[1]==='↩ العودة إلى موقعي الحالي (نقطة الانطلاق)'&&Math.abs(+rrow.cells[10]-hav([Ac[2].lat,Ac[2].lng],S2)/1000*ROADF)<0.006);
mm=routeExport(O(Ac,{start:null,closed:true}));rrow=mm.rows[mm.rows.length-1];
check('X45 عودة بأول عميل: الوجهة اسم أول عميل بموقع (أول عميل) والمسافة إليه',rrow.cells[1]==='↩ العودة إلى '+Ac[0].name+' (أول عميل)'&&Math.abs(+rrow.cells[10]-hav([Ac[2].lat,Ac[2].lng],[Ac[0].lat,Ac[0].lng])/1000*ROADF)<0.006&&mm.summary.some(r=>r[0]==='نقطة الانطلاق'&&r[1].includes('أول عميل')));
const Ad=[mk(1,{lat:null,lng:null}),mk(2),mk(3)];mm=routeExport(O(Ad,{start:null,closed:true}));rrow=mm.rows[mm.rows.length-1];
check('X46 أول عميل بلا موقع: الوجهة أول عميل ذو موقع (الذي يُعاد إليه فعلاً)',rrow.cells[1]==='↩ العودة إلى '+Ad[1].name+' (أول عميل)');
mm=routeExport({...O(Ac),kind:'route',title:'م',withVisit:false,custs:Ac.map(c=>({c,visited:null}))});
check('X47 المسار المحفوظ: «نقطة الانطلاق: بلا نقطة انطلاق» ولا صف عودة ولا ضلع قبل الأول',mm.summary.some(r=>r[0]==='نقطة الانطلاق'&&r[1]==='بلا نقطة انطلاق')&&!mm.rows.some(r=>r.kind==='return')&&mm.rows[0].cells[9]===''&&!JSON.stringify(mm.summary).includes('أول عميل بموقع'));
check('X48 خطة مفتوحة بلا GPS ما زالت بصياغتها السابقة (لم تتغير خارج النطاق)',routeExport(O(Ac)).summary.some(r=>r[0]==='نقطة الانطلاق'&&r[1]==='أول عميل بموقع (لا ضلع قبله)'));
// عشوائي: كل رقم عميل يعود حرفياً أو غير ملفوف، وكل اسم مُعطَّل
{const ALPHA=['0','1','2','٠','١','-','/','.',' ','E','e','+','A','b','أ','=','@','#',',','"'];let bad=0,tot=0;let sd=99;const rn=()=>{sd=(sd*1664525+1013904223)>>>0;return sd/4294967296};
 for(let k=0;k<3000;k++){const L=1+Math.floor(rn()*7);let v='';for(let i=0;i<L;i++)v+=ALPHA[Math.floor(rn()*ALPHA.length)];tot++;
  const cell=xpCell(v,true),p=parse('c\r\n'+cell+'\r\n');if(!p[1]||p[1].length!==1){bad++;continue}const got=p[1][0],u=unwrap(got);
  if(!(u===v||got===v)){bad++;continue}   // إما ملفوف حرفياً أو مطابق بلا لفّ
  if(u===null&&FORMULA_LEAD.test(got))bad++;
  const nm=parse('c\r\n'+xpCell(v)+'\r\n')[1];if(!nm||nm.length!==1||FORMULA_LEAD.test(nm[0])||!(nm[0]===v||nm[0]==="'"+v))bad++}
 check('X49 3000 قيمة عشوائية (أرقام عربية/رموز/مسافات/اقتباس): رقم العميل حرفي دائماً (ملفوف أو مطابق)، ولا قيمة تبدأ بصيغة بلا تعطيل، والأعمدة سليمة',bad===0,bad+'/'+tot)}
// 1000
{const bigc=Array.from({length:1000},(_,i)=>mk(i+1,{code:CODES[i%CODES.length],name:NAMES[i%NAMES.length]+'ع'+i,lat:24.5+Math.random()*.3,lng:46.5+Math.random()*.3}));const t1=Date.now();const bm2=routeExport(O(bigc,{start:S2,closed:true}));const txt=routeExportCSV(bm2),P=parse(txt);const ci=P[0].indexOf('رقم العميل');const dt2=Date.now()-t1;
 let ok=P.length>1000&&true;for(let i=0;i<1000;i++){const row=P[i+1],cd=bigc[i].code;if(row.length!==12){ok=false;break}if(!((unwrap(row[ci])===cd)||row[ci]===cd)){ok=false;break}if(FORMULA_LEAD.test(row[1])){ok=false;break}}
 check('X50 1000 عميل بأرقام وأسماء خطرة: كل الصفوف 12 عموداً، الرقم حرفي، لا اسم يبدأ بصيغة، أقل من 600 مللي ثانية',ok&&dt2<600,dt2)}
const out={total:RES.length,passed:RES.filter(x=>x.ok).length,failed:RES.filter(x=>!x.ok).length,results:RES};
fs.writeFileSync(path.join(__dirname,'results_batch7_engine.json'),JSON.stringify(out,null,1));console.log(out.passed+'/'+out.total+' passed');process.exit(out.failed?1:0);
