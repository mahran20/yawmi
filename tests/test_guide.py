"""First run: choosing the Fajr alarm leads straight into a guided setup; and people can add their own things."""


def _to_code(a):
    a.click("[data-act=ob-next]")
    a.pick("[data-act=ob-alarm][data-v='1']")
    assert a.ob_step() == "code"


def test_each_method_is_explained_before_the_camera(app):
    a = app(android=True)
    _to_code(a)
    assert a.page.locator(".meth").count() == 3
    for m, call in (("barcode", "scan"), ("photo", "photoSetup")):
        a.click(f"[data-act=ob-meth][data-v={m}]")
        assert a.page.locator(".walk li").count() == 3
        assert call not in a.page.evaluate("__calls")
        a.click(".obnav .btn.wide")
        assert call in a.page.evaluate("__calls")
        a.click("[data-act=ob-back]")                      # back returns to the three methods, not out of the step
        assert a.page.locator(".meth").count() == 3
    a.click("[data-act=ob-meth][data-v=barcode]")
    a.page.evaluate("onNativeScan('6221024240102')")
    assert a.ob_step() == "test" and "الباركود اتسجل" in a.page.text_content(".donebox")
    a.click("[data-act=test-alarm]")
    assert "testAlarm" in a.page.evaluate("__calls")


def test_qr_method_shows_the_code_then_goes_on(app):
    a = app(android=True)
    _to_code(a)
    a.click("[data-act=ob-meth][data-v=qr]")
    a.click("[data-act=qr-make]")
    assert a.page.is_visible(".artbox .qrbox svg")
    a.click(".obnav [data-act=ob-next]")
    assert a.ob_step() == "test"


def test_sink_photo_moves_on_by_itself(app):
    a = app(android=True)
    _to_code(a)
    a.click("[data-act=ob-meth][data-v=photo]")
    a.page.evaluate("onNativeChange({kind:'photo', labels:['Sink','Tap'], at:1})")
    assert a.ob_step() == "test" and "صورة الحوض اتسجلت" in a.page.text_content(".donebox")


def test_own_items_with_their_own_days(app):
    a = app()
    while a.ob_step() != "pick":
        a.click("[data-act=ob-next]")
    a.click("[data-act=ob-mine-new]")
    a.click("[data-act=ob-mine-add]")
    assert a.page.is_visible(".minebox")                   # no name, not added
    a.page.fill("#mine-label", "  <b>دوا الضغط</b> ")
    a.click("[data-act=ob-mine-add]")
    a.click("[data-act=ob-mine-new]")
    a.page.fill("#mine-label", "كورس إنجليزي")
    a.click("[data-act=ob-mine-when][data-v=days]")
    assert a.page.input_value("#mine-label") == "كورس إنجليزي"
    a.click("[data-act=ob-mine-add]")
    assert a.page.is_visible(".minebox")                   # days chosen but none ticked
    a.click("[data-act=ob-mine-day][data-v='1']")
    a.click("[data-act=ob-mine-add]")
    a.click("[data-act=ob-mine-new]")
    a.page.fill("#mine-label", "رسم")
    a.click("[data-act=ob-mine-when][data-v=weekly]")
    a.click("[data-act=ob-mine-times][data-v='2']")
    a.click("[data-act=ob-mine-add]")
    assert a.page.locator(".opt.mine").count() == 3 and a.page.locator(".opt.mine b").count() == 0
    a.no_overflow()
    a.click("[data-act=ob-mine-del][data-v='0']")
    while a.page.query_selector(".ob"):
        a.click(".obnav .btn:not(.link)")
    g = next(g for g in a.S()["groups"] if g["title"] == "حاجاتي")
    assert [(i["label"], i["sched"]) for i in g["items"]] == [("كورس إنجليزي", {"type": "days", "days": [1]}), ("رسم", {"type": "weekly", "times": 2})]
    assert not a.errors


def test_the_alarm_always_comes_right_after_the_name(app):
    a = app(android=True)
    a.page.fill("#ob-name", "مهران")
    assert a.page.locator(".ob .obnav button").count() == 1     # one way forward, nothing that skips Fajr
    a.page.dblclick("[data-act=ob-next]")                       # a double tap doesn't answer the alarm question
    a.page.wait_for_timeout(500)
    assert a.ob_step() == "alarm"


def test_a_blank_page_keeps_the_chosen_alarm(app):
    a = app(android=True)
    _to_code(a)
    a.click("[data-act=ob-next]")
    a.click("[data-act=ob-empty]")
    s = a.S()
    assert s["settings"]["alarm"]["enabled"] and [i["id"] for g in s["groups"] for i in g["items"]] == ["fajr"]
    b = app(android=True)
    b.empty()
    assert b.S()["groups"] == [] and not b.S()["settings"]["alarm"]["enabled"]
