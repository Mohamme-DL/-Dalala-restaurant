#!/bin/sh
# Build the restaurant WebView2 installers (full + demo) WITHOUT the old build folder.
# Optional env CORE=/path/DalalaCore.dll replaces the server DLL.
# Usage: build_r.sh <version> <prev-full-setup.exe> <prev-demo-setup.exe> <private.key> [outdir]
# Needs: p7zip (7z), nsis (makensis), python3 + cryptography. Run from anywhere.
# The binaries (Dalala.exe, DalalaCore.dll, DalalaLicense.dll, webview2/*) are taken from the previous
# installers; web/ is replaced with the repo's index.html + assets/sync.js and the manifest is re-signed.
set -e
VER=$1; FULL=$2; DEMO=$3; KEY=$4; OUT=${5:-./out-$VER}
REPO=$(cd "$(dirname "$0")/../.." && pwd)
W=$(mktemp -d); mkdir -p "$OUT"
for k in full demo; do
  [ $k = full ] && SRC=$FULL || SRC=$DEMO
  7z x -y -o"$W/$k" "$SRC" >/dev/null
  rm -rf "$W/$k/\$PLUGINSDIR" "$W/$k/uninstall.exe"
  # PS_BASE=<git ref of the previous release>: carry the repo's ps1 changes into the packaged ps1 (the demo one has its own extra code, so merge instead of copy)
  if [ -n "$PS_BASE" ]; then python3 "$REPO/webview2/tools/merge_ps1.py" "$REPO" "$PS_BASE" "$W/$k/DalalaRestaurant.ps1" || exit 1; fi
  sed -i "s/const APP_VERSION = '[0-9.]*'/const APP_VERSION = '$VER'/" "$REPO/index.html"
  [ -n "$CORE" ] && cp "$CORE" "$W/$k/DalalaCore.dll"   # optional: freshly compiled server DLL
  grep -q QrRoot "$W/$k/DalalaRestaurant.ps1" || sed -i "s|^\( *\)try { \$global:NetSrv.WebRoot = (Join-Path \$web .waiter.) } catch {}|&\n\1try { \$global:NetSrv.QrRoot = (Join-Path \$web 'qr') } catch {}|" "$W/$k/DalalaRestaurant.ps1"
  if [ $k = demo ]; then python3 "$REPO/webview2/tools/patch_demo_days.py" "$W/demo/DalalaLicense.dll" "$W/demo/DalalaLicense.dll" ${DEMO_DAYS:-7} || exit 1; fi   # مدة الديمو (افتراضياً 7 أيام)
  sed -i "s/(14 يوماً)/(7 أيام)/" "$W/$k/DalalaRestaurant.ps1"
  python3 "$REPO/webview2/tools/patch_taskbar.py" "$W/$k/DalalaRestaurant.ps1" "$W/$k/DalalaRestaurant.ps1" || exit 1   # أيقونة شريط المهام = أيقونة المنظومة
  cp "$REPO/index.html" "$W/$k/web/index.html"; cp "$REPO/assets/sync.js" "$REPO/assets/qrcode.js" "$REPO/assets/qrorder.js" "$W/$k/web/assets/"; mkdir -p "$W/$k/web/qr"; cp "$REPO/qr/index.html" "$W/$k/web/qr/index.html"
  [ -f "$REPO/waiter/index.html" ] && cp "$REPO/waiter/index.html" "$W/$k/web/waiter/index.html"
  python3 "$REPO/webview2/tools/make_manifest_r.py" "$W/$k" "$KEY"
done
cd "$REPO/webview2/nsis"
makensis -V1 -INPUTCHARSET UTF8 "-DVER=$VER" "-DSRC=$W/full" restaurant.nsi
makensis -V1 -INPUTCHARSET UTF8 -DDEMO=1 "-DVER=$VER" "-DSRC=$W/demo" restaurant.nsi
mv Dalala-Restaurant-*Setup-*-WebView2.exe "$OUT"/
echo "done -> $OUT (set VER in restaurant.nsi to $VER first)"
