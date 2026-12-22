// Le modele de reconnaissance des noms : fenetrage, decodage BIO, reparation
// de casse et types conserves. Portage de bench/detect/ner_onnx.py
// (detect_noirci). Le moteur d'inference (onnxruntime) est injecte : le meme
// code sert au navigateur et au script de parite.
(() => {
  "use strict";

  const enNode = typeof module !== "undefined" && typeof require === "function";
  const P = enNode ? require("./py.js") : globalThis.NoirciPy;
  const M = enNode ? require("./motifs.js") : globalThis.NoirciMotifs;

  // [debut, fin, gardeDebut, gardeFin] : la zone gardee coupe le
  // recouvrement en son milieu
  function fenetres(n, taille, recouvrement) {
    if (n <= taille) return [[0, n, 0, n]];
    const sortie = [];
    for (let debut = 0; debut < n; debut += taille - recouvrement) {
      const fin = Math.min(debut + taille, n);
      sortie.push([debut, fin,
        debut === 0 ? debut : debut + recouvrement / 2,
        fin === n ? fin : fin - recouvrement / 2]);
      if (fin === n) break;
    }
    return sortie;
  }

  // `inferer(ids)` rend, pour chaque id, le numero de l'etiquette gagnante
  function creerNer({ tokeniseur, inferer, etiquettes, fenetre, equivalences = {} }) {
    const bos = tokeniseur.identifiant("<s>");
    const eos = tokeniseur.identifiant("</s>");
    const jointures = new Set(M.jointures);
    const casseSuspecte = P.motif(M.casseSuspecte[0], M.casseSuspecte[1]);
    const confirmations = Object.fromEntries(Object.entries(M.confirmationNer)
      .map(([type, [source, ic]]) => [type, P.motif(source, ic, "")]));
    const typesDirects = new Set(M.typesNer);

    async function brut(texte) {
      const { ids, positions } = tokeniseur.encoder(texte);
      const predites = new Array(ids.length).fill(null);
      for (const [debut, fin, gardeDebut, gardeFin] of fenetres(ids.length, fenetre, M.recouvrement)) {
        const sortie = await inferer([bos, ...ids.slice(debut, fin), eos]);
        for (let i = gardeDebut; i < gardeFin; i++) predites[i] = etiquettes[sortie[i - debut + 1]];
      }

      const spans = [];
      let courant = null;
      predites.forEach((etiquette, i) => {
        const [d, f] = positions[i];
        if (etiquette === null || etiquette === "O" || d === f) { courant = null; return; }
        const tiret = etiquette.indexOf("-");
        const prefixe = etiquette.slice(0, tiret);
        const nom = etiquette.slice(tiret + 1);
        const type = equivalences[nom] || nom;
        if (courant && type === courant.type && prefixe === "I") courant.fin = f;
        else spans.push(courant = { debut: d, fin: f, type });
      });

      // recalage sur les mots : un nom a moitie masque est une fuite
      for (const s of spans) {
        while (s.debut > 0 && P.alnum(texte, s.debut) && P.alnum(texte, s.debut - 1)) s.debut--;
        while (s.fin < texte.length && P.alnum(texte, s.fin - 1) && P.alnum(texte, s.fin)) s.fin++;
        // « +41 21… » : le signe fait partie du numero
        if (s.type === "PHONE" && s.debut > 0 && texte[s.debut - 1] === "+") s.debut--;
      }

      const fondus = [];
      for (const s of spans) {
        const avant = fondus[fondus.length - 1];
        if (avant && avant.type === s.type && [...texte.slice(avant.fin, s.debut)].every((c) => jointures.has(c))) {
          avant.fin = Math.max(avant.fin, s.fin);
        } else fondus.push(s);
      }
      for (const s of fondus) s.valeur = texte.slice(s.debut, s.fin);
      return fondus;
    }

    // « ArtHur » -> « Arthur », longueur conservee (bruit d'OCR)
    const reparerCasse = (texte) => texte.replace(casseSuspecte, (mot) => {
      if ([...mot].length < 3 || P.estMinuscule(mot) || P.estMajuscule(mot) || P.estCapitalise(mot)) return mot;
      const repare = mot[0].toUpperCase() + mot.slice(1).toLowerCase();
      return repare.length === mot.length ? repare : mot;
    });

    return async function detecter(texte) {
      const spans = await brut(texte);
      const repare = reparerCasse(texte);
      if (repare !== texte) {
        const pris = new Set();
        for (const s of spans) for (let i = s.debut; i < s.fin; i++) pris.add(i);
        for (const s of await brut(repare)) {
          let libre = true;
          for (let i = s.debut; i < s.fin; i++) if (pris.has(i)) libre = false;
          if (!libre) continue;
          for (let i = s.debut; i < s.fin; i++) pris.add(i);
          spans.push({ ...s, valeur: texte.slice(s.debut, s.fin) });
        }
        spans.sort((a, b) => a.debut - b.debut);
      }
      return spans.filter((s) => typesDirects.has(s.type) ||
        (confirmations[s.type] && confirmations[s.type].test(s.valeur)));
    };
  }

  // l'etiquette gagnante de chaque token, depuis le tenseur [1, n, c]
  function argmax(donnees, n, classes) {
    const sortie = new Array(n);
    for (let i = 0; i < n; i++) {
      let meilleur = 0;
      for (let c = 1; c < classes; c++) {
        if (donnees[i * classes + c] > donnees[i * classes + meilleur]) meilleur = c;
      }
      sortie[i] = meilleur;
    }
    return sortie;
  }

  // inferer() au-dessus d'une session onnxruntime (web ou node)
  function inferenceOrt(ort, session) {
    return async (ids) => {
      const entree = (valeurs) =>
        new ort.Tensor("int64", BigInt64Array.from(valeurs, (v) => BigInt(v)), [1, ids.length]);
      const { logits } = await session.run({
        input_ids: entree(ids),
        attention_mask: entree(ids.map(() => 1)),
      });
      return argmax(logits.data, ids.length, logits.dims[2]);
    };
  }

  const NoirciNer = { creerNer, fenetres, inferenceOrt };
  globalThis.NoirciNer = NoirciNer;
  if (typeof module !== "undefined") module.exports = NoirciNer;
})();
