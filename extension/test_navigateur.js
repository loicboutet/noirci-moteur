#!/usr/bin/env node
// Chargement REEL de l'extension empaquetee dans Chromium : telechargement du
// modele, masquage et restauration dans la fenetre et sur une page de
// discussion, usage hors ligne, fichier falsifie refuse.
//
//   ./empaqueter.sh && node test_navigateur.js [--captures dossier]
//        [--parite jeu.jsonl=predictions.jsonl ...]
//
// CHROMIUM=/chemin/vers/chrome si le navigateur de Playwright n'est pas la.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const http = require("node:http");
const path = require("node:path");
const { chromium } = require("playwright");
const { predire } = require("./parite.js");

const args = process.argv.slice(2);
const iCaptures = args.indexOf("--captures");
const TRAVAIL = path.resolve(iCaptures < 0 ? "dist/essais" : args[iCaptures + 1]);
const PARITES = args.flatMap((a, i) => (a === "--parite" ? [args[i + 1].split("=")] : []));
const EXTENSION = path.join(__dirname, "dist", "chrome");
const PAGE = fs.readFileSync(path.join(__dirname, "test_page", "discussion.html"), "utf8");
const capture = (page, nom) => page.screenshot({ path: path.join(TRAVAIL, `${nom}.png`), fullPage: true });

const TEXTE = "Bonjour, Claire Baudry de Vernet Industries m'a relancé hier. " +
  "Julien Marchetti (Atelier Sorelia) attend le devis de 4 200 € avant le 12 mars 2027. " +
  "Son mail : j.marchetti@sorelia.fr, NIR 1 85 07 75 108 123 45.";
const NOMS = ["Claire", "Baudry", "Vernet", "Marchetti", "Sorelia"];
const mesures = {};

async function ouvrir(profil, extension, options = []) {
  const contexte = await chromium.launchPersistentContext(profil, {
    executablePath: process.env.CHROMIUM || undefined,
    channel: process.env.CHROMIUM ? undefined : "chromium",
    headless: true,
    viewport: { width: 900, height: 760 },
    args: [`--disable-extensions-except=${extension}`, `--load-extension=${extension}`, ...options],
  });
  await contexte.route(/^https:\/\/(chatgpt\.com|chat\.mistral\.ai)\//, (route) =>
    route.fulfill({ contentType: "text/html; charset=utf-8", body: PAGE }));
  const service = contexte.serviceWorkers()[0] || await contexte.waitForEvent("serviceworker");
  return { contexte, base: `chrome-extension://${new URL(service.url()).host}` };
}

async function fenetre(contexte, base) {
  const page = await contexte.newPage();
  const erreurs = [];
  page.on("pageerror", (e) => erreurs.push(e.message));
  await page.setViewportSize({ width: 392, height: 900 });
  await page.goto(`${base}/src/fenetre.html`);
  await page.waitForFunction(() => document.getElementById("etat-modele").dataset.etat);
  return { page, erreurs };
}

const etat = (page) => page.evaluate(async () => (await chrome.runtime.sendMessage({ type: "etat" })).resultat);

async function masquer(page, texte) {
  await page.fill("#entree", texte);
  await page.click("#masquer");
  await page.waitForSelector("#resultat:not([hidden])", { timeout: 180000 });
  return page.inputValue("#sortie");
}

