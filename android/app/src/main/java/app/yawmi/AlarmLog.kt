package app.yawmi

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject

/**
 * How the Fajr alarm ended ("code", "photo", "math" or "timeout"), kept until the page picks it up and
 * adds it to the usage statistics. Nothing is kept when the user turned them off, and tests don't count.
 */
object AlarmLog {
    private const val PREF = "alarm_log"
    private const val KEEP = 30

    fun append(saved: String, how: String, at: Long): String {
        val old = try { JSONArray(saved) } catch (e: Exception) { JSONArray() }
        val out = JSONArray()
        for (i in maxOf(0, old.length() - KEEP + 1) until old.length()) out.put(old.get(i))
        return out.put(JSONObject().put("how", how).put("at", at)).toString()
    }

    /** Must never get in the way of the alarm. */
    fun add(ctx: Context, how: String) {
        try {
            if (!Store.settings(ctx).optBoolean("analytics", true)) return
            val p = ctx.getSharedPreferences(PREF, Context.MODE_PRIVATE)
            p.edit().putString("log", append(p.getString("log", "").orEmpty(), how, System.currentTimeMillis())).apply()
        } catch (e: Exception) {
            // a missing number in the statistics, nothing else
        }
    }

    fun take(ctx: Context): String {
        val p = ctx.getSharedPreferences(PREF, Context.MODE_PRIVATE)
        val s = p.getString("log", "").orEmpty()
        if (s.isNotEmpty()) p.edit().remove("log").apply()
        return s
    }
}
