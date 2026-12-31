package app.yawmi

import android.Manifest
import android.annotation.SuppressLint
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import java.text.NumberFormat
import java.util.Locale

object Notifs {
    const val CH_ALARM = "fajr_alarm"
    const val CH_PRAYER = "prayers"
    const val CH_REMIND = "reminders"
    private const val COLOR = 0xFF24346B.toInt()

    private val arFormat: NumberFormat = NumberFormat.getInstance(Locale.forLanguageTag("ar-EG"))
    fun ar(n: Int): String = arFormat.format(n.toLong())

    fun ensureChannels(ctx: Context) {
        val nm = ctx.getSystemService(NotificationManager::class.java)
        val alarm = NotificationChannel(CH_ALARM, "منبه الفجر", NotificationManager.IMPORTANCE_HIGH).apply {
            description = "المنبه اللي مش بيسكت غير لما تقوم"
            setSound(null, null)
            enableVibration(false)
            lockscreenVisibility = Notification.VISIBILITY_PUBLIC
        }
        val prayer = NotificationChannel(CH_PRAYER, "مواقيت الصلاة", NotificationManager.IMPORTANCE_HIGH).apply {
            description = "تذكير عند كل أذان"
        }
        val remind = NotificationChannel(CH_REMIND, "التذكيرات", NotificationManager.IMPORTANCE_DEFAULT).apply {
            description = "البنود والتاسكات وتذكير آخر اليوم"
        }
        nm.createNotificationChannels(listOf(alarm, prayer, remind))
    }

    fun canPost(ctx: Context): Boolean =
        NotificationManagerCompat.from(ctx).areNotificationsEnabled() &&
            (Build.VERSION.SDK_INT < 33 ||
                ContextCompat.checkSelfPermission(ctx, Manifest.permission.POST_NOTIFICATIONS) ==
                PackageManager.PERMISSION_GRANTED)

    /**
     * The notification of a task or an item keeps one number of its own. (They used to share a counter,
     * so a second reminder erased the first one from the screen.)
     */
    fun idFor(kind: String, item: String, other: Int): Int =
        if ((kind == "task" || kind == "item") && item.isNotEmpty()) 1_000_000 + (item.hashCode() and 0xFFFFFF) else other

    /** Is Fajr's own channel blocked in the phone's settings? Then the alarm would ring with no screen. */
    fun alarmBlocked(ctx: Context): Boolean =
        ctx.getSystemService(NotificationManager::class.java).getNotificationChannel(CH_ALARM)?.importance == NotificationManager.IMPORTANCE_NONE

    /** Takes away reminders for what has been done since, in the app or on the widget. */
    fun tidy(ctx: Context, data: org.json.JSONObject) {
        try {
            for (n in ctx.getSystemService(NotificationManager::class.java).activeNotifications) {
                val x = n.notification.extras
                val item = x.getString("yItem") ?: continue
                val date = x.getString("yDate") ?: ""
                val done = if (x.getString("yKind") == "task") data.optJSONObject("tasks")?.optJSONObject(item)?.optBoolean("done", false) ?: true
                else data.optJSONObject("days")?.optJSONObject(date)?.optJSONObject("checks")?.optBoolean(item, false) == true
                if (done) NotificationManagerCompat.from(ctx).cancel(n.id)
            }
        } catch (e: Exception) {
            // tidying must never break saving
        }
    }

    private fun openApp(ctx: Context, code: Int): PendingIntent = PendingIntent.getActivity(
        ctx, 200_000_000 + code,
        Intent(ctx, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
        PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
    )

    /** Opens the app on the morning ("am") or evening ("pm") adhkar. */
    private fun openAdhkar(ctx: Context, code: Int, which: String): PendingIntent = PendingIntent.getActivity(
        ctx, 400_000_000 + code,   // apart from openApp: extras alone don't make a PendingIntent different
        Intent(ctx, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK).putExtra(MainActivity.EXTRA_ADHKAR, which),
        PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
    )

    /** When a ring can't start: a high-priority notification instead, for a task or an item. */
    fun ringFallback(ctx: Context, id: String, text: String, date: String) {
        val nid = idFor(if (date.isEmpty()) "task" else "item", id, 4500)
        if (date.isEmpty()) post(ctx, nid, CH_PRAYER, "تذكير", text, "خلصت ✓", "task", id, "")
        else post(ctx, nid, CH_PRAYER, "تذكير", text, "اتعمل ✓", "item", id, date)
    }

    fun alarmActivityIntent(ctx: Context, mode: String, test: Boolean, task: String = "", text: String = "", date: String = ""): PendingIntent =
        PendingIntent.getActivity(
            ctx, if (mode == "task") 7002 else 7000, alarmScreen(ctx, mode, test, task, text, date),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )

    fun alarmScreen(ctx: Context, mode: String, test: Boolean, task: String, text: String, date: String): Intent =
        Intent(ctx, AlarmActivity::class.java)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_NO_USER_ACTION)
            .putExtra("mode", mode).putExtra("test", test).putExtra("task", task).putExtra("text", text).putExtra("date", date)

