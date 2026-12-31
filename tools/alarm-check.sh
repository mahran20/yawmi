#!/usr/bin/env bash
# On an emulator with root: the Fajr alarm really rings, at Fajr in Cairo minus 15 minutes, only when there is
# a code to stop it with, and moves by itself when the phone's time zone is corrected.
set -u
P=com.yawmiapp.preview; D=/data/data/$P/files; FAILED=0
adb root; sleep 3; adb wait-for-device
sh() { adb shell "$@" | tr -d '\r'; }
check() { if [ "$2" = "$3" ]; then echo "OK   $1: $2"; else echo "FAIL $1: got '$2', expected '$3'"; FAILED=1; fi; }
# the app's own next alarm clock, as epoch seconds ("" if none)
next() { sh "cat /data/data/$P/shared_prefs/sched.xml" | grep -oP 'name="nextAlarm" value="\K[0-9]+' | sed 's/000$//;s/^0$//'; }
ringing() { sh dumpsys activity services $P | grep -q 'AlarmService' && echo yes || echo no; }
clock() { sh cmd alarm set-time "$(( $(TZ=Africa/Cairo date -d "$1" +%s) * 1000 ))" >/dev/null; sleep 6; }
zone() { sh cmd alarm set-timezone "$1" >/dev/null; sleep 6; }
data() { # $1: the alarm's settings
  sh am force-stop $P
  echo "{\"v\":5,\"onboarded\":true,\"settings\":{\"alarm\":$1,\"loc\":${LOC:-$CAIRO}},\"groups\":[],\"days\":{},\"tasks\":${TASKS:-$EMPTY},\"meta\":{}}" > /tmp/data.json
  adb push /tmp/data.json /data/local/tmp/data.json >/dev/null
  sh "rm -f $D/data.json.bak; cp /data/local/tmp/data.json $D/data.json; chown \$(stat -c %u:%g $D) $D/data.json; restorecon $D/data.json; rm -f /data/data/$P/shared_prefs/sched.xml"
  sh am start -W -n $P/app.yawmi.MainActivity >/dev/null; sleep 12
  sh input keyevent KEYCODE_HOME; sleep 5
}
at() { [ -n "$1" ] && TZ=$2 date -d "@$1" '+%F %H:%M' || echo none; }
EMPTY='{}'
CAIRO='{"name":"القاهرة","lat":30.0444,"lng":31.2357}'
CODE='{"enabled":true,"offset":15,"code":"6221024240102","method":"code"}'
NONE='{"enabled":true,"offset":15,"code":null,"method":"code"}'
sh settings put global auto_time 0; sh settings put global auto_time_zone 0
zone Africa/Cairo; clock '2026-12-30 23:00'

data "$NONE"
check "on, no code: nothing is set" "$(at "$(next)" Africa/Cairo)" none
clock '2026-12-31 05:02:30'; sleep 40
check "on, no code: silent at the time" "$(ringing)" no

