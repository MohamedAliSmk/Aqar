# Aqar

تطبيق ويب (PWA + Android/iOS عبر Capacitor) لإنشاء إعلانات إيجار وبيع الشقق في مصر بالفويس أو الكتابة، مع منع تكرار الوحدات وخدمة «دوّرلي» للبحث بالنيابة عن العميل.

- **المتطلبات وخطة البناء:** [docs/PRD.md](docs/PRD.md)
- **تعليمات Claude Code:** [CLAUDE.md](CLAUDE.md)

## الحالة

- المرحلة 0 (الإعداد): تطبيق Frappe + واجهة Vue بالعربي RTL + Docker للتطوير.
- المرحلة 1 (البيانات + المصادقة): كل الـ DocTypes من الـ PRD، أدوار Seeker / Advertiser / Ops Agent، وتسجيل الدخول بـ OTP على واتساب (`/m/login` و`/m/account`).
- المرحلة 4 (البحث وصفحة الوحدة): بحث بالفلاتر والخريطة والكلام/الفويس، صفحة الوحدة بالمعلنين (المالك الأول) وزرار واتساب/اتصال، المفضلة، وتجديد/إيقاف/"اتأجرت" من إعلاناتي.
- المرحلة 6 (النشر والـ PWA): Docker للإنتاج مع HTTPS تلقائي وباك أب يومي برّه السيرفر، تطبيق قابل للتثبيت (manifest + service worker + شاشة «ثبّت التطبيق»)، Sentry، ومراقبة تكلفة الـ AI لكل إعلان. خطوات النشر في [docs/DEPLOY.md](docs/DEPLOY.md).

## هيكل الريبو

| المسار | فيه إيه |
| --- | --- |
| `apps/aqar/` | تطبيق Frappe v15 (الـ API في `aqar/api/`، الـ AI في `aqar/ai/`) |
| `frontend/` | Vue 3 + Vite + TS + Tailwind + frappe-ui، بيتبني جوه `apps/aqar/aqar/public/frontend` |
| `docker/` | docker-compose للتطوير: Frappe, MariaDB, Redis, Meilisearch, Vite |

الواجهة بتتعرض على `/m` (مش `/app` عشان ده مسار الـ Desk في Frappe v15).

## التشغيل محليًا بـ Docker

```bash
docker compose -f docker/docker-compose.yml up
```

أول مرة بتاخد 5–10 دقايق (بتعمل bench وتنزّل Frappe v15 وتعمل الموقع `aqar.local`). بعد كده:

| الرابط | إيه |
| --- | --- |
| http://localhost:8080/m | الواجهة (Vite، بتتحدث لوحدها مع كل تعديل) |
| http://localhost:8000/app | لوحة التشغيل (Desk) — `Administrator` / `admin` |
| http://localhost:7700 | Meilisearch (المفتاح: `aqar-dev-master-key`) |

أوامر مفيدة:

```bash
# tests الـ backend
docker compose -f docker/docker-compose.yml exec frappe bench --site aqar.local run-tests --app aqar

# بناء الواجهة للإنتاج (بعدها تفتح على http://localhost:8000/m)
docker compose -f docker/docker-compose.yml exec frontend npm run build

# مسح كل حاجة والبدء من الأول
docker compose -f docker/docker-compose.yml down -v
```

## التشغيل على bench موجود (من غير Docker)

```bash
cd ~/frappe-bench
ln -s /path/to/Aqar/apps/aqar apps/aqar
./env/bin/pip install -e apps/aqar
sed -i -e '$a\' sites/apps.txt && echo aqar >> sites/apps.txt   # الملف ممكن ميكونش آخره سطر جديد
bench new-site aqar.local --install-app aqar && bench use aqar.local
bench start
# في terminal تاني:
cd /path/to/Aqar/frontend && npm install && npm run dev   # http://localhost:8080/m
```

## تسجيل الدخول بـ OTP

الكود بيتبعت من background job (`aqar.auth.otp.deliver`)، فلازم الـ worker يكون شغال (`bench start` بيشغله).
الترتيب: واتساب الأول، ولو فشل أو مش متظبط يروح SMS.

- **واتساب:** من الـ Desk افتح **App Settings** وحط Phone Number ID وAccess Token واسم قالب authentication متوافق عليه من Meta (فيه زرار copy code).
- **التطوير من غير واتساب:** في **App Settings** اختار SMS Provider = `log`، والكود هيظهر في لوج الـ worker (بيشتغل في developer mode بس).
- الحدود (من App Settings): 3 أكواد في الساعة لكل رقم، الكود صالح 10 دقايق، و5 محاولات غلط.

بعد الدخول الـ API بترجع `token` والواجهة بتبعته في كل طلب: `Authorization: token <api_key>:<api_secret>`.

## البحث (Meilisearch)

البحث بيرجع **وحدات** مش إعلانات (`/m/search`، وصفحة الوحدة `/m/unit/<id>`).

- لو `meilisearch_url` متظبط في الـ site config (الـ Docker بيظبطه)، كل تغيير في إعلان أو وحدة بيعمل job تحدّث الـ index (الـ worker لازم يكون شغال).
- من غير Meilisearch، أو لو وقع، نفس البحث بيشتغل على MariaDB (أبطأ بس نفس الفلاتر والترتيب).
- إعادة بناء الـ index كله: `bench --site aqar.local execute aqar.search.sync.reindex_all`
- البحث بالكلام/الفويس (`search.parse_query`) محتاج مفتاح Anthropic في App Settings، والفويس محتاج كمان مفتاح OpenAI للتفريغ.

## Stack

Frappe v15 · MariaDB · Redis/RQ · Meilisearch · Vue 3 + Vite + TS + Tailwind · Capacitor · Cloudflare R2 · Paymob · WhatsApp Business API
