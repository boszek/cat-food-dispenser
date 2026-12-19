#!/usr/bin/env bash
# Fast 2-second native Android APK builder using local Android SDK build-tools (zero Gradle bloat).
set -euo pipefail

APP_DIR="$(cd "$(dirname "$0")" && pwd)"
SDK="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-$HOME/Android/Sdk}}"
BUILD_TOOLS="${BUILD_TOOLS:-$(ls -d "$SDK"/build-tools/* 2>/dev/null | sort -V | tail -n 1)}"
PLATFORM="${PLATFORM:-$(ls -d "$SDK"/platforms/android-*/android.jar 2>/dev/null | sort -V | tail -n 1)}"
if [ -z "$BUILD_TOOLS" ] || [ ! -x "$BUILD_TOOLS/aapt2" ]; then
  echo "ERROR: Android SDK build-tools not found under $SDK (set ANDROID_HOME)." >&2
  exit 1
fi
if [ -z "$PLATFORM" ] || [ ! -f "$PLATFORM" ]; then
  echo "ERROR: Android platform android.jar not found under $SDK (set ANDROID_HOME)." >&2
  exit 1
fi
if [ -n "${JAVA_HOME:-}" ] && [ -x "$JAVA_HOME/bin/javac" ]; then
  JAVA_HOME_BUILD="$JAVA_HOME"
elif command -v javac >/dev/null 2>&1; then
  JAVA_HOME_BUILD="$(dirname "$(dirname "$(readlink -f "$(command -v javac)")")")"
else
  JAVA_HOME_BUILD="/usr/lib/jvm/default-java"
fi

OUT="$APP_DIR/build"
rm -rf "$OUT"
mkdir -p "$OUT/res_flat" "$OUT/gen" "$OUT/classes" "$OUT/dex"

echo "1/5 Compiling resources with aapt2..."
"$BUILD_TOOLS/aapt2" compile --dir "$APP_DIR/res" -o "$OUT/res.zip"

echo "2/5 Linking APK resources & generating R.java..."
"$BUILD_TOOLS/aapt2" link \
  -o "$OUT/app-unsigned.apk" \
  -I "$PLATFORM" \
  --manifest "$APP_DIR/AndroidManifest.xml" \
  --java "$OUT/gen" \
  "$OUT/res.zip"

echo "3/5 Compiling Java sources (JDK 11 bytecode target)..."
"$JAVA_HOME_BUILD/bin/javac" \
  -source 11 -target 11 \
  -Xlint:-options \
  -classpath "$PLATFORM" \
  -d "$OUT/classes" \
  "$OUT/gen/com/catfeeder/v2/R.java" \
  "$APP_DIR/src/com/catfeeder/v2/BleManager.java" \
  "$APP_DIR/src/com/catfeeder/v2/MainActivity.java"

echo "4/5 Converting bytecode to classes.dex with d8..."
"$BUILD_TOOLS/d8" \
  --lib "$PLATFORM" \
  --min-api 26 \
  --output "$OUT/dex" \
  $(find "$OUT/classes" -name '*.class')

# Add classes.dex into APK
(cd "$OUT/dex" && zip -q -u "$OUT/app-unsigned.apk" classes.dex)

echo "5/5 Aligning & signing debug APK..."
"$BUILD_TOOLS/zipalign" -f 4 "$OUT/app-unsigned.apk" "$OUT/app-aligned.apk"

KEYSTORE="$HOME/.android/debug.keystore"
if [ ! -f "$KEYSTORE" ]; then
  mkdir -p "$HOME/.android"
  "$JAVA_HOME_BUILD/bin/keytool" -genkey -v \
    -keystore "$KEYSTORE" -storepass android -alias androiddebugkey \
    -keypass android -keyalg RSA -keysize 2048 -validity 10000 \
    -dname "CN=Android Debug,O=Android,C=US" >/dev/null 2>&1
fi

FINAL_APK="$APP_DIR/build/CatFeeder-v2-debug.apk"
"$BUILD_TOOLS/apksigner" sign \
  --ks "$KEYSTORE" \
  --ks-pass pass:android \
  --key-pass pass:android \
  --ks-key-alias androiddebugkey \
  --out "$FINAL_APK" \
  "$OUT/app-aligned.apk"

"$BUILD_TOOLS/apksigner" verify "$FINAL_APK"
ls -lh "$FINAL_APK"
echo "APK READY: $FINAL_APK"
