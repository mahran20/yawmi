import base64, pathlib
from playwright.sync_api import sync_playwright
D = pathlib.Path("/home/claude/store"); F = pathlib.Path("/home/claude/yawmi/fonts"); (D/"out").mkdir(exist_ok=True)
b64 = lambda p: base64.b64encode(pathlib.Path(p).read_bytes()).decode()
font = lambda n, w, f: f"@font-face{{font-family:{n};font-weight:{w};src:url(data:font/woff2;base64,{b64(F/f)})}}"
CSS = font("R", 700, "readex-700.woff2") + font("P", 500, "plex-500.woff2") + """
*{box-sizing:border-box;margin:0}body{width:1080px;height:1920px;overflow:hidden;position:relative;font-family:P;color:#FFF6EE;text-align:center;
background:radial-gradient(120% 46% at 50% 108%,#FFB38A 0,#C96F6B 30%,#5A3F8C 62%,transparent 100%),linear-gradient(#0E1330,#1F1A52 55%,#3a2a6e)}
h1{font:700 84px/1.3 R,'Liberation Sans','DejaVu Sans',sans-serif;padding:84px 50px 0}p{font:500 43px/1.5 P,'Liberation Sans','DejaVu Sans',sans-serif;color:#FFD2A8;padding:16px 70px 0}
.ph{position:absolute;left:50%;transform:translateX(-50%);top:396px;width:830px;border:12px solid #0a0d22;outline:3px solid rgba(255,210,168,.45);border-radius:78px;overflow:hidden;box-shadow:0 40px 120px rgba(5,8,30,.65)}
.ph img{display:block;width:100%}"""
SHOTS = [
 ("1-home", "raw/home-night.png", "يومك بيبدأ من الفجر", "وصلواتك وشغلك وعاداتك معاه في مكان واحد"),
 ("2-alarm", "raw/alarm.png", "منبه من غير snooze", "بتقوم وتمسح الكود عشان يسكت"),
 ("3-code", "raw/ob-code.png", "اختار هتسكّته بإيه", "باركود من الحمام، أو صورة الحوض، أو QR"),
 ("4-now", "raw/home-noon.png", "افتح وشوف اللي عليك", "«دلوقتي» بتجمعلك اللي وقته جه"),
 ("5-sections", "raw/sections.png", "يومك بكلامك انت", "كل بند في أيامه: شغل، تمرين، كورس، مية"),
 ("6-tasks", "raw/tasks.png", "مهامك قدامك دايمًا", "بتفكّرك بيها، وممكن ترن زي المنبه"),
 ("7-reports", "raw/reports.png", "شوف ماشي إزاي", "تقرير للأسبوع والشهر، وللفجر لوحده"),
 ("8-place", "raw/place.png", "مواقيت ٨١ دولة", "ومجاني، من غير إعلانات ولا حساب"),
]
if __name__ == "__main__":
    with sync_playwright() as pw:
        b = pw.chromium.launch(); pg = b.new_page(viewport={"width":1080,"height":1920})
        for n, img, h, s in SHOTS:
            if not (D/img).exists(): print("missing", img); continue
            pg.set_content(f"<html dir=rtl lang=ar><style>{CSS}</style><h1>{h}</h1><p>{s}</p><div class=ph><img src='data:image/png;base64,{b64(D/img)}'></div>"); pg.evaluate("document.fonts.ready"); pg.wait_for_timeout(250)
            lines = pg.evaluate("[document.querySelector('h1'),document.querySelector('p')].map(e => Math.round((e.getBoundingClientRect().height - parseFloat(getComputedStyle(e).paddingTop)) / parseFloat(getComputedStyle(e).lineHeight)))")
            print(n, lines); pg.screenshot(path=str(D/"out"/f"{n}.png"))
        g = b.new_page(viewport={"width":1024,"height":500}); svg = (pathlib.Path("/home/claude/yawmi/store/icon.svg")).read_text()
        g.set_content(f"<html dir=rtl lang=ar><style>{font('R',700,'readex-700.woff2')}{font('P',500,'plex-500.woff2')}*{{margin:0;box-sizing:border-box}}body{{width:1024px;height:500px;background:radial-gradient(90% 75% at 50% 118%,#FFB38A 0,#C96F6B 32%,#5A3F8C 66%,transparent 100%),linear-gradient(#0E1330,#1F1A52 60%,#3a2a6e);display:flex;align-items:center;justify-content:space-between;padding:0 84px;color:#FFF6EE}}svg{{width:250px;height:250px;border-radius:56px;box-shadow:0 20px 60px rgba(5,8,30,.55)}}h1{{font:700 100px/1.55 R}}h2{{margin-top:16px;font:700 42px/1.5 R;color:#FFD2A8}}p{{font:500 28px/1.6 P,'Liberation Sans','DejaVu Sans',sans-serif;max-width:470px}}</style><div><h1>يومي</h1><h2>يومك بيبدأ من الفجر</h2><p>منبه من غير snooze، وصلواتك وشغلك وعاداتك في مكان واحد</p></div>{svg}"); g.wait_for_timeout(300); g.screenshot(path=str(D/"out"/"feature-graphic.png"))
        b.close()
