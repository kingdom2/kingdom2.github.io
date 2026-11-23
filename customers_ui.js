/* customers_ui.js — شاشات المرحلة 2: ملف العميل، البحث الشامل، التصنيف، المنتجات، ومركز نسخ ما قبل الترحيل.
   يُحمَّل بعد app.js ويضيف إلى views وEXT فقط. كل الأرقام من profile.js (محسوبة من الطلبيات والزيارات الفعلية). لا وصول مباشر للتخزين. */
const moneyF=v=>v==null?'—':fmtNum(v,2)+' ر.س';
const waUrl=p=>{p=normPhone(p);if(!p)return'';return'https://wa.me/'+(p.startsWith('05')?'966'+p.slice(1):p)};
const dash=v=>v==null||v===''?'—':esc(v);
const goProf=id=>{closeModal();S.tab='prof';S.cid=id;return render().then(()=>scrollTo(0,0))};
const KIND_OPTS=Object.entries(ACT_NAMES);

function barsSvg(series){const W=420,H=120,n=series.length,bw=W/n,mx=Math.max(1,...series.map(s=>s.v));
 return`<svg viewBox="0 0 ${W} ${H+20}" class=chart role=img aria-label="مشتريات آخر ${n} شهراً">`+series.map((s,i)=>{const h=Math.round(s.v/mx*H),x=W-(i+1)*bw+4;   /* الأقدم يميناً (RTL) */
  return`<g><title>${s.k}: ${fmtNum(s.v,2)} ر.س</title><rect x="${x}" y="${H-h}" width="${bw-8}" height="${s.v>0?Math.max(h,2):0}" rx="3" fill="#0f766e"/><text x="${x+(bw-8)/2}" y="${H+13}" font-size="9" text-anchor="middle" fill="#5b6b66">${s.k.slice(5)}</text></g>`}).join('')+'</svg>'}

const chgHtml=ch=>!ch?'<span class=muted>بيانات غير كافية للمقارنة</span>':ch.isNew?'<span class=muted>جديد: لا مشتريات في الـ90 يوماً السابقة للمقارنة</span>'
 :`<b style="color:${ch.pct<0?'var(--dn)':'var(--ok)'}">${ch.pct>0?'+':''}${ch.pct}%</b> <span class=muted>(${fmtNum(ch.cur,2)} مقابل ${fmtNum(ch.prev,2)})</span>`;
const tile=(l,v,sub)=>`<div class=tile><div class=muted>${l}</div><b>${v}</b>${sub?`<div class=muted>${sub}</div>`:''}</div>`;

