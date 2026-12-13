#!/bin/bash
# Double-click to open the Local Agency desktop app.
cd "$(dirname "$0")/electron" && { [ -d node_modules ] || /opt/homebrew/bin/npm install; } && exec /opt/homebrew/bin/npm start
