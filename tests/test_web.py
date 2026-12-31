"""End-to-end tests for the app screens (android/app/src/main/assets/index.html).

The same page runs as the web app and inside the Android app. Tests run it in headless Chromium,
both as the web app and with a fake `window.Android` bridge standing in for the native side.
Any JavaScript error fails the test.

Run:  pip install pytest playwright && python -m playwright install chromium && pytest tests
"""
import json
import pathlib
import subprocess
import sys

import pytest

from conftest import FAKE_ANDROID, PAGE, ROOT, App  # noqa: F401

# ---------- web app ----------

def test_onboarding_builds_the_day(app):
    a = app()
    a.onboard()
    s = a.S()
    assert s["onboarded"] and s["settings"]["name"] == "مهران"
    labels = [i["label"] for g in s["groups"] for i in g["items"]]
    assert "الفجر" in labels and "تمرين" in labels and "كرياتين" in labels
    gym = next(i for g in s["groups"] for i in g["items"] if i["label"] == "تمرين")
    assert gym["sched"] == {"type": "weekly", "times": 4}
    assert a.page.is_visible(".fajr")
    a.no_overflow()


def test_empty_start(app):
    a = app()
    a.empty()
    s = a.S()
    assert s["onboarded"] and s["groups"] == []
    assert a.page.is_visible("[data-act=ob-start]")


def test_checks_survive_reload(app):
    a = app()
    a.onboard()
    item = a.page.locator("[data-act=toggle]").first
    iid = item.get_attribute("data-id")
    item.click()
    a.reload()
    key = a.js("Object.keys(window.__yawmi.S.days).sort().pop()")
    assert a.S()["days"][key]["checks"].get(iid) is True


def test_every_screen_renders(app):
    for scheme in ("light", "dark"):
        a = app(scheme=scheme)
        a.onboard()
        a.click("[data-act=fajr-open] >> nth=0")  # the Fajr tile opens the Fajr sheet
        a.page.keyboard.press("Escape")
        for view in ("settings", "edit", "reports"):
            a.js("window.scrollTo(0,0)")
            a.click(f"header [data-act={view}]")
            a.page.wait_for_timeout(80)
            a.no_overflow()
            if view == "reports":
                for period in ("week", "month"):
                    a.click(f"[data-act=rp-period][data-v={period}]")
                a.click("[data-act=hist] >> nth=0")
                a.page.wait_for_timeout(80)
                a.page.keyboard.press("Escape")
            if view == "edit":
                a.click("[data-act=sheet-item] >> nth=0")
                a.page.keyboard.press("Escape")
                a.click("[data-act=sheet-group] >> nth=0")
                a.page.keyboard.press("Escape")
            a.click("[data-act=back]")


def test_count_habit_fills_then_resets(app):
    a = app()
    a.onboard()
    iid = a.js("""(() => { const S = window.__yawmi.S; const it = S.groups.flatMap(g => g.items).find(i => i.label === 'قراية');
                  it.target = 3; it.unit = 'كوباية'; localStorage.setItem('yawmi', JSON.stringify(S)); return it.id })()""")
    a.reload()
    sel = f"[data-act=toggle][data-id='{iid}']"

    def today():
        return next(d for d in a.S()["days"].values() if iid in d.get("counts", {}) or iid in d.get("checks", {}))

    for n in (1, 2, 3):
        a.click(sel)
        assert today()["counts"][iid] == n
    assert today()["checks"][iid] is True
    a.click(sel)  # tapping a finished count habit starts it over
    assert not any(iid in d.get("checks", {}) or iid in d.get("counts", {}) for d in a.S()["days"].values())


def test_bad_data_never_crashes(app):
    a = app()
    results = a.js("""(() => { const n = window.__yawmi.normalize;
      const inputs = [null, undefined, 0, "x", [], {}, {groups:"bad"}, {groups:[{items:"no"}]}, {settings:null, days:null, tasks:null},
                      {groups:[{id:"g", items:[{id:"i", target:"9999", sched:{type:"days", days:[9,-1,"2"]}}]}], settings:{theme:{mode:"neon", accent:"pink"}, weekStart:4, fajr:{sleepHours:50}}}];
      return inputs.map(i => { const o = n(i); return [Array.isArray(o.groups), o.v, o.settings.theme.mode, o.settings.theme.accent, o.settings.weekStart, o.settings.fajr.sleepHours] }) })()""")
    for groups_ok, v, mode, accent, ws, sleep in results:
        assert groups_ok and v == 5 and mode in ("system", "light", "dark") and ws in (0, 1, 6) and 5 <= sleep <= 9
    assert a.js("window.__yawmi.normalize({settings:{nudges:'yes'}}).settings.nudges") is True
    fixed = a.js("""window.__yawmi.normalize({groups:[{id:"g", items:[{id:"i", target:"9999", sched:{type:"days", days:[9,-1,"2"]}}]}]}).groups[0].items[0]""")
    assert fixed["target"] == 99 and fixed["sched"] == {"type": "days", "days": [2]}


def test_corrupt_saved_data_starts_cleanly(app):
    a = app()
    a.js("localStorage.setItem('yawmi', '{\"groups\": [')")
    a.reload()
    assert a.page.is_visible(".obhello")


def test_first_version_data_is_migrated(app):
    a = app()
    a.js("""localStorage.clear(); localStorage.setItem('dc2', JSON.stringify({days:{'2026-11-01':{checks:{fajr:true, quran:true}}}, tasks:{}}))""")
    a.reload()
    s = a.S()
    assert s["onboarded"] and len(s["groups"]) == 4
    assert s["days"]["2026-11-01"]["checks"] == {"fajr": True, "quran": True}


def test_import_merges_backup(app):
    a = app()
    a.onboard()
    backup = {"days": {"2026-10-01": {"checks": {"fajr": True}}}, "tasks": {"t1": {"text": "مشوار", "done": False}}}
    a.click("header [data-act=settings]")
    a.page.fill("#importbox", json.dumps(backup))
    a.click("[data-act=import]")
    s = a.S()
    assert s["days"]["2026-10-01"]["checks"]["fajr"] is True and s["tasks"]["t1"]["text"] == "مشوار"


