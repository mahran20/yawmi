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
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
PAGE = (ROOT / "android/app/src/main/assets/index.html").as_uri()

# Fake native bridge. The "disk" lives in sessionStorage so it survives reloads, like data.json.
FAKE_ANDROID = """
(() => {
  const ss = sessionStorage, get = (k, d) => { const v = ss.getItem(k); return v === null ? d : v };
  const snaps = () => JSON.parse(get("snaps", "{}"));
  window.__calls = [];
  window.Android = {
    load: () => get("disk", ""),
    save: json => { window.__calls.push("save"); if(get("saveOk", "1") !== "1") return false; JSON.parse(json); ss.setItem("disk", json); return true },
    snapshots: () => JSON.stringify(Object.keys(snaps()).sort().reverse()),
    restore: d => { const s = snaps()[d]; if(!s) return false; ss.setItem("disk", s); return true },
    lastCrash: () => { const c = get("crash", ""); ss.removeItem("crash"); return c },
    status: () => JSON.stringify({notifications:true, exact:true, fullScreen:true, battery:true, camera:true, version:"test", versionCode:7, selfUpdate:get("selfUpdate", "1") === "1"}),
    prayerTimes: () => "",
    shareImage: d => window.__calls.push("shareImage:"+d.slice(0, 22)), printImage: d => window.__calls.push("printImage:"+d.slice(0, 22)),
    scanCode: () => window.__calls.push("scan"), photoSetup: () => window.__calls.push("photoSetup"), testAlarm: () => window.__calls.push("testAlarm"),
    setBars(){}, share(){}, copy(){}, openUrl: u => window.__calls.push("open:"+u), requestNotifications(){}, openExactAlarmSettings(){},
    openFullScreenSettings(){}, requestBattery(){}, requestLocation(){}
  };
})();
"""


@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


class App:
    """One app session: a page plus the errors and analytics pings it produced."""

    def __init__(self, browser, android=False, scheme="light", width=360, preset=None):
        self.ctx = browser.new_context(viewport={"width": width, "height": 740}, timezone_id="Africa/Cairo",
                                       locale="ar-EG", color_scheme=scheme)
        self.errors, self.pings, self.requests = [], [], []
        if preset:
            # native-side state as it is when the app starts (set before the page loads; writing
            # sessionStorage right before a reload can race with Chromium's storage sync)
            self.ctx.add_init_script("if(!sessionStorage.getItem('seeded')){ sessionStorage.setItem('seeded','1'); "
                                     + " ".join(f"sessionStorage.setItem({json.dumps(k)}, {json.dumps(v)});" for k, v in preset.items()) + " }")
        if android:
            self.ctx.add_init_script(FAKE_ANDROID)
        self.page = self.ctx.new_page()
        self.page.on("pageerror", lambda e: self.errors.append(str(e)))
        self.page.on("console", lambda m: m.type == "error" and self.errors.append(m.text))
        self.page.route("**/*", self._net)
        self.page.goto(PAGE)
        self.page.wait_for_timeout(150)

    def _net(self, route):
        url = route.request.url
        if url.startswith("file:"):
            return route.continue_()
        self.requests.append(url)
        if "goatcounter" in url:
            self.pings.append(url)
            return route.fulfill(status=204, body="")
        if url.endswith("/version.json"):
            return route.fulfill(status=200, content_type="application/json", body=json.dumps({"versionCode": 99, "versionName": "9.9", "notes": ["حاجة جديدة"]}))
        return route.abort()

    def click(self, sel):
        self.page.click(sel)

    def S(self):
        return self.page.evaluate("JSON.parse(JSON.stringify(window.__yawmi.S))")

    def js(self, code):
        return self.page.evaluate(code)

    def reload(self):
        # let Chromium commit storage writes first; a reload right after a write can read stale data
        self.page.wait_for_timeout(300)
        self.page.reload()
        self.page.wait_for_timeout(150)

    def pick(self, sel):
        """A single-choice onboarding answer: the screen moves on by itself a moment later."""
        self.click(sel)
        self.page.wait_for_timeout(450)

    def ob_step(self):
        return self.js("document.querySelector('.ob') && document.querySelector('.ob').dataset.step")

    def ob_to(self, step):
        """Walk the onboarding forward with the default answers until the given screen."""
        for _ in range(30):
            if self.ob_step() == step:
                return
            if self.page.is_visible("[data-act=ob-next]"):
                self.click("[data-act=ob-next]")
            else:  # a single-choice screen: re-pick the selected answer to move on
                self.pick(".ob .on[data-act]")
        raise AssertionError(f"never reached {step}, stuck at {self.ob_step()}")

    def onboard(self, name="مهران"):
        p = self.page
        self.click("[data-act=ob-next]")  # welcome
        p.fill("#ob-name", name); self.click("[data-act=ob-next]")
        self.pick("[data-act=ob-fajr][data-v=some]")
        self.pick("[data-act=ob-sleep][data-v='7']")
        self.click("[data-act=ob-next]")  # bedtime
        if p.is_visible("[data-act=ob-alarm]"):  # the alarm steps, in the Android app only
            self.pick("[data-act=ob-alarm][data-v='1']")
            for _ in range(3):  # how it works, the code, the test
                self.click("[data-act=ob-next]")
        self.click("[data-act=ob-area][data-v=work]"); self.click("[data-act=ob-next]")
        self.click("[data-act=ob-next]")  # the work area
        self.click("[data-act=ob-next]")  # prayers
        self.click("[data-act=ob-train][data-v='4']"); self.click("[data-act=ob-next]")
        self.click("[data-act=ob-supp][data-v=creatine]"); self.click("[data-act=ob-next]")
        for g in ("water", "teeth", "read"):
            self.click(f"[data-act=ob-goal][data-v={g}]")
        self.click("[data-act=ob-next]")
        self.click("[data-act=ob-finish]")
        p.wait_for_timeout(100)

    def toast(self):
        return self.page.text_content("#toast")

    def no_overflow(self):
        assert self.js("document.documentElement.scrollWidth <= window.innerWidth"), "page scrolls sideways"

    def close(self):
        errors = self.errors
        self.ctx.close()
        assert not errors, errors