clock '2026-12-30 23:00'; data "$CODE"
echo "exact alarms before the user allows them (Android 14 starts with no): $(sh cmd appops get $P SCHEDULE_EXACT_ALARM)"
sh dumpsys alarm | grep -A4 "app.yawmi.FAJR" | head -12
sh pm grant $P android.permission.POST_NOTIFICATIONS; sh cmd appops set $P SCHEDULE_EXACT_ALARM allow; sleep 8
check "allowed while the app is closed: planned again, on the minute" "$(sh dumpsys alarm | grep -A3 'app.yawmi.FAJR' | grep -q 'window=0' && echo yes || echo no)" yes
data "$CODE"          # opened again after allowing it, as from the settings screen
check "with a code, Cairo time" "$(at "$(next)" Africa/Cairo)" "2026-12-31 05:03"
zone UTC
check "phone on UTC: the same moment, shown as 3:03" "$(at "$(next)" UTC)" "2026-12-31 03:03"
zone Africa/Cairo
check "zone corrected" "$(at "$(next)" Africa/Cairo)" "2026-12-31 05:03"
clock '2026-12-31 05:01:30'
check "not before its time" "$(ringing)" no
for _ in $(seq 12); do sleep 10; [ "$(ringing)" = yes ] && break; done
check "rings" "$(ringing)" yes
[ "$(ringing)" = yes ] || { sh dumpsys alarm | grep -B2 -A6 "app.yawmi.FAJR" | head -30; adb logcat -d | grep -iE "yawmi|AlarmManager" | tail -30; }
check "at" "$(sh TZ=Africa/Cairo date +%H:%M)" 05:03
adb exec-out screencap -p > alarm.png
# no camera permission (a code made in the app never asked for it): the alarm asks, and then scans. Math stays one tap away.
ui() { sh uiautomator dump /sdcard/u.xml >/dev/null 2>&1; sh cat /sdcard/u.xml; }
has() { ui | grep -q "$1" && echo yes || echo no; }
tap() { local b; b=$(ui | grep -oP "text=\"$1\"[^>]*bounds=\"\K[^\"]+" | head -1); [ -n "$b" ] || { echo "nothing to tap: $1"; ui | grep -oP 'text="[^"]+"' | head -20; return; }
  sh input tap $(echo "$b" | tr '[],' '   ' | awk '{print int(($1+$3)/2), int(($2+$4)/2)}'); sleep 5; }
sh input keyevent KEYCODE_WAKEUP; sh wm dismiss-keyguard; sleep 2
sh am start -n $P/app.yawmi.AlarmActivity >/dev/null; sleep 5
check "no camera: says so" "$(has 'الكاميرا مقفولة على يومي')" yes
tap "افتح الكاميرا"
check "Android asks" "$(has 'While using the app')" yes
tap "While using the app"
check "allowed: the scanner opens" "$(has 'امسح الكود اللي سجلته')" yes
check "still ringing" "$(ringing)" yes
adb exec-out screencap -p > alarm-camera.png
check "next one is tomorrow" "$(at "$(next)" Africa/Cairo | cut -d' ' -f1)" "2027-01-01"
# another country: the numbers the page saves are the ones the alarm uses (Riyadh, Umm al-Qura, Fajr 5:14)
clock '2026-12-30 20:00'; zone Asia/Riyadh
LOC='{"name":"الرياض","lat":24.69,"lng":46.72,"cc":"SA","tz":"Asia/Riyadh"},"calc":{"m":"auto","adj":{},"p":{"f":18.5,"im":90,"ir":120,"up":1}}' data "$CODE"
check "Riyadh" "$(at "$(next)" Asia/Riyadh)" "2026-12-31 04:59"
# Two tasks a minute apart, and the plan redone ten seconds before the first: both come, and both stay on the screen.
unset LOC; ms() { echo "$(( $(TZ=Africa/Cairo date -d "$1" +%s) * 1000 ))"; }
said() { sh dumpsys notification --noredact | grep -q "$1" && echo yes || echo no; }
zone Africa/Cairo; clock '2026-12-31 10:00'
TASKS="{\"a\":{\"text\":\"TASKONE\",\"done\":false,\"due\":$(ms '2026-12-31 10:10'),\"nag\":true},\"b\":{\"text\":\"TASKTWO\",\"done\":false,\"due\":$(ms '2026-12-31 10:11'),\"nag\":true}}" data '{"enabled":false}'
clock '2026-12-31 10:09:50'; sleep 90
check "first task's reminder" "$(said TASKONE)" yes
check "second task's reminder" "$(said TASKTWO)" yes
# A reminder is ringing when Fajr's alarm comes: Fajr wins, and the reminder is kept as a notification.
sh pm grant $P android.permission.CAMERA
clock '2026-12-30 23:00'
TASKS="{\"r\":{\"text\":\"RINGTASK\",\"done\":false,\"ring\":true,\"due\":$(ms '2026-12-31 05:02:30'),\"nag\":true}}" data "$CODE"
clock '2026-12-31 05:02:15'; sleep 25
check "a reminder rings" "$(ringing)" yes
sleep 45
# the phone is unlocked and in use: Android shows a notification, not the whole screen, and opening the app leads to it
sh am start -n $P/app.yawmi.MainActivity >/dev/null; sleep 8
check "Fajr takes over" "$(has 'امسح الكود اللي سجلته')" yes
check "the reminder is not lost" "$(said RINGTASK)" yes
unset TASKS

