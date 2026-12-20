# PRD وخطة بناء: تطبيق إعلانات الشقق

آخر تحديث: 2026-12-20

## نظرة عامة

أسهل تطبيق في مصر لنشر وطلب شقق الإيجار والبيع: الإعلان يتعمل في أقل من دقيقة بالفويس أو الكتابة، وكل شقة تظهر مرة واحدة بس.

**المشكلة**

- إنشاء إعلان في التطبيقات الحالية بياخد فورم طويل، وأغلب الملاك مش بيكملوه.
- نفس الشقة بتتنشر 5–10 مرات من سماسرة مختلفين، والمستخدم بيضيع وقته.
- اللي بيدور مالوش طريقة يقول "عايز كذا" ويستنى حد يجيبله.

**الحل**

1. **إعلان بالفويس/الكتابة:** AI يحوّل الكلام لإعلان منظم، والمستخدم يراجع بس.
2. **وحدة واحدة لكل شقة:** نظام منع تكرار يربط كل الإعلانات بنفس الوحدة.
3. **دوّرلي:** طلب بحث برسوم جدية بسيطة، والفريق يدوّر ويجيب الوحدة مقابل عمولة.

**الشرائح**

| الشريحة | عايز إيه | بيدفع إزاي |
| --- | --- | --- |
| المالك | ينشر بسرعة ويوصل لمستأجر جاد | مجاني + تمييز إعلان |
| السمسار | يعرض وحدات كتير ويجيب عملاء | اشتراك شهري |
| الباحث | يلاقي شقة حقيقية من غير لف | رسوم دوّرلي + عمولة |

**المنافسون:** Aqarmap، Dubizzle، Property Finder، وجروبات فيسبوك. الميزة عندنا هي سرعة إنشاء الإعلان ونظافة البيانات من التكرار، مش كمية الإعلانات.

## نطاق الـ MVP

الـ MVP بيغطي منطقة واحدة (مثلًا التجمع الخامس أو السويس) و3 ميزات أساسية، والهدف 500 وحدة حقيقية و50 طلب دوّرلي في أول 3 شهور.

| الميزة | في الـ MVP | بعدين |
| --- | --- | --- |
| تسجيل برقم الموبايل (OTP) | ✓ |  |
| إنشاء إعلان بالفويس/الكتابة + صور | ✓ |  |
| مراجعة الحقول اللي استخرجها الـ AI | ✓ |  |
| منع التكرار (صور + موقع + مواصفات) | ✓ |  |
| بحث بفلاتر + خريطة | ✓ |  |
| تواصل (اتصال / واتساب) | ✓ | شات داخلي |
| طلب دوّرلي + دفع الرسوم | ✓ |  |
| لوحة تشغيل للفريق (طلبات، مراجعة تكرار، توثيق) | ✓ |  |
| حسابات سماسرة + اشتراكات |  | ✓ |
| تمييز الإعلانات المدفوع |  | ✓ |
| توثيق المالك بالمستندات |  | ✓ |
| تنبيهات بحث محفوظ |  | ✓ |
| تطبيقات متاجر (Capacitor) |  | ✓ (PWA الأول) |

**خارج النطاق تمامًا:** تمويل عقاري، عقود إلكترونية، كمبوندات المطورين، عقارات تجارية.

## رحلات المستخدم والشاشات

**رحلة ١: نشر إعلان (المالك أو السمسار)**

1. يضغط زرار "اعرض شقتك" ويختار: إيجار أو بيع.
2. يسجّل فويس أو يكتب نص حر بالعامية.
3. يرفع من 3 لـ 20 صورة.
4. يحدد الموقع على الخريطة (أو يسيب الـ AI يقترحه من الكلام).
5. شاشة المراجعة: الحقول متعبية، والناقص متعلّم بلون مختلف وعليه سؤال.
6. فحص التكرار: لو الوحدة موجودة، يظهر "الوحدة دي منشورة قبل كده" مع خيار "أنا المالك" أو "أنا وسيط عليها".
7. نشر، والإعلان يدخل حالة "قيد المراجعة" لو درجة التكرار متوسطة.

**رحلة ٢: البحث**

