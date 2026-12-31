#!/usr/bin/env bash
# Opens the preview APK on an emulator: does it install, start, show its first screen and survive a notification's "read"?
set -u
APK=$(ls apk/*.apk | head -1); P=com.yawmiapp.preview
"$(ls -d "$ANDROID_HOME"/build-tools/* | sort -V | tail -1)/aapt2" dump badging "$APK" | grep -E "^package|^application-label:" 
adb install -r "$APK" || exit 1
adb logcat -c
adb shell am start -W -n $P/app.yawmi.MainActivity || exit 1
sleep 20
echo "PID after start: $(adb shell pidof $P)"
adb shell uiautomator dump /sdcard/u.xml >/dev/null 2>&1; adb shell cat /sdcard/u.xml | grep -o 'text="[^"]*"' | sort -u | head -20
adb shell am start -W -n $P/app.yawmi.MainActivity --es adhkar am
sleep 5
adb shell input keyevent KEYCODE_HOME; sleep 2
adb shell am start -W -n $P/app.yawmi.MainActivity; sleep 5
PID=$(adb shell pidof $P); echo "PID at the end: $PID"
echo "Alarms set: $(adb shell dumpsys alarm | grep -c "$P")"
echo "--- crashes"; adb logcat -b crash -d | tail -40
echo "--- page errors"; adb logcat -d | grep -iE "chromium.*(Uncaught|SyntaxError|TypeError)" | tail
[ -n "$PID" ] && ! adb logcat -b crash -d | grep -q "$P"
