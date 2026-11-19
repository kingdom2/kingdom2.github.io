/* schema.js — تعريف قاعدة البيانات المحلية (IndexedDB): الإصدار، المخازن، الفهارس، ودالة الترقية. بلا واجهة ولا منطق أعمال.
   قاعدة الترقية: إضافية فقط (مخازن وفهارس جديدة). لا تُعاد كتابة أي سجل موجود، ولا يُحذف أي مخزن. */
const DB_NAME='fieldsales',DB_VERSION=2,PREMIG_DB='fieldsales_premigration';
/* v = الإصدار الذي أُضيف فيه المخزن. ix = [اسم الفهرس، مسار المفتاح]. */
const SCHEMA_STORES={
 customers:{v:1,ix:[['by_class','class'],['by_status','status'],['by_sector','sector'],['by_updated','updatedAt'],['by_phone','phone']]},
 visits:{v:1,ix:[['by_customer','customerId'],['by_date','date']]},
 plans:{v:1,ix:[['by_date','date']]},
 orders:{v:1,ix:[['by_customer','customerId'],['by_status','status'],['by_visit','visitId'],['by_date','date'],['by_no','no']]},
 tasks:{v:1,ix:[['by_customer','customerId'],['by_status','status'],['by_due','due']]},
 settings:{v:1,ix:[]},fields:{v:1,ix:[]},audit:{v:1,ix:[['by_at','at']]},autobackups:{v:1,ix:[]},
 contacts:{v:2,ix:[['by_customer','customerId']]},
 activities:{v:2,ix:[['by_customer','customerId'],['by_at','at']]},
 reminders:{v:2,ix:[['by_customer','customerId'],['by_due','due'],['by_status','status']]},
 products:{v:2,ix:[['by_key','nameKey']]},
 savedFilters:{v:2,ix:[]}
};
const STORES=Object.keys(SCHEMA_STORES);
const V1_STORES=STORES.filter(s=>SCHEMA_STORES[s].v===1);
const NEW_STORES=STORES.filter(s=>SCHEMA_STORES[s].v>1);
/* يُستدعى داخل onupgradeneeded: ينشئ المفقود فقط (آمن للتكرار). */
function applySchema(db,tx){
 for(const[name,def]of Object.entries(SCHEMA_STORES)){
  const st=db.objectStoreNames.contains(name)?tx.objectStore(name):db.createObjectStore(name,{keyPath:'id'});
  for(const[ixn,kp]of def.ix)if(!st.indexNames.contains(ixn))st.createIndex(ixn,kp,{unique:false})}}
function hash(str){let h=2166136261;for(let i=0;i<str.length;i++){h^=str.charCodeAt(i);h=Math.imul(h,16777619)}return(h>>>0).toString(16)}