def test_prayer_times_match_the_alarm(app):
    """Same reference values as PrayerTimesTest.kt, so the screen and the alarm always agree."""
    a = app()
    cases = {
        ("2026-01-15", 30.0444, 31.2357): "05:20 06:52 12:04 14:58 17:17 18:39",
        ("2026-06-21", 30.0444, 31.2357): "04:08 05:54 12:57 16:32 19:59 21:33",
        ("2026-11-14", 30.0444, 31.2357): "04:49 06:19 11:39 14:39 16:59 18:20",
        ("2026-12-21", 24.0889, 32.8998): "04:59 06:27 11:46 14:46 17:06 18:25",
    }
    for (d, lat, lng), want in cases.items():
        y, m, dd = map(int, d.split("-"))
        t = a.js(f"window.__yawmi.calcTimes(new Date({y},{m - 1},{dd},12),{lat},{lng})")
        assert " ".join(t[k] for k in ("fajr", "sunrise", "dhuhr", "asr", "maghrib", "isha")) == want, d


def test_errors_are_counted_without_details(app):
    a = app(key="")
    a.onboard()
    a.js("setTimeout(() => { null.x }, 0)")
    a.page.wait_for_timeout(150)
    a.errors.clear()  # the error was on purpose
    hits = [p for p in a.pings if "%2Ferror%2F" in p]
    assert len(hits) == 1 and "TypeError" in hits[0]


def test_no_pings_when_stats_are_off(app):
    a = app(key="")
    a.onboard()
    a.js("(() => { window.__yawmi.S.settings.analytics = false })()")
    a.pings.clear()
    a.js("setTimeout(() => { null.x }, 0)")
    a.page.wait_for_timeout(150)
    a.errors.clear()
    assert a.pings == []


# ---------- inside the Android app (fake bridge) ----------

def test_native_changes_are_not_overwritten(app):
    a = app(android=True)
    a.onboard()
    key = a.js("(() => { const d = new Date(); if(d.getHours() < 3) d.setDate(d.getDate()-1); return d.toLocaleDateString('en-CA') })()")
    ev = {"kind": "check", "date": key, "item": "fajr"}
    a.js(f"window.onNativeChange({json.dumps(ev)}); window.onNativeChange({json.dumps(ev)})")
    a.js(f"window.onNativeChange({json.dumps({'kind': 'wake', 'date': key, 'hm': '04:41'})})")
    other = a.page.locator("[data-act=toggle]").nth(3).get_attribute("data-id")
    a.click(f"[data-act=toggle][data-id='{other}']")  # a save from the page after the native change
    disk = json.loads(a.js("sessionStorage.getItem('disk')"))
    day = disk["days"][key]
    assert day["checks"]["fajr"] is True and day["checks"][other] is True and day["fajr"]["wake"] == "04:41"


def test_native_count_and_task_events(app):
    a = app(android=True)
    a.onboard()
    a.js("""(() => { const S = window.__yawmi.S; S.tasks.t1 = {text:'x', done:false, createdAt:1}; })()""")
    a.js("""window.onNativeChange({kind:'count', date:'2026-11-14', item:'w', n:2, done:false});
            window.onNativeChange({kind:'count', date:'2026-11-14', item:'w', n:1, done:false});
            window.onNativeChange({kind:'task', id:'t1', at:5}); window.onNativeChange({kind:'nonsense'})""")
    s = a.S()
    assert s["days"]["2026-11-14"]["counts"]["w"] == 2 and s["tasks"]["t1"]["done"] is True


def test_rejected_save_warns_the_user(app):
    a = app(android=True)
    a.onboard()
    a.js("sessionStorage.setItem('saveOk', '0')")
    a.click("[data-act=toggle] >> nth=0")
    assert "مقدرتش أحفظ" in a.toast()


def test_recovers_from_latest_snapshot(app):
    first = app(android=True)
    first.onboard("سارة")
    good = first.js("sessionStorage.getItem('disk')")
    # data.json and its backup are both unreadable (load returns ""), but yesterday's snapshot is fine
    a = app(android=True, preset={"disk": "", "snaps": json.dumps({"2026-11-13": good, "2026-11-12": good})})
    assert a.S()["settings"]["name"] == "سارة"
    assert "رجّعت بياناتك" in a.toast()


def test_restore_from_settings(app):
    a = app(android=True)
    a.onboard("قديم")
    old = a.js("sessionStorage.getItem('disk')")
    a.js(f"sessionStorage.setItem('snaps', JSON.stringify({{'2026-11-13': {json.dumps(old)}}}))")
    a.js("(() => { window.__yawmi.S.settings.name = 'جديد' })()")
    a.click("header [data-act=settings]")
    a.click("[data-act=restore]")
    a.click("[data-act=restore]")
    assert a.S()["settings"]["name"] == "قديم"


def test_crash_from_last_run_is_counted(app):
    first = app(android=True, key="")
    first.onboard()
    doc = first.js("sessionStorage.getItem('disk')")
    a = app(android=True, key="", preset={"disk": doc, "crash": "NullPointerException at Store.kt:42"})
    assert any("%2Fcrash%2Fv7%2FNullPointerException" in p for p in a.pings)


def test_update_check_uses_pages_not_api(app):
    a = app(android=True)
    a.onboard()
    a.js("localStorage.removeItem('updChecked')")
    a.reload()
    a.page.wait_for_function("localStorage.getItem('upd') && localStorage.getItem('upd') !== 'null'", timeout=5000)
    assert json.loads(a.js("localStorage.getItem('upd')"))["v"] == 99
    assert not any("api.github.com" in r for r in a.requests)


# ---------- repo ----------

