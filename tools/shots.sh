set -u
P=com.yawmiapp.preview; D=/data/data/$P/files
adb root; sleep 3; adb wait-for-device; sh() { adb shell "$@" | tr -d '\r'; }
clock() { sh cmd alarm set-time "$(( $(TZ=Africa/Cairo date -d "$1" +%s) * 1000 ))" >/dev/null; sleep 6; }
shot() { adb exec-out screencap -p > $1.png; python3 -c "
import subprocess,sys
subprocess.run(['convert','$1.png','-quality','88','$1.jpg'],check=True)"; echo "BEGIN64 $1"; base64 -w 1000 $1.jpg; echo "END64 $1"; }
sudo apt-get install -y -q imagemagick >/dev/null 2>&1
sh settings put global auto_time 0; sh settings put global auto_time_zone 0; sh cmd alarm set-timezone Africa/Cairo
sh wm size 1080x2160; sh wm density 420
adb install -r "$(ls apk/*.apk | head -1)"
sh pm grant $P android.permission.POST_NOTIFICATIONS; sh pm grant $P android.permission.CAMERA; sh cmd appops set $P SCHEDULE_EXACT_ALARM allow
sh settings put global sysui_demo_allowed 1
demo() { sh am broadcast -a com.android.systemui.demo -e command clock -e hhmm "$1"; sh am broadcast -a com.android.systemui.demo -e command battery -e level 100 -e plugged false; sh am broadcast -a com.android.systemui.demo -e command network -e wifi show -e level 4 -e mobile hide; sh am broadcast -a com.android.systemui.demo -e command notifications -e visible false; }
ring() {
  clock '2027-01-11 23:00'; sh am force-stop $P
  echo "{\"v\":5,\"onboarded\":true,\"settings\":{\"name\":\"كريم\",\"alarm\":$1,\"loc\":{\"name\":\"القاهرة\",\"lat\":30.0444,\"lng\":31.2357}},\"groups\":[],\"days\":{},\"tasks\":{},\"meta\":{}}" > /tmp/d.json
  adb push /tmp/d.json /data/local/tmp/d.json >/dev/null
  sh "mkdir -p $D; rm -f $D/data.json.bak; cp /data/local/tmp/d.json $D/data.json; chown \$(stat -c %u:%g /data/data/$P) $D $D/data.json; restorecon -R $D; rm -f /data/data/$P/shared_prefs/sched.xml"
  sh am start -W -n $P/app.yawmi.MainActivity >/dev/null; sleep 12; sh input keyevent KEYCODE_HOME; sleep 3
  T=$(sh "cat /data/data/$P/shared_prefs/sched.xml" | grep -oP 'name="nextAlarm" value="\K[0-9]+' | sed 's/000$//'); echo "next $T"
  clock "$(TZ=Africa/Cairo date -d "@$((T-20))" '+%F %T')"; sh input keyevent KEYCODE_SLEEP; sleep 35
  sh am start -n $P/app.yawmi.AlarmActivity >/dev/null; sleep 6; demo "$(TZ=Africa/Cairo date -d "@$T" +%H%M)"; sleep 2
}
adb shell pm clear $P >/dev/null; sh pm grant $P android.permission.POST_NOTIFICATIONS; sh pm grant $P android.permission.CAMERA; sh cmd appops set $P SCHEDULE_EXACT_ALARM allow
ring '{"enabled":true,"offset":15,"code":"6221024240102","method":"code"}'; shot code
ring '{"enabled":true,"offset":15,"code":null,"method":"photo","photo":{"labels":["Sink","Tap","Tile"],"at":1}}'; shot photo
