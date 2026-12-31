package app.yawmi

import androidx.core.content.ContextCompat
import android.content.pm.PackageManager
import android.Manifest
import android.app.AlarmManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.os.Build
import androidx.core.app.NotificationManagerCompat
import org.json.JSONObject
import java.time.Instant
import java.time.LocalDate
import java.time.LocalDateTime
import java.time.LocalTime
import java.time.ZoneId
import kotlin.math.abs

/**
 * Schedules the next occurrence of every reminder and alarm.
 * Called on every save, on boot, on time changes, and after each reminder fires,
 * so the next occurrences are always queued.
 *
 * Request code ranges:
 *   4150 Fajr alarm needs a code ·
 *   999 tick · 1000 Fajr alarm · 1001 test alarm · 2000+ adhan · 2100 morning adhkar · 2101 evening adhkar · 3000+ items · 4000 nightly · 4100 bedtime
 *   4200 morning brief · 4600 come-back note · 4700 weekly summary · 4800 update check · (notification ids only: 4300 update available · 4310 updated · 4400 tip · 4500 prayer word)
 *   5000+ task reminders · 6000 Fajr follow-up · 8000+ task and item rings · 9000+ snoozed rings · 30000+ repeat reminders
 */
object Scheduler {
    const val ACT_REMIND = "app.yawmi.REMIND"
    const val ACT_MARK = "app.yawmi.MARK"
    const val ACT_FAJR = "app.yawmi.FAJR"
    const val ACT_TASK_RING = "app.yawmi.TASK_RING"

    const val CODE_TICK = 999
    const val CODE_ALARM = 1000
    const val CODE_TEST = 1001
    const val CODE_ADHKAR = 2100
    const val CODE_NIGHTLY = 4000
    const val CODE_SETUP = 4150
    const val CODE_CAMERA = 4151
    const val CODE_BRIEF = 4200
    const val CODE_COMEBACK = 4600
    const val CODE_WEEKLY = 4700
    const val CODE_UPDATES = 4800

    /** When the app looks for a new version (and, rarely, a tip): twice a day, not tied to the brief. */
    val UPDATE_TIMES: List<LocalTime> = listOf(LocalTime.of(13, 0), LocalTime.of(20, 30))
    const val CODE_FOLLOW = 6000
    private const val RING_FIRST = 8000
    private const val RING_LAST = 8899
    private const val NAG_BASE = 30000

    private const val PREF = "sched"

    /** Reminders of one sort planned ahead at a time. */
    private const val MAX_EACH = 150

    /** Come-back notes: 2 days after the app was last opened, then once more 6 days after. */
    val COMEBACK_AFTER_DAYS = longArrayOf(2, 6)

    fun prefs(ctx: Context) = ctx.getSharedPreferences(PREF, Context.MODE_PRIVATE)

    /** Called when the app comes to the front. Returns true if the come-back plan should be redone. */
    fun markOpened(ctx: Context): Boolean {
        val p = prefs(ctx)
        val now = System.currentTimeMillis()
        val stale = now - p.getLong("lastOpen", 0L) > 3_600_000L || p.getInt("comebackCount", 0) > 0
        p.edit().putLong("lastOpen", now).putInt("comebackCount", 0).apply()
        return stale
    }

    /** At most one summary or come-back note per day. */
    fun claimNudge(ctx: Context, day: LocalDate): Boolean {
        val p = prefs(ctx)
        if (p.getString("lastNudgeDay", "") == day.toString()) return false
        p.edit().putString("lastNudgeDay", day.toString()).apply()
        return true
    }

    private fun alarmManager(ctx: Context): AlarmManager = ctx.getSystemService(AlarmManager::class.java)

    fun canExact(ctx: Context): Boolean =
        Build.VERSION.SDK_INT < 31 || alarmManager(ctx).canScheduleExactAlarms()

    fun location(st: JSONObject): Pair<Double, Double> {
        val l = st.optJSONObject("loc")
        val lat = l?.optDouble("lat", 30.0444)?.takeIf { !it.isNaN() } ?: 30.0444
        val lng = l?.optDouble("lng", 31.2357)?.takeIf { !it.isNaN() } ?: 31.2357
        return Pair(lat, lng)
    }