1. الرئيسية: شريط بحث + فويس ("عايز شقة ٣ أوض في التجمع تحت ١٥ ألف").
2. نتائج بقائمة وخريطة، وكل وحدة تظهر مرة واحدة حتى لو عليها أكتر من معلن.
3. صفحة الوحدة: الصور، المواصفات، المعلنين (المالك أولًا)، زرار اتصال/واتساب.
4. لو مفيش نتيجة مناسبة: زرار "دوّرلي".

**رحلة ٣: دوّرلي**

1. الطلب بالفويس أو الفورم: المنطقة، الميزانية، الغرف، موعد الانتقال.
2. دفع رسوم الجدية (Paymob / فوري / InstaPay).
3. الطلب يظهر في لوحة الفريق، ويتعمل matching تلقائي فورًا مع الوحدات الموجودة.
4. الفريق يضيف ترشيحات (من التطبيق أو من بره)، والعميل يستلمها في التطبيق وواتساب.
5. العميل يقبل أو يرفض كل ترشيح، ويحجز معاينة.
6. عند الإغلاق: تسجيل الصفقة وتحصيل العمولة.

**قائمة الشاشات (MVP)**

| # | الشاشة | المستخدم |
| --- | --- | --- |
| 1 | تسجيل الدخول بـ OTP | الكل |
| 2 | الرئيسية + البحث | الكل |
| 3 | نتائج (قائمة/خريطة) | الكل |
| 4 | صفحة الوحدة | الكل |
| 5 | إنشاء إعلان: إدخال (فويس/نص/صور) | معلن |
| 6 | إنشاء إعلان: مراجعة + تكرار | معلن |
| 7 | إعلاناتي | معلن |
| 8 | طلب دوّرلي + دفع | باحث |
| 9 | طلباتي + الترشيحات | باحث |
| 10 | المفضلة | الكل |
| 11 | الحساب | الكل |
| 12 | لوحة التشغيل (Desk) | الفريق |

## المتطلبات الوظيفية

### FR-1: إنشاء الإعلان بالـ AI

- **فويس:** تسجيل حتى 2 دقيقة، يترفع ويتحول لنص (Speech-to-Text يدعم العامية المصرية).
- **الاستخراج:** LLM يحوّل النص لـ JSON بالـ schema اللي تحت، مع `confidence` لكل حقل.
- **الحقول الناقصة:** أقصى سؤالين متابعة، والباقي يكمله المستخدم في شاشة المراجعة.
- **الصور:** ضغط في المتصفح قبل الرفع (أقصى عرض 1600px)، وحساب pHash على السيرفر.
- **وصف تلقائي:** الـ AI يكتب عنوان ووصف نظيف للإعلان من البيانات.
- **زمن مستهدف:** من فتح الشاشة للنشر أقل من 90 ثانية.

```json
{
  "purpose": "rent | sale",
  "property_type": "apartment | duplex | studio | villa | chalet",
  "governorate": "", "city": "", "district": "", "compound": "",
  "area_sqm": 0, "bedrooms": 0, "bathrooms": 0, "floor": 0,
  "finishing": "none | semi | full | super_lux",
  "furnished": false,
  "price_egp": 0, "payment": "cash | installments | monthly | yearly",
  "deposit_egp": 0,
  "amenities": ["elevator", "parking", "security"],
  "advertiser_role": "owner | broker",
  "missing_fields": [],
  "confidence": {"price_egp": 0.9}
}
```

### FR-2: البحث

- فلاتر: الغرض، المنطقة، السعر، المساحة، الغرف، التشطيب، مفروش.
- بحث بالفويس/النص الحر: نفس الـ LLM يحوّل الجملة لفلاتر.
- خريطة بنتائج داخل حدود الشاشة (bounding box).
- النتائج على مستوى **الوحدة** مش الإعلان، فمفيش تكرار في القائمة.
- ترتيب: الأحدث، الأرخص، الأقرب، والمالك قبل السمسار عند التساوي.

### FR-3: دوّرلي

- طلب بنفس طريقة الإدخال بالفويس، ويتحول لـ `Search Request`.
- رسوم جدية ثابتة يحددها الأدمن (مبدئيًا 150 ج.م)، تتخصم من العمولة لو الصفقة اتقفلت.
- حالات الطلب: `new → paid → searching → shortlisted → viewing → closed_won / closed_lost / refunded`.
- SLA: أول ترشيحات خلال 48 ساعة، وإلا استرداد تلقائي أو تمديد بموافقة العميل.
- matching تلقائي كل ما وحدة جديدة تتنشر وتطابق طلب مفتوح.
- العمولة: نسبة يحددها الأدمن لكل نوع (إيجار: جزء من شهر، بيع: نسبة من السعر).

