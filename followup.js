/* 4.8: مركز المتابعة الذكية وأولوية الزيارة + متابعات العميل (واجهة). المنطق في logic.js (fuCenter) والخدمات في data.js. */
const FU_TABS=[['prio','الأولوية'],['over','متأخرة'],['due','اليوم'],['up','قادمة'],['stale','لم تُزر'],['none','بلا موعد']];
const FU_EMPTY={prio:'لا عملاء مقترحون الآن.',over:'لا متابعات متأخرة.',due:'لا متابعات مستحقة اليوم.',up:'لا متابعات قادمة.',stale:'لا عملاء متأخرون عن الزيارة.',none:'كل العملاء لديهم موعد متابعة.'};
const FU_PAGE=50;let FUN=FU_PAGE,FUBUSY=false;
const fuGps=()=>typeof MYLOC!=='undefined'&&MYLOC&&Date.now()-MYLOC.t<=GPSMAX?[MYLOC.lat,MYLOC.lng]:null;
const fuHead=w=>`<b>${esc(w.name)}</b> <span class=muted>· ${w.code?'رقم '+esc(w.code):'بلا رقم'} · ${esc(w.district)||'بلا حي'} · ${w.class?'تصنيف '+esc(w.class):'بلا تصنيف'} · ${esc(w.status)||'بلا حالة'}</span>`;
const fuLastTxt=w=>w.last?`آخر زيارة فعلية: ${esc(w.last)} (قبل ${fuDays(w.since)})`:w.attempt?`لا توجد زيارة فعلية · آخر محاولة ${esc(w.attempt.date)} (${esc(w.attempt.outcome||'')})`:'لا توجد زيارة فعلية مسجلة';
const fuStTxt=(w)=>w.state==='overdue'?`<b style="color:var(--dn)">متأخرة منذ ${fuDays(w.days)}</b>`:w.state==='due'?'<b style="color:var(--wn)">مستحقة اليوم</b>':`قادمة بعد ${fuDays(w.days)}`;
/* 4.9: ملخص أعلى الخطة: عدد العملاء (لا البنود) وفق تعريف تبويبي «متأخرة» و«اليوم» في المركز، من fuCenter نفسها */
async function fuSummaryHtml(){try{const D=await core.fuCenter({from:fuGps()}),o=fuGroup(D.overdue).length,d=fuGroup(D.due).length;
 return`<div class=row data-act=tab data-k=fu data-fa=sum style="display:block;cursor:pointer"><b>المتابعات</b> · <span style="${o?'color:var(--dn);font-weight:700':''}">متأخرة ${o}</span> · <span style="${d?'color:var(--wn);font-weight:700':''}">مستحقة اليوم ${d}</span> ›<div class=muted>عدد العملاء (توقيت الرياض) — اضغط لفتح مركز المتابعة</div></div>`}catch(e){return'<div class=row style="display:block"><span class=muted>تعذّر حساب المتابعات</span></div>'}}
function fuPlanBtn(w,inPlan){return inPlan.has(w.id)?'<span class=muted>✓ في خطة اليوم</span>':`<button class=sec data-act=fuplan data-id=${w.id} data-r="${esc(w.reason||'')}">＋ خطة اليوم</button>`}
const fuAllTxt=w=>w.all&&w.all.length?`<div class=muted>المتابعات المفتوحة (${w.all.length}): ${w.all.map(x=>`${esc(x.due)} · ${esc(x.title)} [${FU_SRC[x.src]}${x.state==='overdue'?' — متأخرة':x.state==='due'?' — اليوم':''}]`).join(' | ')}</div>`:'<div class=muted>لا موعد متابعة محدد</div>';
const fuGroup=L=>{const m=new Map();L.forEach(w=>{if(!m.has(w.id))m.set(w.id,[]);m.get(w.id).push(w)});return[...m.values()]};
function fuItemHtml(w){const r=w.r,isT=r.src!=='reminder',src=`<span class=muted>[${FU_SRC[r.src]}]</span>`;
 return`<div style="margin-top:4px">${fuStTxt(w)} · موعد المتابعة: ${esc(r.due)} ${src}<div>${esc(r.title)}${r.note?` <span class=muted>(${esc(r.note)})</span>`:''}</div><div class=bar style="margin:2px 0">${isT?`<button class=sec data-act=futask data-id=${r.id}>إكمال</button><span class=muted>التعديل والتأجيل والإلغاء من الزيارة/الطلبية الأصلية</span>`:`<button class=sec data-act=fudone data-id=${r.id}>إكمال</button><button class=sec data-act=fupost data-id=${r.id}>تأجيل</button><button class=sec data-act=fuedit data-id=${r.id}>تعديل</button><button class=sec data-act=fucancel data-id=${r.id}>إلغاء</button>`}</div></div>`}
