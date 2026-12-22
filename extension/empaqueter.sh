#!/usr/bin/env bash
# Fabrique dist/noirci-chrome.zip et dist/noirci-firefox.zip (Chrome et Edge
# prennent le premier). Sans tests, sans outils, sans node_modules.
set -euo pipefail
cd "$(dirname "$0")"

node preparer.js
rm -rf ./dist
mkdir -p dist/chrome dist/firefox

for cible in chrome firefox; do
  cp -R manifest.json _locales src icones donnees vendor "dist/$cible/"
  rm "dist/$cible/icones/128.svg"
  cp ../LICENSE "dist/$cible/LICENSE"
done
rm dist/firefox/src/hors_ecran.html dist/firefox/src/hors_ecran.js

# Firefox : pas de service worker ni de document invisible, une page
# d'arriere-plan qui cree elle-meme le fil ; pas d'isolation multi-fils.
node -e '
const fs = require("node:fs");
const f = "dist/firefox/manifest.json";
const m = JSON.parse(fs.readFileSync(f, "utf8"));
m.background = { scripts: ["src/arriere_plan.js"], type: "module" };
m.permissions = m.permissions.filter((p) => p !== "offscreen");
delete m.minimum_chrome_version;
delete m.cross_origin_embedder_policy;
delete m.cross_origin_opener_policy;
m.browser_specific_settings = { gecko: {
  id: "noirci@5000.dev",
  strict_min_version: "128.0",
  data_collection_permissions: { required: ["none"] },
} };
fs.writeFileSync(f, JSON.stringify(m, null, 2) + "\n");
'

for cible in chrome firefox; do
  # zipfile de Python : `zip` n'est pas installe partout
  python3 -m zipfile -c "dist/noirci-$cible.zip" "dist/$cible"/*
done
ls -l dist/*.zip
