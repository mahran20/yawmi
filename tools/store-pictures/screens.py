"""Real screens of the app (version 23), with a sample person's month, for the store pictures."""
import sys, json, random, pathlib, datetime as dt
sys.path.insert(0, "/home/claude/yawmi/tests")
import conftest as C
from playwright.sync_api import sync_playwright
OUT = pathlib.Path("/home/claude/store/raw"); OUT.mkdir(exist_ok=True)
NOW = dt.datetime(2027, 1, 12)   # a Tuesday
import calendar
ms = lambda d: int((calendar.timegm(d.timetuple()) - 2 * 3600) * 1000)  # Cairo is UTC+2 in January
T0 = ms(NOW - dt.timedelta(days=90))
def it(i, label, icon=None, sched=None, **k): return dict(id=i, label=label, icon=icon, sched=sched, createdAt=T0, **k)
def g(i, title, icon, color, items, **k): return dict(dict(id=i, pack=None, kind=None, title=title, icon=icon, color=color, sched=None, createdAt=T0, items=items), **k)
WORK = {"type": "days", "days": [0, 1, 2, 3, 4]}
groups = [
  g("prayers", "الصلوات", "🕌", "night", [it(p, l) for p, l in (("fajr","الفجر"),("dhuhr","الظهر"),("asr","العصر"),("maghrib","المغرب"),("isha","العشاء"))], pack="prayers", kind="prayers"),
  g("quran", "القرآن", "📖", "teal", [it("werd", "ورد القرآن", "📖", target=10, unit="صفحات")]),
  g("work", "الشغل", "💼", "blue", [it("w1", "رد على الإيميلات", "✍️"), it("w2", "ساعتين من غير موبايل", "📵")], sched=WORK),
  g("health", "الصحة", "💪", "orange", [it("train", "تمرين", "🏋️", {"type": "weekly", "times": 4}), it("water", "شرب مية", "💧", target=8, unit="كوبايات"), it("sleep", "نوم بدري", "😴")]),
  g("study", "كورس الإنجليزي", "🎓", "purple", [it("s1", "درس جديد", "🎓", {"type": "days", "days": [0, 2, 4]}), it("s2", "مراجعة كلمات", "📚")]),
]
random.seed(4); days = {}
def rec(d, today=False):
    k = d.strftime("%Y-%m-%d"); ch = {}; r = {"date": k, "checks": ch, "counts": {}}; wd = (d.weekday() + 1) % 7
    return k, ch, r, wd
for back in range(1, 76):
    d = NOW - dt.timedelta(days=back); k, ch, r, wd = rec(d); good = back < 20
    if back <= 9 or random.random() < (.86 if good else .7):
        ch["fajr"] = True; r["fajr"] = {"s": random.choice(["ontime", "mosque", "ontime"] if back <= 9 else ["ontime", "mosque", "late"]), "wake": "0%d:%02d" % (4 + (random.random() > .5), random.randint(1, 9)) if False else "05:%02d" % random.randint(3, 12)}
    for p, q in (("dhuhr", .93), ("asr", .9), ("maghrib", .96), ("isha", .92)): 
        if random.random() < q: ch[p] = True
    if back >= 30 and random.random() < .6: ch.pop('isha', None); ch.pop('asr', None)
    for i, q in (("werd", .75), ("water", .7), ("sleep", .55), ("s2", .6)):
        if random.random() < q: ch[i] = True
    if wd < 5:
        for i, q in (("w1", .9), ("w2", .65)):
            if random.random() < q: ch[i] = True
    if wd in (0, 2, 4) and random.random() < .75: ch["s1"] = True
    if wd in (0, 2, 4, 6) and random.random() < .88: ch["train"] = True
    days[k] = r
def task(t, kind, hm=None, done=False, day=0, ring=False):
    due = ms(NOW + dt.timedelta(days=day, hours=hm[0], minutes=hm[1])) if hm else None
    c = ms(NOW + dt.timedelta(hours=7)); return dict(text=t, kind=kind, done=done, createdAt=c, doneAt=c + 9e6 if done else None, due=due, dateOnly=False, ring=ring, nag=True)
