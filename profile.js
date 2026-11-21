/* profile.js — منطق صرف للمرحلة 2 (بلا تخزين ولا واجهة): إحصاءات العميل، التوصيات، قواعد التصنيف، الفلاتر، البحث الشامل.
   كل رقم يُحسب من الطلبيات والزيارات الفعلية عند الطلب ولا يُخزَّن (فلا تتكرر البيانات ولا تتعارض). تعتمد على logic.js. */
const PRIORITIES=[{k:'high',n:'عالية'},{k:'med',n:'متوسطة'},{k:'low',n:'منخفضة'}];
const prioName=k=>(PRIORITIES.find(p=>p.k===k)||{}).n||'';
const ACT_NAMES={call:'اتصال',whatsapp:'واتساب',email:'بريد',meeting:'لقاء',note:'ملاحظة'};
/* الطلبية «الفعّالة» = غير ملغاة وغير مرتجعة (نفس تعريف مسار الخطة C.ctx). */
const liveOrder=o=>!o.deletedAt&&o.status!=='cancelled'&&o.status!=='returned';
const odate=o=>o.date||ymd(o.createdAt);
const lineVal=i=>Math.max(0,(+i.qty||0)*(+i.price||0)-(+i.discount||0));
const sumIn=(orders,from,to)=>round2(orders.reduce((s,o)=>{const d=odate(o);return d>=from&&d<=to?s+(+o.total||0):s},0));

function custStats(c,orders,visits,today){
 const live=orders.filter(liveOrder),total=round2(live.reduce((s,o)=>s+(+o.total||0),0)),n=live.length;
 const win=k=>sumIn(live,addDays(today,-k),today);
 const w30=win(30),w90=win(90),w180=win(180),prev90=sumIn(live,addDays(today,-180),addDays(today,-91));
 const dates=live.map(odate).sort(),lastOrder=dates.length?dates[dates.length-1]:null,firstOrder=dates.length?dates[0]:null;
 const dv=visits.filter(v=>!v.cancelled&&!v.deletedAt&&v.done).map(v=>v.date).sort(),lastVisit=dv.length?dv[dv.length-1]:null;
 let change=null;                       /* التغير: آخر 90 يوماً مقابل 90 قبلها. بلا مقارنة إن لم يوجد أساس */
 if(prev90>0)change={pct:Math.round((w90-prev90)/prev90*100),prev:prev90,cur:w90};
 else if(w90>0)change={pct:null,prev:0,cur:w90,isNew:true};
 const delivered=round2(live.filter(o=>o.status==='delivered').reduce((s,o)=>s+(+o.total||0),0));
 const first=[c.firstDealDate,firstOrder].filter(Boolean).sort()[0]||null;
 return{total,count:n,avg:n?round2(total/n):null,w30,w90,w180,prev90,change,lastOrder,daysSinceOrder:lastOrder?dbt(lastOrder,today):null,lastVisit,daysSinceVisit:lastVisit?dbt(lastVisit,today):null,firstDeal:first,delivered}}