views.prof=async()=>{const D=await core.profileData(S.cid);if(!D){S.tab='cust';return views.cust()}
 const td=today(),{c}=D,st=custStats(c,D.orders,D.visits,td),ser=monthlySeries(D.orders,td,12),prods=productsBought(D.orders),rec=recommend(c,st,D.visits,D.tasks,D.cad,td,D.reactDays,D.orders),up=upcoming(D.visits,D.tasks,D.rems,td),cv=c.custom||{};
 const vs=[...D.visits].sort((x,y)=>y.at.localeCompare(x.at)),os=[...D.orders].sort((x,y)=>y.createdAt.localeCompare(x.createdAt)),inf=dueInfo(c,vmap(D.visits).get(c.id),D.cad,td);
 const kv=(k,v)=>`<tr><th>${k}</th><td>${v}</td></tr>`,wa=waUrl(c.phone);
 const lvc={bad:'var(--dn)',warn:'var(--wn)',ok:'var(--ok)',info:'#5b6b66'};
 return`<div class=bar><button class=sec data-act=tab data-k=cust>‹ العملاء</button></div>
 <div class=phead><div><h2 style="margin:0">${esc(c.name)}</h2><div class=muted>${esc([c.class&&'تصنيف '+c.class,c.status,c.priority&&'أولوية '+prioName(c.priority)].filter(Boolean).join(' · '))}</div></div></div>
 <div class=bar><button data-act=vnew data-id=${c.id}>تسجيل زيارة</button><button data-act=onew data-id=${c.id}>طلبية جديدة</button>${c.phone?`<a class=btn style="display:inline-block;margin:0" href="tel:${esc(c.phone)}">اتصال</a>`:''}${wa?`<a class=btn style="display:inline-block;margin:0" href="${wa}" target=_blank rel=noopener>واتساب</a>`:''}${c.lat!=null?`<a class=btn style="display:inline-block;margin:0" href="${gmUrl(c)}" target=_blank rel=noopener>Google Maps</a>`:''}<button class=sec data-act=edit data-id=${c.id}>تعديل</button></div>
 <div class=pgrid>
 <section class=card><h3>التوصيات والمتابعة</h3>${rec.map(r=>`<div class=rec style="border-inline-start:4px solid ${lvc[r.lv]}">${esc(r.t)}</div>`).join('')}
  <h4>القادم</h4>${up.map(u=>`<div class=row2><span>${u.late?'<b style="color:var(--dn)">متأخر</b> ':''}${esc(u.date)} · ${esc(u.text)} <span class=muted>(${{visit:'زيارة',task:'متابعة',reminder:'تذكير'}[u.kind]})</span></span>${u.kind==='reminder'?`<button class=sec data-act=remdone data-id=${u.id}>تم</button>`:u.kind==='task'?`<button class=sec data-act=taskdone data-id=${u.id}>تم</button>`:''}</div>`).join('')||'<div class=muted>لا مواعيد قادمة.</div>'}
  <div class=bar><button class=sec data-act=remadd data-id=${c.id}>＋ تذكير</button></div>${fuProfBlock(D.rems,c.id)}</section>
 <section class=card><h3>المشتريات</h3><div class=tiles>${tile('إجمالي المشتريات',moneyF(st.total))}${tile('عدد الطلبيات',st.count)}${tile('متوسط الطلبية',st.avg==null?'—':moneyF(st.avg))}${tile('آخر 30 يوماً',moneyF(st.w30))}${tile('آخر 90 يوماً',moneyF(st.w90))}${tile('آخر 180 يوماً',moneyF(st.w180))}${tile('آخر طلبية',dash(st.lastOrder),st.daysSinceOrder!=null?'قبل '+st.daysSinceOrder+' يوماً':'')}${tile('آخر زيارة',dash(st.lastVisit),st.daysSinceVisit!=null?'قبل '+st.daysSinceVisit+' يوماً':'')}${tile('أول تعامل',dash(st.firstDeal))}</div>
  <p>التغير (90 يوماً مقابل السابقة): ${chgHtml(st.change)}</p>${barsSvg(ser)}<p class=muted>المشتريات = الطلبيات غير الملغاة وغير المرتجعة${st.total?'، المسلَّم منها فعلاً '+moneyF(st.delivered):''}.</p></section>
 <section class=card><h3>البيانات الأساسية</h3><table class=kv>${kv('رقم العميل',dash(c.code))}${kv('المسؤول',dash(c.manager))}${kv('الجوال',c.phone?`<a href="tel:${esc(c.phone)}">${esc(c.phone)}</a>`:'—')}${kv('جوال إضافي',c.phone2?`<a href="tel:${esc(c.phone2)}">${esc(c.phone2)}</a>`:'—')}${kv('البريد',c.email?`<a href="mailto:${esc(c.email)}">${esc(c.email)}</a>`:'—')}${kv('المدينة',dash(c.city))}${kv('القطاع',dash(c.sector))}${kv('الحي',dash(c.district))}${kv('العنوان',dash(c.address))}${kv('نوع النشاط',dash(c.bizType))}${kv('التصنيف',dash(c.class)+(c.classLock?' <span class=muted>(مثبّت)</span>':''))}${kv('الحالة',dash(c.status))}${kv('الأولوية',dash(prioName(c.priority)))}${kv('دورية الزيارة',inf.days+' يوماً')}${kv('الموقع',c.lat!=null?esc(c.lat.toFixed(5)+', '+c.lng.toFixed(5)):'<span class=muted>غير محدد</span>')}${kv('مصدر الإضافة',dash({manual:'يدوي',import:'استيراد'}[c.source]||c.source))}${D.fields.map(f=>kv(esc(f.label),dash(cv[f.id]))).join('')}${kv('ملاحظات',dash(c.notes))}</table></section>
 <section class=card><h3>المنتجات المشتراة</h3>${prods.length?`<table class=tb><tr><th>المنتج</th><th>الكمية</th><th>القيمة</th><th>طلبيات</th><th>آخر شراء</th></tr>${prods.map(p=>`<tr><td>${esc(p.name)}</td><td>${fmtNum(p.qty)}</td><td>${fmtNum(p.value,2)}</td><td>${p.orders}</td><td>${p.last}</td></tr>`).join('')}</table>`:'<div class=muted>لا مشتريات مسجلة.</div>'}${os.some(o=>o.status!=='cancelled'&&o.status!=='returned'&&!(o.items&&o.items.length))?'<div class=muted>الطلبيات الجديدة لا تتضمن بنود منتجات؛ هذا الجدول من الطلبيات القديمة ذات البنود فقط.</div>':''}</section>
 <section class=card><h3>الطلبيات (${os.length})</h3>${os.map(o=>`<div class=row2><span><b>${esc(ordNo(o))}</b> · ${esc(odate(o))} · ${fmtNum(o.total,2)} ر.س <span class=muted>${esc(stName(o.status))}</span></span><button class=sec data-act=oopen data-id=${o.id}>فتح</button></div>`).join('')||'<div class=muted>لا طلبيات.</div>'}</section>
 <section class=card><h3>سجل الزيارات (${vs.length})</h3>${vs.map(v=>`<div class=row2><span>${v.cancelled?'<s>':''}${esc(fdate(v.at))} · <b>${esc(v.outcome)}</b>${v.cancelled?'</s> <span class=tag>ملغاة</span>':''}${v.notes?`<div class=muted>${esc(v.notes)}</div>`:''}</span><button class=sec data-act=vedit data-id=${v.id}>فتح</button></div>`).join('')||'<div class=muted>لا زيارات.</div>'}</section>
 <section class=card><h3>جهات الاتصال (${D.contacts.length})</h3>${D.contacts.map(t=>`<div class=row2><span><b>${esc(t.name)}</b>${t.primary?' <span class=tag style="background:var(--oks);color:var(--ok)">رئيسي</span>':''} <span class=muted>${esc([t.role,t.phone,t.email].filter(Boolean).join(' · '))}</span>${t.notes?`<div class=muted>${esc(t.notes)}</div>`:''}</span><span><button class=sec data-act=ctedit data-id=${t.id}>تعديل</button> <button class=danger data-act=ctdel data-id=${t.id}>حذف</button></span></div>`).join('')||'<div class=muted>لا جهات اتصال إضافية.</div>'}<div class=bar><button class=sec data-act=ctadd data-id=${c.id}>＋ جهة اتصال</button></div></section>
 <section class=card><h3>سجل التواصل (${D.acts.length})</h3>${D.acts.map(a=>`<div class=row2><span><b>${esc(ACT_NAMES[a.kind]||a.kind)}</b> · ${esc(fdate(a.at))}<div class=muted>${esc(a.note)}</div></span><button class=danger data-act=actdel data-id=${a.id}>حذف</button></div>`).join('')||'<div class=muted>لا تواصل مسجل.</div>'}<div class=bar><button class=sec data-act=actadd data-id=${c.id}>＋ تسجيل تواصل</button></div></section>
 </div>`};

