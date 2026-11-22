/* map.js — الخريطة التفاعلية بمكتبة Leaflet 1.9.4 المضمَّنة محلياً (vendor/leaflet، بلا CDN).
   الدفعة 1 من المرحلة 3: خريطة أساسية فقط (عرض العملاء، تصفية، بطاقة سريعة، قائمة بلا موقع، تعيين موقع بالنقر).
   لا تجميع ولا رسم مناطق ولا GPS بعد (دفعات لاحقة). تقرأ بيانات العملاء من core فقط ولا تلمس التخزين.
   تُحمَّل بعد app.js (تستعمل أدواته: $ وesc وcore وS وMF وMS وMV وSELID وMOVE وPAL وct وtoast وrender)، وبعد leaflet.js (المتغير العام L). */
const OSM_URL='https://tile.openstreetmap.org/{z}/{x}/{y}.png';
let LROUTE=null,RTON=false,RTK=0;   /* 4.4: طبقة مسار خطة اليوم (مُطفأة افتراضياً) */
let LMAP=null,LGRP=null,LSEL=null,LTILE=null,LBLANK=null,LREND=null,LRO=null,LME=null,TILE_ERR=0;
/* موقعي الحالي: في الذاكرة فقط (لا يُحفظ في قاعدة البيانات ولا التخزين المحلي، ويُمسح بإعادة تحميل الصفحة) */
let MYLOC=null,GPSBUSY=false,MNR=5000,MNEAR=[];
/* منطقة التحديد (دائرة/مضلع): في الذاكرة فقط، لا تُحفظ في قاعدة البيانات. AREA المنطقة المعتمدة، ATOOL الأداة النشطة، ADRAW نقاط المضلع قيد الرسم، AIN العملاء داخلها (بعد الفلاتر)، AKM نصف القطر بالكم */
let AREA=null,ATOOL=null,ADRAW=null,AIN=[],AKM=1,AMSG='',LAREA=null,AHI=false;
const MARK=new Map();
/* 3.3: التلوين (الحالة | التصنيف) والتجميع. COL يُعاد تعريفه في كل initMap من قوائم الحالات/التصنيفات الحالية */
let CBY='status',CST=[],CCL=[];
/* 3.4: سحب دبوس العميل المحدد لتعديل موقعه (يُحفظ فقط بعد التأكيد). DRAG={id,orig:[lat,lng],ll:[lat,lng],busy} */
let DRAG=null;
const GREY='#6b7280',BLUE='#2563eb';
const colorOf=c=>{if(CBY==='class'){const i=CCL.indexOf(c.class);return c.class&&i>=0?PAL[i%PAL.length]:GREY}const i=CST.indexOf(c.status);return i>=0?PAL[i%PAL.length]:BLUE};
const legendHtml=(sta,cls)=>CBY==='class'?cls.map((s,i)=>`<span class=dot style="background:${PAL[i%PAL.length]}"></span>${esc(s)}`).join(' ')+`<span class=dot style="background:${GREY}"></span>بلا تصنيف`:sta.map((s,i)=>`<span class=dot style="background:${PAL[i%PAL.length]}"></span>${esc(s)}`).join(' ')+`<span class=dot style="background:${BLUE}"></span>غير محدد`;
/* أيقونة المجموعة: العدد في الوسط وحلقة بألوان الأبناء بنسبها (تحافظ على دلالة اللون داخل المجموعة) */
function clIcon(c){const ms=c.getAllChildMarkers(),n=ms.length,cnt=new Map();for(const m of ms){const k=m.options.fillColor;cnt.set(k,(cnt.get(k)||0)+1)}
 let a=0;const stops=[...cnt].sort((x,y)=>y[1]-x[1]).map(([k,v])=>{const b=a+v/n*100,s=`${k} ${a.toFixed(2)}% ${b.toFixed(2)}%`;a=b;return s});
 return L.divIcon({html:`<div class=mcring style="background:conic-gradient(${stops.join(',')})"><span>${n}</span></div>`,className:'marker-cluster marker-cluster-'+(n<10?'small':n<100?'medium':'large'),iconSize:L.point(40,40)})}
/* إظهار علامة داخل مجموعة: تقريب تدريجي ثم نشر (spiderfy) إن تطابقت المواقع */
function revealMarker(m,ll){if(!LGRP||!m||m._map)return;LMAP.setView(ll,Math.max(LMAP.getZoom(),17),{animate:false});if(m._map)return;LMAP.setView(ll,19,{animate:false});if(m._map)return;
 setTimeout(()=>{if(!LGRP||m._map)return;const p=LGRP.getVisibleParent(m);if(p&&p.spiderfy)p.spiderfy()},450)}   /* spiderfy يُتجاهل أثناء حركة التقريب، فننتظر انتهاءها */

/* إحداثيات صالحة للرسم: أرقام منتهية ضمن النطاق، و(0,0) مرفوضة لأنها «جزيرة الصفر» لا موقع عميل حقيقي. لا يُخترع موقع لأحد. */
const numLL=v=>v===null||v===undefined||v===''?NaN:Number(v);
const validLL=c=>{const a=numLL(c.lat),b=numLL(c.lng);return Number.isFinite(a)&&Number.isFinite(b)&&Math.abs(a)<=90&&Math.abs(b)<=180&&!(a===0&&b===0)};
const hasLL=c=>c.lat!=null&&c.lat!==''&&c.lng!=null&&c.lng!=='';

function mapNote(){const n=$('#mnote');if(!n)return;let t='';
 if(MF.base==='none')t='الخلفية معطّلة: تُعرض مواقع العملاء فقط.';
 else if(!navigator.onLine)t='لا يوجد اتصال بالإنترنت: خلفية الشوارع غير متاحة (تحميل بلاطات جديدة يحتاج اتصالاً). مواقع العملاء معروضة من بياناتك المحفوظة.';
 else if(TILE_ERR>3)t='تعذر تحميل بلاطات الخريطة: المواقع معروضة لكن الخلفية غير متاحة الآن (الخدمة محجوبة أو بطيئة).';
 n.textContent=t;n.style.display=t?'':'none'}
addEventListener('online',()=>{TILE_ERR=0;mapNote();if(LTILE)LTILE.redraw()});addEventListener('offline',mapNote);

