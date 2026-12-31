package app.yawmi

import org.json.JSONArray
import org.junit.Assert.assertEquals
import org.junit.Test

class AlarmLogTest {
    @Test
    fun keepsTheLastThirty() {
        var s = ""
        for (i in 1..40) s = AlarmLog.append(s, "code", i.toLong())
        val a = JSONArray(s)
        assertEquals(30, a.length())
        assertEquals(11L, a.getJSONObject(0).getLong("at"))
        assertEquals(40L, a.getJSONObject(29).getLong("at"))
    }

    @Test
    fun startsOverWhenDamaged() {
        val a = JSONArray(AlarmLog.append("{broken", "math", 5))
        assertEquals(1, a.length())
        assertEquals("math", a.getJSONObject(0).getString("how"))
    }
}
