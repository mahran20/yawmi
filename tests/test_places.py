"""Prayer times outside Egypt, against published timetables (read on 30 Dec 2026), and the place screens."""
import json

import pytest

from conftest import App

KEYS = ("fajr", "sunrise", "dhuhr", "asr", "maghrib", "isha")

# country, city index, phone's time zone, date, published times, minutes allowed
PUBLISHED = [
    # Umm al-Qura calendar 2026 (ummulqura.org.sa, via github.com/sultan-algarbi/umm-alqura-prayer-times, MIT)
    ("SA", 0, "Asia/Riyadh", "2026-01-15", "05:17 06:39 12:03 15:06 17:26 18:56", 1),
    ("SA", 0, "Asia/Riyadh", "2026-03-01", "04:58 06:16 12:06 15:27 17:56 19:56", 1),
    ("SA", 0, "Asia/Riyadh", "2026-06-21", "03:34 05:04 11:56 15:16 18:46 20:16", 1),
    ("SA", 0, "Asia/Riyadh", "2026-10-10", "04:32 05:48 11:41 15:02 17:32 19:02", 1),
    ("SA", 1, "Asia/Riyadh", "2026-01-15", "05:44 07:03 12:33 15:41 18:02 19:32", 1),
    ("SA", 1, "Asia/Riyadh", "2026-03-01", "05:28 06:44 12:36 15:58 18:28 20:28", 1),
    ("SA", 1, "Asia/Riyadh", "2026-06-21", "04:14 05:41 12:26 15:45 19:09 20:39", 1),
    ("SA", 1, "Asia/Riyadh", "2026-10-10", "05:02 06:17 12:11 15:33 18:04 19:34", 1),
    ("SA", 2, "Asia/Riyadh", "2026-01-15", "05:41 07:00 12:31 15:38 18:00 19:30", 1),
    ("SA", 2, "Asia/Riyadh", "2026-03-01", "05:25 06:41 12:33 15:55 18:25 20:25", 1),
    ("SA", 2, "Asia/Riyadh", "2026-06-21", "04:12 05:39 12:23 15:43 19:06 20:36", 1),
    ("SA", 2, "Asia/Riyadh", "2026-10-10", "04:59 06:14 12:08 15:30 18:01 19:31", 1),
    # Ministry of Awqaf and Religious Affairs, Oman (mara.gov.om)
    ("OM", 0, "Asia/Muscat", "2026-12-30", "05:28 06:48 12:14 15:15 17:35 18:51", 1),
    # Diyanet times as printed by diyanethaber.com.tr
    ("TR", 0, "Europe/Istanbul", "2026-12-30", "06:50 08:22 13:11 15:30 17:51 19:18", 1),
    # Kuwait, Al-Anba newspaper
    ("KW", 0, "Asia/Kuwait", "2026-12-30", "05:17 06:42 11:50 14:41 16:59 18:21", 1),
    # London Unified Prayer Timetable: only close (up to 3 minutes), so Britain is not in CHECKED (prayer-times.co.uk; June: almosaly.com)
    ("GB", 0, "Europe/London", "2026-12-01", "05:59 07:41 11:55 13:37 15:58 17:35", 3),
    ("GB", 0, "Europe/London", "2026-06-21", "02:40 04:40 13:07 17:25 21:25 22:43", 3),
    # Doha (taqwim.net), Dubai and Amman (assabile.com, almosaly.com), Algiers (halaltrip.com, ministry's method),
    # Tunis (almosaly.com), Casablanca (hellomanzil.com, UTC+0 since 20 Sep 2026)
    ("QA", 0, "Asia/Qatar", "2026-12-04", "04:43 06:04 11:24 14:24 16:44 18:14", 1),
    ("AE", 0, "Asia/Dubai", "2026-12-01", "05:25 06:43 12:10 15:09 17:32 18:50", 1),
    ("JO", 0, "Asia/Amman", "2026-12-01", "05:52 07:12 12:26 15:13 17:39 18:58", 1),
    ("DZ", 0, "Africa/Algiers", "2026-12-28", "06:27 07:59 12:49 15:21 17:39 19:07", 1),
    ("TN", 0, "Africa/Tunis", "2026-12-05", "05:44 07:17 12:17 14:45 17:05 18:36", 1),
    ("MA", 0, "UTC", "2026-12-27", "05:59 07:30 12:37 15:12 17:35 18:54", 1),
]


