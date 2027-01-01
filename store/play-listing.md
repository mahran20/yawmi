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
يومي: فجرك ويومك

**وصف قصير (٨٠ حرف بالكتير):**
منبه فجر من غير snooze، وصلواتك وشغلك وعاداتك ومهامك في مكان واحد.

**الوصف الكامل:**
يومك بيبدأ من الفجر.

يومي تطبيق مجاني ليومك كله: صلواتك، ووردك، وشغلك، ومذاكرتك، وتمرينك، وعاداتك، ومهامك. في مكان واحد، وبكلامك انت.

منبه فجر بيقوّمك من السرير
• من غير snooze. بتقوم وتمسح باركود من الحمام عشان يسكت، زي باركود معجون السنان.
• أو تصوّر حوض الحمام (لسه تجريبي)، أو تعلّق كود QR.
• الكاميرا عطلت؟ فيه ٣ مسائل حساب للطوارئ.
• بيقولك تنام إمتى عشان تصحى للفجر، ويفكّرك قبلها بنص ساعة.
• تابع سلسلة الفجر، أو ابدأ تحدّي ٤٠ يوم فجر.

صلواتك وأذكارك
• مواقيت الصلاة لـ ٨١ دولة، بتتحسب على موبايلك، وتقدر تظبطها بالدقيقة على مسجدك.
• إشعار مع كل صلاة، تعلّم منه إنك صليت.
• أذكار الصباح والمساء تقراها جوه التطبيق بعدّاد، وبتذكير لو حبيت.

باقي يومك، بمواعيدك انت
• «دلوقتي»: أول ما تفتح، هتلاقي اللي وقته جه.
• كل بند في أيامه: الشغل في أيام الشغل، والتمرين ٤ مرات في الأسبوع. ويوم الإجازة مش محسوب عليك.
• عادات بالعدد: ٨ كوبايات مية، أو ١٠ صفحات قرآن.
• مهام تفكّرك بنفسها، وممكن ترن زي المنبه.
• Widget على الشاشة الرئيسية، تعلّم منه من غير ما تفتح التطبيق.
• تقرير للأسبوع والشهر، من غير لوم.

مجاني وخصوصي
• من غير إعلانات، ولا اشتراك، ولا حساب.
• اللي بتكتبه بيفضل على موبايلك.
• التطبيق بيبعت خطوات الاستخدام من غير اسمك ولا اللي كتبته، عشان نعرف نسهّله. وتقدر تقفلها من الإعدادات.

عشان المنبه يرن في معاده، التطبيق هيطلب منك إذن الإشعارات والمنبهات الدقيقة والكاميرا، وهيقولك كل واحد فيهم ليه.

---

## Store listing: English (add as a translation: en-US)

**App name:** Yawmi: Fajr Alarm & Your Day

**Short description:** A Fajr alarm with no snooze, plus your prayers, work, habits and tasks.

**Full description:**
Your day starts at Fajr.

Yawmi is a free app for your whole day: prayers, Quran, work, study, training, habits and tasks, all in one place and in your own words.

Please note: the app itself is in Egyptian Arabic.

A Fajr alarm that gets you out of bed
• No snooze. You get up and scan a barcode in your bathroom to stop it, like the one on your toothpaste.
• Or take a photo of the sink (experimental), or hang up a QR code.
• Camera not working? Three maths problems are the emergency way out.
• It tells you when to sleep so you can wake for Fajr, and reminds you half an hour before.
• Follow your Fajr streak, or start a 40-day Fajr challenge.

Prayers and adhkar
• Prayer times for 81 countries, worked out on your phone, with a correction in minutes to match your mosque.
• A notification at each prayer, where you can mark it as prayed.
• Morning and evening adhkar to read in the app with a counter, and reminders if you want them.

The rest of your day, on your schedule
• "Now": open the app and see what is due.
• Every item has its own days: work on work days, training 4 times a week. Days off don't count against you.
• Habits you can count: 8 glasses of water, or 10 pages of Quran.
• Tasks that remind you, and can ring like an alarm.
• A home screen widget to tick things off without opening the app.
• Weekly and monthly reports, without the guilt.

Free and private
• No ads, no subscription, no account.
• What you write stays on your phone.
• The app sends usage steps without your name or anything you wrote, so we can make it easier. You can turn this off in the settings.

To ring on time, the app asks for notifications, exact alarms and the camera, and tells you why for each one.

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