@pytest.fixture
def app(browser):
    apps = []

    def make(**kw):
        a = App(browser, **kw)
        apps.append(a)
        return a

    yield make
    for a in apps:
        a.close()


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
    a.click("[data-act=ob-empty]")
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
    a = app()
    a.onboard()
    a.js("setTimeout(() => { null.x }, 0)")
    a.page.wait_for_timeout(150)
    a.errors.clear()  # the error was on purpose
    hits = [p for p in a.pings if "%2Ferror%2F" in p]
    assert len(hits) == 1 and "TypeError" in hits[0]


def test_no_pings_when_stats_are_off(app):
    a = app()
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
    first = app(android=True)
    first.onboard()
    doc = first.js("sessionStorage.getItem('disk')")
    a = app(android=True, preset={"disk": doc, "crash": "NullPointerException at Store.kt:42"})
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
    assert "تمسح كود" in a.page.text_content(".lead")
    a.ob_to("how")
    assert a.page.is_visible(".how") and a.page.get_attribute(".obbar", "aria-valuemax") == "14"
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
    a.click("[data-act=ob-next]")
    p.fill("#ob-name", "سارة"); a.click("[data-act=ob-next]")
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
    a.click("[data-act=ob-finish]")
    groups = {g["title"]: g for g in a.S()["groups"]}
    assert [i["label"] for i in groups["المذاكرة"]["items"]] == ["ساعة أحياء", "حل مسائل كيميا"]
    assert groups["المذاكرة"]["sched"] == {"type": "days", "days": [0, 1, 2, 3]}
    assert [i["label"] for i in groups["الجيم"]["items"]] == ["سكوات", "بنش"]
    assert [i["label"] for i in groups["مشروعي"]["items"]] == ["ساعة على المشروع"]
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
    assert a.ob_step() == "sleep" and a.S()["onboarded"] is False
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
    assert "open:https://play.google.com/store/apps/details?id=app.yawmi" in a.js("window.__calls")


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
