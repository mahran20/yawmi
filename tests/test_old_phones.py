"""Phones whose WebView was never updated: the page must open there too, not stay blank.

Version 22 used Object.hasOwn, which came with Chrome 93, and showed nothing on older ones. Tried by hand on the real
Chromium 80 and 92 on 31 Dec 2026 (npm's chrome-aws-lambda 2.1.1 and 10.1.0 carry them).
"""
import re

import pytest

from conftest import PAGE, ROOT

SAVES = {p.stem: p.read_text(encoding="utf-8") for p in sorted((ROOT / "tests/saves").glob("v*.json"))}
OLD = "delete Object.hasOwn; delete Array.prototype.at; delete String.prototype.at; delete String.prototype.replaceAll; delete window.structuredClone; delete Array.prototype.findLast;"


def _old(app, **preset):
    a = app(android=True, preset={"selfUpdate": "0", **preset})
    a.ctx.add_init_script(OLD)
    p = a.ctx.new_page()
    p.on("pageerror", lambda e: a.errors.append(str(e)))
    p.route("**/*", a._net)
    p.goto(PAGE)
    a.page.close()
    a.page = p
    p.wait_for_timeout(200)
    return a


@pytest.mark.parametrize("name", SAVES)
def test_opens_with_saved_data(app, name):
    a = _old(app, disk=SAVES[name])
    a.skip_tour()
    for act in ("reports", "edit", "settings"):
        a.click(f"header [data-act={act}]")
        a.click("[data-act=back] >> nth=0")
    assert a.S()["groups"] == [] or a.page.is_visible(".fajr")


def test_first_run(app):
    a = _old(app)
    a.start(name="منى", picks=("adhkar",), alarm="1")
    assert "منى" in a.page.text_content("header h1") and a.page.is_visible(".fajr")


def test_nothing_newer_slips_in():
    page = (ROOT / "android/app/src/main/assets/index.html").read_text(encoding="utf-8")
    js = page[page.rindex("<script>"):]
    newer = re.findall(r"structuredClone|\.replaceAll\(|\.findLast|\.toSorted|\.toReversed|\?\?=|\|\|=|&&=|\(\?<[=!]|Object\.groupBy|\.replaceChildren|randomUUID", js)
    assert not newer, f"older WebViews don't have {set(newer)}: add a fallback, as for Object.hasOwn"
    css = page[:page.index("</style>")]
    assert "@supports not (color:color-mix" in css
