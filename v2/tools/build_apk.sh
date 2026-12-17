#!/usr/bin/env bash
# Sestaví APK „Technik v akci“ (Capacitor): www = hra bez hudby + jen písnička do rádia.
# Výstup: dist/technik-v-akci-v2.apk
set -euo pipefail
V2="$(cd "$(dirname "$0")/.." && pwd)"; A="$V2/android"
rm -rf "$A/www"; mkdir -p "$A/www/music"
(cd "$V2/hra" && tar --exclude=./music -cf - .) | (cd "$A/www" && tar -xf -)
cp "$V2/hra/music/nightlife-radio-mix.mp3" "$A/www/music/"
cd "$A"; npx cap copy android
cd android; ./gradlew assembleDebug --no-daemon -q --max-workers=1
mkdir -p "$V2/dist"; cp app/build/outputs/apk/debug/app-debug.apk "$V2/dist/technik-v-akci-v2.apk"
ls -la "$V2/dist/technik-v-akci-v2.apk"