    @SuppressLint("MissingPermission")
    fun post(
        ctx: Context, code: Int, channel: String, title: String, text: String,
        action: String?, kind: String, item: String, date: String,
        read: String? = null, silent: Boolean = false
    ) {
        if (!canPost(ctx)) return
        ensureChannels(ctx)
        val b = NotificationCompat.Builder(ctx, channel)
            .setSmallIcon(R.drawable.ic_stat)
            .setColor(COLOR)
            .setContentTitle(title)
            .setContentText(text)
            .setStyle(NotificationCompat.BigTextStyle().bigText(text))
            .setContentIntent(if (read != null && kind == "adhkar") openAdhkar(ctx, code, read) else openApp(ctx, code))
            .setAutoCancel(true)
            .setSilent(silent)
            .setPriority(
                if (channel == CH_PRAYER) NotificationCompat.PRIORITY_HIGH
                else NotificationCompat.PRIORITY_DEFAULT
            )
        if (read != null) b.addAction(0, if (kind == "adhkar") "اقراها" else "اقرا ${Adhkar.NAMES[read]}", openAdhkar(ctx, code, read))
        if (action != null) {
            b.addExtras(android.os.Bundle().apply { putString("yKind", kind); putString("yItem", item); putString("yDate", date) })
            val mark = Intent(ctx, ReminderReceiver::class.java).setAction(Scheduler.ACT_MARK)
                .putExtra("kind", kind).putExtra("item", item).putExtra("date", date)
                .putExtra("nid", code)
            val pi = PendingIntent.getBroadcast(
                ctx, 100_000_000 + code, mark,
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
            )
            b.addAction(0, action, pi)
        }
        try {
            NotificationManagerCompat.from(ctx).notify(code, b.build())
        } catch (e: SecurityException) {
            // permission revoked between check and post
        }
    }

    /** A notification that opens a web link (e.g. the new APK). */
    @SuppressLint("MissingPermission")
    fun link(ctx: Context, code: Int, title: String, text: String, url: String) {
        if (!canPost(ctx)) return
        ensureChannels(ctx)
        val open = PendingIntent.getActivity(
            ctx, 500_000_000 + code,
            Intent(Intent.ACTION_VIEW, android.net.Uri.parse(url)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
        val n = NotificationCompat.Builder(ctx, CH_REMIND)
            .setSmallIcon(R.drawable.ic_stat)
            .setColor(COLOR)
            .setContentTitle(title)
            .setContentText(text)
            .setStyle(NotificationCompat.BigTextStyle().bigText(text))
            .setContentIntent(open)
            .setAutoCancel(true)
            .build()
        try {
            NotificationManagerCompat.from(ctx).notify(code, n)
        } catch (e: SecurityException) {
            // permission revoked
        }
    }

    /** A silent note that clears itself (e.g. a verse after "صليت ✓"). */
    @SuppressLint("MissingPermission")
    fun quiet(ctx: Context, code: Int, title: String, text: String, timeoutMs: Long = 3 * 60_000L) {
        if (!canPost(ctx)) return
        ensureChannels(ctx)
        val n = NotificationCompat.Builder(ctx, CH_REMIND)
            .setSmallIcon(R.drawable.ic_stat)
            .setColor(COLOR)
            .setContentTitle(title)
            .setContentText(text)
            .setStyle(NotificationCompat.BigTextStyle().bigText(text))
            .setSilent(true)
            .setTimeoutAfter(timeoutMs)
            .setAutoCancel(true)
            .setContentIntent(openApp(ctx, code))
            .build()
        try {
            NotificationManagerCompat.from(ctx).notify(code, n)
        } catch (e: SecurityException) {
            // permission revoked
        }
    }

    /** Used only if the ringing service cannot start: a loud full-screen notification instead. */
    @SuppressLint("MissingPermission")
    fun alarmFallback(ctx: Context, test: Boolean) {
        if (!canPost(ctx)) return
        ensureChannels(ctx)
        val full = alarmActivityIntent(ctx, "fajr", test)
        val n = NotificationCompat.Builder(ctx, CH_PRAYER)
            .setSmallIcon(R.drawable.ic_stat)
            .setColor(COLOR)
            .setContentTitle("الفجر")
            .setContentText("قوم، الصلاة خير من النوم")
            .setPriority(NotificationCompat.PRIORITY_MAX)
            .setCategory(NotificationCompat.CATEGORY_ALARM)
            .setFullScreenIntent(full, true)
            .setContentIntent(full)
            .setAutoCancel(true)
            .build()
        try {
            NotificationManagerCompat.from(ctx).notify(7001, n)
        } catch (e: SecurityException) {
            // nothing else we can do
        }
    }
}