/* ---- نماذج منبثقة عامة ---- */
const fld=(n,l,t,v,o)=>t==='select'?`<label>${l}<select name=${n}>${o.map(([k,x])=>`<option value="${esc(k)}"${String(v??'')===String(k)?' selected':''}>${esc(x)}</option>`).join('')}</select></label>`
 :t==='textarea'?`<label>${l}<textarea name=${n} rows=3>${esc(v)}</textarea></label>`:t==='checkbox'?`<label style="display:flex;gap:8px;align-items:center"><input type=checkbox name=${n} style="width:auto" ${v?'checked':''}> ${l}</label>`:`<label>${l}<input name=${n} type=${t} ${t==='number'?'step=any inputmode=decimal':''} value="${esc(v)}"></label>`;
const mform=(k,title,fs,id,cid)=>openModal(`<form id=pf data-k=${k} data-id="${id||''}" data-cid="${cid||''}"><h3>${title}</h3>${fs.join('')}<div class=bar><button type=submit>حفظ</button><button type=button class=sec data-act=close>إلغاء</button></div></form>`);
const ctForm=(cid,t)=>mform('contact',t?'تعديل جهة اتصال':'جهة اتصال جديدة',[fld('name','الاسم *','text',t&&t.name),fld('role','الصفة','text',t&&t.role),fld('phone','الجوال','tel',t&&t.phone),fld('email','البريد','email',t&&t.email),fld('notes','ملاحظات','textarea',t&&t.notes),fld('primary','جهة الاتصال الرئيسية','checkbox',t&&t.primary)],t&&t.id,cid);
const prForm=p=>mform('product',p?'تعديل منتج':'منتج جديد',[fld('name','اسم المنتج *','text',p&&p.name),fld('sku','الرمز (SKU)','text',p&&p.sku),fld('unit','الوحدة','text',p&&p.unit),fld('category','الفئة','text',p&&p.category),fld('price','سعر الوحدة (ر.س)','number',p&&p.price),fld('active','فعّال','checkbox',p?p.active!==false:true)],p&&p.id);
document.addEventListener('submit',async e=>{const f=e.target;if(f.id!=='pf')return;e.preventDefault();const k=f.dataset.k,id=f.dataset.id,cid=f.dataset.cid,fd=Object.fromEntries(new FormData(f).entries());let r;
 if(k==='contact'){fd.primary=f.elements.primary.checked;r=id?await core.editContact(id,fd):await core.addContact({...fd,customerId:cid})}
 else if(k==='activity')r=await core.addActivity({customerId:cid,kind:fd.kind,note:fd.note,at:fd.at?new Date(fd.at).toISOString():undefined});
 else if(k==='reminder')r=await core.addReminder({customerId:cid,title:fd.title,due:fd.due});
 else if(k==='product'){fd.active=f.elements.active.checked;r=id?await core.editProduct(id,fd):await core.addProduct(fd)}
 if(!r||r.err)return toast(r?r.err:'خطأ');closeModal();toast('تم الحفظ');render()});

