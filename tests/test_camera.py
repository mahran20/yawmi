"""The alarm is stopped with the camera, so the app must hold its permission before Fajr, whatever way was chosen.

Found on a real phone, 31 Dec 2026: a code made in the app never opened the camera, so nothing asked for it
and the ringing alarm could only offer math."""


def _allow(a):
    a.js("sessionStorage.setItem('camera', '1')")
    a.page.evaluate("onNativeStatus()")


def test_making_a_code_asks_for_the_camera(app):
    a = app(android=True, preset={"camera": "0"})
    a.click("[data-act=ob-next]")
    a.pick("[data-act=ob-alarm][data-v='1']")
    a.click("[data-act=ob-meth][data-v=qr]")
    a.click("[data-act=qr-make]")
    assert "requestCamera" in a.page.evaluate("__calls")


def test_the_test_waits_for_the_camera(app):
    a = app(android=True, preset={"camera": "0"})
    a.click("[data-act=ob-next]")
    a.pick("[data-act=ob-alarm][data-v='1']")
    a.page.evaluate("onNativeScan('6221024240102')")
    assert a.ob_step() == "perms" and a.page.is_visible("[data-act=perm-camera]")     # before the test, not after it
    a.click(".obnav [data-act=ob-next]")
    a.click("[data-act=test-alarm]")
    assert "testAlarm" not in a.page.evaluate("__calls")
    a.page.evaluate("onNativeStatus()")                    # refused: no test that only shows math
    assert "testAlarm" not in a.page.evaluate("__calls")
    a.click("[data-act=test-alarm]")
    _allow(a)
    assert a.page.evaluate("__calls").count("testAlarm") == 1


def test_no_test_while_notifications_are_off(app):
    """31 Dec 2026, on a real phone: it rang behind the lock with nothing on the screen to stop it."""
    a = app(android=True, preset={"notif": "0"})
    a.click("[data-act=ob-next]")
    a.pick("[data-act=ob-alarm][data-v='1']")
    a.page.evaluate("onNativeScan('6221024240102')")
    a.click(".obnav [data-act=ob-next]")
    a.click("[data-act=test-alarm]")
    assert a.ob_step() == "perms" and "testAlarm" not in a.page.evaluate("__calls")
    a.js("sessionStorage.setItem('notif', '1')")
    a.page.evaluate("onNativeStatus()")
    a.click(".obnav [data-act=ob-next]")
    a.click("[data-act=test-alarm]")
    assert "testAlarm" in a.page.evaluate("__calls")


def test_home_and_settings_say_it_when_the_camera_is_taken_back(app):
    a = app(android=True)
    a.start()
    s = a.S()
    s["settings"]["alarm"].update(enabled=True, code="622", method="code")
    import json
    b = app(android=True, preset={"disk": json.dumps(s), "camera": "0", "selfUpdate": "0"})
    assert "الكاميرا مقفولة" in b.page.text_content("#app")
    b.click("[data-act=fix]")
    b.click("[data-act=perm-camera]")
    assert "requestCamera" in b.page.evaluate("__calls")
    _allow(b)
    assert not b.page.query_selector("[data-act=perm-camera]")