async function discussion(contexte, adresse, nom) {
  const page = await contexte.newPage();
  await page.goto(adresse);
  const champ = page.locator('[contenteditable="true"], textarea').first();
  const lire = () => champ.evaluate((c) => c.value ?? c.innerText);
  await champ.fill(TEXTE);
  await page.waitForSelector(".noirci-action:visible", { timeout: 120000 });
  assert.equal(await lire(), TEXTE, "rien n'est masque sans l'accord de l'utilisateur");
  await capture(page, `${nom}-1-signalement`);
  await page.click(".noirci-action");
  await page.waitForFunction(() => /remplacées? par des jetons/.test(document.querySelector(".noirci-message").textContent),
    null, { timeout: 120000 });
  const masque = await lire();
  for (const mot of NOMS) assert.ok(!masque.includes(mot), `${mot} est reste dans le champ`);
  await capture(page, `${nom}-2-masque`);

  // la reponse reprend les jetons du champ, l'un d'eux en gras
  const jetons = masque.match(/\b(?:PERSON|COMPANY|CITY)_\d+\b/g);
  await page.evaluate(([premier, ...autres]) => window.repondre(
    `<p>Je prépare la relance pour <strong>${premier}</strong>, puis ${autres.join(", ")}.</p>`), jetons);
  await page.waitForFunction(() => document.querySelector("#fil").innerText.includes("Claire Baudry"));
  const reponse = await page.locator("#fil").innerText();
  for (const mot of NOMS) assert.ok(reponse.includes(mot), `${mot} non restaure : ${reponse}`);
  assert.equal(await lire(), masque, "le champ de saisie ne doit jamais etre restaure");
  await capture(page, `${nom}-3-restaure`);
  await page.close();
}

async function fichierFalsifie() {
  const copie = path.join(TRAVAIL, "ext-falsifiee");
  fs.cpSync(EXTENSION, copie, { recursive: true });
  const serveur = http.createServer((q, r) => {
    r.writeHead(200, { "access-control-allow-origin": "*", "cross-origin-resource-policy": "cross-origin" });
    r.end("faux modele\n");
  });
  await new Promise((r) => serveur.listen(0, "127.0.0.1", r));
  const config = path.join(copie, "src", "config_modele.js");
  fs.writeFileSync(config, fs.readFileSync(config, "utf8")
    .replace(/url: "[^"]+"/, `url: "http://127.0.0.1:${serveur.address().port}/"`)
    .replace(/taille: \d+/g, "taille: 12"));
  const { contexte, base } = await ouvrir(path.join(TRAVAIL, "profil-falsifie"), copie);
  const { page } = await fenetre(contexte, base);
  await page.click("#telecharger");
  await page.waitForFunction(() => document.getElementById("etat-modele").textContent.includes("empreinte"));
  assert.equal((await etat(page)).etat, "absent");
  await capture(page, "fenetre-fichier-refuse");
  await contexte.close();
  serveur.close();
}