/* ---- إجراءات ---- */
Object.assign(EXT,{
 prof:d=>goProf(d.id),
 srch:()=>{S.tab='srch';return render()},
 ctadd:d=>ctForm(d.id),ctedit:async d=>{const t=await core.get('contacts',d.id);ctForm(t.customerId,t)},
 ctdel:async d=>{if(!confirm('حذف جهة الاتصال؟ تنتقل إلى السلة.'))return;await core.remove('contacts',d.id);render()},
 actadd:d=>mform('activity','تسجيل تواصل',[fld('kind','النوع','select','call',KIND_OPTS),fld('at','الوقت (اختياري، الافتراضي الآن)','datetime-local',''),fld('note','الملخص *','textarea','')],'',d.id),
 actdel:async d=>{if(!confirm('حذف سجل التواصل؟ ينتقل إلى السلة.'))return;await core.remove('activities',d.id);render()},
 remadd:d=>mform('reminder','تذكير جديد',[fld('title','العنوان *','text',''),fld('due','الموعد *','date',today())],'',d.id),
 remdone:async d=>{const r=await core.closeReminder(d.id,'done','');if(r.err)return toast(r.err,1);render()},
 taskdone:async d=>{const res=prompt('نتيجة المتابعة؟ (اختياري)','');if(res===null)return;const r=await core.completeTask(d.id,res);if(r.err)return toast(r.err,1);render()},
 /* فلاتر العملاء */
 fclear:()=>{S.f={custom:{}};S.q='';return render()},
 fapply:async d=>{const f=(await core.listFilters()).find(x=>x.id===d.id);if(!f)return;S.f={custom:{},...f.criteria};S.q=f.criteria.q||'';S.tab='cust';return render()},
 fsave:async()=>{if(!critCount({...S.f,q:S.q}))return toast('حدد فلتراً أو بحثاً أولاً');const n=prompt('اسم الفلتر؟');if(n===null)return;let r=await core.saveFilter(n,{...S.f,q:S.q});
  if(r.err==='exists'){if(!confirm('يوجد فلتر بهذا الاسم. استبداله؟'))return;r=await core.saveFilter(n,{...S.f,q:S.q},true)}if(r.err)return toast(r.err,1);toast('حُفظ الفلتر');return render()},
 fdel:async d=>{if(!confirm('حذف الفلتر المحفوظ؟'))return;await core.delFilter(d.id);return render()},
 migok:async()=>{await core.ackMigration();render()},
 /* التصنيف */
 clssave:async()=>{const g=k=>$('#cr_'+k).value,n=k=>g(k)===''?null:Number(dig(g(k))),r={mode:g('mode'),windowDays:n('windowDays'),amountA:n('amountA'),amountB:n('amountB'),pctA:n('pctA'),pctB:n('pctB')},err=classRulesError(r);if(err)return toast(err,1);await core.setS('classRules',r);CLP=null;toast('حُفظت القواعد');render()},
 clsprev:async()=>{CLP=await core.classPreview();render()},
 clsapply:async()=>{if(!CLP||!CLP.items||!CLP.items.length)return;if(!confirm('تغيير تصنيف '+CLP.items.length+' عميل؟ تُنشأ نسخة تلقائية قبل التطبيق ويمكن استعادتها.'))return;const n=await core.applyClasses(CLP.items);CLP=null;toast('تم تغيير '+n+' عميل');render()},
 clsmove:async d=>{const cnt=await core.usage('classes',d.v);const to=await pick('نقل '+cnt+' عميل من التصنيف '+d.v+' إلى',(await core.getS('classes')).filter(x=>x!==d.v));if(to===null)return;if(!confirm('نقل '+cnt+' عميل من '+d.v+' إلى '+to+'؟ تُنشأ نسخة تلقائية قبل النقل.'))return;const r=await core.removeItem('classes',d.v,to);if(r.err)return toast(r.err,1);toast('نُقل '+r.moved+' عميل');render()},
 /* المنتجات */
 pradd:()=>prForm(),predit:async d=>prForm(await core.get('products',d.id)),
 prdel:async d=>{if(!confirm('حذف المنتج؟ ينتقل إلى السلة، ولا تتأثر الطلبيات القديمة.'))return;await core.remove('products',d.id);render()},
 /* نسخ ما قبل الترحيل */
 pmdl:async d=>{const e=(await core.premigList()).find(x=>x.id===d.id);if(!e)return;const sn=e.snap;(typeof dl==='function'?dl:(b,n)=>{const u=URL.createObjectURL(b),a=document.createElement('a');a.href=u;a.download=n;a.click()})(new Blob([JSON.stringify(sn)],{type:'application/json'}),'premigration-'+sn.createdAt.slice(0,10)+'.json')},
 pmrs:async d=>{const e=(await core.premigList()).find(x=>x.id===d.id);if(!e)return;if(!confirm('استعادة بيانات ما قبل الترحيل؟ ستحل محل بياناتك الحالية (بما فيها جهات الاتصال والتواصل والتذكيرات والمنتجات المضافة بعد الترقية)، وتُنشأ نسخة تلقائية بحالتك الحالية أولاً.'))return;doRestore(e.snap)}});