### FR-4: منع التكرار

- كل إعلان جديد يتفحص قبل النشر، والنتيجة: `new_unit` أو `attach_to_unit` أو `manual_review`.
- التفاصيل في قسم "نظام منع التكرار".

### FR-5: الثقة والتشغيل

- رقم موبايل موثّق لكل معلن، وحد أقصى 3 إعلانات نشطة مجانًا للحساب.
- زرار "بلّغ" (مؤجرة، سعر غلط، وهمي)، و3 بلاغات تخفي الإعلان لحد المراجعة.
- انتهاء الإعلان تلقائيًا بعد 30 يوم مع تذكير بالتجديد.
- لوحة تشغيل: مراجعة التكرار، طلبات دوّرلي، البلاغات، المدفوعات.

## المعمارية التقنية

الـ backend على Frappe عشان خبرتك فيه، ولأن الـ Desk بيديك لوحة تشغيل جاهزة للفريق من غير ما تبنيها. الواجهة Vue 3 كـ PWA، ونفس الكود يتغلف بـ Capacitor للمتاجر.

| الطبقة | الاختيار | ليه |
| --- | --- | --- |
| الواجهة | Vue 3 + Vite + TypeScript + Tailwind + frappe-ui | RTL سهل، وfrappe-ui متوافق مع Frappe |
| الموبايل | PWA أولًا، بعدين Capacitor (Android + iOS) | كود واحد |
| الـ Backend | Frappe v15 (Python) | الـ API والصلاحيات والـ Desk جاهزين |
| قاعدة البيانات | MariaDB | pHash كـ BIGINT (signed) ومقارنة بـ `BIT_COUNT(a ^ b)` |
| البحث | Meilisearch | فلاتر + بحث جغرافي + بحث هجين بالـ embeddings |
| الـ Jobs | Frappe background jobs (RQ + Redis) | التفريغ الصوتي، الاستخراج، فحص التكرار |
| الصور | Cloudflare R2 (S3) + CDN | تكلفة قليلة ومفيش رسوم خروج |
| Speech-to-Text | Gemini أو OpenAI transcribe | بيدعموا العامية المصرية |
| الاستخراج + الوصف | Claude API (structured JSON) | دقة عالية في العربي |
| Embeddings | نموذج embeddings متعدد اللغات | تشابه الوصف في منع التكرار |
| الخرائط | Leaflet + OpenStreetMap (Google Places للـ autocomplete بس) | تقليل تكلفة الخرائط |
| OTP والإشعارات | WhatsApp Business API + SMS احتياطي | الناس في مصر عايشة على واتساب |
| الدفع | Paymob (كارت، محافظ، فوري) | الأشهر في مصر |
| الاستضافة | VPS (Hetzner أو DigitalOcean) + Docker | رخيص ومرن |

```mermaid
flowchart TD
  A["Mobile app<br/>Vue 3 PWA + Capacitor"] --> B["Frappe app: aqar<br/>REST API · DocTypes · permissions · webhooks"]
  O["Ops team<br/>Frappe Desk"] --> B
  B --> D["MariaDB<br/>Units · Listings · pHash"]
  B --> J["Redis + RQ jobs<br/>parse · dedup · matching"]
  B --> M["Meilisearch<br/>geo + hybrid search"]
  J --> X["External services<br/>STT · Claude · embeddings · R2 · Paymob · WhatsApp"]
```

التطبيق واللوحة بيكلموا نفس الـ Frappe app، وأي حاجة بطيئة (تفريغ صوتي، استخراج، فحص تكرار، matching) بتروح job في الخلفية.

**بديل لو عايز تبعد عن Frappe:** Supabase (Postgres + PostGIS + pgvector + Auth + Storage) مع نفس الواجهة. أسرع في البداية، بس هتبني لوحة التشغيل بنفسك.

## نموذج البيانات