const mapOpt=(a,v)=>'<option value="">الكل</option>'+a.map(x=>`<option${x===v?' selected':''}>${esc(x)}</option>`).join('');
const MFK=()=>{const o={};for(const[k,v]of Object.entries(MF))if(k!=='vf'&&k!=='base')o[k]=v;return o};
const mopt=(k,arr,all)=>`<select data-mf=${k}><option value="">${all||'الكل'}</option>${arr.map(x=>Array.isArray(x)?`<option value="${esc(x[0])}"${x[0]===MF[k]?' selected':''}>${esc(x[1])}</option>`:`<option${x===MF[k]?' selected':''}>${esc(x)}</option>`).join('')}</select>`;
const uniq=(l,k)=>[...new Set(l.map(c=>(c[k]||'').trim()).filter(Boolean))].sort((a,b)=>a.localeCompare(b,'ar'));
views.map=async()=>{const[sec,cls,sta,cu,fl,fs]=await Promise.all([...['sectors','classes','statuses'].map(k=>core.getS(k)),core.list('customers'),core.listFilters(),core.list('fields')]),cf=fs.filter(x=>x.entity==='customers'&&x.type==='list'),n=critCount(MFK());
 return`<input data-mf=q placeholder="بحث (الاسم، الحي، المدينة، العنوان، الجوال، الحقول المخصصة…)" value="${esc(MF.q)}"><div class=g2><select data-mf=sector>${mapOpt(sec,MF.sector)}</select><select data-mf=class>${mapOpt(cls,MF.class)}</select></div><select data-mf=status>${mapOpt(sta,MF.status)}</select>
 <select data-mf=vf><option value="">كل الزيارات</option>${[['never','لم تُزَر'],['late','متأخرون'],['month','زُيروا هذا الشهر'],['plan','خطة اليوم المحدد']].map(([k,l])=>`<option value=${k}${MF.vf===k?' selected':''}>${l}</option>`).join('')}</select>
 <details ${n>3||MF.district||MF.city||MF.priority||MF.visit||MF.buy||MF.loc?'open':''}><summary>تصفية متقدمة (<span id=mfn>${n}</span>)</summary><div class=g2><label>الحي${mopt('district',uniq(cu,'district'))}</label><label>المدينة${mopt('city',uniq(cu,'city'))}</label>
 <label>الأولوية${mopt('priority',PRIORITIES.map(p=>[p.k,p.n]))}</label><label>الزيارة${mopt('visit',[['never','لم تُزَر'],['late','متأخر'],['30','بلا زيارة 30 يوماً+'],['60','بلا زيارة 60 يوماً+'],['90','بلا زيارة 90 يوماً+']])}</label>
 <label>المشتريات${mopt('buy',[['has','لديه مشتريات 180 يوماً'],['none','بلا مشتريات 180 يوماً']])}</label><label>الموقع${mopt('loc',[['yes','له موقع'],['no','بلا موقع']])}</label>
 <label>مشتريات 180 يوماً من<input data-mf=min inputmode=decimal value="${esc(MF.min??'')}"></label><label>إلى<input data-mf=max inputmode=decimal value="${esc(MF.max??'')}"></label>${cf.map(x=>`<label>${esc(x.label)}<select data-mf="cf:${esc(x.id)}"><option value="">الكل</option>${(x.options||[]).map(o=>`<option${o===(MF.custom||{})[x.id]?' selected':''}>${esc(o)}</option>`).join('')}</select></label>`).join('')}</div></details>
 <div class=bar id=msaved>${fl.map(x=>`<span class=chip><a href=# data-act=mfapply data-id=${x.id}>${esc(x.name)}</a> <b data-act=mfdel data-id=${x.id}>✕</b></span>`).join('')}<button class=sec data-act=mfclear>مسح الفلاتر</button><button class=sec data-act=mfsave>حفظ هذا الفلتر</button></div>
 <div class=bar><button id=mlocb data-act=mloc>📍 موقعي</button><span id=mgps class=muted></span></div>
 <div class=bar id=mtools><button class=sec id=atc data-act=atool data-t=circle aria-pressed=false>⭕ دائرة</button><button class=sec id=atp data-act=atool data-t=poly aria-pressed=false>⬠ مضلع</button><label>نصف القطر (كم)<input id=mar inputmode=decimal size=4 value="${AKM}" style="width:70px"></label><button class=sec id=acl data-act=aclear>مسح المنطقة</button></div><div id=ahint class=muted></div><div id=asum></div>
 <div id=mmove class=muted></div><div class=muted id=mcount></div><div id=mnote class=mnote style="display:none"></div>
 <div class=mapwrap><div id=lmap></div><div id=mcard class=mcard></div></div>
 <div class=bar><label>لوّن حسب<select id=mcb><option value=status${CBY==='status'?' selected':''}>الحالة</option><option value=class${CBY==='class'?' selected':''}>التصنيف</option></select></label><button class="${RTON?'':'sec'}" id=mrt data-act=mrt aria-pressed=${RTON}>${RTON?'إخفاء مسار الخطة':'إظهار مسار خطة اليوم'}</button></div><div class=muted id=mrtmsg></div><div class=muted id=mleg>${legendHtml(sta,cls)}</div><details id=marea><summary>داخل المنطقة (<span id=ann>0</span>)</summary><div id=alist></div></details><details id=mview><summary>عملاء هذه الشاشة (<span id=mvn>0</span>)</summary><div id=mvlist></div></details><details id=mnear ${MYLOC?'open':''}><summary>الأقرب مني (<span id=mnn>0</span>)</summary><label>النطاق<select id=mnr>${[1,3,5,10,25].map(k=>`<option value=${k*1000}${k*1000===MNR?' selected':''}>${k} كم</option>`).join('')}</select></label><div id=mnlist></div></details><div class=bar><button class=sec data-act=mexport>تصدير نتائج التصفية (CSV)</button></div><div id=mnoloc></div>`};

function buildMap(el){
 LMAP=L.map(el,{preferCanvas:true,minZoom:3,maxZoom:19,zoomSnap:1}).setView(MS.c,MS.z);TILE_ERR=0;
 LREND=L.canvas({padding:.5,tolerance:6});
 /* حارس: إزالة علامات التجميع ثم هدم الخريطة قد يترك رسماً مؤجَّلاً (rAF) يصل بعد حذف سياق canvas ← «reading 'save'». نتجاهله إن لم يعد الـrenderer على خريطة (على مثيلنا فقط، لا تعديل في مكتبة Leaflet). */
 {const rd=LREND._redraw;LREND._redraw=function(){if(this._ctx&&this._map)return rd.apply(this,arguments);this._redrawRequest=null}}
 LTILE=L.tileLayer(OSM_URL,{maxZoom:19,attribution:'&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a>'});
 LBLANK=L.layerGroup();
 (MF.base==='none'?LBLANK:LTILE).addTo(LMAP);
 L.control.layers({'خريطة الشوارع (OpenStreetMap)':LTILE,'بدون خلفية (دون إنترنت)':LBLANK},null,{position:'topright'}).addTo(LMAP);
 L.control.scale({imperial:false,position:'bottomleft'}).addTo(LMAP);
 LTILE.on('tileerror',()=>{TILE_ERR++;mapNote()});LTILE.on('tileload',()=>{if(TILE_ERR){TILE_ERR=0;mapNote()}});
 LMAP.on('baselayerchange',e=>{MF.base=e.layer===LBLANK?'none':'osm';mapNote()});
 LMAP.on('moveend',()=>{const c=LMAP.getCenter();MS.c=[c.lat,c.lng];MS.z=LMAP.getZoom()});
 LMAP.on('click',onMapClick);LMAP.on('moveend',vwSoon);
 LGRP=L.markerClusterGroup({maxClusterRadius:50,showCoverageOnHover:false,spiderfyOnMaxZoom:true,zoomToBoundsOnClick:true,iconCreateFunction:clIcon}).addTo(LMAP);LAREA=L.layerGroup().addTo(LMAP);LME=L.layerGroup().addTo(LMAP);LROUTE=L.layerGroup().addTo(LMAP);
 if(typeof ResizeObserver!=='undefined'){LRO=new ResizeObserver(()=>LMAP&&LMAP.invalidateSize());LRO.observe(el)}
 setTimeout(()=>LMAP&&LMAP.invalidateSize(),0)}
/* مجموعة التجميع تؤجّل تنظيف ما بعد حركة التقريب (≈300ms): نُنهي الطابور قبل المسح/الهدم كي لا يعمل على خريطة محذوفة */
const clFlush=(clear)=>{try{if(LGRP&&LGRP._queue){clearTimeout(LGRP._queueTimeout);LGRP._queueTimeout=null;if(clear)LGRP._queue.length=0;else LGRP._processQueue()}}catch{}};
function destroyMap(){try{if(LRO){LRO.disconnect();LRO=null}clFlush(true);if(LMAP)LMAP.remove()}catch{}LMAP=LGRP=LAREA=LME=LROUTE=LSEL=LTILE=LBLANK=LREND=null;MARK.clear()}

function onMapClick(e){
 if(MOVE){const id=MOVE,ll=e.latlng.wrap();
  if(confirm('تعيين موقع العميل هنا؟\n'+ll.lat.toFixed(5)+', '+ll.lng.toFixed(5))){MOVE=null;core.update('customers',id,{lat:ll.lat,lng:ll.lng}).then(r=>{if(r.err)return toast(r.err,1);toast('تم تحديث الموقع');SELID=id;MS.fit=true;render()})}
  return}
 if(ATOOL)return areaClick(e.latlng.wrap());
 if(DRAG)return;                  /* نقل موقع معلّق: لا نفتح شيئاً */
 if(SELID){deselect();return}        /* النقرة الأولى على فراغ تُغلق بطاقة العميل فقط */
 if(LGRP&&LGRP._spiderfied)return;   /* نقرة تطوي علامات منشورة (spiderfy) */
 const ll=e.latlng.wrap();openForm(null,{lat:+ll.lat.toFixed(6),lng:+ll.lng.toFixed(6)})}   /* 3.4: إضافة عميل بالنقر على فراغ: النموذج الحالي وإحداثيات مُعبأة، ولا سجل قبل «حفظ» */
function deselect(){SELID=null;DRAG=null;if(LSEL&&LMAP){LMAP.removeLayer(LSEL);LSEL=null}const c=$('#mcard');if(c)c.innerHTML=''}
const tipEl=t=>{const d=document.createElement('div');d.textContent=t;return d};

function cardHtml(c){return`<button class="sec mclose" data-act=mclose aria-label="إغلاق">✕</button><b>${esc(c.name)}</b><div class=muted>${esc([c.sector,c.district,c.class,c.status].filter(Boolean).join(' · '))}</div><div class=muted>${esc(c.address||'')} ${c.phone?`<a href="tel:${esc(c.phone)}">${esc(c.phone)}</a>`:''}</div>
 <div class=bar><a class=btn style="margin:0;flex:1 1 100%" href="${gmUrl({lat:numLL(c.lat),lng:numLL(c.lng)})}" target=_blank rel=noopener>فتح في Google Maps</a><button data-act=prof data-id=${c.id}>ملف العميل</button><button data-act=vnew data-id=${c.id}>تسجيل زيارة</button><button class=sec data-act=onew data-id=${c.id}>طلبية جديدة</button><button class=sec data-act=mvloc data-id=${c.id}>تعديل الموقع</button><button class=sec data-act=edit data-id=${c.id}>تعديل العميل</button></div>`}
function selectCust(id,pan){const c=MV.find(x=>x.id===id);if(!c||!LMAP)return deselect();SELID=id;
 const ll=L.latLng(c._lat,c._lng);if(pan===true)revealMarker(MARK.get(id),ll);if(LSEL)LMAP.removeLayer(LSEL);DRAG=null;LSEL=L.marker(ll,{icon:new L.Icon.Default(),draggable:true,keyboard:false,zIndexOffset:1000}).addTo(LMAP);
 const card=$('#mcard');card.innerHTML=cardHtml(c);
 const pin=LSEL;pin.on('dragstart',()=>{DRAG={id:c.id,orig:[c._lat,c._lng],ll:[c._lat,c._lng]};dragPanel(c,false)});
 pin.on('drag',e=>{if(!DRAG)return;const p=e.target.getLatLng();DRAG.ll=[p.lat,p.lng];const t=$('#mdrag');if(t)t.textContent=fmtLL(DRAG.ll)});
 pin.on('dragend',()=>{if(!DRAG)return;const p=pin.getLatLng().wrap();DRAG.ll=[p.lat,p.lng];dragPanel(c,true)});
 if(pan!==false){const el=LMAP.getContainer(),p=LMAP.latLngToContainerPoint(ll),W=el.clientWidth,H=el.clientHeight,vis=H-card.offsetHeight-34;   /* ارفع العميل فوق البطاقة إن كانت تغطيه */
  if(p.y>vis-30||p.y<40||p.x<24||p.x>W-24)LMAP.panBy([p.x-W/2,p.y-Math.max(60,vis/2)],{animate:false})}}
EXT.mclose=()=>deselect();
const fmtLL=l=>l[0].toFixed(6)+', '+l[1].toFixed(6);
function dragPanel(c,done,msg){const card=$('#mcard');if(!card||!DRAG)return;
 card.innerHTML=`<button class="sec mclose" data-act=mclose aria-label="إغلاق">✕</button><b>${esc(c.name)}</b><div class=muted>الموقع الجديد (مؤقت، لم يُحفظ): <span id=mdrag dir=ltr>${fmtLL(DRAG.ll)}</span></div>`+
  (done?`<div class=bar><button data-act=dsave>حفظ الموقع الجديد</button><button class=sec data-act=dcancel>إلغاء</button></div>`:'<div class=muted>أفلت الدبوس في الموقع الجديد…</div>')+(msg?`<div class=warn>${esc(msg)}</div>`:'')}
/* إلغاء/فشل: أعد الدبوس لموقعه الأصلي دون أي تغيير في البيانات */
function dragRevert(msg){if(!DRAG)return;const c=MV.find(x=>x.id===DRAG.id);if(LSEL)LSEL.setLatLng(DRAG.orig);DRAG=null;const card=$('#mcard');if(card&&c)card.innerHTML=cardHtml(c)+(msg?`<div class=warn>${esc(msg)}</div>`:'')}
EXT.dcancel=()=>dragRevert();
EXT.dsave=async()=>{if(!DRAG||DRAG.busy)return;DRAG.busy=true;const{id,ll}=DRAG;let r;
 try{r=await core.update('customers',id,{lat:ll[0],lng:ll[1]})}catch(e){r={err:'تعذر حفظ الموقع: '+(e&&e.message?e.message:e)}}
 if(!r||r.err){if(DRAG)DRAG.busy=false;return dragRevert((r&&r.err)||'تعذر حفظ الموقع')}
 DRAG=null;toast('تم تحديث الموقع');SELID=id;await refreshMap()};
function refreshMap(){return initMap()}

async function initMap(){let el=$('#lmap');if(!el)return;
 if(typeof L==='undefined'){el.innerHTML='<div class=warn>تعذر تحميل مكتبة الخريطة (vendor/leaflet). أعد تحميل الصفحة.</div>';return}
 const all=await core.list('customers'),st=await core.getS('statuses'),cls=await core.getS('classes'),vm=vmap(await core.allVisits()),cad=await core.getS('cadence'),td=today(),needVal=!!(MF.buy||(MF.min!==''&&MF.min!=null)||(MF.max!==''&&MF.max!=null)),
  ctx=needVal?(await custX()).ctx:{vm,cad,today:td,val:()=>0,lastDone:()=>null},
  pl=MF.vf==='plan'?await core.getPlan(S.pd||td):null,pos=new Map(pl?pl.items.map((i,k)=>[i.customerId,k+1]):[]);
 if($('#lmap')!==el)return;   /* أُعيد رسم الصفحة أثناء الانتظار: النداء الأحدث يتولى الأمر */
 const pass=c=>{if(!matchFilter(c,MF,ctx))return false;
  if(MF.vf){const inf=dueInfo(c,vm.get(c.id),cad,td);if(MF.vf==='never'&&inf.kind!=='never')return false;if(MF.vf==='late'&&!(inf.late>0))return false;if(MF.vf==='month'&&!(inf.lastDone&&inf.lastDone.slice(0,7)===td.slice(0,7)))return false;if(MF.vf==='plan'&&!pos.has(c.id))return false}return true};
 const F=all.filter(pass);MALL=F;const fn=$('#mfn');if(fn)fn.textContent=critCount(MFK());MV=F.filter(validLL).map(c=>({...c,_lat:numLL(c.lat),_lng:numLL(c.lng)}));
 const none=F.filter(c=>!hasLL(c)),bad=F.filter(c=>hasLL(c)&&!validLL(c));
 $('#mmove').innerHTML=MOVE?'اضغط على الموقع الصحيح للعميل على الخريطة · <a href=# data-act=mvcancel>إلغاء</a>':'';
 $('#mcount').textContent=MV.length+' على الخريطة · '+none.length+' بلا موقع'+(bad.length?' · '+bad.length+' إحداثياتهم غير صالحة':'');
 const rowOf=(c,why)=>`<div class=row><div class=t><b>${esc(c.name)}</b>${why?` <span class=tag>${why}</span>`:''}<div class=muted>${esc(c.district||c.address||'')}</div></div><button data-act=mvloc data-id=${c.id}>تحديد</button><button class=sec data-act=edit data-id=${c.id}>تعديل</button></div>`,rows=[...none.map(c=>rowOf(c,'')),...bad.map(c=>rowOf(c,'إحداثيات غير صالحة'))];
 $('#mnoloc').innerHTML=`<details><summary>عملاء بلا موقع (${rows.length})</summary><p class=muted>لا تُرسم هذه الأسماء على الخريطة ولا تُخمَّن مواقعها. حدّد الموقع بالنقر على الخريطة أو عدّل الإحداثيات.</p>${rows.slice(0,60).join('')}${rows.length>60?'<p class=muted>… و'+(rows.length-60)+' آخرون: ابحث بالاسم</p>':''}</details>`;
 if(LMAP&&LMAP.getContainer()!==el)destroyMap();
 if(!LMAP)buildMap(el);
 el.classList.toggle('leaflet-crosshair',!!(MOVE||ATOOL));AHI=false;
 clFlush();LGRP.clearLayers();MARK.clear();if(LSEL){LMAP.removeLayer(LSEL);LSEL=null}
CST=st;CCL=cls;const col=colorOf,arr=[];
 for(const c of MV){const m=L.circleMarker([c._lat,c._lng],{renderer:LREND,radius:9,weight:2,color:'#fff',fillColor:col(c),fillOpacity:.95,bubblingMouseEvents:false});
  m.on('click',ev=>{L.DomEvent.stopPropagation(ev);if(MOVE||ATOOL)return onMapClick(ev);selectCust(c.id)});
  if(pos.has(c.id))m.bindTooltip(tipEl(pos.get(c.id)+'. '+c.name),{permanent:true,direction:'right',offset:[10,0],className:'mtip'});else m.bindTooltip(tipEl(c.name),{direction:'top',offset:[0,-8],className:'mtip'});
  arr.push(m);MARK.set(c.id,m)}
 LGRP.addLayers(arr);
 if(!MS.fit&&MV.length){MS.fit=true;LMAP.fitBounds(L.latLngBounds(MV.map(c=>[c._lat,c._lng])),{padding:[40,40],maxZoom:16,animate:false})}
 if(SELID){if(MV.some(c=>c.id===SELID))selectCust(SELID,false);else deselect()}
 mapNote();updateView();drawMe();updateNear();drawArea();updateArea();drawRoute(false);if(MYLOC&&!GPSBUSY)gpsMsg(locText())}

/* 4.4: خط مسار خطة اليوم وأرقام التسلسل. طبقة مستقلة غير تفاعلية: لا تدخل MARK/MV ولا التجميع ولا الأدوات، وتُرسم فقط عند التفعيل. تعرض الخطة كاملة بصرف النظر عن فلاتر الخريطة. */
async function drawRoute(fit){const lay=LROUTE,k=++RTK,msg=$('#mrtmsg');if(!lay||!LMAP)return;lay.clearLayers();
 const setMsg=(t,bad)=>{if(msg&&k===RTK){msg.textContent=t;msg.className=bad?'warn':'muted'}};
 if(!RTON){setMsg('');return}
 const date=S.pd||today(),p=await core.getPlan(date);if(k!==RTK||LROUTE!==lay)return;
 if(!p||!p.items.length){setMsg('لا خطة لهذا اليوم: لا مسار للعرض.',true);return}
 const vm=vmap(await core.allVisits()),cs=await Promise.all(p.items.map(i=>core.get('customers',i.customerId)));if(k!==RTK||LROUTE!==lay)return;
 const pts=[],items=[];let nol=0;
 p.items.forEach((it,i)=>{const c=cs[i];if(!c||c.deletedAt||!validLL(c)){nol++;return}const ll=[numLL(c.lat),numLL(c.lng)];pts.push(ll);items.push({n:i+1,name:c.name,ll,done:(vm.get(c.id)||[]).some(v=>v.date===date)})});
 const[kmh,vmin,ret]=await Promise.all([core.getS('driveKmh'),core.getS('visitMin'),core.getS('routeReturn')]),gps0=MYLOC?[MYLOC.lat,MYLOC.lng]:null;if(k!==RTK||LROUTE!==lay)return;
 /* 4.5: أضلاع المسار (مسافة بين كل محطتين) من دالة المشي الموحّدة، وضلع العودة عند تفعيل «العودة» وصلاحية الانطلاق */
 const cl=p.items.map((_,i)=>cs[i]||{}),chk=ret?retStartChk(cl,{isDone:x=>!!x.id&&(vm.get(x.id)||[]).some(v=>v.date===date)}):null,closed=!!(chk&&chk.ok),gps=closed?chk.start:gps0,RLG=routeLegs(cl,{start:gps,closed}),mid=(a,b)=>[(a[0]+b[0])/2,(a[1]+b[1])/2],nLeg=RLG.legs.filter(l=>l.kind!=='return').length,showLbl=nLeg<=40;
 const lbl=(ll,km,ret2)=>L.marker(ll,{interactive:false,keyboard:false,zIndexOffset:450,icon:L.divIcon({className:'rtl'+(ret2?' rtr':''),html:'<span>'+(ret2?'↩ ':'')+km.toFixed(1)+'</span>',iconSize:[48,18]})}).addTo(lay);
 if(pts.length>1)L.polyline(pts,{renderer:LREND,interactive:false,color:'#1d4ed8',weight:4,opacity:.8,lineJoin:'round'}).addTo(lay);
 if(gps&&pts.length)L.polyline([gps,pts[0]],{renderer:LREND,interactive:false,color:'#1d4ed8',weight:3,opacity:.7,dashArray:'6 8'}).addTo(lay);
 for(const x of items)L.marker(x.ll,{interactive:false,keyboard:false,zIndexOffset:600,icon:L.divIcon({className:'rtn'+(x.done?' rtd':''),html:'<span>'+x.n+'</span>',iconSize:[30,30]})}).addTo(lay);
 for(const l of RLG.legs){if(l.kind==='return'){const a=_geo(cl[l.prev]),b=gps||RLG.legs.length&&_geo(cl[cl.findIndex(x=>_geo(x))]);if(a&&b){L.polyline([a,b],{renderer:LREND,interactive:false,color:'#b45309',weight:3,opacity:.85,dashArray:'3 7'}).addTo(lay);if(showLbl)lbl(mid(a,b),l.km,true)}}
  else if(showLbl){const a=l.kind==='start'?gps:_geo(cl[l.prev]),b=_geo(cl[l.i]);if(a&&b)lbl(mid(a,b),l.km,false)}}
 const st=routeStats(cl,{start:gps,driveKmh:kmh,visitMin:vmin,closed});
 setMsg(`مسار خطة ${date}: ${pts.length} نقطة على الخريطة · مسافة تقديرية ${st.estKm.toFixed(1)} كم${gps?' (من موقعي)':''}${closed?' (تشمل العودة '+(RLG.returnM/1000*ROADF).toFixed(1)+' كم)':''}${nol?' · '+nol+' بلا موقع غير مرسومين':''}${showLbl?'':' · تسميات المسافات بين المحطات مخفية (أكثر من 40 ضلعاً)'}${ret&&!closed?' · العودة مفعّلة لكن لم تُحسب: '+chk.err:''}`,ret&&!closed);
 if(fit&&pts.length)LMAP.fitBounds(L.latLngBounds(gps?[gps,...pts]:pts),{padding:[40,40],maxZoom:15,animate:false})}
EXT.mrt=()=>{RTON=!RTON;const b=$('#mrt');if(b){b.className=RTON?'':'sec';b.textContent=RTON?'إخفاء مسار الخطة':'إظهار مسار خطة اليوم';b.setAttribute('aria-pressed',RTON)}drawRoute(true)};

/* موقعي الحالي (GPS) والأقرب مني */
const GPS_MSG={1:'تم رفض إذن الموقع. اسمح للموقع بالوصول إلى موقعك من إعدادات المتصفح (رمز القفل بجانب العنوان) ثم اضغط «موقعي» مجدداً.',2:'تعذر تحديد موقعك: لا إشارة GPS أو خدمة الموقع معطّلة على الجهاز.',3:'انتهت مهلة تحديد الموقع. فعّل GPS وجرّب مكاناً مكشوفاً ثم أعد المحاولة.'};
const fmtD=m=>m<950?Math.max(10,Math.round(m/10)*10)+' م':(m/1000).toFixed(1)+' كم';
const hhmm=t=>new Date(t).toLocaleTimeString('ar-SA-u-nu-latn',{hour:'2-digit',minute:'2-digit'});
function gpsMsg(t,bad){const e=$('#mgps');if(!e)return;e.textContent=t;e.className=bad?'warn':'muted'}
const locText=()=>'موقعك ±'+Math.round(MYLOC.acc)+' م · '+hhmm(MYLOC.t)+(MYLOC.acc>200?' · الدقة منخفضة، المسافات تقريبية':'');
function drawMe(){if(!LME||!LMAP)return;LME.clearLayers();if(!MYLOC)return;const ll=[MYLOC.lat,MYLOC.lng];
 L.circle(ll,{radius:MNR,renderer:LREND,color:'#2563eb',weight:1,dashArray:'6 6',fill:false,interactive:false}).addTo(LME);
 L.circle(ll,{radius:Math.min(MYLOC.acc||0,5000),renderer:LREND,color:'#2563eb',weight:1,fillColor:'#2563eb',fillOpacity:.12,interactive:false}).addTo(LME);
 L.circleMarker(ll,{renderer:LREND,radius:8,color:'#fff',weight:3,fillColor:'#2563eb',fillOpacity:1,interactive:false}).addTo(LME)}
function updateNear(){const box=$('#mnlist'),n=$('#mnn');if(!box)return;
 if(!MYLOC){MNEAR=[];if(n)n.textContent='0';box.innerHTML='<p class=muted>اضغط «موقعي» لعرض أقرب العملاء إليك.</p>';return}
 MNEAR=nearby(MV,[MYLOC.lat,MYLOC.lng],MNR,x=>[x._lat,x._lng]);if(n)n.textContent=MNEAR.length;
 box.innerHTML=MNEAR.length?`<p class=muted>${MNEAR.length} عميل ضمن ${MNR/1000} كم من موقعك (ضمن الفلاتر الحالية). الأقرب: ${esc(MNEAR[0].x.name)} (${fmtD(MNEAR[0].d)}).</p>`+MNEAR.slice(0,50).map(r=>`<div class=row><div class=t><b>${esc(r.x.name)}</b><div class=muted>${esc([r.x.district,r.x.sector].filter(Boolean).join(' · '))} · ${fmtD(r.d)}</div></div><button data-act=mvgo data-id=${r.x.id}>عرض</button><a class=btn style="margin:0" href="https://www.google.com/maps/dir/?api=1&destination=${r.x._lat},${r.x._lng}&travelmode=driving" target=_blank rel=noopener>اتجاهات</a></div>`).join('')+(MNEAR.length>50?`<p class=muted>يُعرض أقرب 50 من ${MNEAR.length}. صغّر النطاق لتضييق القائمة.</p>`:''):`<p class=muted>لا عملاء ضمن ${MNR/1000} كم من موقعك ضمن الفلاتر الحالية. وسّع النطاق أو عدّل الفلاتر. (العملاء بلا موقع صالح لا يظهرون هنا.)</p>`}
document.addEventListener('change',e=>{if(e.target.id==='mnr'){MNR=+e.target.value||5000;drawMe();updateNear()}});
EXT.mloc=()=>{if(GPSBUSY)return;
 if(!navigator.geolocation)return gpsMsg('هذا المتصفح لا يدعم تحديد الموقع.',1);
 if(window.isSecureContext===false)return gpsMsg('تحديد الموقع يعمل فقط على اتصال آمن (HTTPS).',1);
 GPSBUSY=true;const b=$('#mlocb');if(b)b.disabled=true;gpsMsg('جارٍ تحديد موقعك…');
 const done=()=>{GPSBUSY=false;const x=$('#mlocb');if(x)x.disabled=false};
 navigator.geolocation.getCurrentPosition(p=>{done();const c=p&&p.coords;
  if(!c||!geoOk({lat:c.latitude,lng:c.longitude}))return gpsMsg('تعذر الحصول على موقع صالح من الجهاز. أعد المحاولة.',1);
  MYLOC={lat:c.latitude,lng:c.longitude,acc:Number.isFinite(c.accuracy)?c.accuracy:0,t:Date.now(),ft:p.timestamp};   /* ft = وقت الحصول على الموقع فعلاً (لا يُعرض؛ يستعمله فحص حداثة المسار المغلق فقط) */
  if(!LMAP)return;drawMe();updateNear();if(RTON)drawRoute(false);gpsMsg(locText());LMAP.setView([MYLOC.lat,MYLOC.lng],Math.max(LMAP.getZoom(),14),{animate:false});
  const d=$('#mnear');if(d)d.open=true},
  err=>{done();gpsMsg((err&&GPS_MSG[err.code])||'تعذر تحديد الموقع.',1)},
  {enableHighAccuracy:true,timeout:20000,maximumAge:0})};

/* قائمة «عملاء هذه الشاشة»: المعروضون ضمن حدود الخريطة الحالية مرتبين بالأقرب لمركزها */
let VWT=null;const vwSoon=()=>{clearTimeout(VWT);VWT=setTimeout(updateView,120)};
function updateView(){const box=$('#mvlist');if(!box||!LMAP)return;const b=LMAP.getBounds(),c=LMAP.getCenter();
 MVIEW=MV.filter(x=>b.contains([x._lat,x._lng])).map(x=>({...x,_d:LMAP.distance(c,[x._lat,x._lng])})).sort((p,q)=>p._d-q._d);
 const n=$('#mvn');if(n)n.textContent=MVIEW.length;const km=m=>m<950?Math.round(m/10)*10+' م':(m/1000).toFixed(1)+' كم';
 box.innerHTML=MVIEW.length?`<div class=bar><button class=sec data-act=mvselect>تحديد كل عملاء الشاشة (${MVIEW.length}) للتعديل الجماعي</button></div>`+MVIEW.slice(0,40).map(x=>`<div class=row><div class=t><b>${esc(x.name)}</b><div class=muted>${esc([x.district,x.sector].filter(Boolean).join(' · '))} · ${km(x._d)} من مركز الشاشة</div></div><button data-act=mvgo data-id=${x.id}>عرض</button></div>`).join('')+(MVIEW.length>40?`<p class=muted>يُعرض أقرب 40 من ${MVIEW.length}. قرّب الخريطة لتضييق القائمة.</p>`:''):'<p class=muted>لا عملاء ضمن حدود الشاشة الحالية.</p>'}
EXT.mvgo=d=>selectCust(d.id,true);
EXT.mvselect=()=>{for(const x of MVIEW)S.sel.add(x.id);toast('حُدد '+MVIEW.length+' عميلاً. افتح «العملاء» للتعديل الجماعي (الحالة/التصنيف/القطاع)')};

/* الفلاتر المحفوظة (نفس مخزن شاشة العملاء) */
const MDEF=()=>({q:'',sector:'',class:'',status:'',district:'',city:'',priority:'',visit:'',buy:'',min:'',max:'',loc:'',custom:{}});
EXT.mfclear=()=>{Object.assign(MF,MDEF(),{vf:''});MS.fit=false;return render()};
EXT.mfapply=async d=>{const f=(await core.listFilters()).find(x=>x.id===d.id);if(!f)return;Object.assign(MF,MDEF(),f.criteria,{custom:{...(f.criteria.custom||{})},vf:''});MS.fit=false;return render()};
EXT.mfdel=async d=>{if(!confirm('حذف الفلتر المحفوظ؟'))return;await core.delFilter(d.id);return render()};
EXT.mfsave=async()=>{const cr=MFK();if(!critCount(cr))return toast('حدد فلتراً أو بحثاً أولاً');const n=prompt('اسم الفلتر؟');if(n===null)return;let r=await core.saveFilter(n,cr);
 if(r.err==='exists'){if(!confirm('يوجد فلتر بهذا الاسم. استبداله؟'))return;r=await core.saveFilter(n,cr,true)}if(r.err)return toast(r.err,1);toast('حُفظ الفلتر');return render()};

/* تصدير نتائج التصفية الحالية (كل المطابقين بما فيهم بلا موقع) */
const csvCell=v=>{v=String(v??'');if(/^[=+\-@\t\r]/.test(v))v="'"+v;return /[",\n\r]/.test(v)?'"'+v.replace(/"/g,'""')+'"':v};
const csvOut=(list,name)=>{const H=['الاسم','الجوال','القطاع','الحي','المدينة','التصنيف','الحالة','العنوان','خط العرض','خط الطول'];
 const rows=list.map(c=>[c.name,c.phone,c.sector,c.district,c.city,c.class,c.status,c.address,validLL(c)?numLL(c.lat):'',validLL(c)?numLL(c.lng):'']);
 const csv='\ufeff'+[H,...rows].map(r=>r.map(csvCell).join(',')).join('\r\n'),a=document.createElement('a');a.href=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));a.download=name+'-'+today()+'.csv';document.body.appendChild(a);a.click();setTimeout(()=>{URL.revokeObjectURL(a.href);a.remove()},500);toast('صُدِّر '+list.length+' عميلاً')};
EXT.mexport=()=>{if(!MALL.length)return toast('لا عملاء مطابقون للتصدير');csvOut(MALL,'customers-map')};


/* ===== الدفعة 3.2: تحديد بالدائرة والمضلع =====
   الحساب جغرافي (dist بالمتر / inPoly بالإحداثيات) لا بالبكسل؛ يعمل على MV أي العملاء المطابقين للفلاتر ولهم موقع صالح (بلا (0,0)). لا يعدّل أي بيانات. */
const AMS={few:'المضلع يحتاج 3 نقاط على الأقل',bad:'إحداثيات المضلع غير صالحة',flat:'النقاط على خط مستقيم: لا مساحة للمضلع',cross:'أضلاع المضلع متقاطعة: تراجع عن آخر نقطة أو أعد الرسم'};
const akmFmt=k=>(+k.toFixed(2)).toString().replace('.',',');
const parseKm=v=>{const n=Number(String(v).trim().replace(/[٠-٩]/g,d=>'٠١٢٣٤٥٦٧٨٩'.indexOf(d)).replace(/[٫,]/g,'.'));return Number.isFinite(n)&&n>=0.05&&n<=200?n:NaN};
function areaCalc(){AIN=[];if(!AREA)return;
 if(AREA.type==='circle')AIN=nearby(MV,AREA.c,AREA.r,x=>[x._lat,x._lng]).map(r=>({...r.x,_d:r.d}));
 else{const lt=AREA.pts.map(p=>p[0]),ln=AREA.pts.map(p=>p[1]),ctr=[(Math.min(...lt)+Math.max(...lt))/2,(Math.min(...ln)+Math.max(...ln))/2];
  AIN=MV.filter(x=>inPoly([x._lat,x._lng],AREA.pts)).map(x=>({...x,_d:dist(ctr,[x._lat,x._lng])})).sort((a,b)=>a._d-b._d)}}
function drawArea(){if(!LAREA||!LMAP)return;LAREA.clearLayers();const o={renderer:LREND,interactive:false};
 if(AREA){const st={...o,color:'#b45309',weight:3,fillColor:'#f59e0b',fillOpacity:.12};
  if(AREA.type==='circle'){L.circle(AREA.c,{...st,radius:AREA.r}).addTo(LAREA);L.circleMarker(AREA.c,{...o,radius:5,color:'#fff',weight:2,fillColor:'#b45309',fillOpacity:1}).addTo(LAREA)}
  else L.polygon(AREA.pts,st).addTo(LAREA)}
 if(ADRAW&&ADRAW.length){const pl={...o,color:'#0f766e',weight:3,dashArray:'6 6'};
  if(ADRAW.length>2)L.polyline([...ADRAW,ADRAW[0]],{...pl,weight:1,opacity:.6}).addTo(LAREA);L.polyline(ADRAW,pl).addTo(LAREA);
  ADRAW.forEach((p,i)=>L.circleMarker(p,{...o,radius:i?5:8,color:'#fff',weight:2,fillColor:i?'#0f766e':'#b45309',fillOpacity:1}).addTo(LAREA))}}
function hiArea(){if(!AREA&&!AHI)return;const ids=new Set(AIN.map(x=>x.id));for(const[id,m]of MARK)m.setStyle(ids.has(id)?{color:'#b45309',weight:4}:{color:'#fff',weight:2});AHI=!!AREA}
function updateArea(){const hint=$('#ahint');if(!hint)return;areaCalc();
 const tc=$('#atc'),tp=$('#atp');for(const[b,on]of[[tc,ATOOL==='circle'],[tp,ATOOL==='poly']])if(b){b.classList.toggle('tool-on',on);b.setAttribute('aria-pressed',on)}
 const cl=$('#acl');if(cl)cl.disabled=!(AREA||ATOOL);
 if(ATOOL==='circle')hint.innerHTML='<b>أداة الدائرة:</b> اضغط على الخريطة لتحديد '+(AREA&&AREA.type==='circle'?'المركز الجديد':'مركز الدائرة')+' · <a href=# data-act=atool data-t=circle>إلغاء الأداة</a>';
 else if(ATOOL==='poly'){const n=ADRAW?ADRAW.length:0;hint.innerHTML='<b>أداة المضلع:</b> اضغط على الخريطة لإضافة النقاط ('+n+' نقطة، 3 على الأقل) ثم «إنهاء».<div class=bar><button class=sec data-act=apundo'+(n?'':' disabled')+'>↩ تراجع عن آخر نقطة</button><button data-act=apfinish>✔ إنهاء وإغلاق المضلع</button><button class=sec data-act=atool data-t=poly>إلغاء الرسم</button></div>'+(AMSG?'<div class=warn>'+esc(AMSG)+'</div>':'')}
 else hint.innerHTML='';
 const sum=$('#asum'),n=$('#ann'),box=$('#alist');if(n)n.textContent=AIN.length;
 if(!AREA){if(sum)sum.innerHTML='';if(box)box.innerHTML='<p class=muted>لا توجد منطقة محددة. اختر «دائرة» أو «مضلع».</p>';hiArea();return}
 const what=AREA.type==='circle'?'دائرة نصف قطرها '+akmFmt(AREA.r/1000)+' كم':'مضلع من '+AREA.pts.length+' نقاط';
 if(sum)sum.innerHTML=AIN.length?`<div class=muted><b>${AIN.length}</b> عميلاً داخل ${what} (ضمن الفلاتر الحالية ومن لهم موقع صالح) · <a href=# data-act=aclear>مسح المنطقة</a></div>`:`<div class=warn>لا عملاء داخل ${what} ضمن الفلاتر الحالية. <a href=# data-act=aclear>مسح المنطقة</a></div>`;
 if(box){box.innerHTML=AIN.length?`<div class=bar><button class=sec data-act=asel>تحديد عملاء المنطقة (${AIN.length}) للتعديل الجماعي</button><button class=sec data-act=aexport>تصدير CSV لعملاء المنطقة</button></div>`+AIN.slice(0,50).map(x=>`<div class=row><div class=t><b>${esc(x.name)}</b><div class=muted>${esc([x.district,x.sector].filter(Boolean).join(' · '))} · ${fmtD(x._d)} ${AREA.type==='circle'?'من المركز':'من وسط المنطقة'}</div></div><button data-act=mvgo data-id=${x.id}>عرض</button></div>`).join('')+(AIN.length>50?`<p class=muted>تُعرض أقرب 50 من ${AIN.length}. التحديد الجماعي والتصدير يشملان الجميع.</p>`:''):'<p class=muted>لا عملاء داخل المنطقة ضمن الفلاتر الحالية.</p>'}
 hiArea()}