let CLP=null;

EXT.banner=async()=>{const m=await core.migration();if(!m||m.ack)return'';const tot=Object.values(m.counts||{}).reduce((a,b)=>a+b,0);
 return m.verified?`<div class=warn style="background:var(--oks);color:var(--ok)">تمت ترقية قاعدة بياناتك إلى الإصدار ${m.to}، وتحققنا من تطابق كل السجلات (${tot} سجلاً). نسخة ما قبل الترحيل محفوظة في «النسخ الاحتياطي». <a href=# data-act=migok>إخفاء</a></div>`
 :`<div class=warn style="background:var(--dns);color:var(--dn)">تحذير: لم يتطابق التحقق بعد الترقية. لا تعدّل بياناتك. افتح «النسخ الاحتياطي» واستعد نسخة ما قبل الترحيل. <a href=# data-act=tab data-k=bk>فتح النسخ</a></div>`};

/* ---- البحث الشامل ---- */
const gsHtml=r=>{const n=r.customers.length+r.contacts.length+r.orders.length+r.products.length;if(!n)return'<p class=muted>لا نتائج.</p>';
 return`<div class=muted>${n} نتيجة</div>`+(r.customers.length?'<h4>العملاء ('+r.customers.length+')</h4>'+r.customers.slice(0,50).map(c=>`<div class=row data-act=prof data-id=${c.id}><div class=t><b>${esc(c.name)}</b><div class=muted>${esc([c.sector,c.district,c.phone,c.bizType].filter(Boolean).join(' · '))}</div></div><span class=muted>${esc([c.class,c.status].filter(Boolean).join(' / '))}</span></div>`).join(''):'')
 +(r.contacts.length?'<h4>جهات الاتصال ('+r.contacts.length+')</h4>'+r.contacts.slice(0,50).map(t=>`<div class=row data-act=prof data-id=${t.customerId}><div class=t><b>${esc(t.name)}</b><div class=muted>${esc([t.customerName,t.role,t.phone].filter(Boolean).join(' · '))}</div></div></div>`).join(''):'')
 +(r.orders.length?'<h4>الطلبيات ('+r.orders.length+')</h4>'+r.orders.slice(0,50).map(o=>`<div class=row data-act=oopen data-id=${o.id}><div class=t><b>${esc(ordNo(o))}</b><div class=muted>${esc(o.customerName)} · ${fmtNum(o.total,2)} ر.س · ${esc(stName(o.status))}</div></div></div>`).join(''):'')
 +(r.products.length?'<h4>المنتجات ('+r.products.length+')</h4>'+r.products.slice(0,50).map(p=>`<div class=row data-act=predit data-id=${p.id}><div class=t><b>${esc(p.name)}</b><div class=muted>${esc([p.sku,p.category].filter(Boolean).join(' · '))}</div></div></div>`).join(''):'')};
