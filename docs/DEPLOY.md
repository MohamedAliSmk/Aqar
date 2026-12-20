# النشر على VPS

الدليل ده بيطلّع التطبيق على سيرفر واحد (Hetzner أو DigitalOcean) بـ Docker، بشهادة HTTPS تلقائية، وباك أب يومي برّه السيرفر، وSentry، ومراقبة تكلفة الـ AI.

## اللي محتاجه قبل ما تبدأ

| الحاجة | ملاحظات |
| --- | --- |
| VPS بـ Ubuntu 24.04 | أقل حاجة 2 vCPU و4 GB RAM (مثلًا Hetzner CX22 أو DigitalOcean 4GB). بناء الصورة بياخد رام، والسكريبت بيعمل swap. |
| دومين | **لسه سؤال مفتوح في الـ PRD.** أي دومين أو subdomain ينفع للتجربة، وتغييره بعدين = تغيير `DOMAIN` وإعادة تشغيل `deploy.sh`. |
| سجل DNS | `A` record للدومين على IP السيرفر، **قبل** أول تشغيل (عشان شهادة Let's Encrypt). |
| Bucket للباك أب | Cloudflare R2 (نفس حساب الصور): bucket خاص + API token صلاحيته على الـ bucket ده بس. |
| Sentry (اختياري) | مشروع Python/Frappe، وممكن مشروع تاني للمتصفح (Vue). |

## الخطوات

**1. تجهيز السيرفر (مرة واحدة، كـ root):**

```bash
scp docker/prod/setup-vps.sh root@SERVER_IP:/root/
ssh root@SERVER_IP bash /root/setup-vps.sh
```

بيسطّب Docker، ويقفل كل البورتات غير 22 و80 و443، ويفعّل التحديثات الأمنية التلقائية وfail2ban، ويعمل swap 4 GB، ويظبط التوقيت على القاهرة.

**2. الكود والإعدادات:**

```bash
git clone https://github.com/MohamedAliSmk/Aqar.git /opt/aqar
cd /opt/aqar/docker/prod
cp .env.example .env
nano .env   # املا DOMAIN وACME_EMAIL والباسوردات (openssl rand -hex 24) والباك أب وSentry
```

**3. التشغيل:**

```bash
./deploy.sh
```

أول مرة بيبني الصورة (10 لـ 20 دقيقة)، ويعمل الموقع، ويسطّب التطبيق، ويفعّل الـ scheduler. بعد كده:

- التطبيق: `https://DOMAIN/m/` (والدومين لوحده بيحوّل عليه)
- لوحة الفريق: `https://DOMAIN/app` (Administrator + `ADMIN_PASSWORD`)

**4. بعد أول تشغيل، من الـ Desk:**

- App Settings: مفاتيح Anthropic وOpenAI وR2 وWhatsApp وPaymob، و`payment_gateway = paymob` (وضع `test` مقفول في الإنتاج).
- App Settings > App identity: اسم التطبيق والألوان لما يتحسم الاسم. الاسم الحالي «عقار» placeholder.
- App Settings > AI cost monitoring: سعر الدولار (`USD → EGP`)، وحد التنبيه (الـ PRD بيقول أقل من 1 ج.م للإعلان).
- اعمل يوزر لكل حد في الفريق بدور Ops Agent.

## التحديث

```bash
cd /opt/aqar && git pull && docker/prod/deploy.sh
```

كل نشر بيتعمله صورة باسم الـ commit (`aqar:<sha>`). المستخدمين اللي فاتحين التطبيق بيظهرلهم «في نسخة جديدة، حدّث».

**الرجوع لنسخة قديمة** (لو مفيش migration اتعمل بينهم):

```bash
cd /opt/aqar/docker/prod
AQAR_IMAGE=aqar:<old-sha> docker compose up -d
```

## الباك أب

- كل يوم بالليل (job `daily_long` في الـ scheduler): قاعدة البيانات + الملفات العامة والخاصة + `site_config.json`، مضغوطين.
- بيترفعوا على الـ bucket في `DOMAIN/YYYY-MM-DD/`، وبيتمسح اللي أقدم من `BACKUP_KEEP_DAYS` (افتراضي 14 يوم).
- نسخة محلية على السيرفر لمدة 3 أيام.
- لو الرفع فشل أو الـ bucket مش متظبط، بيتسجل Error Log وبيوصل Sentry.

**باك أب يدوي:** `docker compose exec backend bench --site DOMAIN execute aqar.ops.backups.daily_backup`

**الاسترجاع** (نزّل الملفات من الـ bucket على السيرفر الأول):

```bash
docker compose cp ./backup/. backend:/home/frappe/frappe-bench/restore/
docker compose exec backend bench --site DOMAIN restore restore/<date>-database.sql.gz \
  --with-public-files restore/<date>-files.tgz --with-private-files restore/<date>-private-files.tgz \
  --db-root-password "$DB_ROOT_PASSWORD"
docker compose exec backend bench --site DOMAIN migrate
docker compose exec backend bench --site DOMAIN execute aqar.search.sync.reindex_all
```

Meilisearch مش محتاج باك أب: الفهرس بيتبني من قاعدة البيانات بالأمر الأخير.

**جرّب الاسترجاع مرة** على سيرفر تاني قبل الإطلاق. باك أب متجربش = مفيش باك أب.

## المراقبة

| إيه | فين |
| --- | --- |
| أخطاء السيرفر والـ jobs | Sentry (`SENTRY_DSN`)، وكل Error Log بيتبعت كمان |
| أخطاء التطبيق في المتصفح | Sentry (`SENTRY_FRONTEND_DSN`، أو نفس الـ DSN) |
| تكلفة الـ AI | Desk > تقرير **AI Cost per Listing** (باليوم، بالإعلان، بالميزة)، وكل إعلان عليه `AI Cost (EGP)` |
| تنبيه التكلفة | كل يوم الصبح: لو متوسط امبارح أعلى من الحد، بيوصل Notification للفريق وError Log (يعني Sentry) |
| السيرفر شغال؟ | خدمة uptime خارجية (UptimeRobot مثلًا) على `https://DOMAIN/api/method/aqar.api.system.ping` |
| اللوجز | `docker compose logs -f backend queue-long` |

## أوامر مفيدة

```bash
cd /opt/aqar/docker/prod
docker compose ps                                   # حالة الخدمات
docker compose exec backend bench --site DOMAIN console
docker compose exec backend bench --site DOMAIN execute aqar.search.sync.reindex_all
docker compose restart queue-long                   # لو job علّق
```

## ملاحظات

- الـ PWA محتاج HTTPS، وده متوفر من Caddy. على `localhost` بيشتغل من غير HTTPS للتجربة.
- الـ service worker بيتبني مع الواجهة (`npm run build`) وبيتقدّم من `/m/sw.js`. وضع التطوير (`npm run dev`) مفيهوش service worker عشان ميخزنش ملفات قديمة.
- أيقونات التطبيق placeholder (بيت أبيض على أخضر) لحد ما يتحسم الاسم والبراند: `python3 frontend/scripts/make_icons.py` بيرسمهم، أو بدّل الـ PNGs في `frontend/public/icons/` بنفس الأسماء والمقاسات.
