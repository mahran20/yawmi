"""Writes android/app/src/test/resources/places.txt: times worked out by the page, for the Kotlin test to match.
Run it after changing METHODS or calcTimes. Needs pytest and playwright."""
import sys,json,pathlib
ROOT=pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/'tests'))
import conftest as C
from playwright.sync_api import sync_playwright
R=[('EG',17),('SA',0),('AE',0),('KW',0),('OM',0),('QA',0),('JO',0),('TN',0),('DZ',0),('TR',0),('GB',0),('GB',4),('FR',0),('SE',0),('NO',3),('IS',0),('US',0),('AU',0),('ID',0),('NZ',0),('ZA',0)]
out=[]
with sync_playwright() as p:
    b=p.chromium.launch()
    for cc,i in R:
        a=C.App(b,tz='UTC'); P=a.js(f"window.__yawmi.PLACES['{cc}']"); c=P[3][i]; tz=c[3] if len(c)>3 else P[2]; a.ctx.close()
        a=C.App(b,tz=tz); par=a.js(f"window.__yawmi.METHODS['{P[1]}']"); par.pop('n')
        for d in ((2026,1,31),(2026,3,1),(2026,6,21),(2026,10,24),(2028,2,29)):
            t=a.js(f"window.__yawmi.calcTimes(new Date({d[0]},{d[1]-1},{d[2]},12),{c[1]},{c[2]},window.__yawmi.METHODS['{P[1]}'],{{fajr:-2}})")
            out.append('|'.join([tz,str(c[1]),str(c[2]),"%d-%02d-%02d"%d,json.dumps(par,separators=(',',':')).replace('"',"'"),' '.join(t[k] for k in("fajr","sunrise","dhuhr","asr","maghrib","isha"))]))
        a.ctx.close()
f=str(ROOT/'android/app/src/test/resources/places.txt')
import os; os.makedirs(os.path.dirname(f),exist_ok=True); open(f,'w').write('\n'.join(out)+'\n'); print(len(out)); print('\n'.join(x for x in out if 'Stock' in x or 'Reyk' in x or 'Oslo' in x))