let GSEQ=0;const gsDeb=debounce(async v=>{const n=++GSEQ,h=gsHtml(await core.searchAll(v));if(n===GSEQ)setHtml($('#gres'),h)},200);   /* 4.12: تأخير 200ms وتجاهل النتائج المتأخرة */
document.addEventListener('input',e=>{if(e.target.id!=='gs')return;gsDeb(e.target.value)});
views.srch=async()=>`<h3>بحث شامل</h3><input id=gs placeholder="اسم عميل، جوال، حي، رقم طلبية، منتج، جهة اتصال…" autofocus><div id=gres><p class=muted>اكتب للبحث في العملاء وجهات الاتصال والطلبيات والمنتجات.</p></div>`;

/* ---- التصنيف ---- */
views.cls=async()=>{const[r,cs,cl]=await Promise.all([core.getS('classRules'),core.list('customers'),core.getS('classes')]),sel=(v)=>r.mode===v?' selected':'',legacy=cl.filter(x=>!['A','B','C'].includes(x)).map(x=>[x,cs.filter(c=>c.class===x).length]);
 const pv=CLP?(CLP.err?`<div class=warn>${esc(CLP.err)}</div>`:`<h4>المعاينة: ${CLP.items.length} تغيير من ${CLP.total} عميل${CLP.locked?' ('+CLP.locked+' مثبّت التصنيف)':''}</h4>${CLP.items.length?`<table class=tb><tr><th>العميل</th><th>من</th><th>إلى</th><th>مشتريات ${CLP.windowDays} يوماً</th></tr>${CLP.items.slice(0,200).map(i=>`<tr><td>${esc(i.name)}</td><td>${esc(i.from||'—')}</td><td><b>${i.to}</b></td><td>${fmtNum(i.value,2)}</td></tr>`).join('')}</table>${CLP.items.length>200?'<p class=muted>… والبقية ستُطبق أيضاً.</p>':''}<div class=bar><button data-act=clsapply>تطبيق ${CLP.items.length} تغيير</button></div>`:'<p class=muted>التصنيفات الحالية تطابق القواعد: لا تغييرات.</p>'}`):'';
 return`<div class=bar><button class=sec data-act=tab data-k=more>‹ المزيد</button></div><h3>قواعد التصنيف</h3><p class=muted>A = عميل استراتيجي مرتفع القيمة · B = متوسط · C = منخفض أو محدود النشاط. الافتراضي «يدوي»: لا يتغير تصنيف أي عميل إلا بقرارك. عميل «مثبّت التصنيف» يُستثنى دائماً.</p>
 <label>النمط<select id=cr_mode><option value=manual${sel('manual')}>يدوي (بلا اقتراحات)</option><option value=amount${sel('amount')}>حسب مبلغ المشتريات</option><option value=percentile${sel('percentile')}>حسب النسبة من أصحاب المشتريات</option></select></label>
 <div class=g2><label>مدة الحساب (أيام)<input id=cr_windowDays inputmode=numeric value="${r.windowDays}"></label><span></span><label>حدّ A (ر.س، ≥)<input id=cr_amountA inputmode=decimal value="${r.amountA??''}"></label><label>حدّ B (ر.س، ≥)<input id=cr_amountB inputmode=decimal value="${r.amountB??''}"></label><label>A: أعلى % من المشترين<input id=cr_pctA inputmode=decimal value="${r.pctA??''}"></label><label>B: % التالية<input id=cr_pctB inputmode=decimal value="${r.pctB??''}"></label></div>
 <div class=bar><button data-act=clssave>حفظ القواعد</button><button class=sec data-act=clsprev>معاينة التغييرات</button></div>${pv}
 <h3>تصنيفات قديمة</h3>${legacy.length?legacy.map(([v,n])=>`<div class=row><div class=t><b>${esc(v)}</b><div class=muted>${n} عميل. بياناتهم محفوظة كما هي.</div></div><button class=sec data-act=clsmove data-v="${esc(v)}">نقل إلى تصنيف آخر</button></div>`).join(''):'<p class=muted>لا توجد تصنيفات خارج A/B/C.</p>'}`};