    /** The day's prayer times for the user's place, method and corrections. */
    fun times(st: JSONObject, date: LocalDate, zone: ZoneId): Map<String, Int> {
        val (lat, lng) = location(st)
        return PrayerTimes.compute(date, lat, lng, zone, PrayerTimes.method(st), PrayerTimes.adjust(st))
    }

    fun nextAlarm(ctx: Context): Long =
        ctx.getSharedPreferences(PREF, Context.MODE_PRIVATE).getLong("nextAlarm", 0L)

    /**
     * Until when an alarm with no code still rings: only for people who had it that way before this
     * rule and updated. Decided once per phone, and they are told right away.
     */
    @Synchronized
    fun codeGrace(ctx: Context, alarm: JSONObject?): Long {
        val p = prefs(ctx)
        if (p.contains("codeGrace")) return p.getLong("codeGrace", 0L)
        if (alarm == null) return 0L      // nothing saved yet, or unreadable right now: decide later
        val updated = try {
            val pi = ctx.packageManager.getPackageInfo(ctx.packageName, 0)
            pi.lastUpdateTime > pi.firstInstallTime
        } catch (e: Exception) {
            false
        }
        val until = AlarmRule.graceUntil(alarm, updated, System.currentTimeMillis())
        p.edit().putLong("codeGrace", until).apply()
        if (until > 0L) Notifs.post(
            ctx, CODE_SETUP, Notifs.CH_PRAYER, "منبه الفجر محتاج كود",
            "من غير كود هيقف بعد يومين. افتح يومي وسجّل كود من الحمام، زي باركود معجون السنان.",
            null, "setup", "", ""
        )
        return until
    }

    fun setupNudged(ctx: Context, key: String = "setupNudges") {
        val p = prefs(ctx)
        p.edit().putInt(key, p.getInt(key, 0) + 1).apply()
    }

