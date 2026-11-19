/* migrate.js — فتح قاعدة البيانات بأمان وترقيتها من v1 إلى v2.
   الترتيب: (1) فحص القاعدة دون ترقية (2) لقطة كاملة محفوظة في قاعدة منفصلة وتُتحقق منها (3) الترقية الإضافية (4) مقارنة الأعداد والبصمة بعدها.
   إن فشلت الخطوة 2 تُرمى استثناء ولا تبدأ الترقية إطلاقاً. تعتمد على schema.js. */
let MIG={status:'fresh'};
const reqP=r=>new Promise((res,rej)=>{r.onsuccess=()=>res(r.result);r.onerror=()=>rej(r.error)});
const txDone=t=>new Promise((res,rej)=>{t.oncomplete=()=>res();t.onerror=t.onabort=()=>rej(t.error||new Error('transaction aborted'))});

/* يفتح القاعدة بإصدارها الحالي. إن لم تكن موجودة يُلغي الإنشاء ويُرجع null (لا تُنشأ قاعدة فارغة بالخطأ). */
function probeDb(name){return new Promise((res,rej)=>{const r=indexedDB.open(name);let missing=false;
 r.onupgradeneeded=e=>{if(e.oldVersion===0){missing=true;try{r.transaction.abort()}catch{}}};
 r.onsuccess=()=>res(r.result);r.onerror=()=>missing?res(null):rej(r.error)})}

async function readStores(db,names){const have=names.filter(n=>db.objectStoreNames.contains(n)),got={};
 if(have.length){const t=db.transaction(have,'readonly');have.forEach(n=>{const q=t.objectStore(n).getAll();q.onsuccess=()=>{got[n]=q.result}});await txDone(t)}
 const out={};for(const n of names)out[n]=got[n]||[];return out}   /* ترتيب المفاتيح ثابت = بصمة ثابتة */

const countsOf=d=>Object.fromEntries(Object.entries(d).map(([k,v])=>[k,v.length]));
const BK1=V1_STORES.filter(s=>s!=='autobackups');

function openPremig(){return new Promise((res,rej)=>{const r=indexedDB.open(PREMIG_DB,1);r.onupgradeneeded=()=>r.result.createObjectStore('snaps',{keyPath:'id'});r.onsuccess=()=>res(r.result);r.onerror=()=>rej(r.error)})}
async function premigPut(entry){const db=await openPremig();try{const t=db.transaction('snaps','readwrite');t.objectStore('snaps').put(entry);await txDone(t);
 return await reqP(db.transaction('snaps').objectStore('snaps').get(entry.id))}finally{db.close()}}
async function premigList(){const db=await openPremig();try{return(await reqP(db.transaction('snaps').objectStore('snaps').getAll())).sort((a,b)=>b.at.localeCompare(a.at))}finally{db.close()}}

function openV2(){return new Promise((res,rej)=>{const r=indexedDB.open(DB_NAME,DB_VERSION);
 r.onupgradeneeded=()=>applySchema(r.result,r.transaction);
 r.onsuccess=()=>{r.result.onversionchange=()=>r.result.close();res(r.result)};
 r.onerror=()=>rej(r.error);r.onblocked=()=>{globalThis.__dbBlocked=true}})}

async function ensureMigrated(){
 const old=await probeDb(DB_NAME);if(!old)return{status:'fresh'};
 if(old.version>=DB_VERSION){old.close();return{status:'current'}}
 let data;try{data=await readStores(old,BK1)}finally{old.close()}
 const at=new Date().toISOString(),snap={app:'fieldsales',schema:1,createdAt:at,counts:countsOf(data),checksum:hash(JSON.stringify(data)),data},key='pre-v'+DB_VERSION+'-'+at;
 const back=await premigPut({id:key,at,fromVersion:old.version,snap});
 if(!back||!back.snap||back.snap.checksum!==snap.checksum||hash(JSON.stringify(back.snap.data))!==snap.checksum)throw new Error('فشل التحقق من النسخة الاحتياطية قبل الترحيل: لم تبدأ الترقية ولم يتغير شيء');
 return{status:'needs-upgrade',from:old.version,key,counts:snap.counts,checksum:snap.checksum}}

async function verifyMigration(db,m){const data=await readStores(db,BK1),counts=countsOf(data),checksum=hash(JSON.stringify(data));
 const ok=checksum===m.checksum&&BK1.every(s=>counts[s]===m.counts[s]);
 const rec={at:new Date().toISOString(),from:m.from,to:DB_VERSION,counts,expected:m.counts,checksum,backupKey:m.key,verified:ok,ack:false};
 const t=db.transaction('settings','readwrite'),st=t.objectStore('settings');st.put({id:'migration',value:rec});st.put({id:'schemaVersion',value:DB_VERSION});await txDone(t);return rec}

async function openDb(){MIG=await ensureMigrated();const db=await openV2();
 if(MIG.status==='needs-upgrade')MIG.result=await verifyMigration(db,MIG);return db}
