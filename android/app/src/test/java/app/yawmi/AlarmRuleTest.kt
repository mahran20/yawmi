package app.yawmi

import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class AlarmRuleTest {
    private val now = 1_798_600_000_000L
    private val noCode = JSONObject("""{"enabled":true,"code":null,"method":"code","photo":null}""")
    private val code = JSONObject("""{"enabled":true,"code":"622","method":"code"}""")
    private val photo = JSONObject("""{"enabled":true,"code":null,"method":"photo","photo":{"labels":["Sink","Tap"]}}""")
    private val off = JSONObject("""{"enabled":false,"code":"622"}""")

    @Test fun neverRingsWithoutACode() {
        assertFalse(AlarmRule.rings(noCode, now, 0L))
        assertFalse(AlarmRule.rings(JSONObject("""{"enabled":true,"code":"  "}"""), now, 0L))
        assertFalse(AlarmRule.rings(null, now, 0L))
        assertTrue(AlarmRule.needsCode(noCode))
    }

    @Test fun ringsWithACodeOrThePhoto() {
        assertTrue(AlarmRule.rings(code, now, 0L))
        assertTrue(AlarmRule.rings(photo, now, 0L))
        assertFalse(AlarmRule.needsCode(photo))
    }

    @Test fun needsTheCameraOnlyWhenItWillRing() {
        assertTrue(AlarmRule.needsCamera(code, false))
        assertTrue(AlarmRule.needsCamera(photo, false))
        assertFalse(AlarmRule.needsCamera(code, true))
        assertFalse(AlarmRule.needsCamera(noCode, false))
        assertFalse(AlarmRule.needsCamera(off, false))
    }

    @Test fun offIsOff() {
        assertFalse(AlarmRule.rings(off, now, Long.MAX_VALUE))
        assertFalse(AlarmRule.needsCode(off))
    }

    @Test fun halfAPhotoIsNotEnough() =
        assertFalse(AlarmRule.ready(JSONObject("""{"enabled":true,"method":"photo","photo":{"labels":["Sink"]}}""")))

    @Test fun graceIsOnlyForWhoUpdatedWithNoCode() {
        val until = AlarmRule.graceUntil(noCode, true, now)
        assertEquals(now + AlarmRule.GRACE_MS, until)
        assertTrue(AlarmRule.rings(noCode, now + 86_400_000L, until))
        assertFalse(AlarmRule.rings(noCode, until + 1, until))
        assertEquals(0L, AlarmRule.graceUntil(noCode, false, now))   // a fresh install
        assertEquals(0L, AlarmRule.graceUntil(code, true, now))
    }
}
