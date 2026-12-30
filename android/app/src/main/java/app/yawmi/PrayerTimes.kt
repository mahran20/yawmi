package app.yawmi

import org.json.JSONObject
import java.time.LocalDate
import java.time.ZoneId
import java.time.chrono.HijrahDate
import java.time.temporal.ChronoField
import kotlin.math.abs
import kotlin.math.acos
import kotlin.math.asin
import kotlin.math.atan
import kotlin.math.atan2
import kotlin.math.ceil
import kotlin.math.cos
import kotlin.math.floor
import kotlin.math.sin
import kotlin.math.tan

/**
 * Offline prayer times for any place. The default is the Egyptian General Authority of Survey
 * method (Fajr 19.5 deg, Isha 17.5 deg); Asr is the majority's (shadow equal to the object).
 */
object PrayerTimes {
    val PRAYERS = listOf("fajr", "dhuhr", "asr", "maghrib", "isha")
    val NAMES = mapOf(
        "fajr" to "الفجر", "dhuhr" to "الظهر", "asr" to "العصر",
        "maghrib" to "المغرب", "isha" to "العشاء"
    )

    private fun rad(x: Double) = Math.toRadians(x)
    private fun deg(x: Double) = Math.toDegrees(x)
    private fun fix(a: Double, b: Double): Double {
        val r = a % b
        return if (r < 0) r + b else r
    }

    /** [declination, equation of time] */
    private fun sun(jd: Double): DoubleArray {
        val d = jd - 2451545.0
        val g = fix(357.529 + 0.98560028 * d, 360.0)
        val q = fix(280.459 + 0.98564736 * d, 360.0)
        val l = fix(q + 1.915 * sin(rad(g)) + 0.020 * sin(rad(2 * g)), 360.0)
        val e = 23.439 - 0.00000036 * d
        val ra = fix(deg(atan2(cos(rad(e)) * sin(rad(l)), cos(rad(l)))) / 15.0, 24.0)
        val decl = deg(asin(sin(rad(e)) * sin(rad(l))))
        val eqt = fix(q / 15.0 - ra + 12.0, 24.0) - 12.0
        return doubleArrayOf(decl, eqt)
    }

    private fun julian(year: Int, month: Int, day: Int): Double {
        var y = year
        var m = month
        if (m <= 2) {
            y -= 1
            m += 12
        }
        val a = floor(y / 100.0)
        val b = 2 - a + floor(a / 4.0)
        return floor(365.25 * (y + 4716)) + floor(30.6001 * (m + 1)) + day + b - 1524.5
    }

    /**
     * How an authority works out its times. The page picks it by country and saves the numbers
     * (METHODS in index.html), so there is only one list. Angles in degrees; [ishaMin] minutes after
     * Maghrib instead of an angle ([ishaRamadan] in Ramadan); [up] rounds so nothing is announced early.
     */
    data class Method(
        val fajr: Double, val isha: Double, val ishaMin: Int = 0, val ishaRamadan: Int = 0,
        val moon: Boolean = false, val up: Boolean = false, val add: Map<String, Int> = emptyMap()
    )

    val EGYPT = Method(19.5, 17.5)

    private fun ints(o: JSONObject?): Map<String, Int> =
        o?.keys()?.asSequence()?.associateWith { o.optInt(it, 0) } ?: emptyMap()

    fun method(settings: JSONObject): Method {
        val p = settings.optJSONObject("calc")?.optJSONObject("p") ?: return EGYPT
        val f = p.optDouble("f", 0.0)
        if (f !in 5.0..25.0) return EGYPT
        return Method(
            f, p.optDouble("i", 0.0).takeIf { it in 5.0..25.0 } ?: 0.0, p.optInt("im", 0), p.optInt("ir", 0),
            p.optInt("moon", 0) == 1, p.optInt("up", 0) == 1, ints(p.optJSONObject("add"))
        )
    }

    /** The user's own correction, in minutes per prayer. */
    fun adjust(settings: JSONObject): Map<String, Int> =
        ints(settings.optJSONObject("calc")?.optJSONObject("adj")).mapValues { it.value.coerceIn(-60, 60) }

    /** Moonsighting Committee: minutes between dawn and sunrise (or sunset and dusk) by latitude and season. */
    private fun moonMinutes(date: LocalDate, lat: Double, k: DoubleArray): Double {
        val len = date.lengthOfYear()
        var d = if (lat >= 0) date.dayOfYear + 10 else date.dayOfYear - (if (date.isLeapYear) 173 else 172)
        if (d >= len) d -= len
        if (d < 0) d += len
        val (a, b, c, e) = k.map { 75 + it / 55 * abs(lat) }
        return when {
            d < 91 -> a + (b - a) / 91 * d
            d < 137 -> b + (c - b) / 46 * (d - 91)
            d < 183 -> c + (e - c) / 46 * (d - 137)
            d < 229 -> e + (c - e) / 46 * (d - 183)
            d < 275 -> c + (b - c) / 46 * (d - 229)
            else -> b + (a - b) / 91 * (d - 275)
        }
    }

