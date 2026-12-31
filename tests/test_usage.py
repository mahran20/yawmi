"""Usage steps (PostHog): what is sent, that nothing of the user's is in it, and that it stops when told to."""
import json
import re

from conftest import ROOT

NAMES = {"app_open", "onboarding_step", "alarm_choice", "code_saved", "onboarding_done", "tour_end", "alarm_test", "alarm_ended",
         "first_task", "first_task_done", "first_tick", "screen_open", "challenge_start", "error", "crash"}


def _sent(a):
    a.page.wait_for_timeout(1900)
    return [e for b in a.batches for e in b["batch"]]


def _names(a):
    return [e["event"] for e in _sent(a)]


def test_the_first_day_as_steps(app):
    a = app(android=True, key="phc_test")
    a.start(name="مهران السري", picks=("adhkar",))
    a.page.fill("#newtask", "ميعاد دكتور الأسنان")
    a.page.press("#newtask", "Enter")
    a.page.locator("[data-act=task-check]").first.click()
    a.click("header [data-act=reports]")
    ev = _sent(a)
    names = [e["event"] for e in ev]
    steps = [e["properties"]["step"] for e in ev if e["event"] == "onboarding_step"]
    assert steps == ["start", "alarm", "pick", "ready"]
    for n in ("app_open", "alarm_choice", "onboarding_done", "tour_end", "first_task", "first_task_done", "screen_open"):
        assert names.count(n) == 1, n
    assert set(names) <= NAMES and not a.pings, "one service, not two"
    assert len({e["distinct_id"] for e in ev}) == 1 and len({e["uuid"] for e in ev}) == len(ev)
    assert all(e["properties"]["$process_person_profile"] is False and e["properties"]["$geoip_disable"] is True for e in ev)
    assert {b["api_key"] for b in a.batches} == {"phc_test"}


def test_nothing_of_the_users_is_in_it(app):
    a = app(android=True, key="phc_test")
    a.start(name="مهران السري", picks=("adhkar",), alarm="0")
    a.js("window.onNativeScan('6221024240102')")
    for b in range(3):
        a.page.locator("[data-act=toggle]").nth(b).click()
    a.page.fill("#newtask", "دكتور الأسنان")
    a.page.press("#newtask", "Enter")
    a.js("window.onNativeLocation({lat:31.2001, lng:29.9187})")
    body = json.dumps(_sent(a), ensure_ascii=False)
    assert not re.search("[\u0600-\u06ff]", body), "no typed text, and no Arabic at all"
    for x in ("6221024240102", "31.2", "29.9", "fajr", "dhuhr", "adhkar", "quran", "prayer"):
        assert x not in body.replace("com.yawmiapp", ""), x


def test_off_means_off_and_the_number_is_forgotten(app):
    a = app(android=True, key="phc_test")
    a.start()
    first = _sent(a)[0]["distinct_id"]
    a.click("header [data-act=settings]")
    a.click("[data-act=analytics]")
    n = len(_sent(a))
    assert a.js("localStorage.getItem('usage')") is None
    a.click("[data-act=back]")
    a.click("header [data-act=reports]")
    assert len(_sent(a)) == n and a.js("localStorage.getItem('usage')") is None
    a.click("[data-act=back]")
    a.click("header [data-act=settings]")
    a.click("[data-act=analytics]")
    a.click("[data-act=back]")
    a.click("header [data-act=reports]")
    assert _sent(a)[-1]["distinct_id"] != first


def test_europe_is_asked_first(app):
    a = app(android=True, key="phc_test", tz="Europe/Berlin", preset={"country": "DE"})
    assert "غير لو شغّلتها" in a.page.text_content(".ob")
    a.start()
    assert _sent(a) == [] and not a.pings
    a.click("header [data-act=settings]")
    a.click("[data-act=analytics]")
    a.click("[data-act=back]")
    a.click("header [data-act=edit]")
    assert "screen_open" in _names(a)


def test_waits_for_a_connection(app):
    a = app(android=True, key="phc_test", offline=True)
    a.start()
    assert _sent(a) == [] and a.js("JSON.parse(localStorage.getItem('usage')).q.length") > 4
    a.offline = False
    a.errors.clear()                      # Chromium's own note about the failed request
    a.page.evaluate("onNativeResume()")
    assert "onboarding_done" in _names(a) and a.js("JSON.parse(localStorage.getItem('usage')).q.length") == 0


def test_how_the_alarm_ended(app):
    a = app(android=True, key="phc_test", preset={"alarmLog": json.dumps([{"how": "code", "at": 1798600000000}, {"how": "timeout", "at": 1798686400000}, {"how": "<img>", "at": 1}])})
    a.start()
    e = [(x["properties"]["how"], x["timestamp"][:4]) for x in _sent(a) if x["event"] == "alarm_ended"]
    assert e == [("code", "2026"), ("timeout", "2026")]


def test_the_number_is_not_in_a_backup(app):
    a = app(android=True, key="phc_test")
    a.start()
    _sent(a)
    uid = a.js("JSON.parse(localStorage.getItem('usage')).id")
    assert uid not in json.dumps(a.S()) and uid not in a.js("sessionStorage.getItem('disk')")


def test_without_a_key_the_older_counter_is_used(app):
    a = app(android=True, key="")
    a.start()
    assert _sent(a) == [] and a.js("localStorage.getItem('usage')") is None and any("/install/" in p or "install" in p for p in a.pings)


def test_errors_and_crashes_without_details(app):
    a = app(android=True, preset={"crash": "NullPointerException at Store.kt:42"})
    a.start()
    a.js("setTimeout(() => { null.x }, 0)")
    ev = {e["event"]: e["properties"] for e in _sent(a)}
    a.errors.clear()                      # it was on purpose
    assert ev["error"]["kind"] == "TypeError" and re.match(r"\d+:\d+$", ev["error"]["where"])
    assert ev["crash"]["where"] == "NullPointerException at Store.kt:42"


def test_the_preview_build_sends_nothing(app):
    a = app(android=True, preset={"version": "5.2.1-preview"})
    a.start()
    assert _sent(a) == []


def test_every_event_name_is_in_the_list(app):
    page = (ROOT / "android/app/src/main/assets/index.html").read_text(encoding="utf-8")
    assert set(re.findall(r'\bev\("(\w+)"', page)) == NAMES


def test_hostile_values_do_not_pass(app):
    from test_security import P, POISON
    a = app(android=True)
    a.start(picks=("adhkar",))
    bad = json.loads(a.page.evaluate(POISON, P))
    b = app(android=True, preset={"disk": json.dumps(bad)})
    body = json.dumps(_sent(b), ensure_ascii=False)
    b.errors.clear()
    assert "pwned" not in body and "<" not in body and body != "[]"
