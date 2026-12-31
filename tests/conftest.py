"""Shared test harness: the page in headless Chromium, with or without a fake Android bridge."""
import json
import pathlib
import re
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
    country: () => get("country", ""),
    openDateSettings: () => window.__calls.push("dateSettings"),
    startAt: () => { const w = get("startAt", ""); ss.removeItem("startAt"); return w },
    alarmLog: () => { const c = get("alarmLog", ""); ss.removeItem("alarmLog"); return c },
    lastCrash: () => { const c = get("crash", ""); ss.removeItem("crash"); return c },
    status: () => JSON.stringify({notifications:get("notif", "1") === "1", exact:true, fullScreen:true, battery:true, camera:get("camera", "1") === "1", nextAlarm:+get("nextAlarm", "0"), version:get("version", "test"), versionCode:7, selfUpdate:get("selfUpdate", "1") === "1"}),
    prayerTimes: () => "",
    shareImage: d => window.__calls.push("shareImage:"+d.slice(0, 22)), printImage: d => window.__calls.push("printImage:"+d.slice(0, 22)),
    scanCode: () => window.__calls.push("scan"), photoSetup: () => window.__calls.push("photoSetup"), testAlarm: () => window.__calls.push("testAlarm"),
    checkStoreUpdate: () => { window.__calls.push("checkStore"); setTimeout(() => window.onStoreUpdate(+get("store", "0")), 20) }, startStoreUpdate: () => window.__calls.push("startStore"),
    setBars(){}, share(){}, copy(){}, openUrl: u => window.__calls.push("open:"+u), requestNotifications(){}, requestCamera: () => window.__calls.push("requestCamera"), openExactAlarmSettings(){},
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

    def __init__(self, browser, android=False, scheme="light", width=360, preset=None, tz="Africa/Cairo", key="phc_test", offline=False):
        self.ctx = browser.new_context(viewport={"width": width, "height": 740}, timezone_id=tz,
                                       locale="ar-EG", color_scheme=scheme)
        self.errors, self.pings, self.requests = [], [], []
        self.key, self.batches, self.offline = key, [], offline      # [key]: the PostHog key the page has; "" is the older counter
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
            if url == PAGE:
                html = pathlib.Path(ROOT / "android/app/src/main/assets/index.html").read_text(encoding="utf-8")
                html, n = re.subn(r'key:"phc_\w+"}', f'key:"{self.key}"' + "}", html)      # never the real one from a test
                assert n == 1
                return route.fulfill(status=200, content_type="text/html; charset=utf-8", body=html)
            return route.continue_()
        self.requests.append(url)
        if "posthog" in url:
            if self.offline:
                return route.abort()
            if route.request.method == "POST":
                self.batches.append(json.loads(route.request.post_data))
            return route.fulfill(status=200, headers={"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "*"}, body='{"status":1}')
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

    def empty(self):
        """A blank page: offered on the list, after the alarm question."""
        while self.ob_step() != "pick":
            if self.ob_step() == "alarm":
                self.pick("[data-act=ob-alarm][data-v='0']")
            else:
                self.click("[data-act=ob-next]")
        self.click("[data-act=ob-empty]")

    def detailed(self, name=""):
        """The full questionnaire: opened from inside the app, after an empty start."""
        if name:
            self.page.fill("#ob-name", name)
        self.empty()
        self.click("[data-act=ob-start]")

    def start(self, name="", picks=(), alarm="0"):
        """The short first run: name, (Android) the Fajr alarm now or later, one list, ready."""
        self.page.fill("#ob-name", name)
        self.click("[data-act=ob-next]")
        if self.ob_step() == "place":  # outside Egypt
            self.click("[data-act=ob-next]")
        if self.page.is_visible("[data-act=ob-alarm]"):
            self.pick(f"[data-act=ob-alarm][data-v='{alarm}']")
        for x in picks:
            self.click(f"[data-act=ob-pick][data-v={x}]")
        while self.ob_step() != "ready":  # the list, then the alarm's code, test and permissions
            self.click("[data-act=ob-next]")
        self.click("[data-act=ob-finish]")
        self.page.wait_for_timeout(100)
        self.skip_tour()

    def skip_tour(self):
        if self.page.is_visible("#tour [data-act=tour-next], #tour [data-act=tour-end]"):
            self.js("document.querySelector('#tour [data-act=tour-end]').click()")

    def ob_to(self, step):
        """Walk the onboarding forward with the default answers until the given screen."""
        if self.ob_step() == "start" and step not in ("pick", "place", "alarm:first", "ready"):
            self.detailed()
        for _ in range(30):
            if self.ob_step() == step:
                return
            if self.page.is_visible("[data-act=ob-next]"):
                self.click("[data-act=ob-next]")
            else:  # a single-choice screen: re-pick the selected answer to move on
                self.pick(".ob .on[data-act]")
        raise AssertionError(f"never reached {step}, stuck at {self.ob_step()}")

    def onboard(self, name="مهران"):
        """A full space, built with the detailed questionnaire."""
        p = self.page
        self.detailed(name)
        self.click("[data-act=ob-next]")  # welcome
        self.click("[data-act=ob-next]")  # name
        self.pick("[data-act=ob-fajr][data-v=some]")
        self.pick("[data-act=ob-sleep][data-v='7']")
        self.click("[data-act=ob-next]")  # bedtime
        if p.is_visible("[data-act=ob-alarm]"):  # the alarm steps, in the Android app only
            self.pick("[data-act=ob-alarm][data-v='1']")
            while self.ob_step() != "life":  # how it works, then the code (and the test, once there is one)
                self.click("[data-act=ob-next]")
        self.click("[data-act=ob-area][data-v=work]"); self.click("[data-act=ob-next]")
        self.click("[data-act=ob-next]")  # the work area
        self.click("[data-act=ob-next]")  # prayers
        self.click("[data-act=ob-train][data-v='4']"); self.click("[data-act=ob-next]")
        self.click("[data-act=ob-supp][data-v=creatine]"); self.click("[data-act=ob-next]")
        for g in ("water", "teeth", "read"):
            self.click(f"[data-act=ob-goal][data-v={g}]")
        self.click("[data-act=ob-next]")
        self.click("[data-act=ob-finish][data-v=add]")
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


