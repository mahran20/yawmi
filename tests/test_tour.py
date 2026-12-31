"""After the first run: a short tour on the real screen, a guide to open any time, and a task card that shows what it can do."""
import json


def _finish(a):
    while a.ob_step() != "ready":
        a.click("[data-act=ob-alarm][data-v='0']" if a.ob_step() == "alarm" else "[data-act=ob-next]")
        a.page.wait_for_timeout(450)
    a.click("[data-act=ob-finish]")
    a.page.wait_for_timeout(300)


def _reopen(app, a):
    """The app opened again on what it saved. A plain reload can lose the fake disk in Chromium."""
    a.js("dispatchEvent(new Event('visibilitychange'))")
    a.page.wait_for_timeout(300)
    return app(android=True, preset={"disk": a.js("sessionStorage.getItem('disk')")})


def _fits(a):
    b = a.page.locator("#tour .tip").bounding_box()
    assert b["y"] >= 0 and b["y"] + b["height"] <= 740


def test_tour_runs_once_and_survives_a_redraw(app):
    a = app(android=True)
    _finish(a)
    spot, card = a.page.locator("#tour .spot"), a.page.locator(".fajr")
    a.page.wait_for_timeout(400)
    assert abs(spot.bounding_box()["y"] + 6 - card.bounding_box()["y"]) < 4   # the frame sits on the card
    seen = []
    for n in range(4):
        _fits(a)
        seen.append(a.page.text_content("#tour h2"))
        if n == 1:
            a.page.evaluate("onNativeStatus()")            # the notification permission answer redraws the page
            assert a.page.text_content("#tour h2") == seen[1]
            b = _reopen(app, a)                            # closed half way: starts again, not lost
            assert b.page.text_content("#tour h2") == seen[0]
        a.click("[data-act=tour-next]" if n < 3 else "#tour [data-act=tour-end]")
    assert len(set(seen)) == 4 and not a.page.query_selector("#tour > *")
    assert not _reopen(app, a).page.query_selector("#tour > *")
    a.click("[data-act=edit]")                             # the page underneath answers again


def test_back_ends_the_tour(app):
    a = app(android=True)
    _finish(a)
    assert a.page.evaluate("onNativeBack()") is True
    assert not a.page.query_selector("#tour > *") and a.S()["meta"]["tour"] == 1


def test_people_already_using_the_app_see_it_once(app):
    a = app(android=True)
    a.start()
    s = a.S()
    del s["meta"]["tour"]                                  # as version 22 saved it
    b = app(android=True, preset={"disk": json.dumps(s)})
    assert b.page.is_visible("#tour .tip")
    b.click("#tour [data-act=tour-end]")                   # skipped
    assert not b.page.query_selector("#tour > *")
    assert not _reopen(app, b).page.query_selector("#tour > *")


def test_no_tour_after_a_blank_start(app):
    a = app(android=True)
    a.empty()
    assert not a.page.query_selector("#tour > *")
    assert not _reopen(app, a).page.query_selector("#tour > *")


def test_every_guide_row_opens_something(app):
    a = app(android=True)
    a.start(picks=["adhkar"])
    a.click("[data-act=guide]")
    rows = a.page.eval_on_selector_all(".grow", "x => x.map(e => e.dataset.v)")
    assert rows == ["alarm", "task", "edit", "adhkar", "prev", "reports", "theme"]
    where = {"alarm": "#sec-alarm", "task": "#newtask:focus", "edit": "[data-act=grp-add]", "adhkar": ".sheet.adk",
             "prev": "[data-act=next]:not([disabled])", "reports": "[data-act=back]", "theme": "#sec-theme"}
    for r in rows:
        if not a.page.query_selector(".guide"):
            a.click("[data-act=guide]")
        a.click(f"[data-act=guide-go][data-v={r}]")
        assert a.page.is_visible(where[r]), r
        a.page.evaluate("onNativeBack()")


def test_task_card_kinds_and_ready_times(app):
    a = app(android=True)
    a.start()
    a.click("[data-act=new-kind][data-v=call]")
    assert "أكلم" in a.page.get_attribute("#newtask", "placeholder")
    a.page.fill("#newtask", "الدكتور بخصوص التحليل")
    a.click("[data-act=due-quick][data-v=tom]")
    assert a.page.input_value("#newtask") == "الدكتور بخصوص التحليل" and "هفكّرك" in a.page.text_content(".when .hint")
    a.click("#addform [type=submit]")
    t = list(a.S()["tasks"].values())[0]
    hm = a.js(f"[new Date({t['due']}).getHours(), new Date({t['due']}).getMinutes(), Math.round((new Date({t['due']}).setHours(0,0,0,0) - new Date().setHours(0,0,0,0))/864e5)]")
    assert t["kind"] == "call" and hm == [9, 0, 1] and not t["dateOnly"]
    a.page.fill("#newtask", "أذاكر الفصل الأول")            # the kind is guessed while typing; no time is kept from the last one
    assert a.page.get_attribute(".kinds .on", "data-v") == "study"
    a.click("#addform [type=submit]")
    t2 = next(x for x in a.S()["tasks"].values() if x["kind"] == "study")
    assert t2["due"] is None
    a.no_overflow()
