# Leaflet.markercluster (محلي، بلا CDN)
- المكتبة: Leaflet.markercluster، الإصدار المطلوب 1.5.3، ترخيص MIT (MIT-LICENCE.txt، حقوق David Leaver 2012).
- الملفات من مجلد dist/ الرسمي، كما أرسلها المستخدم دون تعديل: leaflet.markercluster.js (UMD مصغّر، 34136 بايت)، MarkerCluster.css، MarkerCluster.Default.css.
- sha256 لـ leaflet.markercluster.js: 1e4e1d22972a3926f48598e0caf14e3fe7049835d428a344fed4f9e3665b3508
- ملاحظة صدق: الملف المصغّر لا يحمل سلسلة رقم الإصدار، فلم يُتحقق من «1.5.3» نصياً. تحققنا من أنه ملف dist (UMD يعرّف L.MarkerClusterGroup/L.markerClusterGroup) ويحتوي ميزات سلسلة 1.5 (clusterPane، spiderLegPolylineOptions، refreshClusters، refreshIconOptions)، وجرّبناه فعلياً مع Leaflet 1.9.4 (انظر TEST_REPORT.md).
- آخر سطر في الملف تعليق sourceMappingURL لملف .map غير مرفق (لا أثر وظيفي؛ يظهر طلب 404 فقط عند فتح أدوات المطور).
- يُحمَّل بعد vendor/leaflet/leaflet.js وقبل map.js. لا Offline ولا CDN.
