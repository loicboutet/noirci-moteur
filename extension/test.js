// Tests du moteur de l'extension. Quatrieme implementation apres Python,
// Ruby et Rust : sans filet, elle divergerait au premier correctif.
const assert = require("node:assert/strict");
const N = require("./src/moteur.js");
const Ner = require("./src/ner.js");
const P = require("./src/py.js");
const { chargerDonnees, predire } = require("./parite.js");
const VECTEURS = require("./test_vecteurs.json");

chargerDonnees();             // les listes de data/, sans vocabulaire

let passes = 0;
const liste = [];
const cas = (nom, fn) => liste.push([nom, fn]);
const types = (t) => N.detecter(t).map((s) => `${s.type}:${s.valeur}`);

cas("les cles de controle valides sont acceptees", () => {
  assert.ok(types("SIRET 316 053 057 04008").includes("SIRET:316 053 057 04008"));
  assert.ok(types("IBAN FR7682113815635002643542726").some((t) => t.startsWith("IBAN:")));
  assert.ok(types("TVA FR18 889076394").some((t) => t.startsWith("TVA:")));
});

cas("une cle de controle fausse est rejetee", () => {
  assert.ok(!types("numero 316 053 057 04009").some((t) => t.startsWith("SIRET:")));
  assert.ok(!types("compte FR7682113815635002643542727").some((t) => t.startsWith("IBAN:")));
});

// Le bug : « Cannot mix BigInt and other types » faisait planter detecter()
// en entier, donc RIEN n'etait masque.
cas("un numero de securite sociale ne fait pas tout planter", () => {
  const texte = "NIR 1 85 07 75 108 123 45, ecrire a claire@exemple-metier.fr";
  assert.doesNotThrow(() => N.detecter(texte));
  assert.ok(types(texte).includes("EMAIL:claire@exemple-metier.fr"));
});

cas("les validateurs rendent les memes verdicts que bench/pii/checksums.py", () => {
  for (const [type, valeur, valide] of VECTEURS) {
    const trouve = N.detecter(`ref. ${valeur} fin`).some((s) => s.type === type && s.valeur === valeur);
    // un SIRET ou une carte invalides peuvent rester sous un autre type
    assert.equal(trouve, valide, `${type} ${valeur}`);
  }
});

cas("les secrets d'un developpeur sont attrapes", () => {
  assert.ok(types("cle AKIAIOSFODNN7EXAMPLE").some((t) => t.startsWith("SECRET:")));
  assert.ok(types("token ghp_AbCdEfGhIjKlMnOpQrStUvWxYz0123456789").some((t) => t.startsWith("SECRET:")));
});

cas("une adresse electronique n'est pas decoupee en morceaux", () => {
  assert.deepEqual(types("ecrire a claire@exemple-metier.fr"), ["EMAIL:claire@exemple-metier.fr"]);
});

cas("l'aller-retour rend le texte a l'identique", () => {
  const texte = "Contact c.baudry@exemple-metier.fr au 06 12 34 56 78, IBAN FR7682113815635002643542726.";
  const m = N.masquer(texte);
  assert.ok(!m.texte.includes("c.baudry@exemple-metier.fr"));
  assert.equal(N.restaurer(m.texte, m.jetons).texte, texte);
});

cas("une meme personne garde le meme jeton", () => {
  const m = N.masquer("M. Baudry a signe. Mme Baudry aussi. Dr Baudry confirme.");
  assert.equal(m.nombre, 1, "trois mentions, un seul jeton");
});

cas("un second masquage ne reutilise pas les jetons du premier", () => {
  const a = N.masquer("Ecrire a claire@exemple-metier.fr");
  const b = N.masquer("Ecrire a paul@exemple-metier.fr ou claire@exemple-metier.fr", a.jetons);
  assert.equal(b.texte, "Ecrire a EMAIL_2 ou EMAIL_1");
  assert.equal(b.jetons.EMAIL_1, "claire@exemple-metier.fr");
});

