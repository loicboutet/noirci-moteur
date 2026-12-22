#!/usr/bin/env node
// Compare le tokeniseur JavaScript a la bibliotheque Python. Entree : un JSONL
// {text, ids, off} produit par `tokenizers` (positions en points de code).
//   node parite_tokeniseur.js reference.jsonl tokenizer.json
const fs = require("node:fs");
const { creerTokeniseur } = require("./src/tokeniseur.js");

const [reference, definition] = process.argv.slice(2);
const tokeniseur = creerTokeniseur(JSON.parse(fs.readFileSync(definition, "utf8")));
let docs = 0, ecartsIds = 0, ecartsPositions = 0, tokens = 0;
for (const ligne of fs.readFileSync(reference, "utf8").split("\n")) {
  if (!ligne) continue;
  const { text, ids, off } = JSON.parse(ligne);
  const cars = [...text];
  const u16 = [0];
  for (const c of cars) u16.push(u16[u16.length - 1] + c.length);
  const r = tokeniseur.encoder(text);
  docs++;
  tokens += ids.length;
  if (r.ids.join() !== ids.join()) {
    if (ecartsIds++ < 5) console.log("ids", JSON.stringify(text.slice(0, 120)), ids.slice(0, 40).join(), r.ids.slice(0, 40).join());
    continue;
  }
  const faux = off.findIndex(([a, b], i) => r.positions[i][0] !== u16[a] || r.positions[i][1] !== u16[b]);
  if (faux >= 0 && ecartsPositions++ < 5) {
    console.log("positions", JSON.stringify(text.slice(Math.max(0, u16[off[faux][0]] - 10), u16[off[faux][1]] + 10)), off[faux], r.positions[faux]);
  }
}
console.log(`${docs} textes, ${tokens} tokens : ${ecartsIds} ecarts d'identifiants, ${ecartsPositions} ecarts de positions`);
process.exit(ecartsIds || ecartsPositions ? 1 : 0);