القاعدة الأساسية: **Property Unit** هي الشقة الفعلية (سجل واحد)، و**Listing** هو عرض معلن واحد عليها. البحث بيعرض الـ Units، والتواصل بيتم مع الـ Listings.

| DocType | الحقول الأساسية | ملاحظات |
| --- | --- | --- |
| App User | phone (unique)، full\_name، role (owner/broker/seeker)، verified، active\_listings\_count | مربوط بـ Frappe User |
| Property Unit | governorate، city، district، compound، building\_no، floor، unit\_no، lat، lng، geohash7، area\_sqm، bedrooms، bathrooms، property\_type، finishing، status (active/rented/sold/archived)، canonical\_listing | الشقة الحقيقية، مفيهاش سعر |
| Listing | unit (Link)، advertiser (Link)، advertiser\_role، purpose، price\_egp، payment، deposit\_egp، furnished، title، description، raw\_text، audio\_file، ai\_json، status (draft/review/active/expired/removed)، expires\_on، dedup\_score، dedup\_decision | سعر لكل معلن |
| Listing Image | listing، file\_url، phash (BIGINT signed، شوف الملاحظة تحت)، phash\_hex، width، height، sort\_order، is\_cover | child table |
| Dedup Candidate | listing، candidate\_unit، score، signals (JSON)، decision (pending/merged/new)، reviewed\_by | طابور المراجعة اليدوية |
| Search Request | seeker، raw\_text، audio\_file، purpose، districts، budget\_min، budget\_max، bedrooms\_min، move\_in\_by، fee\_paid، status، assigned\_to، sla\_due | طلب دوّرلي |
| Request Suggestion | request، unit، listing (اختياري)، external\_notes، status (sent/accepted/rejected/viewed) | ترشيحات الفريق |
| Deal | request، unit، listing، final\_price، commission\_egp، commission\_status | للعمولة |
| Payment | user، reference\_doctype، reference\_name، amount، gateway، gateway\_ref، status | Paymob |
| Report | listing، reporter، reason، notes، status | البلاغات |
| Favorite | user، unit |  |
| App Settings | seeker\_fee\_egp، rent\_commission\_pct، sale\_commission\_pct، free\_listing\_limit، dedup\_thresholds | Single DocType |

**Indexes مهمة:** `(geohash7, bedrooms, area_sqm)` على Property Unit، و`phash` على Listing Image، و`(status, purpose)` على Listing.

**تخزين الـ pHash:** الـ pHash رقم 64 bit من غير إشارة (من 0 لـ 2^64−1)، وحقل `Int` في Frappe v15 بيتعمل `int(11)` يعني 32 bit بس، فمينفعش نستخدمه. القرار:

- عمود `phash` نوعه `BIGINT` (signed) في جدول `tabListing Image`، بيتضاف بـ `after_migrate` hook (`ADD COLUMN IF NOT EXISTS` + index)، ومش متعرّف كحقل في الـ DocType عشان `bench migrate` ميرجعوش `int(11)` ويقص الأرقام.
- قبل التخزين بنحوّل الرقم لـ signed في Python: `h - 2**64 if h >= 2**63 else h`، وعند القراءة بنرجّعه: `h + 2**64 if h < 0 else h`. الدالتين في `aqar/dedup/phash.py` وعليهم tests (0، 2^63−1، 2^63، 2^64−1).
- `BIT_COUNT(a ^ b)` بيدي نفس النتيجة على الأرقام الـ signed، لأن MariaDB بتعمل الـ XOR على الـ 64 bit كلهم.
- حقل `phash_hex` (Data، 16 حرف) للعرض في الـ Desk والـ debugging بس، مش للمقارنة.

## نظام منع التكرار

كل إعلان جديد ياخد درجة من 0 لـ 100 مقابل كل وحدة مرشحة، والدرجة دي بتحدد: ربط تلقائي، أو مراجعة يدوية، أو وحدة جديدة. الأرقام دي قيم بداية تتضبط من بيانات أول شهر.

**الخطوات**

