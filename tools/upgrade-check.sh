#!/usr/bin/env bash
# On an emulator with root: someone who uses version 22 gets this version over it, as from Google Play, and doesn't
# open the app. Their data, their code and the next Fajr alarm must still be there, and it must ring.
# old/*.apk is version 22 and apk/*.apk is this branch, both as the preview package and signed with the same key.
set -u
P=com.yawmiapp.preview; D=/data/data/$P/files; FAILED=0; OLD=$(ls old/*.apk | head -1); NEW=$(ls apk/*.apk | head -1)
adb root; sleep 3; adb wait-for-device
sh() { adb shell "$@" | tr -d '\r'; }
check() { if [ "$2" = "$3" ]; then echo "OK   $1: $2"; else echo "FAIL $1: got '$2', expected '$3'"; FAILED=1; fi; }
next() { sh "cat /data/data/$P/shared_prefs/sched.xml" | grep -oP 'name="nextAlarm" value="\K[0-9]+' | sed 's/000$//;s/^0$//'; }
at() { [ -n "$1" ] && TZ=Africa/Cairo date -d "@$1" '+%F %H:%M' || echo none; }
planned() { sh dumpsys alarm | grep -A6 "$P" | grep -q 'app.yawmi.FAJR' && echo yes || echo no; }
ringing() { sh dumpsys activity services $P | grep -q 'AlarmService' && echo yes || echo no; }
clock() { sh cmd alarm set-time "$(( $(TZ=Africa/Cairo date -d "$1" +%s) * 1000 ))" >/dev/null; sleep 6; }
said() { sh dumpsys notification --noredact | grep -q "$1" && echo yes || echo no; }
has() { sh uiautomator dump /sdcard/u.xml >/dev/null 2>&1; sh cat /sdcard/u.xml | grep -q "$1" && echo yes || echo no; }
same() { rm -f /tmp/now.json; adb pull $D/data.json /tmp/now.json >/dev/null 2>&1 || { echo "can't read the data"; return; }; python3 tools/saves_diff.py "$1" /tmp/now.json | head -5; }
sh settings put global auto_time 0; sh settings put global auto_time_zone 0; sh cmd alarm set-timezone Africa/Cairo >/dev/null
sh svc wifi disable; sh svc data disable      # version 22 would count these visits in the statistics

# $1: a save from tests/saves. Installs version 22 with it, opens it once, then puts this version over it.
update_with() {
  adb shell true || { echo "FAIL the emulator itself stopped, run it again"; exit 1; }
  adb uninstall $P >/dev/null 2>&1
  clock '2027-01-01 20:00'
  adb install "$OLD" >/dev/null || { echo "FAIL version 22 doesn't install"; exit 1; }
  sh pm grant $P android.permission.POST_NOTIFICATIONS; sh pm grant $P android.permission.CAMERA
  sh cmd appops set $P SCHEDULE_EXACT_ALARM allow
  sh am start -W -n $P/app.yawmi.MainActivity >/dev/null; sleep 12; sh am force-stop $P
  adb push "$1" /data/local/tmp/data.json >/dev/null
  sh "rm -f $D/data.json.bak; cp /data/local/tmp/data.json $D/data.json; chown \$(stat -c %u:%g $D) $D/data.json; restorecon $D/data.json; rm -f /data/data/$P/shared_prefs/sched.xml"
  sh am start -W -n $P/app.yawmi.MainActivity >/dev/null; sleep 12
  sh input keyevent KEYCODE_HOME; sleep 5
  BEFORE=$(at "$(next)"); echo "version 22 rings at: $BEFORE"
  check "$2, version 22: planned" "$(planned)" "$3"
  clock '2027-01-01 21:30'
  adb install -r "$NEW" || { echo "FAIL this version doesn't install over version 22"; exit 1; }
  sleep 15
}

update_with tests/saves/v22-busy.json "with a code" yes
check "with a code: the app isn't open" "$(sh dumpsys activity activities | grep -c "ResumedActivity.*$P")" 0
check "with a code: same alarm after the update" "$(at "$(next)")" "$BEFORE"
check "with a code: Android has it" "$(planned)" yes
check "with a code: data before opening" "$(same tests/saves/v22-busy.json)" "nothing lost"
check "permissions stay" "$(sh dumpsys package $P | grep -E 'POST_NOTIFICATIONS: granted=true|CAMERA: granted=true' | wc -l)" 2
check "exact alarms stay allowed" "$(sh cmd appops get $P SCHEDULE_EXACT_ALARM | grep -c allow)" 1
sh am force-stop $P; clock '2027-01-02 12:00'
sh am start -W -n $P/app.yawmi.MainActivity >/dev/null; sleep 12; sh input keyevent KEYCODE_HOME; sleep 4
check "with a code: data after opening" "$(same tests/saves/v22-busy.json)" "nothing lost"
check "with a code: tomorrow is planned" "$(at "$(next)" | cut -d' ' -f1)" 2027-01-03

update_with tests/saves/v22-photo.json "sink photo" yes
check "sink photo: same alarm after the update" "$(at "$(next)")" "$BEFORE"

# Version 22 let the alarm be on with no code. It keeps ringing for two days, and they are told at once.
update_with tests/saves/v22-no-code.json "no code" yes
check "no code: still rings the first night" "$(at "$(next)")" "$BEFORE"
check "no code: told right away" "$(said 'منبه الفجر محتاج كود')" yes
clock '2027-01-02 12:00'; check "no code: and the second night" "$(at "$(next)" | cut -d' ' -f1)" 2027-01-03
clock '2027-01-04 12:00'; check "no code: then it stops" "$(at "$(next)")" none

update_with tests/saves/v22-empty.json "alarm off" no
check "alarm off: stays off" "$(at "$(next)")" none
check "alarm off: no message about a code" "$(said 'منبه الفجر محتاج كود')" no
# The ring itself, last: a phone that was updated and not opened, at Fajr
update_with tests/saves/v22-busy.json "at Fajr" yes
T=$(next); clock "$(TZ=Africa/Cairo date -d "@$((T - 60))" '+%F %T')"
check "at Fajr: not before its time" "$(ringing)" no
for _ in $(seq 14); do sleep 8; [ "$(ringing)" = yes ] && break; done
check "at Fajr: rings, never opened since the update" "$(ringing)" yes
sh input keyevent KEYCODE_WAKEUP; sh wm dismiss-keyguard; sleep 2
sh am start -n $P/app.yawmi.MainActivity >/dev/null; sleep 12
check "at Fajr: opening the app leads to the scanner" "$(has 'امسح الكود اللي سجلته')" yes
adb exec-out screencap -p > upgrade-ring.png
adb shell true || { echo "FAIL the emulator itself stopped, run it again"; exit 1; }
echo "--- crashes"; adb logcat -b crash -d | tail -30
adb logcat -b crash -d | grep -q "$P" && FAILED=1
exit $FAILED
