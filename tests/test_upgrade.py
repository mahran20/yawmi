"""People who already use version 22 get this version: nothing of theirs is lost or changed, and the alarm still has its code.

tests/saves/ is what version 22 itself saved (tools/make-upgrade-saves.py). tools/upgrade-check.sh does the same on an emulator.
"""
import json
import pathlib
import sys

import pytest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))
from saves_diff import lost  # noqa: E402

SAVES = {p.stem: p.read_text(encoding="utf-8") for p in sorted((HERE / "saves").glob("v*.json"))}


@pytest.mark.parametrize("name", SAVES)
def test_nothing_is_lost(app, name):
    old = json.loads(SAVES[name])
    a = app(android=True, preset={"disk": SAVES[name], "selfUpdate": "0"})
    assert a.ob_step() is None, "nobody answers the first run again"
    assert a.page.is_visible("#tour .tip") is (name != "v22-empty")      # the new home screen is shown around, once
    a.skip_tour()
    assert lost(old, a.S()) == []
    disk = json.loads(a.js("sessionStorage.getItem('disk')"))
    assert lost(old, disk) == [] and disk["settings"]["calc"]["p"]["f"] == 19.5      # Kotlin reads the method from here
    b = app(android=True, preset={"disk": json.dumps(disk), "selfUpdate": "0"})
    assert not b.page.is_visible("#tour .tip") and b.S() == disk, "a second opening changes nothing"


@pytest.mark.parametrize("name", SAVES)
def test_every_screen_opens(app, name):
    a = app(android=True, preset={"disk": SAVES[name], "selfUpdate": "0"})
    a.skip_tour()
    for act in ("reports", "edit", "settings"):
        a.click(f"header [data-act={act}]")
        a.page.wait_for_timeout(60)
        a.no_overflow()
        a.click("[data-act=back] >> nth=0")
    a.no_overflow()
    assert lost(json.loads(SAVES[name]), a.S()) == []


def test_the_code_is_kept_and_the_card_is_quiet(app):
    for name in ("v22-busy", "v22-qr", "v22-photo"):
        a = app(android=True, preset={"disk": SAVES[name], "nextAlarm": "1798600000000"})
        assert not a.page.is_visible("[data-act=go-code]"), name


def test_no_code_is_told(app):
    a = app(android=True, preset={"disk": SAVES["v22-no-code"], "nextAlarm": "1798600000000"})
    assert "هيقف قريب" in a.page.text_content(".fajr") and a.page.is_visible("[data-act=go-code]")


def test_a_tick_after_updating_keeps_the_history(app):
    a = app(android=True, preset={"disk": SAVES["v22-busy"]})
    a.skip_tour()
    old = json.loads(SAVES["v22-busy"])
    a.page.fill("#newtask", "تاسك بعد التحديث")
    a.page.press("#newtask", "Enter")
    a.page.wait_for_timeout(700)
    disk = json.loads(a.js("sessionStorage.getItem('disk')"))
    assert lost(old, disk) == [] and len(disk["tasks"]) == len(old["tasks"]) + 1


def test_web_users_keep_theirs(app):
    a = app()
    a.page.wait_for_timeout(100)
    a.js(f"localStorage.setItem('yawmi', {json.dumps(SAVES['v22-busy'])})")
    a.reload()
    assert a.ob_step() is None and lost(json.loads(SAVES["v22-busy"]), a.S()) == []


def test_the_news_comes_first_then_the_tour(app):
    a = app(android=True, preset={"disk": SAVES["v22-busy"], "selfUpdate": "0"})
    a.js("sessionStorage.setItem('disk', %s); localStorage.setItem('seenVer', '22')" % json.dumps(SAVES["v22-busy"]))
    a.reload()
    news = a.page.text_content(".sheet .news")
    assert a.page.locator(".sheet .news li").count() == 5 and "أذكار" in news and "الإحصائيات" in news
    assert not a.page.is_visible("#tour .tip"), "one thing at a time"
    a.no_overflow()
    a.click(".sheet [data-act=sheet-close] >> nth=0")
    a.page.wait_for_timeout(200)
    assert not a.page.is_visible(".sheet .news") and a.page.is_visible("#tour .tip")
