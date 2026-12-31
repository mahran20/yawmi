package app.yawmi

import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File
import java.time.LocalDate
import java.time.ZoneId

class BriefTest {
    private val zone = ZoneId.of("Africa/Cairo")
    private val day = LocalDate.parse("2026-11-22") // Sunday

    private fun at(date: String, hm: String) = java.time.LocalDateTime.parse("${date}T$hm").atZone(zone).toInstant().toEpochMilli()

    private fun data(): JSONObject {
        val items = JSONArray()
            .put(JSONObject().put("id", "quran").put("label", "ورد القرآن"))
            .put(JSONObject().put("id", "read").put("label", "قراية"))
            .put(JSONObject().put("id", "gym").put("label", "تمرين").put("sched", JSONObject().put("type", "weekly").put("times", 3)))
        val work = JSONObject().put("id", "w").put("sched", JSONObject().put("type", "days").put("days", JSONArray(listOf(0, 1, 2, 3, 4))))
            .put("items", JSONArray().put(JSONObject().put("id", "focus").put("label", "ساعتين تركيز")))
        val tasks = JSONObject()
            .put("m", JSONObject().put("text", "ميتنج الفريق").put("kind", "meeting").put("due", at("2026-11-22", "11:00")))
            .put("r", JSONObject().put("text", "تجديد الرخصة").put("kind", "errand").put("due", at("2026-11-20", "09:00")).put("dateOnly", true))
            .put("b", JSONObject().put("text", "كلم البنك").put("kind", "call").put("due", at("2026-11-23", "10:30")))
            .put("x", JSONObject().put("text", "اشتري شاحن"))
            .put("d", JSONObject().put("text", "حاجة خلصت").put("done", true).put("due", at("2026-11-22", "12:00")))
        return JSONObject()
            .put("settings", JSONObject().put("name", "مهران"))
            .put("groups", JSONArray().put(JSONObject().put("id", "g").put("items", items)).put(work))
            .put("days", JSONObject().put("2026-11-22", JSONObject().put("checks", JSONObject().put("quran", true))))
            .put("tasks", tasks)
    }

    @Test fun morningListsTodayLateAndHabits() {
        val n = Brief.morning(data(), day, zone)
        assertEquals("صباح الخير يا مهران · عندك ميعاد النهارده", n.title)
        assertTrue(n.text, n.text.contains("📅 ميتنج الفريق ١١:٠٠ ص"))
        assertTrue(n.text.contains("⏳ متأخر: تجديد الرخصة"))
        assertTrue(n.text.contains("📝 تاسك واحد من غير معاد"))
        assertTrue(n.text.contains("🌱 ٣ عادات النهارده"))      // weekly gym not counted
        assertFalse(n.text.contains("حاجة خلصت"))
    }

    @Test fun eveningNamesWhatIsLeftAndTomorrow() {
        val n = Brief.evening(data(), day, zone)
        assertEquals("فاضلك ٢ من ٣", n.title)
        assertTrue(n.text, n.text.contains("لسه: قراية، ساعتين تركيز"))
        assertTrue(n.text.contains("تجديد الرخصة (متأخر)"))
        assertTrue(n.text.contains("بكرة: 📞 كلم البنك ١٠:٣٠ ص"))
    }

    @Test fun workItemsSkipTheWeekend() {
        val sat = LocalDate.parse("2026-11-21")
        assertTrue(Brief.morning(data(), sat, zone).text.contains("🌱 ٢ عادات"))
    }

    @Test fun emptyDayStillSaysSomething() {
        val n = Brief.morning(JSONObject(), day, zone)
        assertEquals("صباح الخير", n.title)
        assertTrue(n.text.isNotBlank())
        assertEquals("تصبح على خير.", Brief.evening(JSONObject(), day, zone).text)
    }

    @Test fun tipsGoInOrderAndOnlyOnce() {
        val d = JSONObject().put("settings", JSONObject().put("alarm", JSONObject().put("enabled", true)))
        assertEquals("code", Tips.next(d, emptySet(), false)!!.id)
        assertEquals("widget", Tips.next(d, setOf("code"), false)!!.id)
        assertEquals("tasks", Tips.next(d, setOf("code"), true)!!.id)
        assertNull(Tips.next(d.put("tasks", JSONObject().put("a", JSONObject())), setOf("code"), true))
    }

    @Test fun pageConstantsAreReadable() {
        val html = File("src/main/assets/index.html").readText()
        val words = PageData.constant(html, "WORDS")
        assertNotNull(words)
        val w = PageData.prayerWord(words, "fajr", kotlin.random.Random(1))
        assertNotNull(w)
        assertTrue(w!!.second.contains("\n— "))
        assertNotNull(PageData.constant(html, "WHATS_NEW"))
    }

    // ---------- weekly summary and come-back note ----------