/* tab: over/due/up ⇒ ws مصفوفة بنود المتابعة لعميل واحد (بطاقة واحدة)، وغير ذلك ⇒ ws صف عميل واحد */
function fuRowHtml(tab,ws,inPlan,cm){const grp=tab==='over'||tab==='due'||tab==='up',w=grp?ws[0]:ws;let mid;
 if(grp)mid=ws.map(fuItemHtml).join('');
 else if(tab==='prio')mid=`<div><b>لماذا؟</b> ${esc(w.reason)}</div>${fuAllTxt(w)}`;
 else if(tab==='stale')mid=`<div>${esc(w.reason)}${w.limitSrc==='none'?'':w.limitSrc==='setting'?' <span class=muted>(حد الإعدادات)</span>':w.limitSrc==='freq'?' <span class=muted>(دورية هذا العميل)</span>':' <span class=muted>(دورية التصنيف)</span>'}</div>${fuAllTxt(w)}`;
 else mid=`<div class=muted>لا موعد متابعة محدد</div>`;
 const pr=grp?fuRowReason(tab,w):w.reason,btn=grp?'':`<button class=sec data-act=fuform data-c=${w.id}>＋ متابعة</button>`;
 return`<div class=row style="display:block">${fuHead(w)}<div class=muted>${fuLastTxt(w)}</div>${mid}<div class=bar style="margin-top:6px">${btn}${fuPlanBtn({...w,reason:pr},inPlan)}<button class=sec data-act=fugo data-id=${w.id}>ملف العميل</button></div><div class=bar data-fa=row style="margin-top:6px"><button data-act=fuvisit data-id=${w.id}>تسجيل زيارة</button>${(cu=>cu?fieldActs(cu,true):'')(cm&&cm.get(w.id))}</div></div>`}
const fuRowReason=(tab,w)=>tab==='over'?`متابعة متأخرة منذ ${fuDays(w.days)}: ${w.r.title} (${FU_SRC[w.r.src]})`:tab==='due'?`متابعة مستحقة اليوم: ${w.r.title} (${FU_SRC[w.r.src]})`:`متابعة قادمة ${w.r.due}: ${w.r.title} (${FU_SRC[w.r.src]})`;
Object.assign(views,{fu:async()=>{const td=rToday(),[D,p,cl]=await Promise.all([core.fuCenter({from:fuGps()}),core.getPlan(td),core.list('customers')]),cm=new Map(cl.map(c=>[c.id,c])),inPlan=new Set((p?p.items:[]).map(i=>i.customerId)),tab=S.fut||'prio',
  M={prio:D.priority,over:fuGroup(D.overdue),due:fuGroup(D.due),up:fuGroup(D.upcoming),stale:D.stale,none:D.none},L=M[tab]||[];
 let h=`<h3>مركز المتابعة</h3><p class=muted>اليوم (توقيت الرياض): ${td}. «زيارة فعلية» = زيارة مسجلة بنتيجة منفّذة؛ إضافة العميل للخطة أو فتح ملفه ليست زيارة.</p><div class=bar>${FU_TABS.map(([k,l])=>`<button class="${tab===k?'':'sec'}" data-act=fuview data-k=${k}>${l} (${M[k].length})</button>`).join('')}</div><div class=bar><button data-act=fuform>＋ متابعة جديدة</button></div>`;
 if(tab==='prio')h+='<p class=muted>الترتيب: المتابعات المتأخرة، ثم المستحقة اليوم، ثم التصنيف (A ثم B ثم C)، ثم الأقدم زيارة فعلية'+(fuGps()?'، ثم الأقرب إلى موقعي عند التساوي':'')+'. بلا أوزان أو معادلات.</p>';
 h+=L.slice(0,FUN).map(w=>fuRowHtml(tab,w,inPlan,cm)).join('')||`<p class=muted>${FU_EMPTY[tab]}</p>`;
 if(L.length>FUN)h+=`<div class=bar><button class=sec data-act=fumore>عرض المزيد (${L.length-FUN} متبقٍ)</button></div>`;return h}});
