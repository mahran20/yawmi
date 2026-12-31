"""Security and privacy checks: hostile saved data, backups and scan results must never run code,
and nothing personal may leave the device. Uses the App harness from test_web.py."""
import json


# Each payload tries a different way to break out of the HTML: text, an attribute in either quote, a style, a URL.
PAYLOADS = [
    '"><img src=x onerror="window.__pwned=1">',
    "'><svg onload='window.__pwned=2'>",
    "</textarea><script>window.__pwned=3</script>",
    "javascript:window.__pwned=4",
    "red;background:url(javascript:window.__pwned=5)",
    "x' onmouseover='window.__pwned=6",
]
P = "".join(PAYLOADS)

POISON = """(P) => {
  const S = JSON.parse(JSON.stringify(window.__yawmi.S));
  const skip = new Set(["v"]);
  const walk = (o) => {
    if(Array.isArray(o)) return o.map(walk);
    if(o && typeof o === "object"){
      const r = {};
      for(const [k, v] of Object.entries(o)) r[k] = skip.has(k) ? v : walk(v);
      return r;
    }
    return typeof o === "string" ? P + o : o;
  };
  const bad = walk(S);
  // a few extras that onboarding does not create
  bad.tasks = Object.assign(bad.tasks || {}, {["t" + P]: {text: P, done: false, due: P, time: P, kind: P}, t2: {text: P, done: false}});
  bad.settings.name = P; bad.settings.loc = {name: P, lat: 30, lng: 31};
  bad.settings.alarm = Object.assign(bad.settings.alarm || {}, {enabled: true, code: P, qr: P, method: P});
  // the original ids too, so the hostile labels also appear on today's screen
  return JSON.stringify(Object.assign(bad, {groups: bad.groups.concat(S.groups.map(g => Object.assign({}, g, {
    id: g.id + "_x", title: P, icon: P, color: P, items: g.items.map(i => Object.assign({}, i, {id: i.id + "_x", label: P, icon: P, unit: P, target: 3}))})))}));
}"""


def pwned(a):
    """True if any payload ran or left a live element or handler in the page."""
    return a.js("""(() => !!window.__pwned
        || !!document.querySelector('#app img[src=x], #app svg[onload], #app script, #sheet img[src=x], #sheet script')
        || [...document.querySelectorAll('*')].some(el => [...el.attributes].some(at => /^on/i.test(at.name) && /__pwned/.test(at.value))))()""")


def home(a):
    """Back to today's screen, whatever a click opened."""
    a.page.keyboard.press("Escape")
    for _ in range(3):
        if a.page.locator("header [data-act=settings]").count():
            return
        back = a.page.locator("[data-act=back]")
        if not back.count():
            break
        back.first.click(timeout=800)
        a.page.wait_for_timeout(60)
    if not a.page.locator("header [data-act=settings]").count():
        raise AssertionError("could not get back to today's screen: " + a.js("document.body.innerText.slice(0, 120)"))


def tour(a):
    """Every screen and the sheets that show names, labels and task text."""
    seen = []
    for view in ("today", "settings", "edit", "reports"):
        if view != "today":
            home(a)
            a.js("window.scrollTo(0,0)")
            a.click(f"header [data-act={view}]")
            a.page.wait_for_timeout(60)
        seen.append(pwned(a))
        for sel in ("[data-act=sheet-item]", "[data-act=sheet-group]", "[data-act=hist]", "[data-act=task-open]", "[data-act=fajr-open]"):
            if a.page.locator(sel).count():
                try:
                    a.page.locator(sel).first.click(timeout=800)
                    a.page.wait_for_timeout(60)
                    seen.append(pwned(a))
                except Exception:
                    pass
                if view == "today":
                    home(a)
                else:
                    a.page.keyboard.press("Escape")
        home(a)
    a.page.mouse.move(100, 200)
    a.page.mouse.move(200, 400)
    seen.append(pwned(a))
    return seen


def test_hostile_saved_data_never_runs_code(app):
    for android in (False, True):
        a = app(android=android)
        a.onboard()
        bad = a.page.evaluate(POISON, P)
        store = "sessionStorage.setItem('disk', %s)" if android else "localStorage.setItem('yawmi', %s)"
        for _ in range(4):  # a reload right after a storage write can read stale data; write again until it lands
            a.js(store % json.dumps(bad))
            a.reload()
            if a.js("JSON.stringify(window.__yawmi.S).includes('__pwned')"):
                break
        assert a.js("JSON.stringify(window.__yawmi.S).includes('__pwned')"), "the hostile data never loaded"
        assert not any(tour(a)), "a payload in saved data ran"
        a.errors.clear()  # odd values may log a warning; running code is what matters here


def test_hostile_backup_import_never_runs_code(app):
    a = app()
    a.onboard()
    bad = a.page.evaluate(POISON, P)
    a.click("header [data-act=settings]")
    a.page.fill("#importbox", bad)
    a.click("[data-act=import]")
    a.page.wait_for_timeout(100)
    a.click("[data-act=back]")
    assert not any(tour(a)), "a payload in an imported backup ran"
    a.errors.clear()


def test_scanned_code_is_only_text(app):
    a = app(android=True)
    a.onboard()
    for p in PAYLOADS:
        a.js(f"window.onNativeScan && window.onNativeScan({json.dumps(p)})")
        a.page.wait_for_timeout(40)
    assert not pwned(a)
    a.errors.clear()


def test_only_known_hosts_are_contacted(app):
    a = app(android=True, preset={"selfUpdate": "0"})  # the Google Play build
    a.onboard()
    tour(a)
    hosts = {u.split("/")[2] for u in a.requests}
    assert hosts <= {"mahran.goatcounter.com", "us.i.posthog.com"}, hosts


def test_pings_carry_nothing_personal(app):
    a = app(android=True, key="")
    a.onboard(name="مهران السري")
    a.js("window.__yawmi.S.tasks = {t9: {text: 'دكتور الأسنان', done: false}}")
    tour(a)
    personal = ["مهران", "السري", "دكتور", "كرياتين", "creatine", "30.04", "31.23"]
    from urllib.parse import unquote
    for u in a.pings:
        assert not any(w in unquote(u) for w in personal), u
    a.errors.clear()


def test_pings_stop_when_stats_are_off(app):
    a = app(android=True, key="")
    a.onboard()
    a.click("header [data-act=settings]")
    a.click("[data-act=analytics]")  # the switch saves at once
    assert a.js("window.__yawmi.S.settings.analytics") is False
    a.page.wait_for_timeout(200)
    n = len(a.pings)
    a.click("[data-act=back]")
    tour(a)
    assert len(a.pings) == n


def test_only_system_entry_points_are_exported():
    """Other apps may only launch the app, update the widget and deliver system broadcasts."""
    import pathlib
    import xml.etree.ElementTree as ET
    ns = "{http://schemas.android.com/apk/res/android}"
    root = ET.parse(pathlib.Path(__file__).resolve().parent.parent / "android/app/src/main/AndroidManifest.xml").getroot()
    app_el = root.find("application")
    exported = {el.get(ns + "name") for el in app_el if el.get(ns + "exported") == "true"}
    assert exported == {".MainActivity", ".YawmiWidget", ".BootReceiver"}, exported
    provider = app_el.find("provider")
    assert provider.get(ns + "exported") == "false"
    assert app_el.get(ns + "usesCleartextTraffic") in (None, "false")