def mins(hm):
    h, m = hm.split(":")
    return int(h) * 60 + int(m)


def times(a, cc, i, d):
    y, m, dd = map(int, d.split("-"))
    return a.js(f"""(() => {{ const Y = window.__yawmi, p = Y.PLACES['{cc}'], c = p[3][{i}];
        return Y.calcTimes(new Date({y},{m - 1},{dd},12), c[1], c[2], Y.METHODS[p[1]]) }})()""")


@pytest.mark.parametrize("cc,i,tz,d,want,off", PUBLISHED, ids=lambda v: str(v)[:12])
def test_matches_the_published_timetable(app, cc, i, tz, d, want, off):
    t = times(app(tz=tz), cc, i, d)
    diff = {k: mins(t[k]) - mins(w) for k, w in zip(KEYS, want.split())}
    assert all(abs(v) <= off for v in diff.values()), (diff, t)


def test_every_city_has_sane_times_all_year(app):
    a = app(tz="UTC")
    bad = a.js("""(() => { const Y = window.__yawmi, K = ['fajr','sunrise','dhuhr','asr','maghrib','isha'], bad = [];
        for(const cc in Y.PLACES){ const p = Y.PLACES[cc]; p[3].forEach(c => { for(let m = 0; m < 12; m++) for(const day of [1, 21]){
            const t = Y.calcTimes(new Date(2026, m, day, 12), c[1], 0, Y.METHODS[p[1]]);      // longitude 0: the phone's zone is UTC here
            const v = K.map(k => { const [h, n] = t[k].split(':').map(Number); return h*60+n });
            if(v.some(x => !(x >= 0 && x < 1620)) || v.some((x, i) => i && x < v[i-1]) || v[1] - v[0] < 15) bad.push([c[0], m+1, day, v]) } }) }
        return bad })()""")
    assert not bad, bad[:5]


def test_time_zones_and_countries_are_known(app):
    a = app()
    assert a.js("""(() => { const Y = window.__yawmi, bad = []; for(const cc in Y.PLACES){ const p = Y.PLACES[cc];
        if(!Y.METHODS[p[1]]) bad.push(cc); [p[2], ...p[3].map(c => c[3]).filter(Boolean)].forEach(z => { try{ new Intl.DateTimeFormat('en', {timeZone:z}) }catch(e){ bad.push(z) } }) } return bad })()""") == []


# ---------- the screens ----------

def test_egypt_is_not_asked(app):
    a = app(android=True, preset={"country": "EG"}, tz="UTC")          # a wrong clock doesn't move them abroad
    a.click("[data-act=ob-next]")
    assert a.ob_step() == "alarm" and "القاهرة" in a.page.text_content(".obdawn small")
    a.click("[data-act=ob-place]")
    assert a.ob_step() == "place"
    a.click("[data-act=city] >> text=أسوان")
    a.click("[data-act=ob-next]")
    assert a.ob_step() == "alarm" and "أسوان" in a.page.text_content(".obdawn small")


def test_a_phone_in_saudi_arabia(app):
    a = app(android=True, preset={"country": "SA"}, tz="Asia/Riyadh")
    a.click("[data-act=ob-next]")
    assert a.ob_step() == "place" and a.page.input_value("#place-cc") == "SA"
    a.no_overflow()
    a.click("[data-act=city] >> text=جدة")
    a.click("[data-act=ob-next]")
    assert "جدة" in a.page.text_content(".obdawn small")
    a.pick("[data-act=ob-alarm][data-v='0']")
    while a.ob_step() != "ready":
        a.click("[data-act=ob-next]")
    a.click("[data-act=ob-finish]")
    s = a.S()["settings"]
    assert s["loc"]["cc"] == "SA" and s["calc"]["p"]["f"] == 18.5 and s["calc"]["p"]["im"] == 90   # what the alarm reads
    assert not a.page.is_visible(".banner.clock")
    # read back from the "disk" (no reload here: Chromium sometimes drops the fake one)
    assert a.js("window.__yawmi.normalize(JSON.parse(sessionStorage.getItem('disk'))).settings.loc.name") == "جدة"


def test_unknown_country_must_choose(app):
    a = app(android=True, tz="UTC")
    a.click("[data-act=ob-next]")
    assert a.ob_step() == "place" and a.page.is_disabled(".obnav .btn")
    a.page.select_option("#place-cc", "DE")
    assert a.S()["settings"]["loc"]["name"] == "برلين"
    a.click("[data-act=ob-next]")
    assert a.ob_step() == "alarm"


