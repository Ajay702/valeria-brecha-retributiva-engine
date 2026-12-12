#!/bin/sh
# Engine unit + golden tests, a 40-company benchmark that fails on regression, and the UI build.
set -e
cd "$(dirname "$0")"
(cd engine && python3 -m unittest discover -s tests -t .)
(cd engine && python3 -m brecha.cli bench --quick --check)
[ -d node_modules ] || npm install
npm run build
