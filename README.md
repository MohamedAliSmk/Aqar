# Aqar

تطبيق ويب (PWA + Android/iOS عبر Capacitor) لإنشاء إعلانات إيجار وبيع الشقق في مصر بالفويس أو الكتابة، مع منع تكرار الوحدات وخدمة «دوّرلي» للبحث بالنيابة عن العميل.

- **المتطلبات وخطة البناء:** [docs/PRD.md](docs/PRD.md)
- **تعليمات Claude Code:** [CLAUDE.md](CLAUDE.md)

## الحالة

المرحلة 0 (الإعداد) خلصت: تطبيق Frappe فاضي + واجهة Vue بالعربي RTL + Docker للتطوير.

## هيكل الريبو

| المسار | فيه إيه |
| --- | --- |
| `apps/aqar/` | تطبيق Frappe v15 (الـ API في `aqar/api/`، الـ AI في `aqar/ai/`) |
| `frontend/` | Vue 3 + Vite + TS + Tailwind + frappe-ui، بيتبني جوه `apps/aqar/aqar/public/frontend` |
| `docker/` | docker-compose للتطوير: Frappe, MariaDB, Redis, Meilisearch, Vite |

الواجهة بتتعرض على `/aqar` (مش `/app` عشان ده مسار الـ Desk في Frappe v15).

## التشغيل محليًا بـ Docker

```bash
docker compose -f docker/docker-compose.yml up
```

أول مرة بتاخد 5–10 دقايق (بتعمل bench وتنزّل Frappe v15 وتعمل الموقع `aqar.local`). بعد كده:

| الرابط | إيه |
| --- | --- |
| http://localhost:8080/aqar | الواجهة (Vite، بتتحدث لوحدها مع كل تعديل) |
| http://localhost:8000/app | لوحة التشغيل (Desk) — `Administrator` / `admin` |
| http://localhost:7700 | Meilisearch (المفتاح: `aqar-dev-master-key`) |

أوامر مفيدة:

```bash
# tests الـ backend
docker compose -f docker/docker-compose.yml exec frappe bench --site aqar.local run-tests --app aqar

# بناء الواجهة للإنتاج (بعدها تفتح على http://localhost:8000/aqar)
docker compose -f docker/docker-compose.yml exec frontend npm run build

# مسح كل حاجة والبدء من الأول
docker compose -f docker/docker-compose.yml down -v
```

## التشغيل على bench موجود (من غير Docker)

```bash
cd ~/frappe-bench
ln -s /path/to/Aqar/apps/aqar apps/aqar
./env/bin/pip install -e apps/aqar && echo aqar >> sites/apps.txt
bench new-site aqar.local --install-app aqar && bench use aqar.local
bench start
# في terminal تاني:
cd /path/to/Aqar/frontend && npm install && npm run dev   # http://localhost:8080/aqar
```

## Stack

Frappe v15 · MariaDB · Redis/RQ · Meilisearch · Vue 3 + Vite + TS + Tailwind · Capacitor · Cloudflare R2 · Paymob · WhatsApp Business API