    private fun weekData(fajrDays: List<String>, quranDays: List<String>, withFajr: Boolean = true): JSONObject {
        val days = JSONObject()
        for (d in (fajrDays + quranDays).distinct()) {
            val c = JSONObject()
            if (d in fajrDays) c.put("fajr", true)
            if (d in quranDays) c.put("quran", true)
            days.put(d, JSONObject().put("checks", c))
        }
        val groups = JSONArray()
        if (withFajr) groups.put(JSONObject().put("id", "prayers").put("kind", "prayers").put("items", JSONArray().put(JSONObject().put("id", "fajr").put("label", "الفجر"))))
        groups.put(JSONObject().put("id", "g").put("items", JSONArray()
            .put(JSONObject().put("id", "quran").put("label", "ورد القرآن"))
            .put(JSONObject().put("id", "supps").put("label", "المكملات"))))
        return JSONObject().put("settings", JSONObject().put("name", "مهران")).put("groups", groups).put("days", days)
    }

    private val fri = LocalDate.parse("2026-11-27")
    private fun back(n: Int) = (0 until n).map { fri.minusDays(it.toLong()).toString() }

    @Test fun weeklySummarisesFajrAndHabits() {
        val fajr = back(7).filter { it != "2026-11-24" }          // 6 of 7, missed Tuesday
        val n = Brief.weekly(weekData(fajr, back(7)), fri)!!
        assertEquals("أسبوعك في يومي يا مهران", n.title)
        assertTrue(n.text, n.text.contains("الفجر: ٦ من ٧ · ٣ أيام ورا بعض"))
        assertTrue(n.text.contains("🟧🟧🟧⬜🟧🟧🟧"))
        assertTrue(n.text, n.text.contains("العادات: ٥٠٪ · أحسن عادة: ورد القرآن"))
        assertTrue(n.text.contains("محتاجة اهتمام: المكملات"))
    }

    @Test fun weeklyIsSkippedWhenNothingIsTracked() {
        val empty = JSONObject().put("groups", JSONArray()).put("days", JSONObject())
        assertNull(Brief.weekly(empty, fri))
    }

    @Test fun comebackShowsFajrWithoutBlame() {
        val n = Brief.comeback(weekData(back(7).take(2), emptyList()), fri)
        assertEquals("يومك مستنيك يا مهران", n.title)
        assertTrue(n.text, n.text.contains("آخر ٧ أيام: الفجر ٢ من ٧"))
        assertTrue(n.text.contains("النهارده بداية جديدة"))
        assertFalse(n.text.contains("كسرت"))
    }

    @Test fun comebackFallsBackToHabitsThenToAFreshStart() {
        val habitsOnly = Brief.comeback(weekData(emptyList(), back(7), withFajr = false), fri)
        assertTrue(habitsOnly.text, habitsOnly.text.contains("خلصت ٥٠٪ من عاداتك"))
        val nothing = Brief.comeback(weekData(emptyList(), emptyList()), fri)
        assertEquals("النهارده بداية جديدة. افتح وعلّم على اللي عملته.", nothing.text)
    }

    @Test fun fajrStreakCountsFromYesterdayBeforeFajr() {
        val d = weekData(back(4).drop(1), emptyList())               // Thu, Wed, Tue; Friday not yet
        assertEquals(3, Brief.fajrStreak(d, fri))
    }

    // ---------- adhkar ----------

    private fun withAdhkar(vararg done: String): JSONObject {
        val items = JSONArray()
            .put(JSONObject().put("id", "a").put("label", "أذكار الصباح"))                   // saved before the field existed
            .put(JSONObject().put("id", "x").put("label", "قراية"))
            .put(JSONObject().put("id", "p").put("label", "أذكاري بالليل").put("adhkar", "pm"))  // renamed by the user
        val checks = JSONObject()
        done.forEach { checks.put(it, true) }
        return JSONObject().put("settings", JSONObject())
            .put("groups", JSONArray().put(JSONObject().put("id", "g").put("items", items)))
            .put("days", JSONObject().put("2026-11-22", JSONObject().put("checks", checks)))
    }

    @Test fun adhkarItemsAreFoundByFieldOrName() {
        val d = withAdhkar()
        assertEquals("a", Adhkar.find(d, "am")!!.second.getString("id"))
        assertEquals("p", Adhkar.find(d, "pm")!!.second.getString("id"))
        assertNull(Adhkar.of(JSONObject().put("label", "أذكار النوم")))
        assertNull(Adhkar.of(JSONObject().put("label", "x").put("adhkar", "zz")))
        assertNull(Adhkar.find(data(), "am"))
    }

    @Test fun adhkarRemindersAreOnUnlessTurnedOff() {
        assertTrue(Adhkar.enabled(JSONObject(), "am"))
        val s = JSONObject().put("adhkar", JSONObject().put("am", false))
        assertFalse(Adhkar.enabled(s, "am"))
        assertTrue(Adhkar.enabled(s, "pm"))
    }

    @Test fun briefsNameAdhkarOnlyWhileTheyAreLeft() {
        assertTrue(Brief.morning(withAdhkar(), day, zone).text.contains("☀️ لسه أذكار الصباح"))
        assertFalse(Brief.morning(withAdhkar("a"), day, zone).text.contains("أذكار الصباح"))
        assertTrue(Brief.evening(withAdhkar("a"), day, zone).text.contains("لسه: أذكاري بالليل، قراية"))
        assertFalse(Brief.adhkarLeft(withAdhkar("p"), day, "pm"))
    }
}