    fun cameraAllowed(ctx: Context): Boolean =
        ContextCompat.checkSelfPermission(ctx, Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED

    private fun millis(date: LocalDate, minutes: Int, zone: ZoneId): Long =
        date.plusDays((minutes / 1440).toLong()).atTime(minutes % 1440 / 60, minutes % 60).atZone(zone).toInstant().toEpochMilli()

    private fun millis(date: LocalDate, time: LocalTime, zone: ZoneId): Long =
        date.atTime(time).atZone(zone).toInstant().toEpochMilli()

    private fun logicalDateAt(t: Long, zone: ZoneId): LocalDate =
        LocalDate.parse(Store.logicalKey(LocalDateTime.ofInstant(Instant.ofEpochMilli(t), zone)))

    @Synchronized
    fun rescheduleAll(context: Context) {
        val ctx = context.applicationContext
        val am = alarmManager(ctx)
        val prefs = ctx.getSharedPreferences(PREF, Context.MODE_PRIVATE)

        prefs.getString("codes", "").orEmpty().split(",")
            .mapNotNull { it.trim().toIntOrNull() }
            .forEach { cancel(ctx, am, it) }

        val codes = mutableListOf<Int>()
        val data = Store.obj(ctx)
        val st = data.optJSONObject("settings") ?: JSONObject()
        val ws = Sched.weekStart(st)
        val zone = ZoneId.systemDefault()
        val now = System.currentTimeMillis()
        // a second, not more: planning again just before a reminder must not drop it
        val soon = now + 1_000L
        val today = LocalDate.now(zone)
        val tomorrow = today.plusDays(1)
        val pt0 = times(st, today, zone)
        val pt1 = times(st, tomorrow, zone)

        // Fajr alarm
        var nextAlarm = 0L
        val alarm = st.optJSONObject("alarm")
        val grace = codeGrace(ctx, alarm)
        if (alarm != null && AlarmRule.enabled(alarm)) {
            val off = alarm.optInt("offset", 15) * 60_000L
            // the day after tomorrow too: where Fajr is just after midnight, tomorrow's alarm rings tonight
            val t = (0L..2L).map { today.plusDays(it) }
                .map { millis(it, times(st, it, zone).getValue("fajr"), zone) - off }.firstOrNull { it > now } ?: 0L
            if (t > 0L && AlarmRule.rings(alarm, t, grace)) {
                setAlarmClock(ctx, am, t, CODE_ALARM, false)
                codes.add(CODE_ALARM)
                nextAlarm = t
            }
        }
        // Turned on but no code: say so in the evening, a few times at most
        if (AlarmRule.needsCode(alarm)) {
            if (prefs.getInt("setupNudges", 0) < AlarmRule.MAX_NUDGES) {
                var t = millis(today, LocalTime.of(21, 0), zone)
                if (t <= soon) t = millis(tomorrow, LocalTime.of(21, 0), zone)
                remind(
                    ctx, am, CODE_SETUP, t, "setup", "", "",
                    "منبه الفجر محتاج كود", "افتح يومي وسجّل كود من الحمام، زي باركود معجون السنان، عشان يصحّيك."
                )
                codes.add(CODE_SETUP)
            }
        } else {
            prefs.edit().remove("setupNudges").apply()
            NotificationManagerCompat.from(ctx).cancel(CODE_SETUP)
        }
        // Before the night, check the camera is still allowed: Android takes it back after "only this time" or long disuse
        if (cameraAllowed(ctx)) {
            prefs.edit().remove("cameraNudges").apply()
            NotificationManagerCompat.from(ctx).cancel(CODE_CAMERA)
        }
        if (AlarmRule.armed(alarm) && prefs.getInt("cameraNudges", 0) < AlarmRule.MAX_NUDGES) {
            var t = millis(today, LocalTime.of(21, 0), zone)
            if (t <= soon) t = millis(tomorrow, LocalTime.of(21, 0), zone)
            remind(
                ctx, am, CODE_CAMERA, t, "camera", "", "",
                "الكاميرا مقفولة على يومي", "من غيرها مش هتعرف تمسح الكود الفجر. افتح يومي واسمح بيها."
            )
            codes.add(CODE_CAMERA)
        }
        prefs.edit().putLong("nextAlarm", nextAlarm).apply()

        // A reminder at each adhan, only for prayers the user keeps in a prayers section
        val pn = st.optJSONObject("prayerNotify")
        val tracked = mutableSetOf<String>()
        val groups = data.optJSONArray("groups")
        if (groups != null) {
            for (gi in 0 until groups.length()) {
                val g = groups.optJSONObject(gi) ?: continue
                if (g.optString("kind") != "prayers" && g.optString("id") != "prayers") continue
                val items = g.optJSONArray("items") ?: continue
                for (ii in 0 until items.length()) items.optJSONObject(ii)?.str("id")?.let { tracked.add(it) }
            }
        }
        PrayerTimes.PRAYERS.forEachIndexed { i, p ->
            if (p !in tracked) return@forEachIndexed
            if (pn?.optBoolean(p, true) == false) return@forEachIndexed
            // yesterday first: in a northern summer its Isha can still be ahead, after midnight
            val yesterday = today.minusDays(1)
            val (day, t) = listOf(yesterday to times(st, yesterday, zone), today to pt0, tomorrow to pt1)
                .map { (d, pt) -> d to millis(d, pt.getValue(p), zone) }.firstOrNull { it.second > soon } ?: return@forEachIndexed
            val code = 2000 + i
            remind(
                ctx, am, code, t, "prayer", p, day.toString(),
                "حان وقت صلاة ${PrayerTimes.NAMES[p]}", "لو صليت دوس «صليت»"
            )
            codes.add(code)
        }

        // Morning adhkar after Fajr and evening adhkar after Asr, unless the item has a time of its own
        listOf("am" to "fajr", "pm" to "asr").forEachIndexed { i, (which, prayer) ->
            if (!Adhkar.enabled(st, which)) return@forEachIndexed
            val (g, item) = Adhkar.find(data, which) ?: return@forEachIndexed
            if (item.str("time") != null) return@forEachIndexed
            val id = item.str("id") ?: return@forEachIndexed
            for (off in 0..7) {
                val day = today.plusDays(off.toLong())
                val pt = times(st, day, zone)
                val t = millis(day, pt.getValue(prayer) + Adhkar.AFTER_MINUTES, zone)
                if (t <= soon || !Sched.dueOn(data, g, item, day, ws)) continue
                val code = CODE_ADHKAR + i
                remind(
                    ctx, am, code, t, "adhkar", id, day.toString(), Adhkar.NAMES.getValue(which),
                    if (which == "am") "دقايق تبدأ بيها يومك. اقراها من هنا، ولو قلتها علّم عليها."
                    else "قبل ما اليوم يخلص. اقراها من هنا، ولو قلتها علّم عليها."
                )
                codes.add(code)
                break
            }
        }

        // Items with their own reminder time, only on the days they are due (a notification, or a ring like tasks)
        var ic = 3000
        var rc = RING_FIRST
        if (groups != null) {
            outer@ for (gi in 0 until groups.length()) {
                val g = groups.optJSONObject(gi) ?: continue
                if (g.optString("kind") == "prayers" || g.optString("id") == "prayers") continue
                val items = g.optJSONArray("items") ?: continue
                for (ii in 0 until items.length()) {
                    if (ic >= 3000 + MAX_EACH) break@outer
                    val item = items.optJSONObject(ii) ?: continue
                    val id = item.str("id") ?: continue
                    val time = item.str("time") ?: continue
                    val lt = try {
                        LocalTime.parse(time)
                    } catch (e: Exception) {
                        continue
                    }
                    var next = 0L
                    for (off in 0..14) {
                        val t = millis(today.plusDays(off.toLong()), lt, zone)
                        if (t <= soon) continue
                        if (Sched.dueOn(data, g, item, logicalDateAt(t, zone), ws)) {
                            next = t
                            break
                        }
                    }
                    if (next == 0L) continue
                    val label = item.str("label") ?: "بند"
                    val day = logicalDateAt(next, zone).toString()
                    if (item.optBoolean("ring", false) && rc <= RING_LAST) {
                        val icon = item.str("icon")
                        ringTask(ctx, am, rc, next, id, if (icon != null) "$icon $label" else label, day)
                        codes.add(rc); rc++
                        continue
                    }
                    remind(ctx, am, ic, next, "item", id, day, label, "متنساش: $label")
                    codes.add(ic)
                    ic++
                }
            }
        }

        // Bedtime: sleep enough hours before the next Fajr (or the alarm), reminded 30 minutes earlier
        val fajrSt = st.optJSONObject("fajr")
        if (tracked.contains("fajr") && (fajrSt == null || fajrSt.optBoolean("bedtime", true))) {
            val hours = (fajrSt?.optInt("sleepHours", 7) ?: 7).coerceIn(5, 9)
            val alarmOn = AlarmRule.armed(alarm)
            val lead = if (alarmOn) alarm!!.optInt("offset", 15) else 10
            for (d in listOf(tomorrow, tomorrow.plusDays(1))) {
                val pt = times(st, d, zone)
                val wake = millis(d, pt.getValue("fajr"), zone) - lead * 60_000L
                val bed = wake - hours * 3_600_000L
                val t = bed - 30 * 60_000L
                if (t <= soon) continue
                val z = Instant.ofEpochMilli(bed).atZone(zone)
                val h12 = if (z.hour % 12 == 0) 12 else z.hour % 12
                val time = Notifs.ar(h12) + ":" + (if (z.minute < 10) "٠" else "") + Notifs.ar(z.minute) + (if (z.hour < 12) " ص" else " م")
                remind(ctx, am, 4100, t, "bedtime", "", "", "جهّز نفسك للنوم", "عشان تصحى للفجر مرتاح، نام الساعة $time (${Notifs.ar(hours)} ساعات نوم)")
                codes.add(4100)
                break
            }
        }

        // Update check and the rare feature tip: twice a day, whatever else is on or off
        if (st.optBoolean("updatesNotify", true)) {
            val ut = (0..1).flatMap { d -> UPDATE_TIMES.map { millis(today.plusDays(d.toLong()), it, zone) } }.first { it > soon }
            remind(ctx, am, CODE_UPDATES, ut, "updates", "", logicalDateAt(ut, zone).toString(), "", "")
            codes.add(CODE_UPDATES)
        }

        // Morning brief
        val brief = st.optJSONObject("brief")
        if (brief == null || brief.optBoolean("enabled", true)) {
            val bt = try {
                LocalTime.parse(brief?.str("time") ?: "08:00")
            } catch (e: Exception) {
                LocalTime.of(8, 0)
            }
            var t = millis(today, bt, zone)
            if (t <= soon) t = millis(tomorrow, bt, zone)
            remind(ctx, am, CODE_BRIEF, t, "brief", "", logicalDateAt(t, zone).toString(), "", "")
            codes.add(CODE_BRIEF)
        }

        // End-of-day check-in
        val nightly = st.optJSONObject("nightly")
        if (nightly == null || nightly.optBoolean("enabled", true)) {
            val lt = try {
                LocalTime.parse(nightly?.str("time") ?: "22:50")
            } catch (e: Exception) {
                LocalTime.of(22, 50)
            }
            var t = millis(today, lt, zone)
            if (t <= soon) t = millis(tomorrow, lt, zone)
            remind(ctx, am, CODE_NIGHTLY, t, "nightly", "", logicalDateAt(t, zone).toString(), "", "")
            codes.add(CODE_NIGHTLY)
        }

        // Weekly summary (Friday 6 PM) and a come-back note when the app hasn't been opened for days
        if (st.optBoolean("nudges", true)) {
            var fri = today
            while (fri.dayOfWeek != java.time.DayOfWeek.FRIDAY) fri = fri.plusDays(1)
            var wt = millis(fri, LocalTime.of(18, 0), zone)
            if (wt <= soon) wt = millis(fri.plusDays(7), LocalTime.of(18, 0), zone)
            remind(ctx, am, CODE_WEEKLY, wt, "weekly", "", logicalDateAt(wt, zone).toString(), "", "")
            codes.add(CODE_WEEKLY)

            val lastOpen = prefs.getLong("lastOpen", 0L)
            val sent = prefs.getInt("comebackCount", 0)
            if (lastOpen > 0L && sent < COMEBACK_AFTER_DAYS.size) {
                val due = maxOf(lastOpen + COMEBACK_AFTER_DAYS[sent] * 86_400_000L, soon)
                val dz = Instant.ofEpochMilli(due).atZone(zone)
                var ct = millis(dz.toLocalDate(), LocalTime.of(19, 30), zone)
                if (ct < due) ct = millis(dz.toLocalDate().plusDays(1), LocalTime.of(19, 30), zone)
                remind(ctx, am, CODE_COMEBACK, ct, "comeback", "", logicalDateAt(ct, zone).toString(), "", "")
                codes.add(CODE_COMEBACK)
            }
        }

        // Tasks: a time (remind or ring), or a deadline day (the evening before and 9 AM on the day)
        val tasks = data.optJSONObject("tasks")
        var tc = 5000
        if (tasks != null) {
            // the nearest first, and not too many: Android refuses an app more than 500 alarms and stops it
            val next = tasks.keys().asSequence().mapNotNull { id -> tasks.optJSONObject(id)?.let { id to it } }
                .filter { (_, t) -> !t.optBoolean("done", false) && t.optLong("due", 0L) > now - 86_400_000L }
                .sortedBy { (_, t) -> t.optLong("due", 0L) }.take(MAX_EACH / 2).toList()
            for ((id, task) in next) {
                val due = task.optLong("due", 0L)
                val text = Brief.icon(task) + " " + task.optString("text", "")
                val ring = task.optBoolean("ring", false)
                if (task.optBoolean("dateOnly", false)) {
                    val day = Instant.ofEpochMilli(due).atZone(zone).toLocalDate()
                    val eve = millis(day.minusDays(1), LocalTime.of(20, 0), zone)
                    val morning = millis(day, LocalTime.of(9, 0), zone)
                    if (eve > soon && tc < 5900) {
                        remind(ctx, am, tc, eve, "task", id, "", "بكرة آخر يوم", text)
                        codes.add(tc); tc++
                    }
                    if (morning > soon) {
                        if (ring && rc <= RING_LAST) {
                            ringTask(ctx, am, rc, morning, id, "النهارده آخر يوم: $text")
                            codes.add(rc); rc++
                        } else if (tc < 5900) {
                            remind(ctx, am, tc, morning, "task", id, "", "النهارده آخر يوم", text)
                            codes.add(tc); tc++
                        }
                    }
                } else if (due > soon) {
                    // a heads-up 15 minutes before a meeting
                    val early = due - 15 * 60_000L
                    if (task.optString("kind") == "meeting" && early > soon && tc < 5900) {
                        remind(ctx, am, tc, early, "task", id, "", "بعد ربع ساعة", text)
                        codes.add(tc); tc++
                    }
                    if (ring && rc <= RING_LAST) {
                        ringTask(ctx, am, rc, due, id, text)
                        codes.add(rc); rc++
                    } else if (tc < 5900) {
                        remind(ctx, am, tc, due, "task", id, "", "تذكير", text)
                        codes.add(tc); tc++
                    }
                }
            }
        }

        // Safety net: re-plan shortly after midnight even if nothing else fires
        // and when the app's day turns, so the widget doesn't tick things off on yesterday
        val turn = LocalTime.of(Store.cutoffHour, 1)
        val tick = listOf(millis(today, turn, zone), millis(tomorrow, LocalTime.of(0, 5), zone)).first { it > soon }
        remind(ctx, am, CODE_TICK, tick, "tick", "", "", "", "", exact = false)
        codes.add(CODE_TICK)

        prefs.edit().putString("codes", codes.joinToString(",")).putLong("lastPlan", now).apply()
        Notifs.tidy(ctx, data)
        Widget.updateAll(ctx)
    }

    private fun setExact(ctx: Context, am: AlarmManager, t: Long, pi: PendingIntent, exact: Boolean = true) {
        try {
            if (exact && canExact(ctx)) am.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, t, pi)
            else am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, t, pi)
        } catch (e: SecurityException) {
            am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, t, pi)
        }
    }

    private fun remind(
        ctx: Context, am: AlarmManager, code: Int, t: Long,
        kind: String, item: String, date: String, title: String, text: String,
        exact: Boolean = true, attempt: Int = 0
    ) {
        val i = Intent(ctx, ReminderReceiver::class.java).setAction(ACT_REMIND)
            .putExtra("kind", kind).putExtra("item", item).putExtra("date", date)
            .putExtra("title", title).putExtra("text", text).putExtra("code", code)
            .putExtra("attempt", attempt)
        val pi = PendingIntent.getBroadcast(
            ctx, code, i, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
        setExact(ctx, am, t, pi, exact)
    }

    /** Ring like an alarm for a task, or for an item when [date] (its day) is given. */
    private fun ringTask(ctx: Context, am: AlarmManager, code: Int, t: Long, id: String, text: String, date: String = "") {
        val i = Intent(ctx, AlarmReceiver::class.java).setAction(ACT_TASK_RING)
            .putExtra("task", id).putExtra("text", text).putExtra("date", date)
        val pi = PendingIntent.getBroadcast(
            ctx, code, i, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
        setExact(ctx, am, t, pi)
    }

    private fun setAlarmClock(ctx: Context, am: AlarmManager, t: Long, code: Int, test: Boolean) {
        val op = PendingIntent.getBroadcast(
            ctx, code,
            Intent(ctx, AlarmReceiver::class.java).setAction(ACT_FAJR).putExtra("test", test),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
        val show = PendingIntent.getActivity(
            ctx, 0, Intent(ctx, MainActivity::class.java),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
        try {
            am.setAlarmClock(AlarmManager.AlarmClockInfo(t, show), op)
        } catch (e: SecurityException) {
            am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, t, op)
        }
    }

    private fun cancel(ctx: Context, am: AlarmManager, code: Int) {
        val i = when {
            code == CODE_ALARM -> Intent(ctx, AlarmReceiver::class.java).setAction(ACT_FAJR)
            code in RING_FIRST..RING_LAST -> Intent(ctx, AlarmReceiver::class.java).setAction(ACT_TASK_RING)
            else -> Intent(ctx, ReminderReceiver::class.java).setAction(ACT_REMIND)
        }
        val pi = PendingIntent.getBroadcast(
            ctx, code, i, PendingIntent.FLAG_NO_CREATE or PendingIntent.FLAG_IMMUTABLE
        )
        if (pi != null) {
            am.cancel(pi)
            pi.cancel()
        }
    }

    fun testAlarm(context: Context, seconds: Int) {
        val ctx = context.applicationContext
        setAlarmClock(ctx, alarmManager(ctx), System.currentTimeMillis() + seconds * 1000L, CODE_TEST, true)
    }

    /** Ring this task (or item, with its day) again in a few minutes (from the ringing screen). */
    fun snoozeTask(context: Context, id: String, text: String, minutes: Int, date: String = "") {
        val ctx = context.applicationContext
        val code = 9000 + abs(id.hashCode() % 900)
        ringTask(ctx, alarmManager(ctx), code, System.currentTimeMillis() + minutes * 60_000L, id, text, date)
    }

    /**
     * Repeat a reminder later if the user has not marked it done yet.
     * The receiver checks again when it fires, so a finished item is never repeated.
     */
    fun scheduleNag(context: Context, kind: String, item: String, date: String, title: String, text: String, baseCode: Int, attempt: Int) {
        val ctx = context.applicationContext
        val nag = Store.settings(ctx).optJSONObject("nag")
        if (nag != null && !nag.optBoolean("enabled", true)) return
        val every = (nag?.optInt("every", 30) ?: 30).coerceIn(5, 240)
        val max = (nag?.optInt("max", 3) ?: 3).coerceIn(1, 10)
        if (attempt >= max) return
        if (kind == "task" && Store.task(ctx, item)?.optBoolean("nag", true) == false) return
        remind(
            // one repeat per task or item, so two of them don't erase each other's
            ctx, alarmManager(ctx), Notifs.idFor(kind, item, NAG_BASE + baseCode % 10000), System.currentTimeMillis() + every * 60_000L,
            kind, item, date, title, text, attempt = attempt + 1
        )
    }

    /** The phone was off when a task was due: say so once it is back on. */
    fun missedWhileOff(context: Context) {
        val ctx = context.applicationContext
        val since = prefs(ctx).getLong("lastPlan", 0L)
        val now = System.currentTimeMillis()
        if (since <= 0L) return
        val tasks = Store.obj(ctx).optJSONObject("tasks") ?: return
        for (id in tasks.keys()) {
            val t = tasks.optJSONObject(id) ?: continue
            val due = t.optLong("due", 0L)
            if (t.optBoolean("done", false) || t.optBoolean("dateOnly", false) || due <= since || due > now) continue
            Notifs.post(ctx, Notifs.idFor("task", id, 0), Notifs.CH_REMIND, "فات معاده والموبايل مقفول", Brief.icon(t) + " " + t.optString("text"), "خلصت ✓", "task", id, "")
        }
    }

    /** After the Fajr alarm is stopped: ask "did you pray?" a little later. */
    fun followUp(context: Context) {
        val ctx = context.applicationContext
        val zone = ZoneId.systemDefault()
        val today = LocalDate.now(zone)
        val pt = times(Store.settings(ctx), today, zone)
        val t = maxOf(
            System.currentTimeMillis() + 15 * 60_000L,
            millis(today, pt.getValue("fajr"), zone) + 10 * 60_000L
        )
        remind(
            ctx, alarmManager(ctx), CODE_FOLLOW, t, "prayer", "fajr", today.toString(),
            "صليت الفجر؟", "علّم عليها من هنا"
        )
    }
}