/* ---- نماذج ---- */
const fuV=id=>($('#'+id)||{}).value||'';
function fuFormOpen(cid,r){const td=rToday();openModal(`<h3>${r?'تعديل المتابعة':'متابعة جديدة'}</h3><label>سبب المتابعة / الهدف *<input id=fu_t value="${esc(r?r.title:'')}"></label><label>موعد المتابعة *<input type=date id=fu_d value="${esc(r?r.due:td)}" ${r?'':'min='+td}></label><label>ملاحظات (اختياري)<textarea id=fu_n>${esc(r?r.note||'':'')}</textarea></label><div class=bar><button data-act=fusave data-c=${cid} data-id="${r?r.id:''}">حفظ</button><button class=sec data-act=close>إلغاء</button></div>`)}
function fuPostOpen(r){openModal(`<h3>تأجيل المتابعة</h3><p>${esc(r.title)} · الموعد الحالي ${esc(r.due)}</p><label>الموعد الجديد *<input type=date id=fu_d min=${rToday()} value="${addDays(r.due>=rToday()?r.due:rToday(),1)}"></label><label>سبب التأجيل (اختياري)<input id=fu_w></label><p class=muted>يبقى سجل المتابعة الحالية بحالة «مؤجلة» وتُنشأ متابعة جديدة بالموعد الجديد.</p><div class=bar><button data-act=fupostok data-id=${r.id}>تأجيل</button><button class=sec data-act=close>إلغاء</button></div>`)}
Object.assign(EXT,{
 fuview:d=>{S.fut=d.k;FUN=FU_PAGE;render()},fumore:()=>{FUN+=FU_PAGE;render()},
 fugo:d=>goProf(d.id),
 fuform:d=>{if(d.c)return fuFormOpen(d.c);pickCust(id=>{if(id)fuFormOpen(id)})},
 fuedit:async d=>{const r=await core.get('reminders',d.id);if(!r||r.status!=='open')return toast('المتابعة غير مفتوحة');fuFormOpen(r.customerId,r)},
 fusave:async d=>{if(FUBUSY)return;FUBUSY=true;try{const p={title:fuV('fu_t'),due:fuV('fu_d'),note:fuV('fu_n')},r=d.id?await core.editReminder(d.id,p):await core.addReminder({customerId:d.c,...p});if(r.err)return toast(r.err,1);closeModal();toast(d.id?'تم تعديل المتابعة':'تمت إضافة المتابعة');render()}finally{FUBUSY=false}},
 fudone:async d=>{if(FUBUSY)return;FUBUSY=true;try{let r;try{r=await core.closeReminder(d.id,'done','')}catch(e){toast('تعذّر إكمال المتابعة؛ تحقق من حالتها في القائمة');return render()}if(!r||r.err)return toast((r&&r.err)||'تعذّر إكمال المتابعة');toast('تم إكمال المتابعة');render()}finally{FUBUSY=false}},
 fucancel:async d=>{if(!confirm('إلغاء هذه المتابعة؟ يبقى سجلها في السجل بحالة «ملغاة».'))return;if(FUBUSY)return;FUBUSY=true;try{let r;try{r=await core.closeReminder(d.id,'cancelled','')}catch(e){toast('تعذّر إلغاء المتابعة؛ تحقق من حالتها في القائمة');return render()}if(!r||r.err)return toast((r&&r.err)||'تعذّر إلغاء المتابعة');toast('أُلغيت المتابعة');render()}finally{FUBUSY=false}},
 fupost:async d=>{const r=await core.get('reminders',d.id);if(!r||r.status!=='open')return toast('المتابعة غير مفتوحة');fuPostOpen(r)},
 fupostok:async d=>{if(FUBUSY)return;FUBUSY=true;try{let r;try{r=await core.postponeReminder(d.id,fuV('fu_d'),fuV('fu_w'))}catch(e){return toast('تعذّر التأجيل ولم يتغيّر شيء')}if(!r||r.err)return toast((r&&r.err)||'تعذّر التأجيل ولم يتغيّر شيء');closeModal();toast('تم التأجيل');render()}finally{FUBUSY=false}},
 futask:async d=>{if(FUBUSY)return;FUBUSY=true;try{let r;try{r=await core.completeTask(d.id,'')}catch(e){toast('تعذّر إكمال المهمة؛ تحقق من حالتها في القائمة');return render()}if(!r||r.err)return toast((r&&r.err)||'تعذّر إكمال المهمة');toast('أُغلقت المهمة');render()}finally{FUBUSY=false}},
 /* 4.9: تسجيل زيارة من المركز: يفحص زيارة اليوم أولاً (الزيارات المتعددة مدعومة، فيُطلب تأكيد صريح) ثم يستدعي openVisit نفسها: ضمن خطة اليوم ⇒ planId، وإلا غير مخططة */
 fuvisit:async d=>{if(FUBUSY)return;FUBUSY=true;try{const td=today(),[p,ctx]=await Promise.all([core.getPlan(td),core.ctx()]),vs=(ctx.vm.get(d.id)||[]).filter(v=>v.date===td);
  if(!ctx.custs.some(c=>c.id===d.id))return toast('العميل غير موجود');
  if(vs.length&&!confirm('سُجّلت لهذا العميل زيارة اليوم ('+vs.map(v=>v.outcome).join('، ')+'). هل تريد تسجيل زيارة إضافية؟'))return;
  const inP=!!(p&&p.items.some(i=>i.customerId===d.id));await openVisit(inP?{custId:d.id,planId:p.id||'p'+td}:{custId:d.id,unplanned:true})}catch(e){toast('تعذّر فتح نموذج الزيارة')}finally{FUBUSY=false}},
 /* قبل الإضافة: يُعرض سبب الاقتراح وأي تنبيه، ولا تُضاف إلا بتأكيد صريح */
 fuplan:async d=>{const td=rToday(),[c,p,ctx]=await Promise.all([core.get('customers',d.id),core.getPlan(td),core.ctx()]);if(!c)return toast('العميل غير موجود');
  const inP=!!(p&&p.items.some(i=>i.customerId===c.id)),exec=(ctx.vm.get(c.id)||[]).some(v=>v.date===td),W=[];
  if(!geoOk(c))W.push('بلا موقع صالح: سيُضاف إلى الخطة لكنه لا يدخل حساب المسافة ويبقى في آخر القائمة.');if(c.status==='متوقف')W.push('حالته «متوقف».');
  openModal(`<h3>إضافة إلى خطة اليوم (${td})</h3><p><b>${esc(c.name)}</b></p><p><b>سبب الاقتراح:</b> ${esc(d.r||'إضافة يدوية من مركز المتابعة')}</p>${W.map(x=>`<div class=warn>${x}</div>`).join('')}${inP?'<div class=warn>العميل في خطة اليوم مسبقاً.</div>':''}${exec?'<div class=warn>سُجلت له زيارة اليوم.</div>':''}<p class=muted>يُضاف في نهاية الخطة دون تغيير ترتيب العملاء الموجودين ودون تحسين تلقائي للمسار.</p><div class=bar><button data-act=fuplanok data-id=${c.id} data-r="${esc(d.r||'')}" ${inP||exec?'disabled':''}>إضافة</button><button class=sec data-act=close>إلغاء</button></div>`)},
 fuplanok:async d=>{if(FUBUSY)return;FUBUSY=true;try{const r=await core.planAddChecked(rToday(),d.id,d.r||'من مركز المتابعة');if(r.err)return toast(r.err,1);closeModal();toast('أُضيف إلى نهاية خطة اليوم');render()}finally{FUBUSY=false}}
});
/* ---- كتلة المتابعات في ملف العميل (السجل الكامل: قادمة ومكتملة وملغاة ومؤجلة) ---- */
function fuProfBlock(rems,cid){const td=rToday(),L=fuLive(rems).sort((x,y)=>(y.due||'').localeCompare(x.due||'')||String(y.createdAt||'').localeCompare(String(x.createdAt||'')));
 return`<h4>المتابعات وسجلها</h4>`+(L.map(r=>{const st=fuState(r,td),op=r.status==='open';
  return`<div class=row2><span>${esc(r.due)} · ${esc(r.title)}${r.note?` <span class=muted>(${esc(r.note)})</span>`:''} <b>${op&&st==='overdue'?'<span style="color:var(--dn)">':'<span>'}${FU_ST[st]||''}</span></b>${r.prevId?' <span class=muted>(مؤجلة من موعد سابق)</span>':''}${r.status==='postponed'?' <span class=muted>(استُبدلت بموعد جديد)</span>':''}</span>${op?`<span class=bar style="margin:0"><button class=sec data-act=fudone data-id=${r.id}>إكمال</button><button class=sec data-act=fupost data-id=${r.id}>تأجيل</button><button class=sec data-act=fuedit data-id=${r.id}>تعديل</button><button class=sec data-act=fucancel data-id=${r.id}>إلغاء</button></span>`:''}</div>`}).join('')||'<div class=muted>لا متابعات مسجلة.</div>')+`<div class=bar><button class=sec data-act=fuform data-c=${cid}>＋ متابعة</button></div>`}

