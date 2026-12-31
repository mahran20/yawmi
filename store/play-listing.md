# يومي على Google Play: كل اللي هتلصقه في Play Console

كل الصور جاهزة في الفولدر ده:
- `icon-512.png`: أيقونة التطبيق (512×512)
- `feature-graphic.png`: الصورة الكبيرة (1024×500)
- `screenshots/`: صور للموبايل (1080×1920)
- `brand.md`: هوية التطبيق (الألوان، الخط، نبرة الكلام)
- `launch-message.md`: رسايل الإطلاق لصحابك وللمختبِرين
- ملف التطبيق: `yawmi.aab` من [آخر release](https://github.com/mahran20/yawmi/releases/latest). ده بيلد Google Play: من غير تحديث ذاتي، وPlay هو اللي بيحدّثه
- **Play App Signing:** وإنت بتعمل التطبيق اختار إنك ترفع مفتاحك الحالي (yawmi.jks) كمفتاح التوقيع، مش إن Google تعمل مفتاح جديد. كده اللي منزّل الـ APK من GitHub يقدر يحدّث من Play من غير ما يمسح التطبيق ويخسر بياناته
- **أول نزول:** حساب شخصي جديد لازم يعمل **Closed testing** (مش Internal) فيه ١٢ مختبِر على الأقل مشتركين ١٤ يوم ورا بعض، قبل ما يقدر يطلب Production. اجمع الـ١٢ قبل ما تبدأ العدّ. بعدها Production بـ staged rollout (١٠٪ ← ٥٠٪ ← ١٠٠٪)
- سياسة الخصوصية: https://mahran20.github.io/yawmi/privacy.html

---

## Store listing: بالعربي (اللغة الأساسية: ar)

**اسم التطبيق (٣٠ حرف بالكتير):**
يومي: صحّي للفجر وتابع عاداتك

**وصف قصير (٨٠ حرف بالكتير):**
يومك بيبدأ من الفجر: منبه بيصحّيك للفجر، وعاداتك ومهامك بمواعيدك انت.

**الوصف الكامل:**
يومك بيبدأ من الفجر.

الفجر بيفوت أغلبنا عشان النوم المتأخر، مش عشان الإرادة. يومي بيساعدك من الناحيتين: بيقولك تنام إمتى، وبيصحّيك بمنبه مش بيسكت غير لما تقوم فعلاً.

🌅 الفجر الأول
• منبه فجر بأعلى صوت، ومفيهوش snooze، ومش بيسكت غير لما تمسح كود متعلّق في الحمام.
• «نام إمتى؟»: بيحسب ميعاد نومك من وقت الفجر، ويفكّرك قبلها بنص ساعة.
• سجّل صليته إزاي: في وقته، أو في المسجد، أو متأخر. وشوف صحيت الساعة كام.
• سلسلة الفجر، وآخر ٧ أيام قدامك، وتحدّي ٤٠ يوم فجر.
• مواقيت الصلاة من غير نت، وإشعار عند كل أذان فيه زرار «صليت ✓».

📋 وباقي يومك بمواعيدك انت
• ٥ أسئلة سريعة ويومي يبنيلك مساحتك، أو ابنيها بنفسك.
• كل بند ليه أيامه: الشغل من الأحد للخميس، والتمرين ٤ مرات في الأسبوع. والإجازة مش بتتحسب عليك.
• عادات بالعدد: ٨ كوبايات مية، ٢٠ صفحة قرآن.
• تاسكات بآخر يوم أو بمعاد، ممكن ترن، وتفضل تفكّرك لحد ما تخلصها.
• Widget على الشاشة الرئيسية تعلّم منه من غير ما تفتح التطبيق.
• تقارير للأسبوع والشهر: نسبة الفجر في وقته، وأقوى وأضعف عادة، وأحسن يوم.
• وضع رمضان: صيام، سحور، تراويح، وختمة.

🔒 بياناتك على موبايلك بس. مفيش حساب ولا تسجيل دخول.

---

## Store listing: English (add as a translation: en-US)

**App name:** Yawmi: Fajr Alarm & Habits

**Short description:** Your day starts at Fajr: a real wake-up alarm, plus habits on your schedule.

**Full description:**
Your day starts at Fajr.

Most of us miss Fajr because we sleep late, not because we lack willpower. Yawmi helps from both ends: it tells you when to sleep, and it wakes you with an alarm that only stops once you are actually up.

🌅 Fajr first
• A full-volume Fajr alarm with no snooze. It only stops when you scan a code placed in your bathroom.
• "When should I sleep?": your bedtime is calculated from Fajr time, with a reminder 30 minutes before.
• Log how you prayed (on time, at the mosque, or late) and see when you woke up.
• A Fajr streak, the last 7 days at a glance, and a 40-day Fajr challenge.
• Offline prayer times, with a notification at each adhan and a "Prayed ✓" button.

📋 The rest of your day, on your schedule
• Answer 5 quick questions and Yawmi builds your space, or build it yourself.
• Every item has its own days: work Sunday to Thursday, training 4 times a week. Days off never count against you.
• Count habits: 8 glasses of water, 20 pages of Quran.
• Tasks with a deadline or a time. They can ring, and they keep reminding you until you are done.
• A home screen widget to check things off without opening the app.
• Weekly and monthly reports: Fajr on time, strongest and weakest habits, best day.
• Ramadan mode: fasting, suhoor, taraweeh and a Quran khatma.

🔒 Your data stays on your phone. No account, no login.

---

## App content (السياسات)

| السؤال | الإجابة |
|---|---|
| Privacy policy | `https://mahran20.github.io/yawmi/privacy.html` |
| Ads | No, my app does not contain ads |
| App access | All functionality is available without special access |
| Target audience | 18 and over (اختار 13–17 كمان لو عاوز، بس ده بيزوّد مراجعة Families) |
| Content rating | جاوب الاستبيان: مفيش عنف ولا محتوى جنسي ولا مقامرة ولا تواصل بين المستخدمين. هيطلع Everyone / 3+ |
| News app | No |
| Government app | No |
| Financial features | None |
| Health apps | No (هو متابعة عادات، مش تطبيق صحي طبي) |

### Data safety

- **Does your app collect or share any of the required user data types?** Yes
- **Is all of the user data collected by your app encrypted in transit?** Yes (HTTPS)
- **Do you provide a way for users to request that their data is deleted?** يتراجع قبل الإرسال: قفل الإحصائيات بيوقف الإرسال ويمسح الرقم من الموبايل، بس مش بيمسح اللي اتبعت قبل كده
- **Data types collected:**
  - **App activity → App interactions:** Collected · Not shared · Optional (users can turn it off) · Purpose: **Analytics**
  - **App info and performance → Crash logs, Diagnostics:** Collected · Not shared · Optional · Purpose: **Analytics** (نوع العطل ومكانه في الكود ورقم النسخة بس)
  - **Device or other IDs:** Collected · Not shared · Optional · Purpose: **Analytics** (رقم عشوائي للتثبيت مع إحصائيات PostHog، من النسخة اللي بعد ٢٢)
  - **Location:** Not collected (الموقع بيتحسب عليه المواقيت على الجهاز ومش بيطلع منه)
  - **Photos/videos:** Not collected (الكاميرا للمسح بس)
  - **Personal info / Health:** Not collected (كل اللي بتكتبه على الجهاز بس)

### Permission declarations

**Foreground service: systemExempted (Android 14+)**
- **Feature:** The Fajr wake-up alarm and task alarms. When an exact alarm fires, a foreground service plays the alarm sound and vibration until the user dismisses it.
- **User impact if delayed or interrupted:** The user would not be woken up for the Fajr prayer, or would miss a task they asked to be alarmed for.
- **Video:** صوّر شاشة الموبايل ٣٠ ثانية وارفعه على YouTube (Unlisted): افتح الإعدادات ← منبه الفجر ← «جرّب المنبه بعد ٢٠ ثانية» ← اقفل الشاشة ← المنبه يرن ← امسح الكود ← يسكت.

**Full-screen intent (USE_FULL_SCREEN_INTENT)**
- اختار: **Alarm** (My app's core functionality includes alarms). المنبه بيظهر على الشاشة المقفولة عشان المستخدم يقدر يسكته.

**Exact alarms (SCHEDULE_EXACT_ALARM)**
- مش محتاج declaration. المستخدم بيفعّله بنفسه من الإعدادات، والتطبيق بيوريله زرار «فعّله».

**Camera**
- بيُستخدم بس لمسح كود QR أو باركود تسكيت المنبه. مش محتاج declaration.

---

## Release notes (نسخة ٢٣، 6.0)

```
<ar>
الصفحة الرئيسية بقت أوضح: الفجر، وبعده اللي وقته جه، وبعده باقي يومك.
منبه الفجر بيقولك لو ناقصه إذن أو كود. لو شغّال من غير كود، سجّل واحد: هيرن يومين كمان بس.
أذكار الصباح والمساء جوه التطبيق، وبتذكيرين تقدر تقفلهم من الإعدادات.
مواقيت الصلاة لـ ٨١ دولة.
حل مشكلة الصفحة الفاضية على الموبايلات القديمة.
إحصائيات أوضح من غير اسمك ولا اللي بتكتبه، وتقدر تقفلها.
</ar>
<en-US>
A clearer home screen: Fajr first, then what is due now, then the rest of your day.
The Fajr alarm tells you if a permission or a code is missing. With no code it rings two more days only, so add one.
Morning and evening adhkar to read in the app, with two reminders you can turn off.
Prayer times for 81 countries.
Fixed a blank page on older phones.
Clearer usage statistics, without your name or anything you write. You can turn them off.
</en-US>
```
