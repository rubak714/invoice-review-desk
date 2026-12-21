#!/usr/bin/env bash
# Code written by Claude (AI). Idea and direction: Rubaiya.
# Put the website together in the folder _site. Needs npm, only to download Pyodide.
#
# Pyodide is Python for the browser. It is copied into the website and not loaded from another
# server, so nobody else learns who visits the page.
set -euo pipefail
cd "$(dirname "$0")/.."

PYODIDE=314.0.8
rm -rf _site
mkdir -p _site/pyodide _site/reviewdesk

cp website/index.html website/play.css website/play.js _site/
cp src/reviewdesk/static/style.css src/reviewdesk/static/icon.svg _site/

# The browser gets an empty __init__.py, because the real one starts Flask.
touch _site/reviewdesk/__init__.py
for module in models money einvoice intake rules playground; do
  cp "src/reviewdesk/$module.py" _site/reviewdesk/
done

download=$(mktemp -d)
trap 'rm -rf "$download"' EXIT
npm pack --silent --pack-destination "$download" "pyodide@$PYODIDE" > /dev/null
tar -xzf "$download/pyodide-$PYODIDE.tgz" -C "$download"
for file in pyodide.mjs pyodide.asm.mjs pyodide.asm.wasm pyodide-lock.json python_stdlib.zip; do
  cp "$download/package/$file" _site/pyodide/
done
echo "Ready. Look at it with: python -m http.server --directory _site 8081"
