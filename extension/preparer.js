#!/usr/bin/env node
// Copie dans l'extension ce qu'elle embarque sans le versionner : les listes
// de data/ et les fichiers d'onnxruntime-web (Manifest V3 interdit tout code
// distant). A lancer apres `npm install`.
const fs = require("node:fs");
const path = require("node:path");

const ici = __dirname;
const copies = {
  donnees: ["gazetteer_communes.txt", "tools_grand_public.txt"]
    .map((n) => path.join(ici, "..", "data", n)),
  vendor: ["ort.webgpu.min.mjs", "ort-wasm-simd-threaded.asyncify.mjs", "ort-wasm-simd-threaded.asyncify.wasm"]
    .map((n) => path.join(ici, "node_modules", "onnxruntime-web", "dist", n)),
};
for (const [dossier, fichiers] of Object.entries(copies)) {
  // repart de zero : un fichier d'une ancienne version partirait dans le paquet
  fs.rmSync(path.join(ici, dossier), { recursive: true, force: true });
  fs.mkdirSync(path.join(ici, dossier), { recursive: true });
  for (const f of fichiers) fs.copyFileSync(f, path.join(ici, dossier, path.basename(f)));
}
console.log("donnees/ et vendor/ prets : l'extension peut etre chargee");