/* ---- المنتجات ---- */
views.prod=async()=>{const[ps,os]=await Promise.all([core.list('products'),core.list('orders')]),use=new Map(productsBought(os).map(p=>[nn(p.name),p]));ps.sort((a,b)=>a.name.localeCompare(b.name,'ar'));
 return`<div class=bar><button class=sec data-act=tab data-k=more>‹ المزيد</button></div><h3>المنتجات (${ps.length})</h3><p class=muted>كتالوج للمرجع. بنود الطلبيات الحالية تبقى نصية ولا تتغير؛ الربط الكامل بالطلبية يأتي في مرحلة الطلبيات.</p>`+(ps.map(p=>{const u=use.get(p.nameKey);return`<div class=row><div class=t><b>${esc(p.name)}</b>${p.active===false?' <span class=tag>غير فعّال</span>':''}<div class=muted>${esc([p.sku,p.category,p.unit,p.price!=null?fmtNum(p.price,2)+' ر.س':''].filter(Boolean).join(' · '))}</div>${u?`<div class=muted>في الطلبيات: ${fmtNum(u.qty)} وحدة · ${fmtNum(u.value,2)} ر.س</div>`:''}</div><button class=sec data-act=predit data-id=${p.id}>تعديل</button><button class=danger data-act=prdel data-id=${p.id}>حذف</button></div>`}).join('')||'<p class=muted>لا منتجات بعد.</p>')+`<button class=fab data-act=pradd>＋</button>`};

/* ---- ربط بالقوائم الموجودة ---- */
{const _more=views.more,_bk=views.bk;
 views.more=async()=>(await _more())+[['srch','بحث شامل'],['cls','قواعد التصنيف'],['prod','المنتجات']].map(([k,l])=>`<button class=sec style="width:100%;margin:6px 0;text-align:right" data-act=tab data-k=${k}>${l} ›</button>`).join('');
 views.bk=async()=>{const pm=await core.premigList();return(await _bk())+`<h3>نسخ ما قبل الترحيل</h3><p class=muted>تُنشأ تلقائياً قبل ترقية قاعدة البيانات ولا تُحذف.</p>`+(pm.map(e=>`<div class=row><div class=t>${fdate(e.at)}<div class=muted>من الإصدار ${e.fromVersion} · عملاء: ${e.snap.counts.customers} · زيارات: ${e.snap.counts.visits} · طلبيات: ${e.snap.counts.orders}</div></div><button class=sec data-act=pmdl data-id="${e.id}">تنزيل</button><button class=sec data-act=pmrs data-id="${e.id}">استعادة</button></div>`).join('')||'<p class=muted>لا توجد (لم تحدث ترقية على هذا الجهاز).</p>')}}
