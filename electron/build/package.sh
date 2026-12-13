#!/bin/bash
# Builds electron/dist/Local Agency-darwin-arm64/Local Agency.app (icon + project path baked in).
set -e
cd "$(dirname "$0")/.."
ROOT="$(cd .. && pwd)"
(cd build && python3 make_icon.py && iconutil -c icns icon.iconset -o icon.icns)
npx @electron/packager . "Local Agency" --platform=darwin --arch=arm64 --icon=build/icon.icns --out=dist --overwrite \
  --ignore='^/(dist|build)' --app-bundle-id=local.agency.dashboard
printf '%s' "$ROOT" > "dist/Local Agency-darwin-arm64/Local Agency.app/Contents/Resources/root.txt"
echo "Built: $PWD/dist/Local Agency-darwin-arm64/Local Agency.app"
