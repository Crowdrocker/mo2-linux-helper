#!/usr/bin/env bash
# Build the Tauri frontend bundle.
#
# The web build (uvicorn) serves index.html from / and assets from /static/.
# Tauri serves the whole bundle from the app's asset protocol at the root, so
# we copy static/* to dist/ and rewrite the absolute /static/ prefixes.
set -euo pipefail
cd "$(dirname "$0")/.."

SRC="static"
OUT="dist"

rm -rf "$OUT"
mkdir -p "$OUT"
cp -r "$SRC"/. "$OUT"/

# Rewrite /static/... -> .../  in HTML and CSS so the bundle is root-relative.
find "$OUT" -type f \( -name '*.html' -o -name '*.css' -o -name '*.js' \) -print0 \
  | xargs -0 sed -i \
      -e 's#href="/static/#href="#g' \
      -e 's#src="/static/#src="#g' \
      -e 's#url("/static/#url("#g' \
      -e "s#url('/static/#url('#g" \
      -e 's#"/static/img/#"img/#g' \
      -e "s#'/static/img/#'img/#g"

echo "◈ dist/ built ($(find "$OUT" -type f | wc -l) files)"
