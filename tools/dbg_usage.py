import sys, json; sys.path.insert(0, "tests")
import conftest as C
from playwright.sync_api import sync_playwright
O = "https://appassets.androidplatform.net/assets/index.html"      # where the Android app serves the page from
html = (C.ROOT/"android/app/src/main/assets/index.html").read_text(encoding="utf-8")
class R(C.App):
    def _net(self, route):
        u = route.request.url
        if u.startswith(O): return route.fulfill(status=200, content_type="text/html; charset=utf-8", body=html)
        if "posthog" in u: return route.continue_()
        return route.abort()
C.PAGE = O
with sync_playwright() as p:
    b = p.chromium.launch()
    for i in range(3):
        a = R(b, android=True, preset={"country":"EG", "alarmLog": json.dumps([{"how":"code","at":1798715000000}])})
        a.ctx.add_init_script("window.addEventListener('load',()=>{const s=window.Android.status;window.Android.status=()=>JSON.stringify(Object.assign(JSON.parse(s()),{versionCode:'ci'}))})")
        a.page.on("response", lambda r: "posthog" in r.url and print(r.request.method, r.status, r.url))
        a.page.on("requestfailed", lambda r: "posthog" in r.url and print("FAILED", r.failure, r.url))
        a.page.reload(); a.page.wait_for_timeout(500)
        if i == 2:
            a.page.wait_for_timeout(2500)          # one who stops at the first screen
        else:
            a.start(picks=("adhkar",)); a.page.fill("#newtask","x"); a.page.press("#newtask","Enter"); a.click("header [data-act=reports]")
            a.page.wait_for_timeout(3500)
        print("left in the queue:", a.js("JSON.parse(localStorage.getItem('usage')).q.length"))
