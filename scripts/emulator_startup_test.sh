#!/usr/bin/env bash
# Installs the APK on a running emulator, starts Blender and records what happens.
# An emulator has no phone GPU: passing here does not prove any phone works.
set -u
APK="$1"; OUT=emulator-results; PKG=org.blender.blender
mkdir -p $OUT
dump() { adb shell run-as $PKG cat "$1" > "$OUT/$2" 2>/dev/null || true; }

adb install -r "$APK" || { echo "RESULT: install failed"; exit 1; }
adb shell getprop ro.product.cpu.abilist
adb logcat -c
adb shell am start -n $PKG/.BlenderActivity
alive=yes
for i in $(seq 1 24); do
  sleep 15
  pid=$(adb shell pidof $PKG | tr -d '\r')
  echo "t=$((i*15))s pid=${pid:-none}"
  [ -n "$pid" ] || { alive=no; break; }
done
# A live process is not enough: the Blender activity must still be on screen.
foreground=no
adb shell dumpsys activity activities | grep -E 'ResumedActivity' | tee $OUT/resumed.txt
grep -q "$PKG/.BlenderActivity" $OUT/resumed.txt && foreground=yes
adb exec-out screencap -p > $OUT/blender.png
dump files/diagnostics/startup.txt startup.txt
dump files/diagnostics/blender.log blender.log
dump files/diagnostics/native.txt native.txt
dump cache/blender.crash.txt crash.txt
adb logcat -d > $OUT/logcat.txt

# The report screen must show a native crash. Force one if Blender is still running.
if [ $alive = yes ]; then adb shell run-as $PKG kill -11 "$(adb shell pidof $PKG | tr -d '\r')"; sleep 20; fi
adb shell dumpsys activity exit-info $PKG | head -40
adb shell am start -n $PKG/.DiagnosticsActivity
sleep 20
adb exec-out screencap -p > $OUT/diagnostics.png
adb exec-out uiautomator dump /dev/tty > $OUT/diagnostics.xml
report=no
grep -q 'BLENDER DIAGNOSTICS' $OUT/diagnostics.xml && grep -q 'CRASH_NATIVE' $OUT/diagnostics.xml && report=yes

for f in startup.txt blender.log native.txt crash.txt; do echo "===== $f"; head -c 6000 $OUT/$f; echo; [ $(stat -c%s $OUT/$f) -gt 6000 ] && { echo ...; tail -c 5000 $OUT/$f; }; done
echo "===== logcat (filtered)"
grep -E 'STAGE|blender|SDL|vulkan|Vulkan|FATAL|DEBUG   :|libc    :|AndroidRuntime|ndk_translation' $OUT/logcat.txt | grep -v 'chatty' | tail -120
python3 scripts/screenshot.py $OUT/blender.png BLENDER
python3 scripts/screenshot.py $OUT/diagnostics.png DIAGNOSTICS
# Regression: Blender's main() must get past its environment check and keep running.
entered=no
grep -q 'creator: entering Blender main' $OUT/logcat.txt && entered=yes
grep -q 'EXTRACT_DIR is not set' $OUT/logcat.txt && entered=no
grep -q 'activity destroyed' $OUT/startup.txt && foreground=no
echo "RESULT: entered_blender_main=$entered alive=$alive foreground=$foreground crash_report_screen=$report"
[ $entered = yes ] && [ $alive = yes ] && [ $foreground = yes ] && [ $report = yes ]