def test_web_guesses_from_the_time_zone(app):
    a = app(tz="America/Chicago")
    a.click("[data-act=ob-next]")
    assert a.ob_step() == "place" and a.S()["settings"]["loc"]["name"] == "شيكاغو"


def open_prayer_settings(a):
    a.click("[data-act=settings]")
    a.page.wait_for_selector("#sec-prayer")


def test_method_and_minutes(app):
    a = app(android=True)
    a.start()
    open_prayer_settings(a)
    assert not a.page.is_visible("#sec-prayer .warn")                 # Egypt was checked
    a.click(".calc summary")
    for _ in range(3):
        a.click("[data-act=adj-step][data-p=fajr][data-v='-1']")
    a.click("[data-act=adj-step][data-p=isha][data-v='1']")
    c = a.S()["settings"]["calc"]
    assert c["adj"] == {"fajr": -3, "isha": 1} and a.page.is_visible("#calc-m")      # the box stays open
    a.no_overflow()
    a.page.select_option("#calc-m", "mwl")
    assert a.S()["settings"]["calc"]["p"]["f"] == 18
    a.click("[data-act=adj-clear]")
    assert a.S()["settings"]["calc"]["adj"] == {}
    a.page.select_option("#place-cc", "IQ")                            # another country starts clean
    c = a.S()["settings"]["calc"]
    assert c["m"] == "auto" and a.page.is_visible("#sec-prayer .warn")


def test_older_saves_get_a_country(app):
    a = app()
    f = "(l => { const s = window.__yawmi.normalize({onboarded:true, v:5, settings:{loc:l}}).settings; return [s.loc.cc, s.loc.name, s.calc.p.f] })"
    assert a.js(f + "({name:'القاهرة', lat:30.0444, lng:31.2357})") == ["EG", "القاهرة", 19.5]
    assert a.js(f + "({name:'موقعي', lat:21.42, lng:39.83})") == ["SA", "موقعي", 18.5]
    assert a.js(f + "({name:'x', lat:'bad', lng:999})")[0] == "EG"


def test_bad_calc_is_dropped(app):
    a = app()
    r = a.js("window.__yawmi.normalize({onboarded:true, v:5, settings:{calc:{m:'__proto__', adj:{fajr:'9999', x:5, isha:'a'}, p:{f:-4}}}}).settings.calc")
    assert r["m"] == "auto" and r["adj"] == {"fajr": 60} and r["p"]["f"] == 19.5


def test_gps_sets_the_country(app):
    a = app(android=True, tz="Europe/Berlin", preset={"country": "DE"})
    a.start()
    a.js("window.onNativeLocation({lat:52.4, lng:13.05})")             # Potsdam
    s = a.S()["settings"]
    assert s["loc"]["name"] == "موقعي" and s["loc"]["cc"] == "DE"
    assert not a.page.is_visible(".banner.clock")


def test_morocco_on_either_clock(app):
    for tz in ("UTC", "Africa/Lagos"):                                  # phones that know of the change, and those that don't
        a = app(android=True, tz=tz, preset={"country": "MA"})
        a.start()
        assert a.S()["settings"]["loc"]["cc"] == "MA" and not a.page.is_visible(".banner.clock")


AT = "(t => { const R = Date, off = new R(t).getTime() - R.now(); window.Date = class extends R { constructor(...x){ x.length ? super(...x) : super(R.now() + off) } static now(){ return R.now() + off } } })('%s')"


def test_early_summer_fajr_belongs_to_its_own_day(app):
    a = app(android=True, tz="Europe/London", preset={"country": "GB"})
    a.start()
    assert a.S()["settings"]["cut"] == 1                               # Fajr at 2:40 in June
    b = app(android=True)
    b.start()
    assert b.S()["settings"]["cut"] == 3


def test_isha_after_midnight(app):
    a = app(tz="Europe/Madrid")
    t = a.js("(() => { const Y = window.__yawmi; return Y.calcTimes(new Date(2026,5,21,12), 42.24, -8.72, Y.METHODS.mwl) })()")   # Vigo
    assert t["isha"] > "24:00" and mins(t["isha"]) - mins(t["maghrib"]) < 150
