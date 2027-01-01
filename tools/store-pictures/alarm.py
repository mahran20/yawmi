import base64, pathlib
from playwright.sync_api import sync_playwright
D=pathlib.Path("/home/claude/store"); b=base64.b64encode((D/"raw/emu-code.jpg").read_bytes()).decode()
bars="".join(f'<rect x="{x}" y="0" width="{w}" height="250" fill="#1F1A52"/>' for x,w in [(0,14),(22,7),(38,10),(62,18),(90,7),(106,14),(132,7),(148,20),(180,8),(198,14),(222,7),(240,18),(270,8),(288,14),(314,7),(330,20),(362,14)])
svg=f'''<svg viewBox="0 0 954 1168" width="954" height="1168"><defs><linearGradient id="w" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#39406e"/><stop offset=".62" stop-color="#2a2f58"/><stop offset=".62" stop-color="#585f92"/><stop offset="1" stop-color="#3c4273"/></linearGradient><filter id="s"><feGaussianBlur stdDeviation="16"/></filter></defs>
<rect width="954" height="1168" fill="url(#w)"/><g stroke="#4a5186" stroke-width="3" opacity=".55">{"".join(f'<path d="M{x} 0V724"/>' for x in range(0,954,159))}{"".join(f'<path d="M0 {y}H954"/>' for y in range(85,724,160))}</g>
<ellipse cx="490" cy="800" rx="390" ry="38" fill="#10153A" opacity=".55" filter="url(#s)"/>
<g transform="rotate(-7 477 580)"><path d="M70 400H742l80 46v268l-80 46H70z" fill="#FFF6EE"/><rect x="822" y="494" width="92" height="172" rx="20" fill="#F29A7B"/><rect x="36" y="388" width="52" height="384" rx="12" fill="#E9D8F2"/><rect x="130" y="470" width="150" height="46" rx="23" fill="#5A3F8C"/><rect x="130" y="546" width="104" height="34" rx="17" fill="#F29A7B"/><rect x="130" y="604" width="128" height="34" rx="17" fill="#E9D8F2"/><g transform="translate(330 458)">{bars}</g></g>
<path fill-rule="evenodd" d="M0 0H954V1168H0zM96 154V1016H860V154z" fill="#0E1330" opacity=".5"/><path d="M96 582H860" stroke="#e5484d" stroke-width="5"/></svg>'''
with sync_playwright() as pw:
    br=pw.chromium.launch(); p=br.new_page(viewport={"width":1080,"height":2160})
    p.set_content(f"<style>*{{margin:0}}body{{width:1080px;height:2160px;position:relative}}img{{width:1080px;height:2160px;display:block}}svg{{position:absolute;left:63px;top:744px}}</style><img src='data:image/jpeg;base64,{b}'>{svg}"); p.wait_for_timeout(300); p.screenshot(path=str(D/"raw/alarm.png")); br.close()
