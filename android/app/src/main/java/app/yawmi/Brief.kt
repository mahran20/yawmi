package app.yawmi

import org.json.JSONObject
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId

/**
 * The morning brief and the evening review, built from the user's data.
 * Plain logic (no Android types) so it can be unit tested.
 */
object Brief {
    data class Note(val title: String, val text: String)

    /** Same icons as TASK_KINDS in the page. */
    private val KIND_ICON = mapOf(
        "task" to "✅", "meeting" to "📅", "work" to "💼", "errand" to "🚗", "call" to "📞", "study" to "📚"
    )

    fun icon(task: JSONObject): String = KIND_ICON[task.optString("kind")] ?: "✅"

    fun time12(minutes: Int): String {
        val h = minutes / 60
        val m = minutes % 60
        val h12 = if (h % 12 == 0) 12 else h % 12
        return Notifs.ar(h12) + ":" + (if (m < 10) "٠" else "") + Notifs.ar(m) + (if (h < 12) " ص" else " م")
    }

    /** Joins up to [max] names, then "و٣ كمان". */
    private fun list(names: List<String>, max: Int = 4): String {
        val shown = names.take(max).joinToString("، ")
        return if (names.size > max) "$shown، و${Notifs.ar(names.size - max)} كمان" else shown
    }

    private class OpenTask(val text: String, val icon: String, val due: Long, val dateOnly: Boolean, val day: LocalDate?, val minutes: Int)

    private fun openTasks(data: JSONObject, zone: ZoneId): List<OpenTask> {
        val out = mutableListOf<OpenTask>()
        val tasks = data.optJSONObject("tasks") ?: return out
        for (id in tasks.keys()) {
            val t = tasks.optJSONObject(id) ?: continue
            if (t.optBoolean("done", false)) continue
            val text = t.optString("text").trim()
            if (text.isEmpty()) continue
            val due = t.optLong("due", 0L)
            val at = if (due > 0) Instant.ofEpochMilli(due).atZone(zone) else null
            out.add(OpenTask(text, icon(t), due, t.optBoolean("dateOnly", false), at?.toLocalDate(), at?.let { it.hour * 60 + it.minute } ?: 0))
        }
        return out.sortedBy { if (it.due > 0) it.due else Long.MAX_VALUE }
    }

    /** Items scheduled for [day] (weekly items left out), with whether each is checked. */
    private class Habit(val label: String, val done: Boolean, val adhkar: String?)

    private fun habits(data: JSONObject, day: LocalDate): List<Habit> {
        val checks = data.optJSONObject("days")?.optJSONObject(day.toString())?.optJSONObject("checks")
        val out = mutableListOf<Habit>()
        val groups = data.optJSONArray("groups") ?: return out
        for (gi in 0 until groups.length()) {
            val g = groups.optJSONObject(gi) ?: continue
            val items = g.optJSONArray("items") ?: continue
            for (ii in 0 until items.length()) {
                val item = items.optJSONObject(ii) ?: continue
                val id = item.str("id") ?: continue
                val s = Sched.of(g, item)
                if (Sched.isWeekly(s) || !Sched.scheduledOn(s, day)) continue
                out.add(Habit(item.optString("label"), checks?.optBoolean(id, false) == true, Adhkar.of(item)))
            }
        }
        return out
    }

    /** Are the morning/evening adhkar on this day's list and still not ticked? */
    fun adhkarLeft(data: JSONObject, day: LocalDate, which: String): Boolean =
        habits(data, day).any { it.adhkar == which && !it.done }

    private fun appointments(tasks: List<OpenTask>, day: LocalDate): List<String> =
        tasks.filter { it.day == day }.map { if (it.dateOnly) "${it.icon} ${it.text} (آخر يوم)" else "${it.icon} ${it.text} ${time12(it.minutes)}" }

