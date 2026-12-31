package app.yawmi

import org.json.JSONObject

/**
 * When the Fajr alarm may ring. Turned on isn't enough: it needs something to stop it with, a
 * registered code or the sink's photo. Math is only the emergency exit once there is one.
 * The page has the same rule (alarmReady). Plain logic, unit tested.
 */
object AlarmRule {
    /** People who updated with the alarm on and no code keep it this long, with a notice, so nobody misses Fajr. */
    const val GRACE_MS = 48 * 3_600_000L

    /** The evening reminder to register a code comes at most this many times. */
    const val MAX_NUDGES = 3

    fun enabled(alarm: JSONObject?): Boolean = alarm?.optBoolean("enabled", false) == true

    fun ready(alarm: JSONObject?): Boolean {
        if (alarm == null) return false
        if (alarm.str("code") != null) return true
        val labels = alarm.optJSONObject("photo")?.optJSONArray("labels")
        return alarm.optString("method") == "photo" && (labels?.length() ?: 0) >= PhotoCheck.MIN_REFERENCE
    }

    fun armed(alarm: JSONObject?): Boolean = enabled(alarm) && ready(alarm)

    fun needsCode(alarm: JSONObject?): Boolean = enabled(alarm) && !ready(alarm)

    /** It has something to scan or photograph, but the camera isn't allowed: only math could stop it. */
    fun needsCamera(alarm: JSONObject?, allowed: Boolean): Boolean = armed(alarm) && !allowed

    /** May it ring at [t]? */
    fun rings(alarm: JSONObject?, t: Long, graceUntil: Long): Boolean =
        enabled(alarm) && (ready(alarm) || t <= graceUntil)

    /** End of the grace, decided once, the first time this rule runs on a phone. 0 = none. */
    fun graceUntil(alarm: JSONObject?, updated: Boolean, now: Long): Long =
        if (updated && needsCode(alarm)) now + GRACE_MS else 0L
}
