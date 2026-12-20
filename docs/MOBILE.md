# تطبيقات المتاجر (المرحلة 7)

نفس كود الواجهة (Vue) متغلّف بـ Capacitor لـ Android وiOS. الـ PWA زي ما هي، وكل ميزة native ليها بديل على الويب.

## الفكرة في سطرين

- التطبيق بيشيل ملفات الواجهة جوّاه (`frontend/dist-native`)، مش بيفتح الموقع. عشان كده بيكلم السيرفر بالعنوان الكامل (`AQAR_API_URL`) والتوكن في `Authorization`، زي الـ PWA بالظبط.
- السيرفر لازم يسمح للتطبيق يكلّمه (CORS): Android بيبعت من `https://localhost` وiOS من `capacitor://localhost`. `deploy.sh` بيظبط ده (`allow_cors`).

| الميزة | في التطبيق | في الـ PWA |
| --- | --- | --- |
| الكاميرا والصور | `@capacitor/camera`: زرار "صوّر" وزرار "من المعرض" | `<input type=file>` |
| الموقع | `@capacitor/geolocation` (بيطلب الإذن الأول) | `navigator.geolocation` |
| الفويس | التسجيل جوّه الـ WebView، والإذن من النظام (انظر "تخمينات") | MediaRecorder |
| الإشعارات | `@capacitor/push-notifications` + FCM | مفيش (realtime + واتساب) |
| الدفع | Paymob في متصفح جوّه التطبيق، ولما يتقفل الطلب بيتحدّث | نفس الصفحة |
| زرار الرجوع في Android | بيرجع صفحة، ومن أول صفحة بيقفل التطبيق | — |
| مسح الحساب | حسابي ← امسح حسابي (مطلوب من المتجرين) | نفس الحاجة |

الكود: `frontend/src/lib/native.ts` و`push.ts` و`shell.ts`، والـ backend: `aqar/messaging/fcm.py` و`push.py` و`aqar/api/device.py` و`aqar/auth/deletion.py`.

## تبني على جهازك

محتاج Node 24 (أداة Capacitor بتطلبه). Android: Android Studio (فيه الـ SDK وJava). iOS: ماك عليه Xcode 26 أو أحدث.

```bash
cd frontend
npm ci
AQAR_API_URL=https://DOMAIN npm run build:native   # الواجهة للتطبيق
npm run native:sync                                # تنسخها لـ android/ و ios/
npx cap open android                               # أو: npx cap open ios
```

متغيرات البناء (كلها اختيارية ما عدا `AQAR_API_URL`):

| المتغير | لازمته |
| --- | --- |
| `AQAR_API_URL` | عنوان السيرفر، من غير `/m` |
| `AQAR_APP_NAME` | الاسم تحت الأيقونة وجوّه التطبيق (الافتراضي: عقار، لحد ما الاسم يتحسم) |
| `AQAR_APP_ID` | الـ id في المتجر. **مينفعش يتغير بعد أول رفع.** الافتراضي `app.aqar.mobile` (تخمين) |
| `AQAR_VERSION_NAME` / `AQAR_VERSION_CODE` | رقم النسخة، والـ code لازم يزيد مع كل رفع |
| `AQAR_PUSH=1` | شغّل الإشعارات. **ماتحطهوش** غير لما ملفات Firebase تكون موجودة، وإلا Android بيقفل |
| `AQAR_SENTRY_DSN` | أخطاء التطبيق تروح Sentry |

`npm run native:sync` بيكتب الاسم والـ id والنسخة في ملفات Android وiOS قبل `cap sync`.

**تجربة سريعة على موبايل Android من غير Android Studio:** كل push على `main` أو PR بيعمل APK في GitHub Actions (workflow اسمه Mobile). افتح الـ run ← Artifacts ← `app-debug-apk`، نزّله على الموبايل وثبّته. حط `AQAR_API_URL` في Settings ← Secrets and variables ← Actions ← Variables عشان يكلم سيرفرك.

**أيقونات وsplash:** مؤقتة (بيت أبيض على أخضر). غيّر الصور في `frontend/resources/` (أو `COLOR` في `scripts/make_icons.py` وشغّله)، وبعدين `npm run native:assets`.

## إعدادات السيرفر

`deploy.sh` بيعملها من `.env` (شوف `docker/prod/.env.example`):