    private fun isRamadan(date: LocalDate): Boolean = try {
        HijrahDate.from(date).get(ChronoField.MONTH_OF_YEAR) == 9
    } catch (e: Exception) {
        false
    }

    /**
     * Minutes after local midnight for fajr, sunrise, dhuhr, asr, maghrib, isha. A time that falls
     * after the next midnight counts on (24:10 is 1450). The same steps as calcTimes in the page.
     */
    fun compute(
        date: LocalDate, lat0: Double, lng: Double, zone: ZoneId,
        p: Method = EGYPT, adj: Map<String, Int> = emptyMap()
    ): Map<String, Int> {
        val lat = lat0.coerceIn(-65.0, 65.0)
        val tz = zone.rules.getOffset(date.atTime(12, 0)).totalSeconds / 3600.0
        val jd = julian(date.year, date.monthValue, date.dayOfMonth) - lng / (15.0 * 24.0)

        fun noon(t: Double): Double = 12.0 - sun(jd + t / 24.0)[1]

        fun angleT(a: Double, t: Double, ccw: Boolean): Double {
            val decl = sun(jd + t / 24.0)[0]
            val n = noon(t)
            val x = (-sin(rad(a)) - sin(rad(decl)) * sin(rad(lat))) / (cos(rad(decl)) * cos(rad(lat)))
            val h = deg(acos(x.coerceIn(-1.0, 1.0))) / 15.0
            return if (ccw) n - h else n + h
        }

        fun asrT(t: Double): Double {
            val decl = sun(jd + t / 24.0)[0]
            val a = -deg(atan(1.0 / (1.0 + tan(rad(abs(lat - decl))))))
            return angleT(a, t, false)
        }

        val ishaAngle = if (p.isha > 0) p.isha else 18.0
        var fajr = 5.0
        var sunrise = 6.0
        var dhuhr = 12.0
        var asr = 13.0
        var maghrib = 18.0
        var isha = 18.0
        repeat(2) {
            fajr = angleT(p.fajr, fajr, true)
            sunrise = angleT(0.833, sunrise, true)
            dhuhr = noon(dhuhr)
            asr = asrT(asr)
            maghrib = angleT(0.833, maghrib, false)
            isha = angleT(ishaAngle, isha, false)
        }

        // Far north in summer the night never gets that dark: Fajr and Isha take a share of the night instead
        val night = 24 - (maghrib - sunrise)
        if (p.moon && abs(lat0) >= 55) {
            fajr = sunrise - night / 7
            isha = maghrib + night / 7
        } else if (p.moon) {
            fajr = maxOf(fajr, sunrise - moonMinutes(date, lat0, doubleArrayOf(28.65, 19.44, 32.74, 48.1)) / 60)
            isha = minOf(isha, maghrib + moonMinutes(date, lat0, doubleArrayOf(25.6, 2.05, -9.21, 6.14)) / 60)
        } else {
            fajr = maxOf(fajr, sunrise - p.fajr / 60 * night)
            isha = minOf(isha, maghrib + ishaAngle / 60 * night)
        }

        val base = tz - lng / 15.0
        val turn = -1440 * floor((dhuhr + base) / 24).toInt()
        fun mins(v: Double, k: String, how: (Double) -> Double): Int =
            how((v + base) * 60.0).toInt() + turn + (p.add[k] ?: 0) + (adj[k] ?: 0)

        val near: (Double) -> Double = { floor(it + 0.5) }
        val up: (Double) -> Double = if (p.up) { x -> ceil(x) } else near
        val down: (Double) -> Double = { floor(it) }
        val mg = mins(maghrib, "maghrib", up)
        val ishaM = if (p.ishaMin > 0) {
            mg - (adj["maghrib"] ?: 0) + (if (p.ishaRamadan > 0 && isRamadan(date)) p.ishaRamadan else p.ishaMin) + (adj["isha"] ?: 0)
        } else mins(isha, "isha", up)
        return linkedMapOf(
            "fajr" to mins(fajr, "fajr", if (p.up) up else down),
            "sunrise" to mins(sunrise, "sunrise", if (p.up) down else near),
            "dhuhr" to mins(dhuhr, "dhuhr", up),
            "asr" to mins(asr, "asr", up),
            "maghrib" to mg,
            "isha" to ishaM
        ).mapValues { maxOf(0, it.value) }
    }
}