1. **تضييق المرشحين (blocking):** وحدات في نفس الـ geohash7 أو المجاورين الثمانية (تقريبًا 150 متر)، ونفس عدد الغرف، والمساحة ± 15%.
2. **مرشحين بالصور من أي مكان:** أي وحدة فيها صورة مسافة Hamming بينها وبين صورة جديدة ≤ 6، حتى لو الموقع مختلف (السماسرة بيغيروا العنوان أحيانًا).
3. **حساب الإشارات** لكل مرشح (الجدول تحت).
4. **القرار:** ≥ 75 ربط تلقائي بالوحدة، 45–74 مراجعة يدوية، < 45 وحدة جديدة.
5. **لو اتربط:** الإعلان يظهر كمعلن إضافي على الوحدة، والـ canonical listing يبقى: المالك أولًا، وبعدين الأقدم.

| الإشارة | الوزن | الحساب |
| --- | --- | --- |
| تطابق الصور | 40 | نسبة الصور الجديدة اللي لها شبيه (Hamming ≤ 6) |
| المسافة | 20 | 20 لو < 30 متر، وتنزل خطيًا لـ 0 عند 300 متر |
| نفس الدور + المساحة ± 5% | 15 | لو الدور مجهول: نص الوزن |
| تشابه الوصف (embeddings) | 15 | cosine similarity × 15 |
| نفس رقم المعلن أو الكمبوند + رقم العمارة | 10 | 10 لو واحد منهم متطابق |

**حالات خاصة**

- **نفس المعلن نشر نفس الوحدة مرتين:** منع مباشر وتوجيه لتعديل الإعلان القديم.
- **وحدتين متطابقتين فعلًا في نفس العمارة** (نفس النموذج في أدوار مختلفة): الدور المختلف ينزل الدرجة لـ 0 في بند الدور، ولو في شك تروح للمراجعة.
- **صور رندر من المطور:** صورة تتكرر في أكتر من 5 وحدات تتعلّم `generic` ومتتحسبش في تطابق الصور.
- **المالك ينازع:** "دي شقتي" ← طلب توثيق والفريق يحسم.
- **بعد الإيجار أو البيع:** الوحدة تتقفل وكل إعلاناتها تنتهي مرة واحدة.

## الـ API

كل الـ endpoints تحت `/api/method/aqar.api.*` (اسم الـ app مبدئي: `aqar`)، والمصادقة بـ token بعد OTP. المهام التقيلة بترجع `job_id` والواجهة تعمل polling أو تستقبل realtime عبر socket.io.

| Method | Endpoint | الوظيفة |
| --- | --- | --- |
| POST | auth.send\_otp | إرسال كود على واتساب/SMS |
| POST | auth.verify\_otp | تأكيد وإرجاع token |
| POST | listing.upload\_media | رفع صور/صوت (presigned URL لـ R2) |
| POST | listing.parse | نص أو صوت ← job: تفريغ + استخراج ← ai\_json |
| POST | listing.check\_duplicates | ai\_json + صور + موقع ← مرشحين + قرار |
| POST | listing.publish | حفظ الإعلان بعد المراجعة (مع القرار) |
| GET | listing.mine | إعلاناتي |
| POST | listing.update\_status | تجديد / إيقاف / "اتأجرت" |
| GET | search.units | فلاتر + bbox + ترتيب + صفحات |
| POST | search.parse\_query | جملة/فويس ← فلاتر |
| GET | unit.get | تفاصيل الوحدة + المعلنين |
| POST | unit.contact | تسجيل تواصل + إرجاع رقم/رابط واتساب |
| POST | request.create | طلب دوّرلي ← رابط دفع |
| POST | payment.webhook | Paymob callback (HMAC) |
| GET | request.mine | طلباتي + الترشيحات |
| POST | request.respond | قبول/رفض ترشيح |
| POST | favorite.toggle | المفضلة |
| POST | report.create | بلاغ عن إعلان |

**Rate limits:** OTP 3 مرات/ساعة لكل رقم، وparse 20 مرة/ساعة لكل مستخدم (لحماية تكلفة الـ AI).

## نموذج الربح والمقاييس

الدخل في أول 6 شهور جاي من دوّرلي، واشتراكات السماسرة بتبدأ بعد ما يبقى فيه زيارات كفاية. كل الأسعار مبدئية ومحتاجة اختبار في السوق.

