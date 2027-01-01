#!/bin/sh
# Builds dist/capy-nano-tts-v0.3.0.zip: the package, the offline demo and the documents. Run: npm run zip
set -e
cd "$(dirname "$0")/.."
V=$(node -p 'require("./package.json").version'); N=capy-nano-tts-v$V; D=dist/$N
rm -rf "$D" "dist/$N.zip"; mkdir -p "$D/docs"
cp -R capy test package.json README.md MODEL_CARD.md CHANGELOG.md CITATION.cff LICENSE NOTICE.md "$D/"
mkdir "$D/THIRD_PARTY_LICENSES"; cp THIRD_PARTY_LICENSES/README.md THIRD_PARTY_LICENSES/CC-BY-4.0.txt THIRD_PARTY_LICENSES/misaki-js-NOTICE.txt "$D/THIRD_PARTY_LICENSES/"
for f in index.html about.html app-v03.js feedback.js show.js styles-v03.css sw.js prompts.json serve.py favicon.svg audio assets capy; do cp -R "docs/$f" "$D/docs/"; done
rm -f "$D/docs/assets/hero-banner-v025.jpg" "$D/docs/assets/live-preview.png" "$D/docs/assets/capybara.svg"
# The listening test stays on the web site, so its links point there.
sed -i.bak 's|href="listen/|href="https://redeian.github.io/capy-nano-tts/listen/|g' "$D/docs/index.html" && rm "$D/docs/index.html.bak"
find "$D" \( -name .DS_Store -o -name __pycache__ \) -prune -exec rm -rf {} +
(cd dist && zip -qrX "$N.zip" "$N"); rm -rf "$D"; ls -l "dist/$N.zip"
