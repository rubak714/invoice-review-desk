#!/usr/bin/env bash
# Code written by Claude (AI). Idea and direction: Rubaiya.
# Put the website together in the folder _site. Needs npm, only to download Pyodide.
#
# Pyodide is Python for the browser. It is copied into the website and not loaded from another
# server, so nobody else learns who visits the page.
set -euo pipefail
cd "$(dirname "$0")/.."

# Always the same version, so that the website does not change by surprise.
PYODIDE=314.0.8
# Start with an empty folder every time.
rm -rf _site
mkdir -p _site/pyodide _site/reviewdesk

# First the page itself.
cp website/index.html website/play.css website/play.js _site/
# Then the look of the app, so that both look like one family.
cp src/reviewdesk/static/style.css src/reviewdesk/static/icon.svg _site/

# The browser gets an empty __init__.py, because the real one starts Flask.
touch _site/reviewdesk/__init__.py
for module in models money einvoice intake rules playground; do
  cp "src/reviewdesk/$module.py" _site/reviewdesk/
done

# Get Python for the browser and put it next to the page.
download=$(mktemp -d)
trap 'rm -rf "$download"' EXIT
npm pack --silent --pack-destination "$download" "pyodide@$PYODIDE" > /dev/null
tar -xzf "$download/pyodide-$PYODIDE.tgz" -C "$download"
# Take only the five files that are really needed.
for file in pyodide.mjs pyodide.asm.mjs pyodide.asm.wasm pyodide-lock.json python_stdlib.zip; do
  cp "$download/package/$file" _site/pyodide/
done
echo "Ready. Look at it with: python -m http.server --directory _site 8081"
