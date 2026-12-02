#!/bin/bash
# ============================================================
# Vision — Mac Build Script
# Run this script to build a fresh .app, .dmg, and .zip
# Usage: bash build_mac.sh [version]
# Example: bash build_mac.sh 1.2.0
# ============================================================

set -e  # Exit on any error

VERSION=${1:-"1.2.0"}
APP_NAME="Vision"
BUNDLE_ID="com.bishalsarkar.vision"
REPO="bishalsarkar246800-spec/Vision"

echo ""
echo "🚀 Vision Mac Build Script"
echo "   Version: v$VERSION"
echo "============================================"

# Step 1: Clean previous builds
echo ""
echo "🧹 Step 1: Cleaning old build artifacts..."
rm -rf build dist __pycache__ *.spec
rm -rf "$HOME/Library/Application Support/pyinstaller"
echo "   ✅ Clean done"

# Step 2: PyInstaller build
echo ""
echo "🔨 Step 2: Building Vision.app with PyInstaller..."
PYINSTALLER_CONFIG_DIR=/tmp/pyinstaller_cache \
python3 -m PyInstaller \
  --noconfirm \
  --onedir \
  --windowed \
  --name "$APP_NAME" \
  --icon="assets/Vision.icns" \
  --add-data "index.html:." \
  --add-data "assets:assets" \
  --osx-bundle-identifier "$BUNDLE_ID" \
  gui_app.py
echo "   ✅ App built"

# Step 3: Inject Info.plist
echo ""
echo "📋 Step 3: Injecting Info.plist..."
cp Info.plist "dist/$APP_NAME.app/Contents/Info.plist"
echo "   ✅ Info.plist injected"

# Step 4: Code sign (without App Sandbox so in-app self-updater can replace the bundle on direct DMG/GitHub installs)
echo ""
echo "✍️  Step 4: Code signing (ad-hoc, hardened runtime)..."
codesign \
  --deep --force --verify --verbose \
  --options runtime \
  --sign - \
  "dist/$APP_NAME.app"
echo "   ✅ Signed"

# Step 5: Create ZIP
echo ""
echo "🗜️  Step 5: Creating ZIP..."
ZIP_NAME="${APP_NAME}-macOS-v${VERSION}.zip"
zip -r -y "dist/$ZIP_NAME" "dist/$APP_NAME.app"
echo "   ✅ ZIP: dist/$ZIP_NAME ($(du -sh "dist/$ZIP_NAME" | cut -f1))"

# Step 6: Create DMG
echo ""
echo "💿 Step 6: Creating DMG..."
DMG_NAME="${APP_NAME}-macOS-Installer.dmg"
hdiutil create \
  -volname "$APP_NAME" \
  -srcfolder "dist/$APP_NAME.app" \
  -ov -format UDZO \
  "dist/$DMG_NAME"
echo "   ✅ DMG: dist/$DMG_NAME ($(du -sh "dist/$DMG_NAME" | cut -f1))"

# Step 7: PKG for App Store
echo ""
echo "📦 Step 7: Building .pkg for Mac App Store..."
productbuild \
  --component "dist/$APP_NAME.app" /Applications \
  "dist/$APP_NAME.pkg"
echo "   ✅ PKG: dist/$APP_NAME.pkg"

echo ""
echo "============================================"
echo "✅ ALL DONE! Build artifacts in dist/:"
ls -lh dist/*.dmg dist/*.zip dist/*.pkg 2>/dev/null
echo ""
echo "👉 To upload to GitHub Release v$VERSION, run:"
echo "   gh release upload v$VERSION dist/$DMG_NAME dist/$ZIP_NAME --clobber --repo $REPO"
echo ""