| المصدر | السعر المبدئي | يبدأ |
| --- | --- | --- |
| رسوم جدية دوّرلي | 150 ج.م للطلب | MVP |
| عمولة دوّرلي (إيجار) | نص شهر إيجار | MVP |
| عمولة دوّرلي (بيع) | نسبة من السعر تتحدد بعد المراجعة القانونية | MVP |
| اشتراك سمسار | 300–800 ج.م/شهر حسب عدد الإعلانات | المرحلة 2 |
| تمييز إعلان | 50–100 ج.م/أسبوع | المرحلة 2 |

**مقاييس النجاح (أول 3 شهور في منطقة واحدة)**

| المقياس | الهدف |
| --- | --- |
| وحدات نشطة (بدون تكرار) | 500 |
| متوسط وقت إنشاء الإعلان | < 90 ثانية |
| نسبة اللي بيكملوا الإعلان بعد ما يبدأوه | > 70% |
| دقة الربط التلقائي في منع التكرار | > 95% |
| طلبات دوّرلي مدفوعة | 50 |
| نسبة إغلاق طلبات دوّرلي | > 25% |
| تكلفة الـ AI للإعلان الواحد | < 1 ج.م |

## خطة البناء مع Claude Code

الـ MVP في 7 مراحل، حوالي 8–10 أسابيع بشغل جزئي. كل مرحلة بتخلص بحاجة تقدر تجربها، وماتبدأش اللي بعدها قبل ما تعدي معيار القبول.

### طريقة الشغل

1. حط المستند ده في الريبو كـ `docs/PRD.md`، واعمل `CLAUDE.md` في الجذر (القالب تحت).
2. كل مرحلة: ابدأ بـ Plan Mode، راجع الخطة، بعدين نفّذ.
3. اطلب tests مع كل ميزة، خصوصًا منع التكرار والدفع.
4. commit بعد كل مهمة ناجحة، وsession جديدة لكل مرحلة عشان الـ context يفضل نضيف.

**قالب CLAUDE.md**

```markdown
# Aqar — Egyptian apartment listings app
Read docs/PRD.md before any task.

## Stack
- Backend: Frappe v15 app `aqar` (apps/aqar). MariaDB. Redis/RQ jobs.
- Frontend: Vue 3 + Vite + TS + Tailwind + frappe-ui in /frontend. RTL Arabic first.
- Mobile: PWA, then Capacitor.

## Rules
- Property Unit = the real apartment; Listing = one advertiser's offer. Search returns Units.
- All AI calls go through aqar/ai/ (one module per provider) and run in background jobs.
- Never call external APIs in request handlers; enqueue.
- Whitelisted APIs live in aqar/api/<area>.py and validate input.
- UI copy in Egyptian Arabic; code and comments in English.
- Write pytest/FrappeTestCase tests for every API and for dedup scoring.

## Commands
- bench start | bench --site aqar.local run-tests --app aqar
- cd frontend && npm run dev | npm run build
```

### المراحل

| # | المرحلة | المدة | معيار القبول |
| --- | --- | --- | --- |
| 0 | الإعداد | 3 أيام | bench + الـ app + الواجهة شغالين محليًا بـ Docker |
| 1 | البيانات + المصادقة | أسبوع | كل الـ DocTypes + تسجيل دخول بـ OTP شغال |
| 2 | إنشاء الإعلان بالـ AI | أسبوعين | فويس ← إعلان منشور في < 90 ثانية |
| 3 | منع التكرار | أسبوع | الـ tests بتغطي كل الحالات الخاصة |
| 4 | البحث وصفحة الوحدة | أسبوع | بحث بالفويس + خريطة + تواصل |
| 5 | دوّرلي + الدفع | أسبوعين | طلب مدفوع ← ترشيح ← صفقة |
| 6 | النشر والـ PWA | أسبوع | شغال على دومين + قابل للتثبيت على الموبايل |
| 7 | تطبيقات المتاجر | أسبوع | APK + نسخة TestFlight |

### المهام والـ prompts

**المرحلة 0: الإعداد**

- [ ] ريبو واحد: `apps/aqar` + `frontend/` + `docker/`
- [ ] frappe\_docker للتطوير + Meilisearch في docker-compose
- [ ] الواجهة بـ RTL وخط عربي (IBM Plex Sans Arabic أو Cairo)
- [ ] الواجهة على المسار `/m` مش `/app` (`/app` هو الـ Desk في Frappe v15 والفريق محتاجه)

