// Moteur de detection, en local dans le navigateur.
//
// Portage du pipeline de reference « noirci » (bench/detect/run.py), motifs
// et sommes de controle, vocabulaire local, modele de reconnaissance des noms,
// communes, propagation sur tout le document, filtre des outils grand public.
//
// Aucun appel reseau ici, jamais. Le modele est injecte par l'appelant (voir
// ner.js). Sans lui les autres couches tournent quand meme, et le resultat le
// dit.
//
// Regle de robustesse : une couche qui plante ne doit JAMAIS supprimer le
// masquage des autres. L'erreur est collectee et remontee a l'utilisateur.
(() => {
  "use strict";

  const enNode = typeof module !== "undefined" && typeof require === "function";
  const P = enNode ? require("./py.js") : globalThis.NoirciPy;
  const M = enNode ? require("./motifs.js") : globalThis.NoirciMotifs;

  // --- donnees ------------------------------------------------------------

  const donnees = {
    communes: { multi: new Set(), mono: new Set(), maxMots: 1 },
    outils: new Set(),
    vocabulaire: [],
    pannes: [],               // donnees qui n'ont pas pu etre chargees
  };

  const normVille = (s) => P.sansMarques(
    s.replaceAll("St-", "Saint-").replaceAll("Ste-", "Sainte-")
      .replaceAll("St ", "Saint ").replaceAll("Ste ", "Sainte "))
    .replace(/[- ']+/g, " ").toLowerCase().trim();

  const normOutil = (s) => P.sansMarques(s.toLowerCase())
    .replace(/[^a-z0-9]+/g, " ").trim();


  const lignes = (t) => t.split(/\r?\n/);

  function analyserVocabulaire(contenu) {
    const entrees = [];
    for (let ligne of lignes(contenu || "")) {
      ligne = ligne.split("#")[0].trim();
      if (!ligne) continue;
      const egal = ligne.indexOf("=");
      const valeur = egal < 0 ? ligne : ligne.slice(0, egal).trim();
      const type = egal < 0 ? "COMPANY" : ligne.slice(egal + 1).trim().toUpperCase();
      if (valeur.length < 2) continue;
      entrees.push([P.replier(valeur), type || "COMPANY", valeur]);
    }
    return entrees.sort((a, b) => b[0].length - a[0].length);
  }

  // Chaque cle est facultative : on peut ne recharger que le vocabulaire.
  function configurer({ communes, outils, vocabulaire, pannes } = {}) {
    if (communes !== undefined) {
      const c = { multi: new Set(), mono: new Set(), maxMots: 1 };
      for (const nom of lignes(communes)) {
        const cle = normVille(nom);
        if (!cle) continue;
        const n = cle.split(" ").length;
        c.maxMots = Math.max(c.maxMots, n);
        (n > 1 ? c.multi : c.mono).add(cle);
      }
      donnees.communes = c;
    }
    if (outils !== undefined) {
      donnees.outils = new Set(lignes(outils).filter((l) => l.trim()).map(normOutil));
    }
    if (vocabulaire !== undefined) donnees.vocabulaire = analyserVocabulaire(vocabulaire);
    if (pannes !== undefined) donnees.pannes = pannes;
  }

  // --- sommes de controle (bench/pii/checksums.py) -------------------------

  const serre = (v) => v.replaceAll(" ", "");
  const numerique = (v) => /^\d+$/.test(v);

  function luhn(valeur) {
    if (!numerique(valeur)) return false;
    let somme = 0;
    for (let i = 0; i < valeur.length; i++) {
      let n = Number(valeur[valeur.length - 1 - i]);
      if (i % 2 === 1) {
        n *= 2;
        if (n > 9) n -= 9;
      }
      somme += n;
    }
    return somme % 10 === 0;
  }

  const siren = (v) => v.length === 9 && luhn(v);
  const siret = (v) => v.length === 14 && luhn(v);

  // Cle = 97 - (NIR mod 97). Corse : 2A vaut -1e6, 2B vaut -2e6. Treize
  // chiffres tiennent exactement dans un Number : pas de BigInt, dont le
  // melange avec Number faisait planter toute la detection.
  function nir(valeur) {
    const s = serre(valeur).toUpperCase();
    if (s.length !== 15) return false;
    const corps = s.slice(0, 13);
    const cle = s.slice(13);
    if (!numerique(cle)) return false;
    const chiffres = corps.replace(/[AB]/g, "");
    if (!numerique(chiffres) || chiffres.length < 12) return false;
    if (corps.includes("A") && corps.includes("B")) return false;
    let n;
    if (corps.includes("A")) n = Number(corps.replace("A", "0")) - 1000000;
    else if (corps.includes("B")) n = Number(corps.replace("B", "0")) - 2000000;
    else n = Number(corps);
    return 97 - (n % 97) === Number(cle);
  }

  function iban(valeur) {
    const s = serre(valeur).toUpperCase();
    if (s.length < 15 || !/^[A-Z]{2}\d{2}[0-9A-Z]+$/.test(s)) return false;
    let modulo = 0;
    for (const c of s.slice(4) + s.slice(0, 4)) {
      const n = parseInt(c, 36);
      modulo = (modulo * (n > 9 ? 100 : 10) + n) % 97;
    }
    return modulo === 1;
  }

  function tvaFr(valeur) {
    const s = serre(valeur).toUpperCase();
    if (s.length !== 13 || !s.startsWith("FR") || !numerique(s.slice(2))) return false;
    const corps = s.slice(4);
    return Number(s.slice(2, 4)) === (12 + 3 * (Number(corps) % 97)) % 97 && siren(corps);
  }

  const VALIDATEURS = {
    IBAN: iban,
    NIR: nir,
    SIRET: (v) => siret(serre(v)),
    TVA: tvaFr,
    SIREN: (v) => siren(serre(v)),
    CARD: (v) => luhn(serre(v)),
  };

  const ipValide = (v) => v.split(".").every((o) => Number(o) <= 255);

  // --- couche motifs (bench/detect/regex_layer.py) -------------------------

  let compiles = null;

  function compiler() {
    if (compiles) return compiles;
    compiles = { motifs: [], pannes: [] };
    for (const [type, source, ignoreCasse, contexte] of M.regex) {
      // un motif que ce navigateur ne sait pas compiler ne doit pas
      // emporter les autres
      try {
        compiles.motifs.push({
          type,
          re: P.motif(source, ignoreCasse, "gd"),
          contexte: contexte === null ? null : P.motif(contexte, true, ""),
        });
      } catch (e) {
        compiles.pannes.push(`motif ${type} : ${e.message}`);
      }
    }
    return compiles;
  }

  const VERS_CHIFFRE = { O: "0", o: "0", l: "1", I: "1", S: "5", s: "5", B: "8", b: "8" };
  const VERS_LETTRE = { 0: "o", 1: "l", 5: "s", 8: "b" };

  // confusions OCR corrigees mot par mot, longueur conservee ; la somme de
  // controle reste juge en aval
  function normaliserOcr(texte) {
    return texte.replace(/[A-Za-z0-9]+/g, (mot) => {
      if (mot.length < 2) return mot;
      const chiffres = (mot.match(/\d/g) || []).length;
      return chiffres * 2 >= mot.length
        ? mot.replace(/[OolISsBb]/g, (c) => VERS_CHIFFRE[c])
        : mot.replace(/[0158]/g, (c) => VERS_LETTRE[c]);
    });
  }

  function balayer(texte, original, erreurs) {
    const candidats = [];
    for (const { type, re, contexte } of compiler().motifs) {
      try {
        re.lastIndex = 0;
        let m;
        while ((m = re.exec(texte)) !== null) {
          if (m[0].length === 0) {
            re.lastIndex += 1;
            continue;
          }
          const groupe = m.length > 1 ? 1 : 0;
          const valeur = m[groupe];
          if (!valeur) continue;
          const [debut, fin] = m.indices[groupe];
          if (VALIDATEURS[type]) {
            // un validateur en panne : on masque quand meme, mieux vaut un
            // jeton de trop qu'un identifiant qui part
            try {
              if (!VALIDATEURS[type](valeur)) continue;
            } catch (e) {
              noter(erreurs, `contrôle ${type}`, e);
            }
          }
          if (type === "IP" && !ipValide(valeur)) continue;
          if (contexte && !contexte.test(texte.slice(Math.max(0, m.index - M.fenetreContexte), m.index))) continue;
          candidats.push({ debut, fin, type, valeur: original.slice(debut, fin) });
        }
      } catch (e) {
        noter(erreurs, `motif ${type}`, e);
      }
    }
    return candidats;
  }

  // le span le plus long gagne : un nom a moitie masque est une fuite
  function sansChevauchement(candidats) {
    candidats.sort((a, b) => (b.fin - b.debut) - (a.fin - a.debut) || a.debut - b.debut);
    const gardes = [];
    const pris = new Set();
    for (const c of candidats) {
      if (chevauche(pris, c.debut, c.fin)) continue;
      gardes.push(c);
      occuper(pris, c.debut, c.fin);
    }
    return trier(gardes);
  }

  const SANS_APLATI = new Set(["ADDRESS", "COMPANY", "CITY", "URL", "REF",
    "USERAGENT", "SECRET", "AGE"]);

  function coucheMotifs(texte, erreurs) {
    for (const panne of compiler().pannes) noter(erreurs, "motifs", new Error(panne));
    // variantes a longueur constante : correction OCR, sauts de ligne aplatis
    const variantes = [texte];
    for (const base of [texte, normaliserOcr(texte)]) {
      for (const v of [base, base.replaceAll("\n", " ")]) {
        if (!variantes.includes(v)) variantes.push(v);
      }
    }
    const candidats = balayer(texte, texte, erreurs);
    const vus = new Set(candidats.map((c) => `${c.debut}:${c.fin}:${c.type}`));
    for (const v of variantes.slice(1)) {
      const aplati = texte.includes("\n") && !v.includes("\n");
      for (const c of balayer(v, texte, erreurs)) {
        if (aplati && SANS_APLATI.has(c.type)) continue;
        const cle = `${c.debut}:${c.fin}:${c.type}`;
        if (!vus.has(cle)) {
          vus.add(cle);
          candidats.push(c);
        }
      }
    }
    return sansChevauchement(candidats);
  }

  // --- vocabulaire local (bench/detect/vocabulaire.py) ---------------------

  let reMontant = null;

  function coucheVocabulaire(texte) {
    if (!donnees.vocabulaire.length) return [];
    reMontant = reMontant || P.motif(M.apresMontant[0], M.apresMontant[1], "y");
    const replie = P.replier(texte);
    const pris = new Set();
    const spans = [];
    for (const [aiguille, type, origine] of donnees.vocabulaire) {
      const exigeMaj = /\p{Lu}/u.test(origine);
      for (let i = replie.indexOf(aiguille); i >= 0; i = replie.indexOf(aiguille, i + 1)) {
        const j = i + aiguille.length;
        if (chevauche(pris, i, j)) continue;
        if (i > 0 && (P.alnum(texte, i - 1) || "@.".includes(texte[i - 1]))) continue;
        if (j < texte.length && (P.alnum(texte, j) ||
          (texte[j] === "." && j + 1 < texte.length && P.alnum(texte, j + 1)))) continue;
        const surface = texte.slice(i, j);
        if (exigeMaj && !/\p{Lu}/u.test(surface) && !/\d/.test(surface)) continue;
        if (numerique(serre(surface))) {
          reMontant.lastIndex = 0;
          if (reMontant.test(texte.slice(j, j + 12))) continue;
        }
        occuper(pris, i, j);
        spans.push({ debut: i, fin: j, type, valeur: surface });
      }
    }
    return trier(spans);
  }

  // --- communes (bench/detect/gazetteer.py) --------------------------------

  let reVille = null;
  let reContexteVille = null;

  function coucheCommunes(texte) {
    const { multi, mono, maxMots } = donnees.communes;
    reVille = reVille || P.motif(M.villeCandidat[0], M.villeCandidat[1]);
    reContexteVille = reContexteVille || P.motif(M.villeContexte[0], M.villeContexte[1], "");
    const spans = [];
    reVille.lastIndex = 0;
    let m;
    while ((m = reVille.exec(texte)) !== null) {
      const mots = [...m[0].matchAll(/[\p{L}\p{N}_']+/gu)];
      const total = m[0].split(/[- ]/).filter(Boolean).length;
      for (let n = Math.min(total, maxMots); n >= 1; n--) {
        const dernier = mots[n - 1];
        const fin = dernier ? m.index + dernier.index + dernier[0].length : m.index;
        const surface = texte.slice(m.index, fin);
        const cle = normVille(surface);
        if (multi.has(cle)) {
          spans.push({ debut: m.index, fin, type: "CITY", valeur: surface });
          break;
        }
        if (mono.has(cle)) {
          // contexte exige : « Baron » est aussi un patronyme
          if (reContexteVille.test(texte.slice(Math.max(0, m.index - M.villeFenetre), m.index))) {
            spans.push({ debut: m.index, fin, type: "CITY", valeur: surface });
          }
          break;
        }
      }
    }
    return spans;
  }

  // --- repli sans modele ---------------------------------------------------
  //
  // Hors reference : sans le modele, les noms precedes d'une civilite sont
  // quand meme pris. Des que le modele tourne, cette couche se tait.

  let reCivilite = null;

  function coucheCivilite(texte) {
    reCivilite = reCivilite || P.motif(
      `\\b${M.titres}\\s+[A-ZÀ-Þ][\\wÀ-ÿ'’-]+(?:\\s+[A-ZÀ-Þ][\\wÀ-ÿ'’-]+)?`, false);
    return [...texte.matchAll(reCivilite)].map((m) =>
      ({ debut: m.index, fin: m.index + m[0].length, type: "PERSON", valeur: m[0] }));
  }

  // --- propagation (bench/detect/propagation.py) ---------------------------

  function nomPrenom(valeur) {
    const titre = new RegExp(`^(?:${P.traduire(M.titres)})$`, "u");
    const mots = valeur.trim().split(/\s+/)
      .filter((t) => t && !titre.test(t) && /^[\p{L}\p{Nl}\p{No}]/u.test(t));
    if (!mots.length) return [null, null];
    if (mots.length === 1) return [null, mots[0]];
    return [mots[0], mots[mots.length - 1]];
  }

  function motifVariantes(prenom, nom) {
    const alternatives = (formes) => [...new Set(formes.map(P.echapper))]
      .sort((a, b) => b.length - a.length).join("|");
    const nu = P.sansMarques(nom);
    const noms = alternatives([nom, nom.toUpperCase(), nu, nu.toUpperCase()]);
    let initiale = "";
    if (prenom) {
      const lettre = P.echapper(String.fromCodePoint(prenom.codePointAt(0)).toUpperCase());
      const prenoms = alternatives([prenom, prenom.toUpperCase()]);
      initiale = `(?:(?:${prenoms})\\s+|${lettre}\\.\\s*)?`;
    }
    return `(?:${M.titres}\\s+)?${initiale}(?:${noms})\\b`;
  }

  function propagerPersonnes(texte, spans) {
    const pris = occupation(spans);
    const extra = [];
    const vus = new Set();
    for (const s of spans.filter((x) => x.type === "PERSON")) {
      const [prenom, nom] = nomPrenom(s.valeur);
      if (nom === null || [...nom].length < 3) continue;
      const source = motifVariantes(prenom, nom);
      if (vus.has(source)) continue;
      vus.add(source);
      for (const m of texte.matchAll(P.motif(source, false))) {
        const fin = m.index + m[0].length;
        if (chevauche(pris, m.index, fin)) continue;
        occuper(pris, m.index, fin);
        extra.push({ debut: m.index, fin, type: "PERSON", valeur: m[0] });
      }
    }
    return extra;
  }

  function propagerExact(texte, spans) {
    const pris = occupation(spans);
    const valeurs = new Map();
    for (const s of spans) {
      const v = s.valeur.trim();
      if (["COMPANY", "CITY", "ADDRESS"].includes(s.type) && [...v].length >= 4 &&
        !numerique(v) && !valeurs.has(v)) valeurs.set(v, s.type);
    }
    const replie = P.replier(texte);
    const extra = [];
    for (const [valeur, type] of valeurs) {
      const aiguille = P.replier(valeur);
      for (let i = replie.indexOf(aiguille); i >= 0; i = replie.indexOf(aiguille, i + 1)) {
        const j = i + valeur.length;
        if (chevauche(pris, i, j)) continue;
        if (i > 0 && P.alnum(texte, i - 1)) continue;
        if (j < texte.length && P.alnum(texte, j)) continue;
        const surface = texte.slice(i, j);
        // jamais un homographe en minuscules
        if (surface !== valeur && !/\p{Lu}/u.test(surface)) continue;
        occuper(pris, i, j);
        extra.push({ debut: i, fin: j, type, valeur: surface });
      }
    }
    return extra;
  }

  // dans une liste d'au moins trois elements dont un est une societe, les
  // voisins heritent du type
  function propagerEnumerations(texte, spans) {
    if (!spans.some((s) => s.type === "COMPANY")) return [];
    const parPosition = new Map();
    for (const s of spans) for (let k = s.debut; k < s.fin; k++) parPosition.set(k, s.type);

    const extra = [];
    const liste = P.motif(M.liste[0], M.liste[1]);
    const separateur = P.motif(M.separateur[0], M.separateur[1]);
    const mots = new Set(M.motsListe);
    for (const m of texte.matchAll(liste)) {
      const elements = [];
      let position = m.index;
      for (const part of m[0].split(separateur)) {
        const i = texte.indexOf(part, position);
        if (i < 0) continue;
        elements.push([i, i + part.length, part]);
        position = i + part.length;
      }
      if (elements.length < 3) continue;

      const vus = new Set();
      for (const [i, j] of elements) for (let k = i; k < j; k++) vus.add(parPosition.get(k));
      if (!vus.has("COMPANY") || [...vus].some((t) => t !== undefined && t !== "COMPANY")) continue;

      for (const [i, j, part] of elements) {
        let pris = false;
        for (let k = i; k < j; k++) if (parPosition.has(k)) pris = true;
        const base = P.sansMarques(part).toLowerCase().replace(/^[.,;:!?)]+|[.,;:!?)]+$/g, "");
        if (pris || [...part].length < 3 || mots.has(base)) continue;
        for (let k = i; k < j; k++) parPosition.set(k, "COMPANY");
        extra.push({ debut: i, fin: j, type: "COMPANY", valeur: part });
      }
    }
    return extra;
  }

  // --- outils grand public (bench/detect/tools_filter.py) ------------------

  function estOutil(valeur) {
    const v = normOutil(valeur);
    if (!v) return false;
    if (donnees.outils.has(v)) return true;
    return donnees.outils.has(v.split(" ")[0]) && v.split(" ").length <= 2;
  }

  const invraisemblables = Object.fromEntries(Object.entries(M.invraisemblables)
    .map(([type, [source, ic]]) => [type, P.motif(source, ic, "")]));
  const motsCourants = new Set(M.motsCourants);
  const separateurOutils = P.motif(M.separateurOutils[0], M.separateurOutils[1]);

  // Vrai si la valeur ne peut pas etre une donnee du type annonce : une heure
  // n'est pas une date, « HT » n'est pas un montant.
  function invraisemblable({ type, valeur }) {
    if (invraisemblables[type] && invraisemblables[type].test(valeur)) return true;
    if (type === "COMPANY" && motsCourants.has(normOutil(valeur))) return true;
    if (type !== "COMPANY" && type !== "URL") return false;
    // « Outlook, Teams, Copilot » : une liste d'outils n'est pas un nom
    const noms = valeur.split(separateurOutils).filter((n) => n.trim());
    return noms.length > 1 && noms.every((n) => estOutil(n) || motsCourants.has(normOutil(n)));
  }

  const filtrer = (spans) => spans.filter((s) =>
    !(s.type === "COMPANY" && estOutil(s.valeur)) && !invraisemblable(s));

  // --- vrai type des dates et des montants (bench/detect/precision.py) -----

  const typesEnClair = new Set(M.typesEnClair);
  const naissance = P.motif(M.naissance[0], M.naissance[1], "");
  const voie = P.motif(M.voie[0], M.voie[1], "");
  const numero = P.motif(M.numero[0], M.numero[1], "");

  function typePrecis(texte, span, indices) {
    for (const i of indices) {
      if (typesEnClair.has(i.type)) continue;
      if (i.type === "DATE_BIRTH") {
        if (span.type === "DATE" && i.debut < span.fin && span.debut < i.fin) return "DATE_BIRTH";
      } else if (i.debut <= span.debut && span.fin <= i.fin &&
        // un type que le filtre final rejetterait ferait perdre le span
        filtrer([{ ...span, type: i.type }]).length) return i.type;
    }
    if (span.type === "AMOUNT" && numero.test(span.valeur)) return "REF";
    const avant = texte.slice(Math.max(0, span.debut - M.naissanceFenetre), span.debut);
    if (span.type !== "DATE") return null;
    if (naissance.test(avant)) return "DATE_BIRTH";
    return voie.test(avant) ? "ADDRESS" : null;
  }

  function preciser(texte, spans, indices) {
    const corriges = new Map();
    for (const s of spans) {
      const type = typesEnClair.has(s.type) && typePrecis(texte, s, indices);
      if (!type) continue;
      s.type = type;
      if (!corriges.has(s.valeur)) corriges.set(s.valeur, type);
    }
    // la meme valeur ailleurs dans le document est la meme donnee
    for (const s of spans) if (typesEnClair.has(s.type)) s.type = corriges.get(s.valeur) || s.type;
    return [];
  }

  // les dates et les montants ordinaires, laisses en clair sauf demande
  const sansDatesNiMontants = (spans) => spans.filter((s) => !typesEnClair.has(s.type));

  // --- assemblage ----------------------------------------------------------

  const trier = (spans) => spans.sort((a, b) => a.debut - b.debut);
  function occuper(pris, debut, fin) { for (let i = debut; i < fin; i++) pris.add(i); }
  function chevauche(pris, debut, fin) {
    for (let i = debut; i < fin; i++) if (pris.has(i)) return true;
    return false;
  }
  function occupation(spans) {
    const pris = new Set();
    for (const s of spans) occuper(pris, s.debut, s.fin);
    return pris;
  }

  // ponctuation de phrase, retiree au bord d'un morceau ; les autres symboles
  // restent : « + » d'un telephone, « $ » d'un mot de passe
  const BORDS = " \t\r\n\u00a0\u202f.,;:()[]{}«»\"'’“”";

  // decoupe un span autour des zones deja prises et garde les morceaux libres
  function decouper(span, pris, texte) {
    const morceaux = [];
    let depart = null;
    for (let i = span.debut; i <= span.fin; i++) {
      const libre = i < span.fin && !pris.has(i);
      if (libre && depart === null) depart = i;
      else if (!libre && depart !== null) {
        while (depart < i && BORDS.includes(texte[depart])) depart++;
        let fin = i;
        while (fin > depart && BORDS.includes(texte[fin - 1])) fin--;
        let utile = false;
        for (let k = depart; k < fin && !utile; k++) utile = P.alnum(texte, k);
        if (utile) {
          morceaux.push({ debut: depart, fin, type: span.type, valeur: texte.slice(depart, fin) });
        }
        depart = null;
      }
    }
    return morceaux;
  }

  function noter(erreurs, couche, e) {
    const message = `${couche} : ${e && e.message ? e.message : e}`;
    if (!erreurs.includes(message)) erreurs.push(message);
  }

  function proteger(erreurs, couche, calcul) {
    try {
      return calcul();
    } catch (e) {
      noter(erreurs, couche, e);
      return [];
    }
  }

  // Le pipeline est un generateur : il rend la main
  // (`yield texte`) pour obtenir les spans du modele, que l'appelant calcule
  // de facon synchrone (aucun modele) ou asynchrone.
  function* couches(texte, erreurs) {
    const spans = proteger(erreurs, "motifs", () => coucheMotifs(texte, erreurs));
    const pris = occupation(spans);
    const duModele = yield texte;
    // le vocabulaire passe avant le modele : c'est une connaissance certaine
    const indices = [
      ...proteger(erreurs, "vocabulaire", () => coucheVocabulaire(texte)),
      ...(duModele === null
        ? proteger(erreurs, "civilités", () => coucheCivilite(texte))
        // avant le decoupage : une fausse URL ne doit pas entamer le nom voisin
        : duModele.filter((s) => !invraisemblable(s))),
    ];
    const sources = [indices, proteger(erreurs, "communes", () => coucheCommunes(texte))];
    for (const source of sources) {
      for (const s of source) {
        for (const morceau of decouper(s, pris, texte)) {
          occuper(pris, morceau.debut, morceau.fin);
          spans.push(morceau);
        }
      }
    }
    const ajouter = (couche, calcul) => spans.push(...proteger(erreurs, couche, calcul));
    // avant la propagation : « Avril » rendu a « Jean Avril » doit l'ancrer
    ajouter("types", () => preciser(texte, spans, indices));
    ajouter("propagation", () => propagerPersonnes(texte, spans));
    ajouter("propagation", () => propagerExact(texte, spans));
    ajouter("énumérations", () => propagerEnumerations(texte, spans));
    ajouter("propagation", () => propagerExact(texte, spans));
    return appliquerFiltre(spans, erreurs);
  }

  const appliquerFiltre = (spans, erreurs) => {
    trier(spans);
    try {
      return filtrer(spans);
    } catch (e) {
      noter(erreurs, "filtre des outils", e);
      return spans;           // dans le doute on masque
    }
  };

  function demarrer(texte) {
    const erreurs = donnees.pannes.map((p) => `données : ${p}`);
    return { erreurs, passes: couches(texte, erreurs) };
  }

  // `modele(texte)` rend les spans du modele (voir ner.js), ou est absent.
  // Resultat : { spans, erreurs, noms } ; `noms` dit si le modele a bien lu
  // tout le texte.
  async function analyser(texte, modele) {
    const { erreurs, passes } = demarrer(texte);
    let noms = Boolean(modele);
    let pas = passes.next();
    while (!pas.done) {
      let reponse = null;
      if (modele) {
        try {
          reponse = await modele(pas.value);
        } catch (e) {
          noms = false;
          noter(erreurs, "modèle", e);
        }
      }
      pas = passes.next(reponse);
    }
    return { spans: pas.value, erreurs, noms };
  }

  function analyserSansModele(texte) {
    const { erreurs, passes } = demarrer(texte);
    let pas = passes.next();
    while (!pas.done) pas = passes.next(null);
    return { spans: pas.value, erreurs, noms: false };
  }

  // --- table de correspondance ---------------------------------------------

  function cleCoherence(type, valeur) {
    const v = valeur.trim();
    if (type === "PERSON") {
      const titre = new RegExp(`^(?:${P.traduire(M.titres)})$`, "u");
      const mots = v.split(/\s+/).filter((m) => !titre.test(m) && m.length > 2);
      return `PERSON:${P.sansMarques(mots[mots.length - 1] || v).toLowerCase()}`;
    }
    const mots = v.replace(/\s+/g, " ").split(" ");
    if (mots.length > 1 && /^(le|la|les|l'|du|de|des)$/i.test(mots[0])) mots.shift();
    return `${type}:${P.sansMarques(mots.join(" ")).toLowerCase()}`;
  }

  // `table` : les jetons deja attribues. La numerotation continue, sinon un
  // second masquage reutiliserait PERSON_1 pour quelqu'un d'autre et la
  // restauration mettrait le mauvais nom.
  function remplacer(texte, spans, table = {}) {
    const jetons = {};
    const cles = new Map();
    const compteurs = {};
    for (const [jeton, valeur] of Object.entries(table)) {
      const [, type, n] = /^(.*)_(\d+)$/.exec(jeton) || [];
      if (!type) continue;
      compteurs[type] = Math.max(compteurs[type] || 0, Number(n));
      cles.set(cleCoherence(type, valeur), [jeton, valeur]);
    }
    let sortie = "";
    let position = 0;
    for (const span of trier([...spans])) {
      if (span.debut < position) continue;
      // un jeton deja pose n'est pas une donnee a masquer a nouveau
      if (Object.hasOwn(table, span.valeur)) continue;
      const cle = cleCoherence(span.type, span.valeur);
      let [jeton] = cles.get(cle) || [];
      if (!jeton) {
        do {
          compteurs[span.type] = (compteurs[span.type] || 0) + 1;
          jeton = `${span.type}_${compteurs[span.type]}`;
        } while (texte.includes(jeton));
        cles.set(cle, [jeton, span.valeur]);
      }
      if (!(jeton in jetons)) jetons[jeton] = cles.get(cle)[1];
      sortie += texte.slice(position, span.debut) + jeton;
      position = span.fin;
    }
    sortie += texte.slice(position);
    return { texte: sortie, jetons, nombre: Object.keys(jetons).length };
  }

  // Restauration tolerante : le modele met les jetons en gras, entre
  // backticks, ou change leur casse.
  function restaurer(texte, jetons) {
    let sortie = texte;
    const ordonnes = Object.keys(jetons).sort((a, b) => b.length - a.length);
    for (const jeton of ordonnes) {
      const motif = new RegExp(`(?:\\*\\*|__|\`|\\*)?\\b${jeton}\\b(?:\\*\\*|__|\`|\\*)?`, "gi");
      // une fonction : « $& » dans une valeur ne doit pas etre interprete
      sortie = sortie.replace(motif, () => jetons[jeton]);
    }
    const inconnus = [...new Set(sortie.match(/\b[A-Z][A-Z0-9_]*_\d+\b/g) || [])];
    return { texte: sortie, inconnus };
  }

  // acces synchrones, sans modele
  const detecter = (texte) => analyserSansModele(texte).spans;
  const masquer = (texte, table) => remplacer(texte, detecter(texte), table);

  const Noirci = {
    configurer, analyser, analyserSansModele, detecter, masquer, remplacer, restaurer, sansDatesNiMontants,
  };
  globalThis.Noirci = Noirci;
  if (typeof module !== "undefined") module.exports = Noirci;
})();