1. **CORS:** `allow_cors` = `https://localhost` و`capacitor://localhost`. أوتوماتيك.
2. **صور R2:** لو الرفع على Cloudflare R2، ضيف نفس الـ origins دول في CORS بتاع الـ bucket (Cloudflare ← R2 ← bucket ← Settings ← CORS Policy)، مع `PUT` و`GET` والـ header `Content-Type`.
3. **الإشعارات:** `FCM_SERVICE_ACCOUNT_FILE` = مسار ملف الـ service account (تحت).
4. **دخول المراجعين:** `STORE_REVIEW_PHONE` و`STORE_REVIEW_CODE`. Apple وGoogle مش هيوصلهم كود الواتساب، فبتديهم الرقم والكود ده في بيانات المراجعة. الكود ده شغال للرقم ده بس. استخدم رقم مش بتاع حد.

## Firebase (الإشعارات)

1. [console.firebase.google.com](https://console.firebase.google.com) ← مشروع جديد (Analytics مش لازم).
2. **Android:** Add app ← Android ← نفس الـ `AQAR_APP_ID` ← نزّل `google-services.json` وحطه في `frontend/android/app/` (مش بيترفع على git؛ في GitHub حط محتواه في secret اسمه `AQAR_GOOGLE_SERVICES_JSON`).
3. **iOS:**
   - Add app ← iOS ← نفس الـ id ← نزّل `GoogleService-Info.plist` واسحبه في Xcode جوّه `App/App` (Copy items if needed).
   - Xcode ← File ← Add Package Dependencies ← `https://github.com/firebase/firebase-ios-sdk` ← اختار `FirebaseMessaging` للـ target اسمه App. الكود في `AppDelegate.swift` جاهز وبيشتغل لوحده أول ما الـ package تتضاف.
   - Xcode ← App ← Signing & Capabilities ← `+ Capability` ← Push Notifications.
   - developer.apple.com ← Keys ← مفتاح جديد عليه Apple Push Notifications service ← نزّل الـ `.p8`، وارفعه في Firebase ← Project settings ← Cloud Messaging ← Apple app configuration.
4. **السيرفر:** Firebase ← Project settings ← Service accounts ← Generate new private key. حط الملف على السيرفر وحط مساره في `FCM_SERVICE_ACCOUNT_FILE`، وشغّل `deploy.sh`.
5. ابني التطبيق بـ `AQAR_PUSH=1`.

الإشعارات بتتبعت دلوقتي لطلبات دوّرلي: الدفع، كل ترشيح، ورجوع الفلوس. الضغط على الإشعار بيفتح صفحة الطلب.

## التوقيع والرفع

### Google Play

1. **حساب مطوّر:** [play.google.com/console](https://play.google.com/console) (25 دولار مرة واحدة). الحسابات الشخصية الجديدة لازم تعمل اختبار مغلق مع 12 مختبِر لمدة 14 يوم قبل الإنتاج؛ حساب شركة بيعدّي الشرط ده بس محتاج D-U-N-S.
2. **مفتاح التوقيع** (مرة واحدة، واحتفظ بيه وبالباسورد في مكان آمن):
   ```bash
   keytool -genkey -v -keystore release.jks -keyalg RSA -keysize 2048 -validity 10000 -alias upload
   base64 -w0 release.jks   # الناتج في secret اسمه AQAR_KEYSTORE_BASE64
   ```
   وكمان secrets: `AQAR_KEYSTORE_PASSWORD` و`AQAR_KEY_ALIAS` (= upload) و`AQAR_KEY_PASSWORD`. ساعتها كل run بيطلّع `app-release-aab`. فعّل Play App Signing لما تعمل التطبيق (الافتراضي).
3. شغّل workflow اسمه Mobile يدوي (Run workflow) واكتب رقم النسخة، ونزّل الـ `.aab`.
4. Play Console ← Create app ← Testing ← Internal testing ← ارفع الـ `.aab`.

### App Store (محتاج ماك)

1. **حساب:** [developer.apple.com/programs](https://developer.apple.com/programs) (99 دولار في السنة). حساب شركة محتاج D-U-N-S.
2. App Store Connect ← Apps ← `+` ← نفس الـ id.
3. على الماك: `npm run build:native` و`npm run native:sync` وبعدين `npx cap open ios`. في Xcode ← Signing & Capabilities اختار الـ Team وسيب Automatically manage signing.
4. Product ← Archive ← Distribute App ← App Store Connect ← Upload. بعد ربع ساعة تقريبًا النسخة تظهر في TestFlight.

## قائمة قبل التقديم

**الاتنين:**

- [ ] اسم التطبيق والـ id اتحسموا (سؤال مفتوح في الـ PRD)، ومتحطوطين في `AQAR_APP_NAME` و`AQAR_APP_ID`
- [ ] أيقونة وsplash حقيقيين بدل المؤقتين
- [ ] محامي راجع سياسة الخصوصية (`/m/privacy`، مسودة من اللي التطبيق بيعمله فعلًا) وشروط الاستخدام
- [ ] رابط سياسة الخصوصية: `https://DOMAIN/m/privacy`
- [ ] رابط مسح الحساب (Google بيطلبه): نفس الصفحة، قسم "مسح حسابك"
- [ ] رقم ودخول المراجعين (`STORE_REVIEW_PHONE` و`STORE_REVIEW_CODE`) شغالين على السيرفر الحقيقي، ومكتوبين في بيانات المراجعة
- [ ] الإشعارات اتجربت على موبايل حقيقي (Android وiPhone)
- [ ] screenshots: موبايل (والـ iPad لو التطبيق شغال عليه)، بالعربي
- [ ] وصف قصير وطويل بالعامية المصرية

**Google Play:**

- [ ] Data safety: رقم الموبايل، الاسم، الصور، الصوت، الموقع التقريبي والدقيق (بإذن المستخدم، مش في الخلفية)، معلومات الدفع عند Paymob، أخطاء التطبيق. كله متشفّر، والمستخدم يقدر يمسح حسابه
- [ ] Content rating (استبيان)، والجمهور: +18 (عقود إيجار وبيع ودفع)
- [ ] Financial features: التطبيق فيه دفع رسوم خدمة (دوّرلي) عن طريق Paymob
- [ ] Internal testing ← Closed testing (لو حساب شخصي) ← Production

**App Store:**

- [ ] App Privacy (نفس البيانات اللي فوق)، ومفيش tracking
- [ ] Review notes: إزاي تدخل برقم المراجعين، وإن الإعلان بيتعمل من فويس أو كلام بالذكاء الاصطناعي، وإن الدفع لخدمة بيقدمها فريق بشري (دوّرلي) مش محتوى رقمي، فـ Paymob مسموح بدل In-App Purchase
- [ ] الميزات الـ native اللي بتفرّقه عن موقع (خطر 4.2 في الـ PRD): الكاميرا، الفويس، الموقع، الإشعارات
- [ ] Export compliance: `ITSAppUsesNonExemptEncryption` = NO متحطوطة في `Info.plist` (HTTPS بس)

## تخمينات (الـ PRD مقالش)

- **الـ id** `app.aqar.mobile` لحد ما الاسم يتحسم. بيتغير بـ `AQAR_APP_ID` قبل أول رفع.
- **الفويس من غير plugin native:** الـ plugin المتاح بيسجّل AAC خام، والـ speech-to-text مش بيقبله. التسجيل جوّه الـ WebView بيطلع webm على Android وmp4 على iOS، والاتنين مقبولين، والإذن بيطلبه النظام نفسه. لو Apple اعترضت، نضيف تحويل للصوت على السيرفر ونستخدم plugin.
- **الإشعارات عن طريق FCM بس** (حتى على iOS)، عشان السيرفر يبقى فيه مزوّد واحد.
- **إذن الإشعارات** بيتطلب بعد تسجيل الدخول على طول.
- **مسح الحساب:** بيشيل الاسم والرقم ويقفل الإعلانات ويمسح المفضلة والأجهزة، والمدفوعات والطلبات بتفضل من غير اسم. لو فيه طلب دوّرلي مدفوع لسه شغال، المسح بيستنى لحد ما الفريق يقفله.
- **دخول المراجعين** برقم وكود ثابت من إعدادات السيرفر.
- **الدفع:** Paymob في متصفح جوّه التطبيق؛ بعد الدفع المستخدم بيقفل المتصفح والطلب بيتحدّث. مفيش deep link بيرجّع التطبيق لوحده (ممكن نضيفه بعدين مع App Links / Universal Links لما الدومين يتحسم).
- **الاتجاه:** iPhone طولي بس.