/* ---- إعداد واحد اختياري: حدّ «لم تُزر منذ فترة». فارغ = دورية العميل نفسه (freq) ثم دورية تصنيفه من الإعدادات ---- */
const _setFu=views.set;views.set=async()=>await _setFu()+`<h3>المتابعة والأولوية</h3><label>اعتبار العميل متأخراً عن الزيارة بعد (يوماً) — اتركه فارغاً لاستعمال دورية العميل/تصنيفه<input type=number min=1 max=365 data-s=staleDays value="${esc(String(await core.getS('staleDays')??''))}"></label>`;

/* 4.12: عدّاد المتابعات على شريط التنقل (زر «المزيد» يفتح مركز المتابعة): متأخرة (أحمر) وإلا مستحقة اليوم (كهرماني). مؤجَّل وغير حاجب للرسم؛ يُهمل النداء الأقدم */
let NBT=0;async function navBadgesNow(){const n=++NBT;try{const D=await core.fuCenter({from:fuGps()}),o=fuGroup(D.overdue).length,d=fuGroup(D.due).length;if(n!==NBT)return;const b=document.querySelector('nav [data-k=more]');if(!b)return;let e=b.querySelector('.bdg');if(o+d===0){if(e)e.remove();b.setAttribute('aria-label','المزيد');return}if(!e){e=document.createElement('span');e.className='bdg';b.append(e)}e.textContent=(o+d)>99?'99+':String(o+d);e.classList.toggle('due',!o);b.setAttribute('aria-label','المزيد: متأخرة '+o+' ومستحقة اليوم '+d)}catch{}}
const navBadges=debounce(navBadgesNow,300);   /* مؤجَّل 300ms: لا ينافس الرسم، ويُحسب مرة واحدة عند توالي render */