function monthlySeries(orders,today,months){months=months||12;const live=orders.filter(liveOrder),out=[],base=new Date(today+'T12:00:00');
 for(let i=months-1;i>=0;i--){const d=new Date(base.getFullYear(),base.getMonth()-i,1,12),k=d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0');out.push({k,v:0})}
 for(const o of live){const m=odate(o).slice(0,7),e=out.find(x=>x.k===m);if(e)e.v=round2(e.v+(+o.total||0))}return out}

function productsBought(orders){const m=new Map();
 for(const o of orders.filter(liveOrder))for(const i of o.items||[]){const k=nn(i.name);if(!k)continue;const e=m.get(k)||{name:i.name,qty:0,value:0,orders:new Set(),last:''};
  e.qty+=+i.qty||0;e.value=round2(e.value+lineVal(i));e.orders.add(o.id);const d=odate(o);if(d>e.last)e.last=d;m.set(k,e)}
 return[...m.values()].map(e=>({...e,orders:e.orders.size})).sort((a,b)=>b.value-a.value)}

/* توصيات المتابعة: كل توصية تذكر سببها بالأرقام. */
function recommend(c,st,vs,tasks,cad,today,reactDays,orders){const R=[],vm=vs.filter(v=>!v.cancelled&&!v.deletedAt).sort((x,y)=>y.at.localeCompare(x.at)),inf=dueInfo(c,vm,cad,today);
 if(c.status==='متوقف')R.push({lv:'info',t:'العميل بحالة «متوقف»: لا تُقترح زيارته تلقائياً.'});
 if(inf.kind==='never')R.push({lv:'warn',t:'لم تتم زيارته بعد.'});
 else if(inf.late>0)R.push({lv:'bad',t:`متأخر ${inf.late} يوماً عن ${inf.kind==='scheduled'?'الموعد المحدد':'دورية '+inf.days+' يوماً'}.`});
 else R.push({lv:'ok',t:`موعد الزيارة القادم: ${inf.due}${inf.due===today?' (اليوم)':''}.`});
 const ot=tasks.filter(t=>t.status==='open'&&t.due<=today);if(ot.length)R.push({lv:'bad',t:`لديه ${ot.length} متابعة مستحقة (${ot.map(t=>t.title).slice(0,2).join('، ')}).`});
 if(st.change&&st.change.pct!=null&&st.change.pct<=-30)R.push({lv:'bad',t:`انخفضت مشترياته ${Math.abs(st.change.pct)}% (آخر 90 يوماً ${st.change.cur} مقابل ${st.change.prev} قبلها).`});
 if(st.count&&st.daysSinceOrder>reactDays)R.push({lv:'warn',t:`يحتاج إعادة تنشيط: آخر طلبية قبل ${st.daysSinceOrder} يوماً (الحد ${reactDays}).`});
 else if(st.count&&st.daysSinceOrder>cadDays(c,cad)*2)R.push({lv:'warn',t:`لم يطلب منذ ${st.daysSinceOrder} يوماً (أكثر من ضعف دورية زيارته).`});
 const has=new Set((orders||[]).filter(o=>o.status!=='cancelled').map(o=>o.visitId));const nov=vm.filter(v=>v.sale&&!has.has(v.id));if(nov.length)R.push({lv:'warn',t:`${nov.length} زيارة سُجلت «طلبية جديدة» دون طلبية مرتبطة: أنشئ الطلبية.`});
 if(!st.count&&inf.kind!=='never')R.push({lv:'info',t:'لا توجد طلبيات مسجلة لهذا العميل بعد.'});
 return R}

/* القادم: موعد زيارة محدد + مهام مفتوحة + تذكيرات مفتوحة، مرتبة بالتاريخ. */
function upcoming(vs,tasks,rems,today){const out=[],last=[...vs].filter(v=>!v.cancelled).sort((x,y)=>y.at.localeCompare(x.at))[0];
 if(last&&last.nextDate)out.push({kind:'visit',date:last.nextDate,text:'زيارة مجدولة'});
 tasks.filter(t=>t.status==='open').forEach(t=>out.push({kind:'task',id:t.id,date:t.due,text:t.title}));
 rems.filter(r=>r.status==='open').forEach(r=>out.push({kind:'reminder',id:r.id,date:r.due,text:r.title}));
 return out.map(x=>({...x,late:x.date<today})).sort((a,b)=>a.date.localeCompare(b.date))}

/* ---------- قواعد التصنيف (قابلة للتعديل من الإعدادات) ----------
   mode: manual (لا اقتراح) | amount (حدود بالريال: ≥A ⇒ A، ≥B ⇒ B، غير ذلك C) | percentile (أعلى pctA% من أصحاب المشتريات = A، التالي pctB% = B، والباقي وغير المشترين = C). */
function classRulesError(r){if(!r||!['manual','amount','percentile'].includes(r.mode))return'نمط غير معروف';if(!(r.windowDays>=1&&r.windowDays<=730))return'مدة الحساب بين 1 و730 يوماً';
 if(r.mode==='amount'){if(!(r.amountA>0)||!(r.amountB>=0))return'حدّ A يجب أن يكون أكبر من صفر وحدّ B غير سالب';if(r.amountB>=r.amountA)return'حدّ B يجب أن يكون أقل من حدّ A'}
 if(r.mode==='percentile'){if(!(r.pctA>0)||!(r.pctB>=0)||r.pctA+r.pctB>100)return'النسب غير صالحة (A>0، B≥0، المجموع ≤ 100)'}return null}
function proposeClasses(custs,om,rules,today){const err=classRulesError(rules);if(err||rules.mode==='manual')return{err:err||'نمط التصنيف «يدوي»: لا اقتراحات',items:[]};
 const val=c=>sumIn((om.get?om.get(c.id):om[c.id])||[],addDays(today,-rules.windowDays),today),rows=custs.filter(c=>!c.deletedAt).map(c=>({c,v:val(c)}));let to;
 if(rules.mode==='amount')to=r=>r.v>=rules.amountA?'A':r.v>=rules.amountB?'B':'C';
 else{const buyers=rows.filter(r=>r.v>0).sort((x,y)=>y.v-x.v),na=Math.ceil(buyers.length*rules.pctA/100),nb=Math.ceil(buyers.length*(rules.pctA+rules.pctB)/100),rank=new Map(buyers.map((r,i)=>[r.c.id,i]));
  to=r=>{const i=rank.get(r.c.id);return i==null?'C':i<na?'A':i<nb?'B':'C'}}
 const items=[],locked=rows.filter(r=>r.c.classLock).length;
 for(const r of rows){if(r.c.classLock)continue;const t=to(r);if((r.c.class||'')!==t)items.push({id:r.c.id,name:r.c.name,from:r.c.class||'',to:t,value:r.v})}
 return{items,locked,total:rows.length,windowDays:rules.windowDays}}

/* ---------- الفلاتر ----------
   crit: {q,sector,class,status,priority,city,bizType,visit:'never|late|30|60|90',buy:'none|has',min,max (مشتريات المدة),loc:'yes|no',custom:{id:قيمة}} */
function matchFilter(c,crit,x){crit=crit||{};const q=nn(crit.q);
 if(q&&!(nn(ct0(c)).includes(q)||(crit.q&&normPhone(crit.q).length>=3&&[c.phone,c.phone2].some(p=>p&&p.includes(normPhone(crit.q))))))return false;
 for(const f of['sector','class','status','priority','city','bizType','district'])if(crit[f]&&(c[f]||'')!==crit[f])return false;
 if(crit.loc==='yes'&&c.lat==null)return false;if(crit.loc==='no'&&c.lat!=null)return false;
 if(crit.visit){const inf=dueInfo(c,x.vm.get(c.id),x.cad,x.today);
  if(crit.visit==='never'&&inf.kind!=='never')return false;if(crit.visit==='late'&&!(inf.late>0))return false;
  if(['30','60','90'].includes(crit.visit)&&!(inf.sinceDone==null||inf.sinceDone>=+crit.visit))return false}
 const v=x.val(c);if(crit.buy==='none'&&v>0)return false;if(crit.buy==='has'&&!(v>0))return false;
 if(crit.min!==''&&crit.min!=null&&v<+crit.min)return false;if(crit.max!==''&&crit.max!=null&&v>+crit.max)return false;
 for(const[id,val]of Object.entries(crit.custom||{}))if(val&&String((c.custom||{})[id]??'')!==String(val))return false;return true}
const ct0=c=>[c.name,c.code,c.phone,c.phone2,c.email,c.manager,c.city,c.bizType,c.district,c.sector,c.address,c.group,c.notes,...Object.values(c.custom||{})].join(' ');
const critCount=crit=>Object.entries(crit||{}).filter(([k,v])=>k==='custom'?Object.values(v||{}).some(Boolean):v!==''&&v!=null).length;
function sortCustomers(list,key,x){const cmp={name:(a,b)=>a.name.localeCompare(b.name,'ar'),class:(a,b)=>(a.class||'~').localeCompare(b.class||'~')||a.name.localeCompare(b.name,'ar'),
 buy:(a,b)=>x.val(b)-x.val(a),visit:(a,b)=>(x.lastDone(a)||'').localeCompare(x.lastDone(b)||'')};return[...list].sort(cmp[key]||cmp.name)}

/* ---------- البحث الشامل ---------- */
function globalSearch(q,d){q=String(q||'').trim();const k=nn(q),ph=normPhone(q),out={customers:[],contacts:[],orders:[],products:[]};if(!k&&ph.length<3)return out;
 const byId=new Map(d.custs.map(c=>[c.id,c]));
 for(const c of d.custs){if(nn(ct0(c)).includes(k)&&k||(ph.length>=3&&[c.phone,c.phone2].some(p=>p&&p.includes(ph))))out.customers.push(c)}
 for(const t of d.contacts){const c=byId.get(t.customerId);if(!c)continue;if(k&&nn([t.name,t.role,t.email].join(' ')).includes(k)||(ph.length>=3&&t.phone&&t.phone.includes(ph)))out.contacts.push({...t,customerName:c.name})}
 for(const o of d.orders){const c=byId.get(o.customerId);if(!c)continue;if(k&&(nn(o.no).includes(k)||nn(o.orderNo).includes(k)||nn(c.name).includes(k)||(o.items||[]).some(i=>nn(i.name).includes(k))))out.orders.push({...o,customerName:c.name})}
 for(const p of d.products)if(k&&nn([p.name,p.sku,p.category].join(' ')).includes(k))out.products.push(p);
 out.customers.sort((a,b)=>a.name.localeCompare(b.name,'ar'));out.orders.sort((a,b)=>(b.createdAt||'').localeCompare(a.createdAt||''));return out}