tasks = {"t1": task("ابعت عرض السعر", "task", (15, 0), ring=True), "t2": task("كلّم أحمد", "call", (18, 30)), "t3": task("اشتري هدية لماما", "errand", (17, 0), day=1)}
def state(now, checks=(), counts=None, mode="dark", fajr=None, **st):
    k, ch, r, _ = rec(NOW); ch.update({c: True for c in checks}); r["counts"] = counts or {}
    if fajr: r["fajr"] = fajr
    s = {"name": "كريم", "theme": {"mode": mode, "accent": "night"}, "fajr": {"sleepHours": 7, "bedtime": True, "challenge": {"start": "2027-01-04"}}, "loc": {"name": "القاهرة", "lat": 30.0444, "lng": 31.2357, "cc": "EG", "tz": "Africa/Cairo"},
         "alarm": {"enabled": True, "offset": 15, "code": "6221024240102", "qr": None, "method": "code", "photo": None}, "analytics": True, "weekStart": 6}
    s.update(st)
    return {"v": 5, "onboarded": True, "settings": s, "groups": groups, "days": {**days, k: r}, "tasks": tasks, "meta": {"installAt": T0, "tour": 1, "counted": True, "sent": []}}
W, H = 400, 800
def page(b, now, disk, first=False, scheme="dark", country=""):
    ctx = b.new_context(viewport={"width": W, "height": H}, device_scale_factor=2.7, timezone_id="Africa/Cairo", locale="ar-EG", color_scheme=scheme, reduced_motion="reduce")
    seed = {"disk": json.dumps(disk, ensure_ascii=False) if disk else "", "country": country, "version": "6.0", "selfUpdate": "0"}
    ctx.add_init_script("if(!sessionStorage.getItem('seeded')){sessionStorage.setItem('seeded','1');localStorage.setItem('seenVer','23');" + "".join(f"sessionStorage.setItem({json.dumps(k)},{json.dumps(v)});" for k, v in seed.items()) + "}")
    ctx.add_init_script(C.FAKE_ANDROID); p = ctx.new_page(); p.clock.set_fixed_time(dt.datetime.fromtimestamp(ms(now) / 1000, dt.timezone.utc))
    p.route("**/*", lambda r: r.continue_() if r.request.url.startswith("file:") else r.abort())
    p.goto((pathlib.Path("/home/claude/yawmi/android/app/src/main/assets/index.html")).as_uri()); p.wait_for_timeout(500); return p
at = lambda h, m, d=0: NOW + dt.timedelta(days=d, hours=h, minutes=m)
if __name__ == "__main__":
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        sh = lambda p, n: p.screenshot(path=str(OUT / f"{n}.png"))
        am = ["fajr", "s2", "w1"]
        p = page(b, at(21, 40), state(None, ["fajr","dhuhr","asr","maghrib","isha","s1","w1","train","werd","water"], fajr={"s": "ontime", "wake": "05:06"})); sh(p, "home-night"); 
        p = page(b, at(13, 20), state(None, am, {"werd": 4, "water": 3}, fajr={"s": "mosque", "wake": "05:05"})); sh(p, "home-noon")
        for n, sel, up in (("tasks", "#newtask", 88), ("sections", ".datebar", 26)):
            p.evaluate("s => { const e = document.querySelector(s); e.scrollIntoView({block:'start'}); window.scrollBy(0, -%d) }" % up, sel); p.wait_for_timeout(200); sh(p, n)
        p.evaluate("window.scrollTo(0,0)"); p.click("header [data-act=reports]"); p.wait_for_timeout(300); sh(p, "reports")
        p.get_by_text("آخر ٣٠ يوم", exact=True).click(); p.wait_for_timeout(300); sh(p, "reports")
        p.evaluate("window.scrollBy(0, 330)"); p.wait_for_timeout(200); sh(p, "reports2")
        p = page(b, at(21, 0), None); p.fill("#ob-name", "كريم"); p.click("[data-act=ob-next]"); p.wait_for_timeout(300); sh(p, "ob-alarm")
        p.click("[data-act=ob-alarm][data-v='1']"); p.wait_for_timeout(600); sh(p, "ob-code")
        p = page(b, at(21, 0), None, country="SA"); p.fill("#ob-name", "كريم"); p.click("[data-act=ob-next]"); p.wait_for_timeout(300); sh(p, "place")
        b.close()