    fun morning(data: JSONObject, day: LocalDate, zone: ZoneId): Note {
        val name = data.optJSONObject("settings")?.str("name")
        val tasks = openTasks(data, zone)
        val today = appointments(tasks, day)
        val late = tasks.filter { it.day != null && it.day.isBefore(day) }.map { it.text }
        val loose = tasks.count { it.day == null }
        val habitCount = habits(data, day).size
        val lines = mutableListOf<String>()
        if (today.isNotEmpty()) lines.add("النهارده: " + list(today))
        if (late.isNotEmpty()) lines.add("⏳ متأخر: " + list(late, 3))
        if (loose > 0) lines.add(if (loose == 1) "📝 تاسك واحد من غير معاد" else "📝 ${Notifs.ar(loose)} تاسكات من غير معاد")
        if (adhkarLeft(data, day, "am")) lines.add("☀️ لسه أذكار الصباح")
        if (habitCount > 0) lines.add("🌱 ${Notifs.ar(habitCount)} ${if (habitCount == 1) "عادة" else "عادات"} النهارده")
        if (lines.isEmpty()) lines.add("يومك فاضي من المواعيد. ضيف أي حاجة جدّت من التطبيق.")
        val title = (if (name != null) "صباح الخير يا $name" else "صباح الخير") +
            when (today.size) {
                0 -> ""
                1 -> " · عندك ميعاد النهارده"
                2 -> " · عندك ميعادين النهارده"
                else -> " · عندك ${Notifs.ar(today.size)} مواعيد النهارده"
            }
        return Note(title, lines.joinToString("\n"))
    }

    fun evening(data: JSONObject, day: LocalDate, zone: ZoneId): Note {
        val name = data.optJSONObject("settings")?.str("name")
        val h = habits(data, day)
        val left = h.filter { !it.done }.sortedBy { if (it.adhkar == "pm") 0 else 1 }.map { it.label }   // evening adhkar first: there is still time
        val tasks = openTasks(data, zone)
        val pending = tasks.filter { it.day != null && !it.day.isAfter(day) }.map { if (it.day!!.isBefore(day)) "${it.text} (متأخر)" else it.text }
        val tomorrow = appointments(tasks, day.plusDays(1))
        val lines = mutableListOf<String>()
        if (left.isNotEmpty()) lines.add("لسه: " + list(left))
        if (pending.isNotEmpty()) lines.add("تاسكات: " + list(pending, 3))
        if (tomorrow.isNotEmpty()) lines.add("بكرة: " + list(tomorrow, 3))
        val title = when {
            h.isEmpty() && pending.isEmpty() -> if (name != null) "يومك خلص يا $name" else "يومك خلص"
            left.isEmpty() -> if (name != null) "خلصت عاداتك كلها يا $name 👏" else "خلصت عاداتك كلها 👏"
            else -> "فاضلك ${Notifs.ar(left.size)} من ${Notifs.ar(h.size)}"
        }
        if (left.isNotEmpty() || pending.isNotEmpty()) lines.add("علّم على اللي عملته قبل ما تنام")
        if (lines.isEmpty()) lines.add("تصبح على خير.")
        return Note(title, lines.joinToString("\n"))
    }

    // ---------- weekly summary and the "come back" note ----------

    private fun checked(data: JSONObject, day: LocalDate, id: String): Boolean =
        data.optJSONObject("days")?.optJSONObject(day.toString())?.optJSONObject("checks")?.optBoolean(id, false) == true

    private fun isPrayers(g: JSONObject) = g.optString("kind") == "prayers" || g.optString("id") == "prayers"

    fun tracksFajr(data: JSONObject): Boolean {
        val groups = data.optJSONArray("groups") ?: return false
        for (gi in 0 until groups.length()) {
            val g = groups.optJSONObject(gi) ?: continue
            if (!isPrayers(g)) continue
            val items = g.optJSONArray("items") ?: continue
            for (ii in 0 until items.length()) if (items.optJSONObject(ii)?.str("id") == "fajr") return true
        }
        return false
    }

    /** Fajr over the [n] days ending on [end]: 🟧 prayed, ⬜ not. Same idea as the strip on the Fajr card. */
    fun fajrStrip(data: JSONObject, end: LocalDate, n: Int = 7): String =
        (n - 1 downTo 0).joinToString("") { if (checked(data, end.minusDays(it.toLong()), "fajr")) "🟧" else "⬜" }

    private fun fajrCount(data: JSONObject, end: LocalDate, n: Int = 7): Int =
        (0 until n).count { checked(data, end.minusDays(it.toLong()), "fajr") }