cas("un jeton deja ecrit dans le texte n'est pas attribue", () => {
  assert.equal(N.masquer("EMAIL_1 vaut claire@exemple-metier.fr").texte, "EMAIL_1 vaut EMAIL_2");
});

cas("le gras markdown ne gene pas la restauration", () => {
  const m = N.masquer("Ecrire a c.baudry@exemple-metier.fr");
  const r = N.restaurer("Envoye a **EMAIL_1** ce matin.", m.jetons);
  assert.ok(r.texte.includes("c.baudry@exemple-metier.fr"));
});

cas("un « $& » dans une valeur est rendu tel quel", () => {
  assert.equal(N.restaurer("SECRET_1", { SECRET_1: "ab$&cd$$" }).texte, "ab$&cd$$");
});

cas("un jeton invente par le modele est signale, pas devine", () => {
  const m = N.masquer("Ecrire a c.baudry@exemple-metier.fr");
  assert.deepEqual(N.restaurer("Copie a PERSON_9.", m.jetons).inconnus, ["PERSON_9"]);
});

cas("les pieges ne declenchent rien", () => {
  assert.equal(types("La version 2.14 corrige le bug.").length, 0);
  assert.ok(!types("Le ratio est de 2/3.").some((t) => t.startsWith("SIREN")));
});

cas("les communes sont detectees", () => {
  assert.ok(types("Bureaux à Lyon.").includes("CITY:Lyon"));
  assert.ok(types("Le siège est à Saint-Denis.").includes("CITY:Saint-Denis"));
});

cas("un mono-mot ambigu exige du contexte", () => {
  assert.ok(!types("M. Baron a signé.").some((t) => t === "CITY:Baron"));
});

// PIEGE DE PORTAGE : en JavaScript \b est ASCII, donc /\bà\b/ ne matche
// jamais. Le contexte des villes etait silencieusement mort avant ce test.
cas("\\b, \\w et (?i:) sont traduits en unicode", () => {
  assert.ok(types("Domicilié à Lyon").includes("CITY:Lyon"));
  assert.equal("un à un".match(P.motif("\\bà\\b", false))[0], "à");
  assert.ok(P.motif("(?i:rue)\\s+X", false, "").test("RUE X"));
  assert.ok(!P.motif("(?i:rue)\\s+X", false, "").test("rue x"));
});

cas("le patronyme en signature est rattrape sur tout le document", () => {
  const m = N.masquer("M. Baudry suit le dossier.\n\nCordialement,\nBAUDRY");
  assert.ok(!m.texte.includes("BAUDRY"), "la signature doit être masquée aussi");
  assert.equal(m.nombre, 1, "une seule personne, un seul jeton");
});

cas("un article en tete ne fait pas une autre societe", () => {
  const m = N.masquer("Bureaux à Lyon. Nos bureaux de Lyon sont ouverts.");
  assert.equal(m.nombre, 1, "deux mentions de Lyon, un seul jeton");
});

cas("sans le modele un nom nu passe, et le resultat le dit", () => {
  const r = N.analyserSansModele("Claire Baudry suit le dossier.");
  assert.equal(r.noms, false);
  assert.equal(r.spans.length, 0);
});

cas("un modele en panne ne supprime pas les autres couches, et se signale", async () => {
  const r = await N.analyser("M. Baudry : claire@exemple-metier.fr", async () => { throw new Error("boum"); });
  assert.equal(r.noms, false);
  assert.ok(r.erreurs.some((e) => e.includes("boum")));
  assert.deepEqual(r.spans.map((s) => s.type), ["PERSON", "EMAIL"]);
});

cas("une couche deterministe en panne n'emporte pas les autres", () => {
  const origine = String.prototype.matchAll;
  // la propagation et la couche civilite s'appuient sur matchAll
  String.prototype.matchAll = () => { throw new Error("couche cassee"); };
  try {
    const r = N.analyserSansModele("claire@exemple-metier.fr à Lyon");
    assert.ok(r.erreurs.length);
    assert.ok(r.spans.some((s) => s.type === "EMAIL"));
  } finally {
    String.prototype.matchAll = origine;
  }
});

