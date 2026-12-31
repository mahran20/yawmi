package app.yawmi

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import java.time.LocalDate

class ReminderReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val ctx = context.applicationContext
        val kind = intent.getStringExtra("kind") ?: ""
        val item = intent.getStringExtra("item") ?: ""
        val date = intent.getStringExtra("date") ?: ""
        when (intent.action) {
            Scheduler.ACT_MARK -> {
                if (kind == "task") {
                    if (item.isNotEmpty()) Store.markTask(ctx, item)
                } else if (item.isNotEmpty() && date.isNotEmpty()) {
                    Store.markItem(ctx, date, item)
                }
                NotificationManagerCompat.from(ctx).cancel(intent.getIntExtra("nid", 0))
                if (kind == "prayer" && Store.settings(ctx).optBoolean("prayerWords", true)) {
                    PageData.prayerWord(ctx, item)?.let { (opener, word) -> Notifs.quiet(ctx, 4500, opener, word) }
                }
            }
            Scheduler.ACT_REMIND -> {
                if (kind == "updates") Updates.daily(ctx, goAsync())   // posts only if there is news
                else show(ctx, intent, kind, item, date)
            }
        }
        Scheduler.rescheduleAll(ctx)
    }


    private fun show(ctx: Context, intent: Intent, kind: String, item: String, date: String) {
        val code = intent.getIntExtra("code", 0)
        val attempt = intent.getIntExtra("attempt", 0)
        val baseTitle = intent.getStringExtra("title") ?: ""
        val baseText = intent.getStringExtra("text") ?: ""
        var title = baseTitle
        var text = baseText
        var action: String? = null
        var read: String? = null       // offers "اقراها": opens these adhkar in the app
        var silent = false
        when (kind) {
            "tick" -> return
            "setup" -> {
                if (!AlarmRule.needsCode(Store.settings(ctx).optJSONObject("alarm"))) return
                Scheduler.setupNudged(ctx)
            }
            "camera" -> {
                if (!AlarmRule.needsCamera(Store.settings(ctx).optJSONObject("alarm"), Scheduler.cameraAllowed(ctx))) return
                Scheduler.setupNudged(ctx, "cameraNudges")
            }
            "prayer" -> {
                if (Store.isChecked(ctx, date, item)) return
                action = "صليت ✓"
            }
            "adhkar" -> {
                val data = Store.obj(ctx)
                val found = Store.findItem(data, item) ?: return
                read = Adhkar.of(found.second) ?: return
                if (!Adhkar.enabled(data.optJSONObject("settings") ?: org.json.JSONObject(), read)) return
                if (Store.isChecked(ctx, date, item)) return
                silent = read == "am"      // it waits quietly for whoever went back to sleep
                action = "قلتها ✓"
            }
            "item" -> {
                val data = Store.obj(ctx)
                val found = Store.findItem(data, item) ?: return
                read = Adhkar.of(found.second)
                if (Store.isChecked(ctx, date, item)) return
                val day = try {
                    LocalDate.parse(date)
                } catch (e: Exception) {
                    LocalDate.now()
                }
                val ws = Sched.weekStart(data.optJSONObject("settings") ?: org.json.JSONObject())
                if (!Sched.dueOn(data, found.first, found.second, day, ws)) return
                action = "اتعمل ✓"
                if (attempt > 0) title = "لسه: $baseTitle"
            }
            "task" -> {
                if (Store.isTaskDone(ctx, item)) return
                action = "خلصت ✓"
                if (attempt > 0) title = "لسه ماخلصتش؟"
            }
            "weekly", "comeback" -> {
                val data = Store.obj(ctx)
                if (data.optJSONObject("settings")?.optBoolean("nudges", true) == false) return
                val day = try {
                    LocalDate.parse(date)
                } catch (e: Exception) {
                    LocalDate.now()
                }
                val note = if (kind == "weekly") {
                    Brief.weekly(data, day) ?: return
                } else {
                    val p = Scheduler.prefs(ctx)
                    val sent = p.getInt("comebackCount", 0)
                    val away = System.currentTimeMillis() - p.getLong("lastOpen", 0L)
                    // opened since this was planned? then there is nothing to come back to
                    if (sent >= Scheduler.COMEBACK_AFTER_DAYS.size || away < Scheduler.COMEBACK_AFTER_DAYS[sent] * 86_400_000L - 3_600_000L) return
                    if (!Scheduler.claimNudge(ctx, LocalDate.now())) return
                    p.edit().putInt("comebackCount", sent + 1).apply()
                    Brief.comeback(data, day)
                }
                if (kind == "weekly" && !Scheduler.claimNudge(ctx, LocalDate.now())) return
                title = note.title
                text = note.text
            }
            "nightly", "brief" -> {
                val data = Store.obj(ctx)
                val day = try {
                    LocalDate.parse(date)
                } catch (e: Exception) {
                    LocalDate.now()
                }
                val zone = java.time.ZoneId.systemDefault()
                val note = if (kind == "brief") Brief.morning(data, day, zone) else Brief.evening(data, day, zone)
                title = note.title
                text = note.text
                // still not said? the brief and the review name them and open them, instead of one more notification
                val which = if (kind == "brief") "am" else "pm"
                if (Brief.adhkarLeft(data, day, which)) read = which
            }
        }
        val channel = if (kind == "prayer" || kind == "setup" || kind == "camera") Notifs.CH_PRAYER else Notifs.CH_REMIND
        Notifs.post(ctx, code % 10000, channel, title, text, action, kind, item, date, read, silent)
        if (kind == "item" || kind == "task") {
            Scheduler.scheduleNag(ctx, kind, item, date, baseTitle, baseText, code, attempt)
        }
    }
}

class AlarmReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val ctx = context.applicationContext
        if (intent.action == Scheduler.ACT_TASK_RING) {
            val id = intent.getStringExtra("task") ?: ""
            val date = intent.getStringExtra("date") ?: ""
            if (id.isEmpty() || Store.ringDone(ctx, id, date)) {
                Scheduler.rescheduleAll(ctx)
                return
            }
            val text = intent.getStringExtra("text") ?: ""
            try {
                ContextCompat.startForegroundService(
                    ctx,
                    Intent(ctx, AlarmService::class.java).putExtra("mode", "task").putExtra("task", id)
                        .putExtra("text", text).putExtra("date", date)
                )
            } catch (e: Exception) {
                Notifs.ringFallback(ctx, id, text, date)
            }
            Scheduler.rescheduleAll(ctx)
            return
        }
        val test = intent.getBooleanExtra("test", false)
        val alarm = Store.settings(ctx).optJSONObject("alarm")
        // an alarm queued before the code was removed, or by an older version
        if (!test && AlarmRule.needsCode(alarm) && System.currentTimeMillis() > Scheduler.codeGrace(ctx, alarm) + 60_000L) {
            Scheduler.rescheduleAll(ctx)
            return
        }
        try {
            ContextCompat.startForegroundService(
                ctx, Intent(ctx, AlarmService::class.java).putExtra("mode", "fajr").putExtra("test", test)
            )
        } catch (e: Exception) {
            Notifs.alarmFallback(ctx, test)
        }
        if (!test) Scheduler.rescheduleAll(ctx)
    }
}

class BootReceiver : BroadcastReceiver() {
    private val actions = setOf(
        Intent.ACTION_BOOT_COMPLETED, Intent.ACTION_MY_PACKAGE_REPLACED, Intent.ACTION_TIME_CHANGED,
        Intent.ACTION_TIMEZONE_CHANGED, Intent.ACTION_DATE_CHANGED
    )

    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action !in actions) return // exported for system broadcasts only
        val ctx = context.applicationContext
        Scheduler.rescheduleAll(ctx)
        if (intent.action == Intent.ACTION_MY_PACKAGE_REPLACED) Updates.justUpdated(ctx)
    }
}