# Google Play has a newer version (Google's pretend store, in the preview app only): told on opening and by a notification.
clock '2026-12-31 12:00'; UPD='فيه تحديث جديد ليومي'
data '{"enabled":false}'; sh am start -W -n $P/app.yawmi.MainActivity >/dev/null; sleep 5
check "no newer version: nothing is said" "$(has "$UPD")" no
sh "echo 24 > $D/pretend-update; chown \$(stat -c %u:%g $D) $D/pretend-update; restorecon $D/pretend-update"
sh input keyevent KEYCODE_HOME; sleep 2; sh am start -W -n $P/app.yawmi.MainActivity >/dev/null; sleep 6
check "newer version: told on opening the app" "$(has "$UPD")" yes
adb exec-out screencap -p > update.png
tap "حدّث دلوقتي"
check "the button opens Google Play's update" "$(adb logcat -d -s yawmi:I | grep -c 'update screen shown: true' | sed 's/^[1-9].*/yes/')" yes
sh input keyevent KEYCODE_HOME; sleep 2
check "no notification before its time" "$(said "$UPD")" no
clock '2026-12-31 12:59:30'; sleep 50
check "newer version: a notification at 13:00" "$(said "$UPD")" yes
sh cmd notification list | head -5; clock '2026-12-31 20:29:30'; sleep 50
check "the notification comes once" "$(sh dumpsys notification --noredact | grep -c "android.title=.*$UPD")" 1
sh rm -f $D/pretend-update

# Over a real lock (a PIN), with the screen off. LOC is Cairo again.
PHOTO='{"enabled":true,"offset":15,"code":null,"method":"photo","photo":{"labels":["Sink","Tap","Tile"],"at":1}}'
top() { sh dumpsys activity activities | grep -m1 -oE 'topResumedActivity=.*|ResumedActivity:.*' | grep -oE 'AlarmActivity|MainActivity|Launcher[A-Za-z]*' | head -1; }
ring() { # $1: the alarm's settings. Rings with the phone locked and the screen off
  zone Africa/Cairo; clock '2026-12-30 23:00'; data "$1"; clock '2026-12-31 05:02:30'
  sh input keyevent KEYCODE_SLEEP; sleep 2
  for _ in $(seq 14); do sleep 5; [ "$(ringing)" = yes ] && break; done; sleep 8
}
sh pm grant $P android.permission.CAMERA
sh locksettings set-pin 1234
ring "$PHOTO"
check "locked, sink photo: rings" "$(ringing)" yes
check "locked, sink photo: its screen is on top" "$(top)" AlarmActivity
check "locked, sink photo: the button to take it" "$(has 'صوّر الحوض')" yes
adb exec-out screencap -p > alarm-photo.png
ring "$CODE"
check "locked, code: the scanner" "$(has 'امسح الكود اللي سجلته')" yes
sh pm revoke $P android.permission.POST_NOTIFICATIONS
ring "$CODE"
check "notifications off: rings" "$(ringing)" yes
echo "notifications off, on top: $(top)"
sh input keyevent KEYCODE_WAKEUP; sleep 1; sh wm dismiss-keyguard; sleep 2; sh input text 1234; sh input keyevent KEYCODE_ENTER; sleep 3
sh am start -n $P/app.yawmi.MainActivity >/dev/null; sleep 8
check "notifications off: opening the app leads to the way to stop it" "$(top)" AlarmActivity
sh locksettings clear --old 1234
adb logcat -b crash -d | grep "$P" && FAILED=1
exit $FAILED