function areaClick(ll){if(!LMAP)return;
 if(ATOOL==='circle'){const km=parseKm($('#mar')?$('#mar').value:AKM);if(Number.isNaN(km))return toast('نصف القطر بين 0.05 و200 كم');AKM=km;AREA={type:'circle',c:[ll.lat,ll.lng],r:km*1000};ATOOL=null;AMSG='';
  const d=$('#marea');if(d)d.open=true}
 else if(ATOOL==='poly'){ADRAW=ADRAW||[];const l=ADRAW[ADRAW.length-1];
  if(l&&LMAP.latLngToContainerPoint(l).distanceTo(LMAP.latLngToContainerPoint(ll))<8)return;   /* نقرة مزدوجة/لمسة مكررة على نفس الموضع */
  ADRAW.push([ll.lat,ll.lng]);AMSG=''}
 LMAP.getContainer().classList.toggle('leaflet-crosshair',!!(MOVE||ATOOL));drawArea();updateArea()}
EXT.atool=d=>{if(!LMAP)return;if(MOVE){MOVE=null;const m=$('#mmove');if(m)m.innerHTML=''}
 if(ATOOL===d.t){ATOOL=null;ADRAW=null}else{ATOOL=d.t;ADRAW=d.t==='poly'?[]:null}AMSG='';
 LMAP.getContainer().classList.toggle('leaflet-crosshair',!!ATOOL);drawArea();updateArea()};