> Prompt: Read docs/PRD.md and CLAUDE.md. Set up a monorepo with a new Frappe v15 app `aqar`, a Vue 3 + Vite + TS + Tailwind + frappe-ui frontend served at /m (NOT /app, which is Frappe v15 Desk; use website_route_rules `/m/<path:app_path>` -> `m` and Vue Router base `/m`), and a docker-compose with Frappe, MariaDB, Redis and Meilisearch. Make the frontend RTL Arabic by default. Give me the exact commands to run it locally.

**المرحلة 1: البيانات + المصادقة**

- [ ] كل الـ DocTypes من قسم "نموذج البيانات" + الـ indexes
- [ ] صلاحيات: المعلن يشوف إعلاناته بس، والفريق بدور Ops Agent
- [ ] OTP عبر WhatsApp Cloud API + rate limit
- [ ] شاشات الدخول والحساب

> Prompt: Create all DocTypes from the "نموذج البيانات" section of the PRD with the listed indexes and permissions (roles: Seeker, Advertiser, Ops Agent). Then build phone OTP login (auth.send\_otp / auth.verify\_otp) using WhatsApp Cloud API with an SMS fallback interface, 3 sends per hour per phone, and token auth. Add tests.

**المرحلة 2: إنشاء الإعلان بالـ AI**

- [ ] رفع الصور والصوت لـ R2 (presigned) + ضغط في المتصفح
- [ ] job: تفريغ صوتي ← استخراج JSON ← أسئلة الناقص
- [ ] شاشة المراجعة بحقول متعبية + الخريطة
- [ ] 30 مثال حقيقي بالعامية كـ eval set للاستخراج

> Prompt: Build the listing creation flow per FR-1. Backend: listing.upload\_media (R2 presigned URLs), listing.parse as a background job (speech-to-text, then Claude structured extraction into the JSON schema in FR-1, then up to 2 follow-up questions for missing fields), realtime progress to the client. Frontend: record/type/upload screen and a review screen with prefilled fields, missing fields highlighted, and a map pin. Add an eval script that runs extraction on tests/fixtures/listings\_ar.json and reports per-field accuracy.

**المرحلة 3: منع التكرار**

- [ ] حساب pHash لكل صورة (مكتبة imagehash) وتخزينه BIGINT signed زي ما مكتوب في "نموذج البيانات"
- [ ] blocking بالـ geohash + مرشحين بالصور
- [ ] دالة الدرجة بالأوزان من App Settings
- [ ] طابور المراجعة في الـ Desk مع عرض الصور جنب بعض

> Prompt: Implement the dedup system exactly as described in the "نظام منع التكرار" section: pHash per image, geohash7 + neighbours blocking, image-based candidates by Hamming distance via BIT\_COUNT, weighted score with weights and thresholds read from App Settings, decisions new\_unit / attach\_to\_unit / manual\_review, generic-image flag, and all special cases. Write unit tests for each special case first, then the implementation. Add a Desk page for Dedup Candidate review showing both units’ photos side by side with Merge / Keep separate buttons.

**المرحلة 4: البحث وصفحة الوحدة**

- [ ] مزامنة الـ Units النشطة لـ Meilisearch (on\_update hooks)
- [ ] search.parse\_query للبحث بالفويس
- [ ] نتائج قائمة/خريطة + صفحة الوحدة + زرار واتساب

> Prompt: Index active Property Units into Meilisearch with geo and filterable fields, synced from doc hooks. Build search.units (filters, bbox, sort, pagination) and search.parse\_query (Arabic free text or voice to filters via Claude). Frontend: home with voice search, results as list and Leaflet map, unit page with gallery, specs, advertisers (owner first) and a WhatsApp contact button that logs unit.contact.

**المرحلة 5: دوّرلي + الدفع**

- [ ] طلب بالفويس ← Search Request
- [ ] Paymob (كارت + محافظ) + webhook بـ HMAC
- [ ] matching تلقائي مع الوحدات الجديدة
- [ ] لوحة الفريق: Kanban بالحالات + SLA + إضافة ترشيحات
- [ ] إشعارات واتساب للعميل عند كل ترشيح

> Prompt: Build the دوّرلي flow per FR-3: request.create from voice/text, Paymob payment link and HMAC-verified webhook, status machine with SLA timers and auto-refund job, auto-matching job on every new Unit, Ops Kanban in Desk, Request Suggestion with accept/reject from the client, WhatsApp notifications, and Deal + commission records. Tests for the webhook and the status machine.

