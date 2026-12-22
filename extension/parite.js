#!/usr/bin/env node
// Predictions du moteur JavaScript sur un JSONL {id, text}, au format du
// harness : {id, entities:[{start, end, type, value}]}, positions en POINTS
// DE CODE comme en Python.
//
//   node parite.js jeu.jsonl --modele ../models/noirci [--sortie pred.jsonl]
//        [--fenetre 380] [--vocabulaire ../data/vocabulaire.txt] [--web] [--fils 1]
//
// --web : onnxruntime-web (les memes noyaux WASM que le navigateur) au lieu
// de onnxruntime-node. Sans --modele : la chaine sans reconnaissance des noms.
const fs = require("node:fs");
const path = require("node:path");
const Noirci = require("./src/moteur.js");
const Ner = require("./src/ner.js");
const { creerTokeniseur } = require("./src/tokeniseur.js");
const CONFIG = require("./src/config_modele.js");

const donnee = (nom) => path.join(__dirname, "..", "data", nom);

function chargerDonnees(vocabulaire) {
  const lire = (p) => fs.readFileSync(p, "utf8");
  Noirci.configurer({
    communes: lire(donnee("gazetteer_communes.txt")),
    outils: lire(donnee("tools_grand_public.txt")),
    vocabulaire: vocabulaire && fs.existsSync(vocabulaire) ? lire(vocabulaire) : "",
  });
}

async function chargerModele(dossier, { fenetre = CONFIG.fenetre, web = false, fils = 1 } = {}) {
  const ort = web ? require("onnxruntime-web") : require("onnxruntime-node");
  if (web) ort.env.wasm.numThreads = fils;
  const poids = path.join(dossier, CONFIG.fichiers.poids.nom);
  const session = await ort.InferenceSession.create(web ? fs.readFileSync(poids) : poids,
    web ? { executionProviders: ["wasm"] } : { intraOpNumThreads: fils });
  const json = (f) => JSON.parse(fs.readFileSync(path.join(dossier, f), "utf8"));
  return Ner.creerNer({
    tokeniseur: creerTokeniseur(json(CONFIG.fichiers.tokeniseur.nom)),
    inferer: Ner.inferenceOrt(ort, session),
    etiquettes: json(CONFIG.fichiers.etiquettes.nom).id2label,
    fenetre,
    equivalences: CONFIG.equivalences,
  });
}

// position UTF-16 -> position en points de code
function enPointsDeCode(texte) {
  const table = new Array(texte.length + 1);
  let n = 0;
  for (let i = 0; i < texte.length; i++) {
    table[i] = n;
    const c = texte.charCodeAt(i);
    if (!(c >= 0xd800 && c <= 0xdbff && (texte.charCodeAt(i + 1) & 0xfc00) === 0xdc00)) n++;
  }
  table[texte.length] = n;
  return table;
}

function predire(id, texte, spans) {
  const cp = enPointsDeCode(texte);
  return { id, entities: spans.map((s) => ({ start: cp[s.debut], end: cp[s.fin], type: s.type, value: s.valeur })) };
}

async function principal() {
  const args = process.argv.slice(2);
  const option = (nom, defaut) => {
    const i = args.indexOf(nom);
    return i < 0 ? defaut : args.splice(i, 2)[1];
  };
  const web = args.includes("--web");
  if (web) args.splice(args.indexOf("--web"), 1);
  const dossier = option("--modele");
  const sortie = option("--sortie");
  const fenetre = Number(option("--fenetre", CONFIG.fenetre));
  const vocabulaire = option("--vocabulaire", donnee("vocabulaire.txt"));
  const fils = Number(option("--fils", 1));
  if (args.length !== 1) throw new Error("usage : node parite.js jeu.jsonl [--modele dossier] [--sortie fichier]");

  chargerDonnees(vocabulaire);
  const modele = dossier ? await chargerModele(dossier, { fenetre, web, fils }) : null;
  const lignes = [];
  const erreurs = new Set();
  const depart = Date.now();
  for (const ligne of fs.readFileSync(args[0], "utf8").split("\n")) {
    if (!ligne.trim()) continue;
    const doc = JSON.parse(ligne);
    const r = await Noirci.analyser(doc.text, modele);
    for (const e of r.erreurs) erreurs.add(e);
    lignes.push(JSON.stringify(predire(doc.id, doc.text, r.spans)));
  }
  const texte = lignes.join("\n") + "\n";
  if (sortie) fs.writeFileSync(sortie, texte);
  else process.stdout.write(texte);
  process.stderr.write(`${lignes.length} documents en ${((Date.now() - depart) / 1000).toFixed(1)} s\n`);
  for (const e of erreurs) process.stderr.write(`ERREUR ${e}\n`);
  process.exit(erreurs.size ? 1 : 0);
}

if (require.main === module) principal().catch((e) => { console.error(e.message); process.exit(1); });

module.exports = { chargerDonnees, chargerModele, predire };