    /** Days in a row ending on [end] (or the day before, if [end] isn't checked yet). */
    fun fajrStreak(data: JSONObject, end: LocalDate): Int {
        var d = if (checked(data, end, "fajr")) end else end.minusDays(1)
        var n = 0
        while (n < 1000 && checked(data, d, "fajr")) { n++; d = d.minusDays(1) }
        return n
    }

    private class HabitWeek(val done: Int, val total: Int, val best: String?, val weakest: String?)

    /** Daily habits (not prayers, not "N times a week") over the 7 days ending on [end]. */
    private fun habitWeek(data: JSONObject, end: LocalDate): HabitWeek {
        val per = linkedMapOf<String, IntArray>()   // label -> [done, due]
        val groups = data.optJSONArray("groups") ?: return HabitWeek(0, 0, null, null)
        for (k in 0..6) {
            val day = end.minusDays(k.toLong())
            for (gi in 0 until groups.length()) {
                val g = groups.optJSONObject(gi) ?: continue
                if (isPrayers(g)) continue
                val items = g.optJSONArray("items") ?: continue
                for (ii in 0 until items.length()) {
                    val item = items.optJSONObject(ii) ?: continue
                    val id = item.str("id") ?: continue
                    val s = Sched.of(g, item)
                    if (Sched.isWeekly(s) || !Sched.scheduledOn(s, day)) continue
                    val a = per.getOrPut(item.optString("label", id)) { IntArray(2) }
                    a[1]++
                    if (checked(data, day, id)) a[0]++
                }
            }
        }
        val done = per.values.sumOf { it[0] }
        val total = per.values.sumOf { it[1] }
        val rated = per.filter { it.value[1] >= 2 }.map { it.key to it.value[0].toDouble() / it.value[1] }
        val best = rated.maxByOrNull { it.second }?.takeIf { it.second >= 0.5 }?.first
        val weakest = rated.minByOrNull { it.second }?.takeIf { it.second < 0.6 && it.first != best }?.first
        return HabitWeek(done, total, best, weakest)
    }

    private fun pct(done: Int, total: Int) = Notifs.ar(Math.round(done * 100.0 / total).toInt()) + "٪"

    private fun days(n: Int) = when {
        n == 1 -> "يوم"
        n == 2 -> "يومين"
        n in 3..10 -> "${Notifs.ar(n)} أيام"
        else -> "${Notifs.ar(n)} يوم"
    }

    /** Friday evening: the week in Fajr and habits. Null when nothing is tracked. */
    fun weekly(data: JSONObject, day: LocalDate): Note? {
        val name = data.optJSONObject("settings")?.str("name")
        val lines = mutableListOf<String>()
        if (tracksFajr(data)) {
            val n = fajrCount(data, day)
            val streak = fajrStreak(data, day)
            lines.add("الفجر: ${Notifs.ar(n)} من ٧" + (if (streak >= 2) " · ${days(streak)} ورا بعض" else ""))
            lines.add(fajrStrip(data, day))
        }
        val h = habitWeek(data, day)
        if (h.total > 0) {
            lines.add("العادات: ${pct(h.done, h.total)}" + (h.best?.let { " · أحسن عادة: $it" } ?: ""))
            h.weakest?.let { lines.add("محتاجة اهتمام: $it") }
        }
        if (lines.isEmpty()) return null
        return Note(if (name != null) "أسبوعك في يومي يا $name" else "أسبوعك في يومي", lines.joinToString("\n"))
    }

    /** After a couple of days without opening the app: a short, blame-free look back. */
    fun comeback(data: JSONObject, day: LocalDate): Note {
        val name = data.optJSONObject("settings")?.str("name")
        val lines = mutableListOf<String>()
        val fajr = if (tracksFajr(data)) fajrCount(data, day) else 0
        if (fajr > 0) {
            lines.add("آخر ٧ أيام: الفجر ${Notifs.ar(fajr)} من ٧")
            lines.add(fajrStrip(data, day))
        } else {
            val h = habitWeek(data, day)
            if (h.done > 0) lines.add("آخر ٧ أيام: خلصت ${pct(h.done, h.total)} من عاداتك")
        }
        lines.add("النهارده بداية جديدة. افتح وعلّم على اللي عملته.")
        return Note(if (name != null) "يومك مستنيك يا $name" else "يومك مستنيك", lines.joinToString("\n"))
    }
}
