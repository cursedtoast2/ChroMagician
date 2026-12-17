#!/bin/sh
# Run from flutter/ after dart run tool/build_desktop.dart. No hardware required.
set -eu
export PATH=/usr/bin:/bin
tmp=$(mktemp -d "${TMPDIR:-/tmp}/ChroMagician test.XXXXXX")
trap 'rm -rf "$tmp"' EXIT
ditto build/macos/Build/Products/Release/ChroMagician.app "$tmp/ChroMagician.app"
cd "$tmp"
codesign --verify --deep --strict ChroMagician.app
cd ChroMagician.app/Contents
tools=Resources/firmware/tools
test -f Resources/firmware/manifest.json
test -f Resources/firmware/licenses/libusb.txt
for binary in MacOS/ChroMagician Helpers/chromatic-backup "$tools"/*; do
    lipo "$binary" -verify_arch "$(uname -m)"
    codesign --verify --strict "$binary"
done
Helpers/chromatic-backup --devices --json | grep '"event":"devices"'
"$tools/esptool" version
"$tools/openFPGALoader" --version
"$tools/openFPGALoader" --list-cables | grep gwu2x
"$tools/openFPGALoader" --list-fpga | grep GW5A-25
"$tools/openFPGALoader" --scan-usb
