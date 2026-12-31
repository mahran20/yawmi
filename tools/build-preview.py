"""The public preview page: the real page in one file, with a pretend phone (scanning and the sink photo answer by themselves).

python3 tools/build-preview.py OUT.html
"""
import re,base64,sys,pathlib
out=sys.argv[1]
D=str(pathlib.Path(__file__).resolve().parent.parent/'android/app/src/main/assets')+'/'
s=open(D+'index.html',encoding='utf-8').read()

s=re.sub(r'url\((fonts/[^)]+)\)',lambda m:'url(data:font/woff2;base64,'+base64.b64encode(open(D+m[1],'rb').read()).decode()+')',s)
desc="""Interactive preview of the Yawmi (يومي) day tracker in Egyptian Arabic: a short first run in four screens that opens with the Fajr alarm and the next Fajr time, a pick list, the day screen with a short "now" list and tasks near the top, and a one-at-a-time morning and evening adhkar reader with a tap counter. Outside Egypt it first asks for the country and city, and works out prayer times with that country's method. Dark navy and dawn colours."""
s=s.replace('<title>يومي</title>','<title>معاينة يومي: بداية أقصر وأذكار</title>\n<meta name="claude:search" content="'+desc.replace('"now"','&quot;now&quot;')+'">',1)
br='''<script>
(() => { let disk = ""; const no = () => {}; window.Android = {load:() => disk, save:j => { disk = j; return true }, snapshots:() => "[]", restore:() => false, lastCrash:() => "", startAt:() => "",
  status:() => JSON.stringify({notifications:true, exact:true, fullScreen:true, battery:true, camera:true, version:"معاينة", versionCode:22, selfUpdate:false}), prayerTimes:() => "",
  setBars:no, share:no, copy:no, openUrl:no, requestNotifications:no, openExactAlarmSettings:no, openFullScreenSettings:no, requestBattery:no, requestLocation:no, scanCode:no, photoSetup:no, testAlarm:no, shareImage:no, printImage:no} })();
</script>
'''
br=br.replace('scanCode:no,','openDateSettings:no, country:() => "", scanCode:() => setTimeout(() => window.onNativeScan("6221024240102"), 300),').replace('photoSetup:no','photoSetup:() => setTimeout(() => window.onNativeChange({kind:"photo", labels:["Sink","Tap"], at:Date.now()}), 300)').replace('requestLocation:no','requestLocation:() => setTimeout(() => window.onNativeLocation(null), 600)')
i=s.index('</style>\n')+9; s=s[:i]+br+s[i:]
open(out,'w',encoding='utf-8').write(s)
n=0
for l in s.rstrip('\n').split('\n'): n+=max(1,-(-len(l.encode())//4096))
print(n,len(s))