EXT.apundo=()=>{if(ADRAW&&ADRAW.length){ADRAW.pop();AMSG=''}drawArea();updateArea()};
EXT.apfinish=()=>{const is=polyIssue(ADRAW);if(is){AMSG=AMS[is];return updateArea()}
 AREA={type:'poly',pts:ADRAW.map(p=>[p[0],p[1]])};ATOOL=null;ADRAW=null;AMSG='';const d=$('#marea');if(d)d.open=true;
 LMAP.getContainer().classList.toggle('leaflet-crosshair',!!MOVE);drawArea();updateArea()};
EXT.aclear=()=>{AREA=null;ATOOL=null;ADRAW=null;AMSG='';if(LMAP)LMAP.getContainer().classList.toggle('leaflet-crosshair',!!MOVE);drawArea();updateArea()};
EXT.asel=()=>{for(const x of AIN)S.sel.add(x.id);toast('حُدد '+AIN.length+' عميلاً من المنطقة. افتح «العملاء» للتعديل الجماعي')};
EXT.aexport=()=>{if(!AIN.length)return toast('لا عملاء داخل المنطقة للتصدير');csvOut(AIN,'customers-area')};
document.addEventListener('input',e=>{if(!e.target||e.target.id!=='mar')return;const km=parseKm(e.target.value);
 if(Number.isNaN(km)){e.target.style.outline='2px solid #b42318';return}e.target.style.outline='';AKM=km;
 if(AREA&&AREA.type==='circle'){AREA.r=km*1000;drawArea();updateArea()}});


/* 3.3: تغيير «لوّن حسب» يعيد تلوين العلامات القائمة دون إعادة بناء الخريطة أو العلامات */
document.addEventListener('change',e=>{if(!e.target||e.target.id!=='mcb')return;CBY=e.target.value==='class'?'class':'status';if(!LMAP)return;
 for(const c of MV){const m=MARK.get(c.id);if(m)m.setStyle({fillColor:colorOf(c)})}
 if(LGRP)LGRP.refreshClusters();const l=$('#mleg');if(l)l.innerHTML=legendHtml(CST,CCL)});