(async () => {
  for (const d of ["profil", "profil-falsifie", "ext-falsifiee"]) {
    fs.rmSync(path.join(TRAVAIL, d), { recursive: true, force: true });
  }
  fs.mkdirSync(TRAVAIL, { recursive: true });
  const profil = path.join(TRAVAIL, "profil");
  const etape = (t) => console.log(`  ok   ${t}`);
  let { contexte, base } = await ouvrir(profil, EXTENSION);
  let { page, erreurs } = await fenetre(contexte, base);

  assert.equal((await etat(page)).etat, "absent");
  const sans = await masquer(page, TEXTE);
  assert.ok(sans.includes("Claire Baudry") && sans.includes("EMAIL_1") && sans.includes("NIR"));
  assert.ok((await page.locator("#alerte-resultat").innerText()).includes("ne sont pas masqués"));
  await capture(page, "fenetre-1-sans-modele");
  await page.click("#oublier");
  etape("sans modele : les motifs tournent et la fenetre dit que les noms restent");

  let depart = Date.now();
  await page.click("#telecharger");
  await page.waitForFunction(() => {
    const p = document.getElementById("progression");
    return !p.hidden && p.value > 0.15;
  }, null, { timeout: 600000, polling: 100 }).then(() => capture(page, "fenetre-2-telechargement"));
  await page.waitForFunction(() => document.getElementById("etat-modele").dataset.etat === "pret",
    null, { timeout: 600000 });
  mesures.telechargement_s = (Date.now() - depart) / 1000;
  etape(`modele telecharge et verifie (${mesures.telechargement_s.toFixed(0)} s)`);

  depart = Date.now();
  const masque = await masquer(page, TEXTE);
  mesures.premier_masquage_s = (Date.now() - depart) / 1000;
  for (const mot of NOMS) assert.ok(!masque.includes(mot), `${mot} : ${masque}`);
  const e = await etat(page);
  for (const clair of ["4 200 €", "12 mars 2027"]) assert.ok(masque.includes(clair), `${clair} : ${masque}`);
  await page.check("#dates-montants");
  const complet = await masquer(page, TEXTE);
  assert.ok(!/4 200|12 mars/.test(complet), complet);
  await capture(page, "fenetre-dates-montants");
  await page.uncheck("#dates-montants");
  etape("dates et montants en clair, masques quand la case est cochee");
  Object.assign(mesures, { moteur: e.moteur, fils: e.fils, chargement_ms: e.tempsChargement, inference_texte_court_ms: e.dernierTemps });
  await page.click("#bloc-restaurer summary");
  await page.fill("#reponse", masque);
  await page.click("#restaurer");
  await page.waitForFunction(() => document.getElementById("restaure").value);
  assert.equal(await page.inputValue("#restaure"), TEXTE);
  await capture(page, "fenetre-3-masque-restaure");
  assert.deepEqual(erreurs, []);
  etape("fenetre : noms et societes masques, puis texte restaure a l'identique");

  await discussion(contexte, "https://chatgpt.com/", "editeur-riche");
  await page.click("#oublier");
  await discussion(contexte, "https://chat.mistral.ai/?champ=textarea", "zone-texte");
  etape("pages de discussion : signalement, masquage sur accord, reponse restauree");

  const long = Array(12).fill(TEXTE).join("\n");
  await masquer(page, long);
  mesures.inference_texte_long = { caracteres: long.length, ms: (await etat(page)).dernierTemps };
  await contexte.close();

  // meme profil, reseau coupe : un mandataire qui n'existe pas
  ({ contexte, base } = await ouvrir(profil, EXTENSION, ["--proxy-server=http://127.0.0.1:9"]));
  ({ page, erreurs } = await fenetre(contexte, base));
  assert.equal((await etat(page)).etat, "pret");
  await page.click("#oublier");
  depart = Date.now();
  const horsLigne = await masquer(page, TEXTE);
  mesures.relance_hors_ligne_premier_masquage_s = (Date.now() - depart) / 1000;
  mesures.relance_chargement_ms = (await etat(page)).tempsChargement;
  for (const mot of NOMS) assert.ok(!horsLigne.includes(mot));
  await capture(page, "fenetre-4-hors-ligne");
  etape("hors ligne : le modele garde en cache masque les noms");

  for (const [jeu, sortie] of PARITES) {
    const docs = fs.readFileSync(jeu, "utf8").split("\n").filter((l) => l.trim()).map((l) => JSON.parse(l));
    const vocabulaire = fs.readFileSync(path.join(__dirname, "..", "data", "vocabulaire.txt"), "utf8");
    await page.evaluate((v) => chrome.storage.local.set({ vocabulaire: v, table: {} }), vocabulaire);
    const lignes = [];
    const temps = [];
    depart = Date.now();
    for (const doc of docs) {
      const r = await page.evaluate(async (texte) =>
        chrome.runtime.sendMessage({ type: "analyser", texte }), doc.text);
      assert.ok(r.resultat.noms && !r.resultat.erreurs.length, JSON.stringify(r.resultat.erreurs));
      temps.push(r.resultat.temps);
      lignes.push(JSON.stringify(predire(doc.id, doc.text, r.resultat.spans)));
    }
    fs.writeFileSync(sortie, lignes.join("\n") + "\n");
    temps.sort((a, b) => a - b);
    mesures[`parite ${path.basename(jeu)}`] = {
      documents: docs.length,
      total_s: (Date.now() - depart) / 1000,
      median_ms: temps[temps.length >> 1],
      p95_ms: temps[Math.floor(temps.length * 0.95)],
    };
    etape(`predictions du navigateur : ${path.basename(sortie)}`);
  }
  await contexte.close();

  await fichierFalsifie();
  etape("un fichier a l'empreinte fausse est refuse");

  console.log(JSON.stringify(mesures, null, 1));
})().catch((e) => { console.error(e); process.exit(1); });
