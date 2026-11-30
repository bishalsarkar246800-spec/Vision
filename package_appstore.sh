#!/usr/bin/env bash
set -e

# ==============================================================================
# Vision — Mac App Store Packaging Script
# ==============================================================================
# Usage:
#   ./package_appstore.sh "Your Apple Developer Team Name or ID"
# ==============================================================================

TEAM_NAME="$1"

echo "==> 1. Compiling Vision.app with PyInstaller..."
pyinstaller --noconfirm --onedir --windowed \
  --name "Vision" \
  --icon="assets/Vision.icns" \
  --add-data "index.html:." \
  --add-data "assets:assets" \
  --osx-bundle-identifier "com.bishalsarkar.vision" \
  gui_app.py

echo "==> 2. Installing Apple-Compliant Info.plist..."
cp Info.plist dist/Vision.app/Contents/Info.plist

if [ -n "$TEAM_NAME" ]; then
  echo "==> 3. Signing with Apple Developer ID: $TEAM_NAME..."
  codesign --deep --force --verify --verbose \
    --options runtime \
    --entitlements entitlements.plist \
    --sign "3rd Party Mac Developer Application: $TEAM_NAME" \
    dist/Vision.app

  echo "==> 4. Building Signed .pkg Installer for App Store Connect..."
  productbuild --component dist/Vision.app /Applications \
    --sign "3rd Party Mac Developer Installer: $TEAM_NAME" \
    dist/Vision.pkg
else
  echo "==> 3. Signing with Hardened Runtime & App Sandbox (Local)..."
  codesign --deep --force --verify --verbose \
    --options runtime \
    --entitlements entitlements.plist \
    --sign - \
    dist/Vision.app

  echo "==> 4. Packaging component into dist/Vision.pkg..."
  productbuild --component dist/Vision.app /Applications dist/Vision.pkg
fi

echo "==> Complete! App Store package ready at: dist/Vision.pkg"