**المرحلة 6: النشر والـ PWA**

- [ ] VPS + Docker + SSL + backups يومية
- [ ] manifest + service worker + شاشة "ثبّت التطبيق"
- [ ] Sentry + مراقبة تكلفة الـ AI لكل إعلان

**المرحلة 7: تطبيقات المتاجر**

- [ ] Capacitor: ميكروفون، كاميرا، موقع، push notifications
- [ ] أيقونات + splash + سياسة خصوصية
- [ ] حساب Google Play (دفعة واحدة) + Apple Developer (سنوي) + مراجعة المتاجر

> Prompt: Wrap the frontend with Capacitor for Android and iOS. Use native plugins for microphone, camera, geolocation and push notifications, with web fallbacks so the same code keeps working as a PWA. Generate icons and splash screens and give me a release checklist for Play Store and App Store.

## المخاطر والإطلاق

أكبر خطر مش تقني: التطبيق ممكن ينزل ومفيهوش وحدات كفاية. عشان كده الإطلاق بيبدأ بمنطقة واحدة ومخزون مجمّع يدويًا.

| الخطر | الحل |
| --- | --- |
| مفيش وحدات في البداية | منطقة واحدة، و200 وحدة مجمّعة بالتليفون مع ملاك وسماسرة قبل الإطلاق |
| السماسرة يغرقوا التطبيق | حد الـ 3 إعلانات المجانية + منع التكرار + المالك أولًا في الترتيب |
| إعلانات وهمية | OTP إجباري، بلاغات، انتهاء بعد 30 يوم |
| العميل والمالك يتفقوا من ورا دوّرلي | اتفاقية مكتوبة قبل المعاينة، والفريق يحضر المعاينات |
| تكلفة الـ AI تزيد | rate limits، نماذج صغيرة للاستخراج، مراقبة التكلفة لكل إعلان |
| خطأ في دمج وحدتين مختلفتين | حد الربط التلقائي عالي (75)، وزرار "فصل" في الـ Desk |
| رفض التطبيق من App Store | PWA شغالة الأول، وميزات native حقيقية (ميكروفون، push) في نسخة iOS |

**قانوني (محتاج محامي قبل الإطلاق)**

- [ ] الإطار القانوني لأخذ عمولة وساطة عقارية في مصر (ترخيص، سجل تجاري، نشاط)
- [ ] شروط الاستخدام + سياسة الخصوصية (قانون حماية البيانات الشخصية المصري)
- [ ] سياسة استرداد رسوم دوّرلي
- [ ] اتفاقية عمولة مع السماسرة الشركاء

**خطة الإطلاق**

1. **الأسابيع 1–8:** البناء، وفي نفس الوقت تجميع 200 وحدة وقائمة انتظار من جروبات فيسبوك المنطقة.
2. **الأسبوع 9:** إطلاق مغلق لـ 50 مستخدم وتظبيط أوزان منع التكرار.
3. **الأسبوع 10:** إطلاق عام في المنطقة + إعلانات ممولة بميزانية صغيرة على دوّرلي.
4. **بعد 3 شهور:** لو المقاييس اتحققت، التوسع لمنطقة تانية وتشغيل اشتراكات السماسرة.

**أسئلة مفتوحة**

| السؤال | بيأثر على إيه | لازم يتحسم قبل |
| --- | --- | --- |
| اسم التطبيق والدومين | اسم الـ PWA، الـ manifest، حساب WhatsApp Business، Paymob، المتاجر | المرحلة 6 (النشر)، والأحسن قبل تسجيل WhatsApp وPaymob |
| منطقة الإطلاق: التجمع الخامس أم السويس؟ | بيانات الأحياء والكمبوندات، تجميع أول 200 وحدة، جروبات فيسبوك، أسعار دوّرلي | أسبوع 1 (تجميع الوحدات بيبدأ من أول يوم) |
| مين هيشتغل على طلبات دوّرلي في البداية؟ (إنت، موظف، ولا سماسرة شركاء) | الـ SLA، صلاحيات الـ Desk، اتفاقية العمولة، توزيع الطلبات | المرحلة 5 (دوّرلي + الدفع) |