def test_web_copy_is_in_sync():
    r = subprocess.run([sys.executable, str(ROOT / "tools/sync-web.py"), "--check"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr or r.stdout


# ---------- the Fajr alarm code ----------

def test_web_onboarding_has_no_alarm_step(app):
    a = app()
    a.ob_to("bedtime")
    a.click("[data-act=ob-next]")
    assert a.ob_step() == "life" and not a.page.is_visible("[data-act=ob-alarm]")
    assert a.page.get_attribute(".obbar", "aria-valuemax") == "10"


def test_alarm_step_explains_and_makes_a_qr(app):
    a = app(android=True)
    a.ob_to("how")
    assert a.page.is_visible(".how") and a.page.get_attribute(".obbar", "aria-valuemax") == "13"
    a.ob_to("code")
    assert "مفيش كود متسجل" in a.page.text_content(".obbody")
    a.click("[data-act=qr-make]")
    al = a.S()["settings"]["alarm"]
    assert al["qr"].startswith("YAWMI-") and al["code"] == al["qr"]
    assert a.page.is_visible(".qrbox svg") and "الـ QR بتاعك متسجل" in a.page.text_content(".obbody")
    a.click("[data-act=qr-share]"); a.click("[data-act=qr-print]")
    calls = a.js("window.__calls")
    assert "shareImage:data:image/png;base64," in calls and "printImage:data:image/png;base64," in calls
    # the same QR comes back when opened again
    a.click("[data-act=qr-make]"); a.click("[data-act=qr-make]")
    assert a.S()["settings"]["alarm"]["qr"] == al["qr"]


def test_verify_scan_does_not_change_the_code(app):
    a = app(android=True)
    a.ob_to("code")
    a.click("[data-act=qr-make]")
    qr = a.S()["settings"]["alarm"]["qr"]
    a.click("[data-act=scan][data-v=verify]")
    a.js("window.onNativeScan('5449000000996')")
    assert "ده مش الكود المتسجل" in a.toast() and a.S()["settings"]["alarm"]["code"] == qr
    a.click("[data-act=scan][data-v=verify]")
    a.js(f"window.onNativeScan({json.dumps(qr)})")
    assert "الكود بيتقري" in a.toast()


def test_bathroom_barcode_replaces_the_qr(app):
    a = app(android=True)
    a.ob_to("code")
    a.click("[data-act=qr-make]")
    a.click("[data-act=scan] >> nth=0")
    a.js("window.onNativeScan('6221024240102')")
    assert a.S()["settings"]["alarm"]["code"] == "6221024240102"
    assert "الباركود متسجل" in a.page.text_content(".obbody") and not a.page.is_visible(".qrbox")


def test_fajr_card_asks_for_the_code(app):
    a = app(android=True)
    a.onboard()
    assert a.S()["settings"]["alarm"]["enabled"] is True
    a.click("[data-act=go-code]")
    assert a.page.is_visible("#sec-code")


def test_qr_image_is_a_png(app):
    a = app(android=True)
    url = a.js("window.__yawmi.qrImage('YAWMI-TEST1234')")
    assert url.startswith("data:image/png;base64,") and len(url) > 20000


# ---------- photo method and update messages ----------

def test_sink_photo_option(app):
    a = app(android=True)
    a.ob_to("code")
    a.click("[data-act=photo-setup]")
    assert "photoSetup" in a.js("window.__calls")
    a.js("window.onNativeChange({kind:'photo', labels:['Sink','Tap','Tile'], at:1})")
    al = a.S()["settings"]["alarm"]
    assert al["method"] == "photo" and al["photo"]["labels"] == ["Sink", "Tap", "Tile"]
    assert "صورة الحوض متسجلة" in a.page.text_content(".obbody")
    # scanning a code switches back to the code method
    a.click("[data-act=scan] >> nth=0")
    a.js("window.onNativeScan('6221024240102')")
    assert a.S()["settings"]["alarm"]["method"] == "code"


def test_update_message_shows_once(app):
    a = app(android=True)
    a.onboard()
    # checked here directly: reloading right after a save can read stale fake-native storage
    a.js("localStorage.removeItem('updChecked'); localStorage.removeItem('updShown'); window.__yawmi.checkUpdate(false)")
    a.page.wait_for_selector(".news", timeout=5000)
    assert "حاجة جديدة" in a.page.text_content(".sheet") and "9.9" in a.page.text_content(".sheet")
    a.click(".sheet [data-act=update]")
    assert not a.page.is_visible(".sheet")
    assert a.page.is_visible("[data-act=upd-open]")  # the banner stays until they update
    a.js("localStorage.removeItem('updChecked'); window.__yawmi.checkUpdate(false)")
    a.page.wait_for_timeout(300)
    assert not a.page.is_visible(".sheet")


def test_whats_new_after_updating(app):
    a = app()
    a.onboard()
    assert not a.page.is_visible(".sheet")  # a fresh install doesn't get it
    a.js("localStorage.setItem('seenVer', '9')")
    a.reload()
    assert a.page.is_visible(".news")
    a.click(".sheet [data-act=sheet-close]")
    a.reload()
    assert not a.page.is_visible(".sheet")


def test_version_matches_the_android_build():
    import re
    page = (ROOT / "android/app/src/main/assets/index.html").read_text(encoding="utf-8")
    gradle = (ROOT / "android/app/build.gradle.kts").read_text(encoding="utf-8")
    code = re.search(r"versionCode = (\d+)", gradle).group(1)
    name = re.search(r'versionName = "([^"]+)"', gradle).group(1)
    m = re.search(r'^const APP_VERSION = (\d+), APP_VERSION_NAME = "([^"]+)";$', page, re.M)
    assert m and m.group(1) == code and m.group(2) == name, "update APP_VERSION in index.html"
    notes = json.loads(re.search(r"^const WHATS_NEW = (\{.*\});$", page, re.M).group(1))
    assert notes.get(code), "add the new version's notes to WHATS_NEW"


# ---------- personal onboarding, prayer words, task types, briefs ----------

def test_onboarding_uses_your_own_words(app):
    a = app()
    p = a.page
    a.detailed("سارة")
    a.click("[data-act=ob-next]"); a.click("[data-act=ob-next]")
    assert a.page.is_visible(".ob.dark")  # the night sky at the start
    a.ob_to("life")
    a.click("[data-act=ob-area][data-v=study]")
    a.click("[data-act=ob-area][data-v=other]")
    a.click("[data-act=ob-area][data-v=project]")  # left empty: gets the suggestion
    a.click("[data-act=ob-next]")
    assert a.ob_step() == "area:study"  # one screen per picked area, in the list's order
    p.fill("#ob-t-study", "ساعة أحياء\nحل مسائل كيميا")
    a.click("[data-act=ob-day][data-k=study][data-v='4']")  # drop Thursday
    a.click("[data-act=ob-next]")
    assert a.ob_step() == "area:project"
    a.click("[data-act=ob-next]")
    p.fill("[data-input=ob-other-name]", "الجيم")
    p.fill("#ob-t-other", "سكوات، بنش")
    a.ob_to("goals")
    p.fill("#ob-extra", "أقرا ١٠ صفحات")
    a.click("[data-act=ob-next]")
    assert a.ob_step() == "review" and a.page.is_visible(".ob.light")  # sunrise at the end
    a.click("[data-act=ob-finish][data-v=add]")
    groups = {g["title"]: g for g in a.S()["groups"]}
    assert [i["label"] for i in groups["المذاكرة"]["items"]] == ["ساعة أحياء", "حل مسائل كيميا"]
    assert groups["المذاكرة"]["sched"] == {"type": "days", "days": [0, 1, 2, 3]}
    assert [i["label"] for i in groups["الجيم"]["items"]] == ["سكوات", "بنش"]
    assert groups["مشروعي"]["items"] == [] and groups["مشروعي"]["ask"] == "project"  # left blank: asked later, nothing invented
    assert "أقرا ١٠ صفحات" in [i["label"] for i in groups["عاداتي"]["items"]]


def test_text_survives_rerender_in_onboarding(app):
    a = app()
    a.ob_to("life")
    a.click("[data-act=ob-area][data-v=work]"); a.click("[data-act=ob-next]")
    a.page.fill("#ob-t-work", "مكالمات العملاء")
    a.click("[data-act=ob-day][data-k=work][data-v='5']")  # re-renders the step
    assert a.page.input_value("#ob-t-work") == "مكالمات العملاء"
    a.click("[data-act=ob-back]"); a.click("[data-act=ob-next]")  # and leaving the screen
    assert a.page.input_value("#ob-t-work") == "مكالمات العملاء"


def test_single_choice_screens_move_on_by_themselves(app):
    a = app()
    a.ob_to("fajr")
    a.pick("[data-act=ob-fajr][data-v=often]")
    assert a.ob_step() == "sleep"
    a.pick("[data-act=ob-sleep][data-v='8']")
    assert a.ob_step() == "bedtime" and "مش لوحدك" in a.page.text_content(".obbody")
    # going back cancels a pending move
    a.click("[data-act=ob-back]"); a.click("[data-act=ob-sleep][data-v='6']"); a.click("[data-act=ob-back]")
    a.page.wait_for_timeout(450)
    assert a.ob_step() == "fajr"


def test_prayer_shows_a_verse_or_hadith(app):
    a = app()
    a.onboard()
    a.click("[data-act=toggle][data-id=dhuhr]")
    assert a.page.is_visible("#praise")
    words = a.js("window.__yawmi.WORDS.words.map(w => w.t)")
    assert a.page.text_content("#praise p") in words and a.page.text_content("#praise small")
    a.click("#praise")
    assert not a.page.is_visible("#praise")
    a.js("(() => { window.__yawmi.S.settings.prayerWords = false })()")
    a.click("[data-act=toggle][data-id=asr]")
    assert not a.page.is_visible("#praise")


def test_no_verse_for_ordinary_items(app):
    a = app()
    a.onboard()
    other = a.js("window.__yawmi.S.groups.find(g => g.kind !== 'prayers').items[0].id")
    a.click(f"[data-act=toggle][data-id='{other}']")
    assert not a.page.is_visible("#praise")


def test_fajr_words_fit_fajr():
    page = (ROOT / "android/app/src/main/assets/index.html").read_text(encoding="utf-8")
    import re
    w = json.loads(re.search(r"^const WORDS = (\{.*\});$", page, re.M).group(1))
    assert len(w["words"]) >= 10 and all(x["t"] and x["s"] for x in w["words"])
    assert any("fajr" in x.get("p", []) for x in w["words"])


def test_task_type_is_guessed_and_editable(app):
    a = app()
    a.onboard()
    for text, kind in [("ميتنج مع الفريق", "meeting"), ("مشوار البنك", "errand"), ("كلم أحمد", "call"),
                       ("مذاكرة فصل ٣", "study"), ("تقرير الشهر", "work"), ("اشتري هدية", "errand"), ("أرتب الأوضة", "task")]:
        a.page.fill("#newtask", text)
        a.page.press("#newtask", "Enter")
        t = next(t for t in a.S()["tasks"].values() if t["text"] == text)
        assert t["kind"] == kind, text
    a.click("[data-act=task-open] >> nth=0")
    a.click("[data-act=task-kind][data-v=call]")
    assert any(t["kind"] == "call" and t["text"] != "كلم أحمد" for t in a.S()["tasks"].values())


def test_brief_settings(app):
    a = app(android=True)
    a.onboard()
    a.click("header [data-act=settings]")
    assert a.page.is_visible("#sec-brief")
    a.click("[data-act=brief-enabled]")
    assert a.S()["settings"]["brief"]["enabled"] is False
    a.click("[data-act=updates-notify]")
    assert a.S()["settings"]["updatesNotify"] is False
    assert a.S()["settings"]["nudges"] is True
    a.click("[data-act=nudges]")
    assert a.S()["settings"]["nudges"] is False


def test_fajr_strip_shows_14_days(app):
    a = app()
    a.onboard()
    a.page.wait_for_timeout(700)  # let the debounced save land
    a.js("""(() => { const o = JSON.parse(localStorage.getItem('yawmi'));
      const pad = n => String(n).padStart(2, '0');
      for(let i = 1; i <= 3; i++){ const x = new Date(); x.setHours(12,0,0,0); x.setDate(x.getDate()-i);
        const k = x.getFullYear()+'-'+pad(x.getMonth()+1)+'-'+pad(x.getDate());
        o.days[k] = {date:k, checks:{fajr:true}} }
      localStorage.setItem('yawmi', JSON.stringify(o)) })()""")
    a.reload()
    assert a.page.is_visible(".fajr")
    if a.page.is_visible(".fajr.line"):                      # by day the card is one line until it's tapped
        a.click("[data-act=fajr-more]")
    assert a.page.locator(".fdots span").count() == 14
    assert a.page.locator(".fdots span.ok").count() >= 3
    assert "من ١٤" in a.page.inner_text(".fstrip .cap")


def test_play_build_leaves_updates_to_play(app):
    a = app(android=True, preset={"selfUpdate": "0"})
    a.onboard()
    a.js("localStorage.removeItem('updChecked'); localStorage.removeItem('updShown'); window.__yawmi.checkUpdate(true)")
    a.page.wait_for_timeout(400)
    assert not any("version.json" in r for r in a.requests)
    assert not a.page.is_visible("[data-act=upd-open]")
    a.click("header [data-act=settings]")
    assert not a.page.is_visible("[data-act=check-update]")
    a.click("[data-act=update]")
    assert "open:https://play.google.com/store/apps/details?id=com.yawmiapp" in a.js("window.__calls")


def test_fajr_look_is_default_and_migrates_once(app):
    a = app()
    assert a.js("window.__yawmi.normalize({}).settings.theme.mode") == "dark"
    assert a.js("window.__yawmi.normalize({settings:{theme:{mode:'system'}}}).settings.theme.mode") == "dark"
    assert a.js("window.__yawmi.normalize({settings:{theme:{mode:'light'}}}).settings.theme.mode") == "light"
    # once moved, choosing "system" again sticks
    assert a.js("window.__yawmi.normalize({settings:{fajrLook:true, theme:{mode:'system'}}}).settings.theme.mode") == "system"
    a.onboard()
    assert a.js("document.documentElement.dataset.theme") == "dark"


def test_item_can_ring_like_an_alarm(app):
    a = app(android=True)
    a.onboard()
    a.click("header [data-act=edit]")
    iid = a.js("""(() => { const g = window.__yawmi.S.groups.find(g => g.kind !== 'prayers'); return g.items[0].id })()""")
    a.click(f"[data-act=sheet-item][data-i='{iid}']")
    assert not a.page.is_visible(".sheet [data-act=item-ring]"), "no ring choice before a time is set"
    a.page.fill(f".sheet [data-input=item-time][data-i='{iid}']", "17:00")
    a.page.dispatch_event(f".sheet [data-input=item-time][data-i='{iid}']", "change")
    a.click(".sheet [data-act=item-ring][data-v=ring]")
    it = next(i for g in a.S()["groups"] for i in g["items"] if i["id"] == iid)
    assert it["time"] == "17:00" and it["ring"] is True
    a.click(".sheet [data-act=item-ring][data-v='']")
    it = next(i for g in a.S()["groups"] for i in g["items"] if i["id"] == iid)
    assert "ring" not in it
    a.click(".sheet [data-act=item-ring][data-v=ring]")
    a.click(".sheet [data-act=item-time-clear]")
    it = next(i for g in a.S()["groups"] for i in g["items"] if i["id"] == iid)
    assert it["time"] is None and "ring" not in it
    a.no_overflow()


def test_ring_without_time_is_dropped_on_load(app):
    a = app()
    a.onboard()
    a.js("""(() => { const S = window.__yawmi.S; const it = S.groups.find(g => g.kind !== 'prayers').items[0]; it.ring = true; it.time = null; localStorage.setItem('yawmi', JSON.stringify(S)) })()""")
    a.reload()
    assert not any(i.get("ring") for g in a.S()["groups"] for i in g["items"])


# ---------- short first run, adhkar, next steps ----------

def test_short_first_run_on_the_web(app):
    a = app()
    assert a.ob_step() == "start"
    a.page.fill("#ob-name", "سارة"); a.click("[data-act=ob-next]")
    assert a.ob_step() == "pick" and a.page.get_attribute(".obbar", "aria-valuemax") == "2"
    a.no_overflow()
    a.click("[data-act=ob-pick][data-v=water]"); a.click("[data-act=ob-pick][data-v=work]")
    a.click("[data-act=ob-pick][data-v=quran]")  # on by default: this turns it off
    a.click("[data-act=ob-next]")
    assert a.ob_step() == "ready" and "سارة" in a.page.text_content("h1")
    a.click("[data-act=ob-finish]")
    s = a.S()
    labels = [i["label"] for g in s["groups"] for i in g["items"]]
    assert s["onboarded"] and s["settings"]["name"] == "سارة"
    assert labels == ["الفجر", "الظهر", "العصر", "المغرب", "العشاء", "شرب مية كفاية"]                # nothing is invented for work: the app asks
    assert next(g for g in s["groups"] if g["title"] == "الشغل")["ask"] == "work"
    assert not any("/fajr/" in p for p in map(__import__("urllib.parse").parse.unquote, a.pings))  # no personal answer is sent


def test_short_first_run_alarm_later_or_now(app):
    a = app(android=True)
    a.start()
    assert a.S()["settings"]["alarm"]["enabled"] is False
    assert a.page.is_visible("[data-act=fajr-alarm-on]")  # still one tap away on the Fajr card
    b = app(android=True)
    assert "للفجر بمنبه" in b.page.text_content(".lead")
    b.click("[data-act=ob-next]")
    assert b.ob_step() == "alarm" and b.page.is_visible(".obdawn b")  # Fajr comes before everything else
    b.no_overflow()
    b.pick("[data-act=ob-alarm][data-v='1']")
    for step in ("code", "pick", "ready"):                            # nothing to test without a code
        assert b.ob_step() == step
        if step != "ready":
            b.click("[data-act=ob-next]")
    assert "لسه مش شغال" in b.page.text_content(".obfajr")
    b.click("[data-act=ob-back]")
    b.click("[data-act=ob-back]")
    b.js("window.onNativeScan('6221024240102')")
    for step in ("test", "pick", "ready"):
        assert b.ob_step() == step
        if step != "ready":
            b.click("[data-act=ob-next]")
    assert "والمنبه هيصحّيك" in b.page.text_content(".obfajr")
    for _ in range(4):
        b.click("[data-act=ob-back]")
    b.pick("[data-act=ob-alarm][data-v='0']")  # changed their mind
    b.click("[data-act=ob-next]"); assert b.ob_step() == "ready"
    b.click("[data-act=ob-finish]")
    assert b.S()["settings"]["alarm"]["enabled"] is False


AT = "(hm => { const R = Date, [h, m] = hm.split(':'), off = new R(2026, 11, 28, +h, +m).getTime() - R.now(); window.Date = class extends R { constructor(...x){ x.length ? super(...x) : super(R.now() + off) } static now(){ return R.now() + off } } })('%s')"


def at(app, hm, **kw):
    a = app(**kw)
    a.ctx.add_init_script(AT % hm)
    a.reload()
    return a


def test_adhkar_reader_counts_and_ticks(app):
    a = at(app, "07:30")
    a.start(picks=("adhkar",))
    assert "أذكار الصباح" in a.page.text_content(".nowcard")
    a.click("[data-act=adk-open]")
    n = a.js("window.__yawmi.ADHKAR.am.length")
    a.click("[data-act=adk-tap]")                      # once is enough for the first
    for _ in range(2):
        a.click("[data-act=adk-tap]")
    assert a.page.text_content(".adktap b") == "٢"      # second one: 2 of 3
    a.page.keyboard.press("Escape"); a.click("[data-act=adk-open]")
    assert a.page.text_content(".adktap b") == "٢"      # closing by mistake keeps the place
    a.no_overflow()
    for _ in range(n):
        if a.page.is_visible("[data-act=adk-skip]"):
            a.click("[data-act=adk-skip]")
    a.click("[data-act=adk-tap]")                      # a hundred times is one tap, not a hundred
    s = a.S()
    am = next(i for g in s["groups"] for i in g["items"] if i.get("adhkar") == "am")
    assert s["days"]["2026-12-28"]["checks"] == {am["id"]: True}
    assert not a.page.is_visible(".sheet") and not a.page.is_visible("[data-act=adk-open]")


def test_adhkar_follow_the_time_of_day(app):
    for hm, name in (("05:40", "الصباح"), ("13:00", "الصباح"), ("16:00", "المساء"), ("01:30", "المساء")):
        a = at(app, hm)
        a.start(picks=("adhkar",))
        assert name in a.page.text_content(".nowcard"), hm
    a.click("[data-act=adk-open]"); a.click("[data-act=adk-done]")
    assert list(a.S()["days"]) == ["2026-12-27"]        # 1:30 AM still counts for the day before


def test_adhkar_have_sources_and_counts(app):
    a = app()
    ad = a.js("window.__yawmi.ADHKAR")
    for w in ("am", "pm"):
        assert 6 <= len(ad[w]) <= 8 and all(x["t"] and x["s"] and x["n"] >= 1 for x in ad[w])
    import re
    plain = {w: " | ".join(re.sub("[\u064b-\u0652]", "", x["t"]) for x in ad[w]) for w in ad}
    assert "بك أصبحنا" in plain["am"] and "وإليك النشور" in plain["am"] and "وإليك المصير" in plain["pm"]


def test_old_adhkar_items_are_recognised(app):
    a = app()
    r = a.js("""(() => { const N = window.__yawmi.normalize; const o = N({v:5, onboarded:true, groups:[{id:"g", items:[
        {id:"a", label:"أذكار الصباح"}, {id:"b", label:"اذكار المساء "}, {id:"c", label:"أذكار النوم"}, {id:"d", label:"صباحي", adhkar:"am"}, {id:"e", label:"x", adhkar:"<img>"}]}], meta:{steps:"bad"}});
        return {k:o.groups[0].items.map(i => i.adhkar || null), s:o.settings.adhkar, m:o.meta.steps === undefined} })()""")
    assert r == {"k": ["am", "pm", None, "am", None], "s": {"am": True, "pm": True}, "m": True}


def test_notification_opens_the_reader_once(app):
    a = app(android=True)
    a.start(picks=("adhkar",))
    a.js("(() => { sessionStorage.setItem('startAt', 'pm'); window.onNativeResume() })()")
    assert "أذكار المساء" in a.page.text_content(".sheet h2")
    a.page.keyboard.press("Escape")
    a.js("window.onNativeResume()")
    assert not a.page.is_visible(".sheet")
    a.js("(() => { sessionStorage.setItem('startAt', 'javascript:1'); window.onNativeResume() })()")
    assert not a.page.is_visible(".sheet")


def test_adhkar_reminder_switches(app):
    a = app(android=True)
    a.start(picks=("adhkar",))
    a.click("header [data-act=settings]")
    a.click("[data-act=adk-am]")
    assert a.S()["settings"]["adhkar"] == {"am": False, "pm": True}


def test_one_next_step_a_day(app):
    a = app()
    a.start(picks=("train", "work"))
    assert "القاهرة" in a.page.text_content(".step")
    a.click("[data-act=step-ok]")
    assert not a.page.is_visible(".step")               # the next one waits for tomorrow
    a.js("(() => { const m = window.__yawmi.S.meta.steps; m.city = '2026-01-01' })()")
    a.click("header [data-act=edit]"); a.click("[data-act=back]")
    a.click("[data-act=step-train][data-v='5']")
    it = next(i for g in a.S()["groups"] for i in g["items"] if i["label"] == "تمرين")
    assert it["sched"] == {"type": "weekly", "times": 5}
    b = app()
    b.onboard()                                          # people already using the app never see it
    assert not b.page.is_visible(".step")


def test_cup_is_a_cup_and_creatine_a_capsule(app):
    a = app()
    a.onboard()
    a.js("(() => { window.__yawmi.S.groups[1].items.push({id:'juice', label:'عصير', icon:'🥤', sched:null}) })()")
    a.click("header [data-act=edit]"); a.click("[data-act=back]")
    svg = lambda name: a.page.locator(".tile", has_text=name).first.locator(".emo").inner_html()
    assert "M5 11h14v-3" in svg("عصير") and "M5 11h14v-3" not in svg("كرياتين")
    assert next(i for g in a.S()["groups"] for i in g["items"] if i["label"] == "كرياتين")["icon"] == "🥤"


# ---------- home: Fajr in one line by day, now, tasks, then the sections ----------

def test_fajr_card_is_large_only_when_it_matters(app):
    for hm, line in (("04:00", False), ("06:00", False), ("13:00", True), ("20:00", False)):
        a = at(app, hm); a.start()
        assert a.page.is_visible(".fajr.line") is line, hm
    a = at(app, "10:30"); a.start()
    assert not a.page.is_visible(".fajr.line")               # not prayed yet, and Dhuhr hasn't come
    a.click(".fajr [data-act=fajr-open]"); a.click("[data-act=fajr-set][data-v=ontime]")
    a.page.keyboard.press("Escape")
    assert "صليت الفجر في وقته" in a.page.text_content(".fajr.line")
    a.click("[data-act=fajr-more]"); assert a.page.is_visible(".fdots")
    a.click("[data-act=fajr-more]"); assert a.page.is_visible(".fajr.line")


def test_now_fits_the_time_and_keeps_its_place(app):
    names = lambda a: [x.strip() for x in a.page.eval_on_selector_all(".nrow .t", "e => e.map(x => x.firstChild.textContent)")]
    a = at(app, "10:30"); a.onboard()
    morning = names(a)
    assert len(morning) == 3 and morning[0] == "أذكار الصباح"
    assert not any("بالليل" in x or "نوم" in x or x in ("الظهر", "الفجر") for x in morning)
    a.click(".nrow:nth-of-type(3) .ntick")
    assert names(a) == morning                               # a ticked row stays: nothing jumps under the finger
    assert a.page.locator(".nrow.on").count() == 1
    for i in range(3):
        if a.page.locator(".nrow .ntick").nth(i).get_attribute("aria-pressed") == "false":
            a.page.locator(".nrow .ntick").nth(i).click()
    a.click("[data-act=now-more]")
    assert not set(names(a)) & set(morning)
    b = at(app, "12:30"); b.onboard()
    assert names(b)[0] == "الظهر"


def test_now_always_ticks_today(app):
    a = at(app, "10:30"); a.onboard()
    a.click("[data-act=prev]")
    a.page.locator(".nrow .ntick").first.click()
    assert list(k for k, d in a.S()["days"].items() if d.get("checks")) == ["2026-12-28"]


def test_home_shows_something_to_tick_and_tasks_early(app):
    a = at(app, "13:00", android=True); a.onboard()
    top = lambda q: a.page.locator(q).first.bounding_box()["y"]
    assert top(".nrow") < 400 and top("#addform") < 740
    assert a.page.get_by_text("سجّل الكود").count() <= 1      # said once, not in a banner too
    a.no_overflow()


def test_preview_build_is_not_counted(app):
    a = app(android=True, key="")
    assert a.js("window.__yawmi && true")
    a.js("(() => { const s = window.Android.status; window.Android.status = () => JSON.stringify(Object.assign(JSON.parse(s()), {version:'5.2.1-preview'})) })()")
    a.js("window.onNativeResume()")
    before = len(a.pings)
    a.start()
    assert a.S()["onboarded"] and len(a.pings) == before


def test_a_picked_section_asks_instead_of_inventing(app):
    a = app()
    a.start(picks=("work", "study", "home"))
    assert not a.page.is_visible(".askcard")                 # the city question comes first, one at a time
    assert a.page.locator(".readrow.ask").count() == 3
    a.click("[data-act=step-ok]")
    assert "شغلك" in a.page.text_content(".askcard") and a.page.locator(".readrow.ask").count() == 2
    a.click("[data-act=ask-idea][data-v='0']")
    a.page.fill("#ask-new", "<b>تقرير</b> المبيعات"); a.page.press("#ask-new", "Enter")
    work = lambda: next(g for g in a.S()["groups"] if g["title"] == "الشغل")
    assert [i["label"] for i in work()["items"]] == ["أرد على الإيميلات", "<b>تقرير</b> المبيعات"]
    assert a.page.locator(".asked b").count() == 0
    a.no_overflow()
    a.click("[data-act=ask-done]")
    assert "ask" not in work()
    assert a.page.locator(".tile", has_text="أرد على الإيميلات").count() == 1
    a.click(".askcard [data-act=ask-done]")                  # study: "I don't need this section"
    assert not any(g["title"] == "المذاكرة" for g in a.S()["groups"])


def test_half_filled_section_becomes_a_normal_one(app):
    a = app()
    a.start(picks=("work",))
    a.click("[data-act=ask-open]"); a.click("[data-act=ask-idea][data-v='1']")
    a.page.wait_for_timeout(700); a.reload()
    assert a.page.locator(".tile", has_text="أرتّب شغل بكرة").count() == 1 and not a.page.is_visible(".askcard")


def test_bad_ask_values_are_dropped(app):
    a = app()
    r = a.js("window.__yawmi.normalize({v:5, onboarded:true, groups:['work','other','constructor','<x>',5].map((k, n) => ({id:'g'+n, title:'x', items:[], ask:k}))}).groups.map(g => g.ask || null)")
    assert r == ["work", None, None, None, None]


def test_empty_tasks_ask_about_today(app):
    a = app()
    a.start()
    assert "أهم حاجة" in a.page.locator("section:has(#addform) h2").inner_text()
    a.page.fill("#newtask", "أخلص التقرير"); a.page.press("#newtask", "Enter")
    assert "تاسكات" in a.page.locator("section:has(#addform) h2").inner_text()


def test_adhkar_reminders_only_for_who_picks_them(app):
    a = app(android=True)
    a.click("[data-act=ob-next]"); a.pick("[data-act=ob-alarm][data-v='0']")
    on = lambda x: "on" in a.page.get_attribute(f"[data-act=ob-pick][data-v={x}]", "class").split()
    assert on("prayers") and on("quran") and not on("adhkar")
    a.click("[data-act=ob-next]")
    assert "أذكار" not in a.page.text_content(".remlist")     # it doesn't promise what won't come
    a.click("[data-act=ob-finish]")
    assert not any(i.get("adhkar") for g in a.S()["groups"] for i in g["items"])
    b = app(android=True)
    b.start(picks=("adhkar",))
    assert sorted(i["adhkar"] for g in b.S()["groups"] for i in g["items"] if i.get("adhkar")) == ["am", "pm"]
    assert b.S()["settings"]["adhkar"] == {"am": True, "pm": True}


def test_a_tap_anywhere_counts_in_the_reader(app):
    a = at(app, "07:30")
    a.start(picks=("adhkar",))
    a.click("[data-act=adk-open]")
    a.click(".adkbody")                                      # the first one is said once: on to the next
    box = a.page.locator(".adkbody").bounding_box()
    a.page.mouse.click(box["x"] + 8, box["y"] + box["height"] - 8)   # an empty corner counts too
    assert a.page.text_content(".adktap b") == "١"
    a.click(".adkbody .dk")
    assert a.page.text_content(".adktap b") == "٢"
    a.page.mouse.move(box["x"] + 60, box["y"] + 60); a.page.mouse.wheel(0, 300); a.page.wait_for_timeout(200)
    assert a.page.text_content(".adktap b") == "٢"           # scrolling is not a tap
    a.js("getSelection().selectAllChildren(document.querySelector('.adkbody .dk'))")
    a.js("document.querySelector('.adkbody .dk').click()")
    assert a.page.text_content(".adktap b") == "٢"           # neither is selecting the text
    a.click("[data-act=adk-tap].adktap")
    assert a.page.is_visible(".adktap")                       # the button still works


def test_optional_areas_come_after_the_first_done_thing(app):
    a = app()
    a.start()
    assert "القاهرة" in a.page.text_content(".step") and not a.page.is_visible(".more")
    a.click(".tile[data-act=toggle] >> nth=0")
    assert not a.page.is_visible(".more")                     # the city comes first
    a.click(".tile[data-act=toggle] >> nth=0")
    a.click("[data-act=step-ok]")
    assert not a.page.is_visible(".more")                     # nothing is done yet
    tile = a.page.locator(".tile[data-act=toggle]").first
    tile.scroll_into_view_if_needed(); y = tile.bounding_box()["y"]
    tile.click()
    assert a.page.is_visible(".more") and a.page.locator(".more .chip").count() == 5
    assert abs(tile.bounding_box()["y"] - y) < 3              # what was tapped stays under the finger
    a.no_overflow()
    a.click("[data-act=more-add][data-v=read]")
    assert any(i["label"] == "قراية" for g in a.S()["groups"] for i in g["items"])
    assert a.page.locator(".more .chip").count() == 4
    a.click("[data-act=more-add][data-v=work]")
    assert "شغلك" in a.page.text_content(".askcard") and not a.page.is_visible(".more")   # one question at a time
    a.click("[data-act=ask-idea][data-v='0']"); a.click("[data-act=ask-done]")
    assert a.page.locator(".more .chip").count() == 3
    a.click("[data-act=more-off]")
    assert not a.page.is_visible(".more")
    a.page.wait_for_timeout(700); a.reload()
    assert not a.page.is_visible(".more") and a.S()["meta"]["more"]["off"] is True


def test_optional_areas_two_days_at_most(app):
    a = app()
    a.start()
    a.click("[data-act=step-ok]")
    a.page.fill("#newtask", "أشتري عيش"); a.page.press("#newtask", "Enter")
    assert not a.page.is_visible(".more")
    a.click("[data-act=task-check]")                          # a finished task counts as well as a ticked item
    assert a.page.is_visible(".more")
    again = lambda days: (a.js("window.__yawmi.S.meta.more = {days:%s}" % json.dumps(days)), a.click("header [data-act=edit]"), a.click("[data-act=back]"))
    again(["2026-01-01"]); assert a.page.is_visible(".more")
    again(["2026-01-01", "2026-01-02"]); assert not a.page.is_visible(".more")
    b = app(); b.onboard()
    b.click(".tile[data-act=toggle] >> nth=0")
    assert not b.page.is_visible(".more")                     # people already using the app never see it


def test_fajr_label_is_honest_about_the_clock(app, browser):
    a = app(android=True)
    a.click("[data-act=ob-next]")
    assert a.page.text_content(".obdawn small") == "بتوقيت القاهرة"
    ctx = browser.new_context(timezone_id="Asia/Riyadh")
    p = ctx.new_page(); p.add_init_script("sessionStorage.setItem('country', 'EG')"); p.add_init_script(FAKE_ANDROID)
    p.route("**/*", lambda r: r.continue_() if r.request.url.startswith("file:") else r.abort())
    p.goto(PAGE)
    p.click("[data-act=ob-next]")
    assert "بساعة موبايلك" in p.text_content(".obdawn small")
    ctx.close()


# ---------- the alarm needs a code, and the phone's clock ----------

def test_alarm_without_a_code_is_not_on(app):
    a = app(android=True)
    a.start(alarm="1")                                                # wanted it, skipped the code
    assert a.S()["settings"]["alarm"]["enabled"] is True
    assert "لسه مش شغال" in a.page.text_content(".fajr") and a.page.is_visible("[data-act=go-code]")
    a.no_overflow()
    a.click("[data-act=go-code]")
    assert "لسه مش شغال" in a.page.text_content("#sec-alarm")
    a.click("[data-act=test-alarm]")
    assert "testAlarm" not in a.js("window.__calls") and "سجّل الكود الأول" in a.toast()
    a.js("window.onNativeScan('6221024240102')")
    assert "لسه مش شغال" not in a.page.text_content("#sec-alarm")
    a.click("[data-act=test-alarm]")
    assert "testAlarm" in a.js("window.__calls")
    a.click("[data-act=back]")
    assert "لسه مش شغال" not in a.page.text_content(".fajr")


def test_sink_photo_counts_as_a_code(app):
    a = app(android=True)
    a.start(alarm="1")
    a.js("window.onNativeChange({kind:'photo', labels:['Sink','Tap'], at:1})")
    assert "لسه مش شغال" not in a.page.text_content(".fajr") and not a.page.is_visible("[data-act=go-code]")


def test_updated_phone_is_told_before_the_alarm_stops(app):
    a = app(android=True, preset={"nextAlarm": "1798600000000"})      # still rings for two days
    a.start(alarm="1")
    assert "هيقف قريب" in a.page.text_content(".fajr")


@pytest.mark.parametrize("tz,off", [("Africa/Cairo", False), ("UTC", True), ("Europe/Paris", True), ("Asia/Riyadh", True)])
def test_clock_that_is_not_egypts_is_flagged(app, tz, off):
    a = app(android=True, tz=tz, preset={"country": "EG"})
    a.js(AT % "12:00")                                                # winter: Cairo is UTC+2
    a.start()
    assert a.page.is_visible(".banner.clock") is off
    a.no_overflow()
    if off:
        a.click("[data-act=clock-fix]")
        assert "dateSettings" in a.js("window.__calls") and "التلقائي" in a.toast()
        a.js("window.onNativeLocation({lat:24.71, lng:46.67})")       # in Riyadh: right only for a phone on Riyadh's time
        assert a.page.is_visible(".banner.clock") is (tz != "Asia/Riyadh")
        a.js("window.onNativeLocation({lat:31.2, lng:29.92})")        # Alexandria, by location
        assert a.page.is_visible(".banner.clock")


def test_web_never_warns_about_the_clock(app):
    a = app(tz="Asia/Riyadh")
    a.start()
    assert not a.page.is_visible(".banner.clock")


def test_the_google_play_build_tells_about_an_update(app):
    a = app(android=True, preset={"selfUpdate": "0"})
    a.onboard()
    a.page.wait_for_timeout(100)
    assert not a.page.is_visible(".sheet") and not a.page.is_visible("[data-act=upd-open]"), "Play has nothing newer"
    a.js("sessionStorage.setItem('store', '99'); window.onNativeResume()")
    a.page.wait_for_selector(".sheet [data-act=update]", timeout=3000)
    text = a.page.text_content(".sheet")
    assert "فيه تحديث جديد" in text and "Google Play" in text and "ملف التطبيق" not in text
    a.no_overflow()
    a.click(".sheet [data-act=update]")
    calls = a.js("window.__calls")
    assert "startStore" in calls and not any(c.startswith("open:") for c in calls), "Play installs it from inside the app"
    a.js("window.onNativeResume()")
    a.page.wait_for_timeout(200)
    assert not a.page.is_visible(".sheet"), "the message comes once for each version"
    assert a.page.is_visible("[data-act=upd-open]") and a.page.is_visible(".banner [data-act=update]"), "the banner stays"
    a.js("sessionStorage.setItem('store', '0'); window.onNativeResume()")
    a.page.wait_for_timeout(200)
    assert not a.page.is_visible("[data-act=upd-open]")


def test_an_update_never_interrupts_the_first_run(app):
    a = app(android=True, preset={"selfUpdate": "0", "store": "99"})
    a.page.wait_for_timeout(200)
    assert a.ob_step() is not None and not a.page.is_visible(".sheet")