cas("les fenetres couvrent tout sans trou ni double", () => {
  for (const n of [1, 380, 381, 700, 1000, 5000]) {
    let attendu = 0;
    for (const [, , a, b] of Ner.fenetres(n, 380, 64)) { assert.equal(a, attendu); attendu = b; }
    assert.equal(attendu, n);
  }
});

// un faux modele : un token par mot, les noms connus sont etiquetes
function faux(noms) {
  let mots = [];
  const tokeniseur = {
    identifiant: () => 0,
    encoder(texte) {
      mots = [...texte.matchAll(/[\p{L}\p{N}]+/gu)];
      return { ids: mots.map((_, i) => i + 1), positions: mots.map((m) => [m.index, m.index + m[0].length]) };
    },
  };
  const etiquettes = ["O", "B-PERSON", "I-PERSON", "B-COMPANY", "I-COMPANY", "B-SECRET", "B-AGE"];
  const inferer = async (ids) => ids.map((id) => (id ? etiquettes.indexOf(noms[mots[id - 1][0]] || "O") : 0));
  return Ner.creerNer({ tokeniseur, inferer, etiquettes, fenetre: 380 });
}

cas("avec un modele : noms, societes, propagation et enumerations", async () => {
  const modele = faux({ Claire: "B-PERSON", Baudry: "I-PERSON", Vernet: "B-COMPANY" });
  const texte = "Claire Baudry (BAUDRY) compare Vernet, Sorelia et Kalimbo pour demain.";
  const r = await N.analyser(texte, modele);
  assert.equal(r.noms, true);
  assert.deepEqual(r.spans.map((s) => `${s.type}:${s.valeur}`),
    ["PERSON:Claire Baudry", "PERSON:BAUDRY", "COMPANY:Vernet", "COMPANY:Sorelia", "COMPANY:Kalimbo"]);
});

cas("dates et montants en clair par defaut, jamais une naissance ni un nom", async () => {
  const texte = "Jean Avril, né à Lyon (69) le 12/03/1975, règle 4 200 € le 14/11/2026, 12 rue du 8 mai 1945.";
  const r = await N.analyser(texte, faux({ Jean: "B-PERSON", Avril: "I-PERSON" }));
  const { texte: masque } = N.remplacer(texte, N.sansDatesNiMontants(r.spans));
  for (const clair of ["4 200 €", "14/11/2026"]) assert.ok(masque.includes(clair), masque);
  for (const secret of ["Avril", "1975", "8 mai"]) assert.ok(!masque.includes(secret), masque);
  assert.ok(!/4 200|14\/11/.test(N.remplacer(texte, r.spans).texte));
});

cas("un outil grand public n'est pas une societe a masquer", async () => {
  const r = await N.analyser("Envoyez le lien Zoom.", faux({ Zoom: "B-COMPANY" }));
  assert.equal(r.spans.length, 0);
});

// filtre elargi du 22/12 : tout ce que le modele voit et qui a la forme
// d'une donnee est garde
cas("tout ce que le modele signale est garde, sauf l'age et le navigateur", async () => {
  const essai = async (mot, etiquette) => (await N.analyser(`x ${mot} y`, faux({ [mot]: etiquette }))).spans.length;
  assert.equal(await essai("Zorro", "B-PERSON"), 1);
  assert.equal(await essai("Xk9pass2", "B-SECRET"), 1);
  assert.equal(await essai("42", "B-AGE"), 0);
});

cas("les positions de parite sont en points de code", () => {
  const texte = "😀 claire@exemple-metier.fr";
  assert.equal(predire("x", texte, N.detecter(texte)).entities[0].start, 2);
});

(async () => {
  console.log("moteur de l'extension");
  for (const [nom, fn] of liste) {
    try { await fn(); passes++; console.log(`  ok   ${nom}`); }
    catch (e) { console.log(`  ECHEC ${nom}\n       ${e.message}`); process.exitCode = 1; }
  }
  console.log(`\n${passes} tests passes sur ${liste.length}`);
})();
