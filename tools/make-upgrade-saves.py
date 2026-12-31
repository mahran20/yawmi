#!/usr/bin/env python3
"""Saves of people who already use a released version, for tests/test_upgrade.py and tools/upgrade-check.sh.

They are made by that version's own page, tapped the way its users tap it, not written by hand:
    git worktree add ../v22 v22 && python3 tools/make-upgrade-saves.py ../v22 v22
"""
import json
import pathlib
import sys

old, tag = pathlib.Path(sys.argv[1]).resolve(), sys.argv[2]
sys.path.insert(0, str(old / "tests"))
from conftest import App, sync_playwright  # noqa: E402  (the old version's own harness)

OUT = pathlib.Path(__file__).resolve().parent.parent / "tests/saves"


def item(a, label):
    return a.page.evaluate("l => window.__yawmi.S.groups.flatMap(g => g.items).find(i => i.label.includes(l)).id", label)


def busy(a):
    """Someone who uses everything: three days of history, counts, a ringing item, tasks, a challenge, own look and city."""
    p = a.page
    a.onboard("سارة")
    a.click("header [data-act=settings]")
    a.click("[data-act=scan] >> nth=0")
    a.js("window.onNativeScan('6221024240102')")
    a.click("[data-act=theme-mode][data-v=light]")
    a.click("[data-act=city][data-name='الإسكندرية']")
    a.click("[data-act=pn][data-p=dhuhr]")
    a.click("[data-act=brief-enabled]")
    a.click("[data-act=chal-start]")
    a.click("[data-act=back] >> nth=0")
    # an item that rings at five
    a.click("header [data-act=edit]")
    iid = item(a, "كرياتين")
    a.click(f"[data-act=sheet-item][data-i='{iid}']")
    p.fill(f".sheet [data-input=item-time][data-i='{iid}']", "17:00")
    p.dispatch_event(f".sheet [data-input=item-time][data-i='{iid}']", "change")
    a.click(".sheet [data-act=item-ring][data-v=ring]")
    a.click(".sheet [data-act=sheet-close] >> nth=0")
    a.click("[data-act=back] >> nth=0")
    # today and the two days before
    for back in range(3):
        a.click("[data-act=fajr-open].tile")
        a.click(f".sheet [data-act=fajr-set][data-v={('mosque', 'ontime', 'late')[back]}]")
        if p.is_visible(".praise [data-act=praise-close]"):
            a.click(".praise [data-act=praise-close]")
        for pr in ("dhuhr", "asr"):
            b = p.locator(f"[data-act=toggle][data-id={pr}]")
            if b.count() and b.first.is_visible():
                b.first.click()
                if p.is_visible(".praise [data-act=praise-close]"):
                    a.click(".praise [data-act=praise-close]")
        ids = a.js("[...document.querySelectorAll('[data-act=toggle]')].map(b => b.dataset.id)")
        for i in [x for x in ids if x not in ("fajr", "dhuhr", "asr", "maghrib", "isha")][:4]:
            p.locator(f"[data-act=toggle][data-id='{i}']").first.click()
        a.click("[data-act=prev]")
    a.js("(() => { const d = Object.keys(window.__yawmi.S.days).sort()[0]; window.onNativeChange({kind:'wake', date:d, hm:'04:41'}) })()")
    for t in ("ميتنج مع الفريق", "كلم أحمد", "اشتري هدية"):
        p.fill("#newtask", t); p.press("#newtask", "Enter")
    p.locator("[data-act=task-check]").first.click()


def no_code(a):
    """The alarm on, as version 22 left it for everyone who said yes, and no code registered."""
    a.onboard("عمر")


def photo(a):
    a.onboard("منى")
    a.click("header [data-act=settings]")
    a.click("[data-act=photo-setup] >> nth=0")
    a.js("window.onNativeChange({kind:'photo', labels:['Sink','Tap','Tile'], at:1})")


def qr(a):
    a.onboard("علي")
    a.click("header [data-act=settings]")
    a.click("[data-act=qr-make] >> nth=0")


def empty(a):
    """Started with a blank page and never set the alarm."""
    a.click("[data-act=ob-empty]")


with sync_playwright() as pw:
    b = pw.chromium.launch()
    for name, make in {"busy": busy, "no-code": no_code, "photo": photo, "qr": qr, "empty": empty}.items():
        a = App(b, android=True, preset={"selfUpdate": "0"})
        make(a)
        a.page.wait_for_timeout(900)
        s = a.S()      # on a phone the native side writes its own changes (the photo) to the same file
        (OUT / f"{tag}-{name}.json").write_text(json.dumps(s, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(name, "days", len(s["days"]), "tasks", len(s["tasks"]), "alarm", s["settings"]["alarm"])
        a.close()
    b.close()
