"""Bugs found by reading the whole code, 31 Dec 2026. Each test failed before its fix."""
import json


def _again(app, a, change=None, **kw):
    """The app opened again on what it saved, after an optional change to it."""
    s = a.S()
    if change:
        change(s)
    return app(android=True, preset={"disk": json.dumps(s), "selfUpdate": "0"}, **kw)


def test_challenge_day_across_the_summer_clock(app):
    """Egypt moves its clock on the last Friday of April: a day of 23 hours lost one day of the challenge."""
    a = app(android=True)
    a.start()
    b = _again(app, a, lambda s: s["settings"]["fajr"].update(challenge={"start": "2026-04-20"}))
    n = b.js("""(() => { const R = Date, at = new R(2026, 4, 1, 13).getTime();
      window.Date = class extends R { constructor(...x){ x.length ? super(...x) : super(at) } static now(){ return at } };
      onNativeResume(); const m = /اليوم ([٠-٩]+)/.exec(document.querySelector('#app').textContent); window.Date = R; return m && m[1] })()""")
    assert n == "١٢"


def test_moving_to_another_phone_keeps_fajr_details_counts_and_code(app):
    a = app(android=True)
    a.start()
    s = a.S()
    s["days"]["2026-12-20"] = {"date": "2026-12-20", "checks": {"fajr": True}, "fajr": {"s": "mosque", "wake": "05:01"}, "counts": {"w": 5}}
    s["settings"]["alarm"].update(enabled=True, code="6221", method="code")
    s.pop("meta")
    b = app(android=True)
    b.start()
    b.click("[data-act=settings]")
    b.page.fill("#importbox", json.dumps(s))
    b.click("[data-act=import]")
    d = b.S()["days"]["2026-12-20"]
    assert d["fajr"] == {"s": "mosque", "wake": "05:01"} and d["counts"] == {"w": 5}
    assert b.S()["settings"]["alarm"]["code"] == "6221"


def test_import_keeps_a_code_that_already_works_here(app):
    a = app(android=True)
    a.start()
    s = a.S()
    s["settings"]["alarm"].update(enabled=True, code="other", method="photo", photo={"labels": ["A", "B"], "at": 1})
    b = _again(app, a, lambda x: x["settings"]["alarm"].update(enabled=True, code="mine", method="code"))
    b.click("[data-act=settings]")
    b.page.fill("#importbox", json.dumps(s))
    b.click("[data-act=import]")
    al = b.S()["settings"]["alarm"]
    assert (al["code"], al["method"]) == ("mine", "code")


def test_a_deleted_task_can_be_brought_back(app):
    a = app(android=True)
    a.start()
    a.page.fill("#newtask", "أجدد الرخصة")
    a.click("#addform [type=submit]")
    a.click("[data-act=task-del]")
    assert not a.S()["tasks"]
    a.click("#toast button")
    assert [t["text"] for t in a.S()["tasks"].values()] == ["أجدد الرخصة"]


def test_a_time_that_has_passed_is_not_promised(app):
    a = app(android=True)
    a.start()
    a.page.fill("#newtask", "ميتنج")
    a.click("[data-act=toggle-due]")
    a.page.fill("#new-date", "2026-01-05")
    a.page.fill("#new-time", "10:00")
    a.click("#addform [type=submit]")
    assert "هفكّرك" not in a.page.text_content("#toast") and "عدّى" in a.page.text_content("#toast")


def test_replacing_everything_asks_first(app):
    a = app(android=True)
    a.start()
    before = [g["id"] for g in a.S()["groups"]]
    a.js("document.querySelector('[data-act=edit]').click()")
    a.click("[data-act=ob-start]")
    while not a.page.query_selector("[data-act=ob-finish][data-v=replace]"):
        a.js("(document.querySelector('.obnav [data-act=ob-next]') || document.querySelector('[data-act=ob-alarm][data-v=\"0\"]') || document.querySelector('.ob [data-act=ob-sleep]') || document.querySelector('.ob [data-act=ob-fajr]')).click()")
        a.page.wait_for_timeout(400)
    a.click("[data-act=ob-finish][data-v=replace]")
    assert [g["id"] for g in a.S()["groups"]] == before
    a.click("[data-act=ob-finish][data-v=replace]")
    assert [g["id"] for g in a.S()["groups"]] != before


def test_looking_at_the_qr_does_not_replace_a_working_code(app):
    a = app(android=True)
    a.start()
    b = _again(app, a, lambda s: s["settings"]["alarm"].update(enabled=True, code="6221", method="code"))
    b.click("[data-act=settings]")
    b.click("[data-act=qr-make]")
    assert b.S()["settings"]["alarm"]["code"] == "6221"
    b.click("[data-act=qr-make]")
    assert b.S()["settings"]["alarm"]["code"].startswith("YAWMI-")


def test_phone_back_button_matches_the_one_on_the_screen(app):
    a = app(android=True)
    a.click("[data-act=ob-next]")
    a.pick("[data-act=ob-alarm][data-v='1']")
    a.click("[data-act=ob-meth][data-v=barcode]")
    a.page.evaluate("onNativeBack()")
    assert a.ob_step() == "code" and a.page.locator(".meth").count() == 3


def test_done_from_a_notification_fills_the_count(app):
    a = app(android=True)
    a.start(picks=[])
    b = _again(app, a, lambda s: s["groups"].append({"id": "g1", "title": "مية", "items": [{"id": "w", "label": "مية", "target": 8}]}))
    k = b.js("Object.keys(__yawmi.S.days)[0] || new Date().toLocaleDateString('en-CA')")
    b.page.evaluate("k => onNativeChange({kind:'check', date:k, item:'w'})", k)
    assert b.js(f"__yawmi.S.days['{k}'].counts.w") == 8


def test_web_two_tabs_do_not_overwrite_each_other(app):
    a = app()
    a.start()
    a.js("""(() => { const s = JSON.parse(localStorage.getItem('yawmi')); s.tasks.t9 = {text:'من تاب تاني', done:false, createdAt:1};
      localStorage.setItem('yawmi', JSON.stringify(s)); dispatchEvent(new StorageEvent('storage', {key:'yawmi'})) })()""")
    a.page.fill("#newtask", "من هنا")
    a.click("#addform [type=submit]")
    assert {t["text"] for t in a.S()["tasks"].values()} == {"من تاب تاني", "من هنا"}
