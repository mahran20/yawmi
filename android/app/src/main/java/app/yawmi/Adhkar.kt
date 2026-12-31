package app.yawmi

import org.json.JSONObject

/**
 * Morning ("am") and evening ("pm") adhkar items: which item is which, and whether to remind.
 * The text itself lives in the page (ADHKAR). Plain logic, unit tested.
 */
object Adhkar {
    val NAMES = mapOf("am" to "أذكار الصباح", "pm" to "أذكار المساء")

    /** Minutes after Fajr (morning) and Asr (evening). */
    const val AFTER_MINUTES = 30

    private val LABEL = Regex("^[أا]ذكار (الصباح|المساء)$")

    /** "am", "pm" or null. The page saves it on the item; data from before that is known by its name. */
    fun of(item: JSONObject): String? {
        item.str("adhkar")?.let { if (it in NAMES) return it }
        val m = LABEL.find(item.optString("label").trim()) ?: return null
        return if (m.groupValues[1] == "الصباح") "am" else "pm"
    }

    /** The section and item the user keeps for these adhkar, or null. */
    fun find(data: JSONObject, which: String): Pair<JSONObject, JSONObject>? {
        val groups = data.optJSONArray("groups") ?: return null
        for (gi in 0 until groups.length()) {
            val g = groups.optJSONObject(gi) ?: continue
            val items = g.optJSONArray("items") ?: continue
            for (ii in 0 until items.length()) {
                val item = items.optJSONObject(ii) ?: continue
                if (item.str("id") != null && of(item) == which) return Pair(g, item)
            }
        }
        return null
    }

    fun enabled(settings: JSONObject, which: String): Boolean =
        settings.optJSONObject("adhkar")?.optBoolean(which, true) ?: true
}
