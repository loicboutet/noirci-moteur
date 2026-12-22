// Tokeniseur Unigram (SentencePiece) lu dans tokenizer.json, avec les
// positions de chaque token dans le texte d'origine.
//
// Pourquoi ne pas prendre @huggingface/tokenizers ou transformers.js : aucun
// des deux ne rend les positions, et sans elles on ne sait pas quoi masquer.
// La parite avec la bibliotheque Python est verifiee par
// parite_tokeniseur.js sur tous les jeux du depot.
(() => {
  "use strict";

  // --- normaliseur « Precompiled » : la table nmt_nfkc de SentencePiece ----
  // Un trie a double tableau (format darts) suivi des chaines de
  // remplacement, terminees par un octet nul.

  function tableDeNormalisation(base64) {
    const brut = atob(base64);
    const octets = new Uint8Array(brut.length);
    for (let i = 0; i < brut.length; i++) octets[i] = brut.charCodeAt(i);
    const vue = new DataView(octets.buffer);
    const taille = vue.getUint32(0, true);
    const trie = new Uint32Array(taille / 4);
    for (let i = 0; i < trie.length; i++) trie[i] = vue.getUint32(4 + 4 * i, true);
    const chaines = octets.subarray(4 + taille);
    const utf8 = new TextEncoder();
    const texte = new TextDecoder();
    const decalage = (u) => (u >>> 10) << ((u & 0x200) >>> 6);

    // remplacement du plus court prefixe connu de `morceau`, ou null
    return (morceau) => {
      let noeud = decalage(trie[0]);
      for (const c of utf8.encode(morceau)) {
        if (c === 0) return null;
        noeud ^= c;
        const unite = trie[noeud];
        if ((unite & 0x800000ff) >>> 0 !== c) return null;
        noeud ^= decalage(unite);
        if ((unite >>> 8) & 1) {
          const debut = trie[noeud] & 0x7fffffff;
          return texte.decode(chaines.subarray(debut, chaines.indexOf(0, debut)));
        }
      }
      return null;
    };
  }

  // blancs au sens de Unicode (White_Space), comme la bibliotheque Rust
  const BLANC = /\p{White_Space}/u;

  // eslint-disable-next-line no-control-regex
  const PASSAGES = /\r\n|[\x00-\x7f]?[^\x00-\x7f]+|[\x00-\x7f]/g;

  function creerTokeniseur(definition) {
    const modele = definition.model;
    if (modele.type !== "Unigram") throw new Error(`tokeniseur non pris en charge : ${modele.type}`);

    const chercher = definition.normalizer?.precompiled_charsmap
      ? tableDeNormalisation(definition.normalizer.precompiled_charsmap)
      : null;
    const graphemes = new Intl.Segmenter("fr", { granularity: "grapheme" });
    const meta = "\u2581";
    const utf8 = new TextEncoder();
    const connus = new Map();
    const remplacement = (morceau) => {
      let r = connus.get(morceau);
      if (r === undefined) connus.set(morceau, r = chercher(morceau));
      return r;
    };

    const racine = { suite: new Map() };
    let scoreMin = 0;
    modele.vocab.forEach(([token, score], id) => {
      let noeud = racine;
      for (const c of token) {
        if (!noeud.suite.has(c)) noeud.suite.set(c, { suite: new Map() });
        noeud = noeud.suite.get(c);
      }
      noeud.id = id;
      noeud.score = score;
      scoreMin = Math.min(scoreMin, score);
    });
    const scoreInconnu = scoreMin - 10;

    const jetonsAjoutes = new Map(definition.added_tokens.map((t) => [t.content, t]));
    const motifAjoutes = new RegExp([...jetonsAjoutes.keys()]
      .sort((a, b) => b.length - a.length)
      .map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|") || "(?!)", "g");

    // texte normalise, chaque caractere gardant sa position d'origine
    function normaliser(texte, base) {
      const cars = [];
      const poser = (chaine, debut, fin) => {
        for (const c of chaine) cars.push([c, base + debut, base + fin]);
      };
      const grapheme = (segment, index) => {
        if (!chercher) { poser(segment, index, index + segment.length); return; }
        const entier = utf8.encode(segment).length < 6 ? remplacement(segment) : null;
        if (entier !== null) { poser(entier, index, index + segment.length); return; }
        let i = index;
        for (const c of segment) {
          const remplace = remplacement(c);
          poser(remplace === null ? c : remplace, i, i + c.length);
          i += c.length;
        }
      };
      // Intl.Segmenter est quadratique sur un long texte : on ne l'appelle
      // que sur les passages non ASCII (et le caractere qui les precede)
      for (const m of texte.matchAll(PASSAGES)) {
        if (m[0].length === 1 || m[0] === "\r\n") { grapheme(m[0], m.index); continue; }
        for (const { segment, index } of graphemes.segment(m[0])) grapheme(segment, m.index + index);
      }
      return cars;
    }

    // Viterbi : la decoupe de plus forte probabilite ; les inconnus voisins
    // sont fondus en un seul token
    function decouper(cars, ids, positions) {
      const n = cars.length;
      const meilleur = new Array(n + 1).fill(-Infinity);
      const depuis = new Array(n + 1);
      meilleur[0] = 0;
      for (let i = 0; i < n; i++) {
        let noeud = racine;
        let seul = false;
        for (let j = i; j < n; j++) {
          noeud = noeud.suite.get(cars[j][0]);
          if (!noeud) break;
          if (noeud.id === undefined) continue;
          const score = meilleur[i] + noeud.score;
          if (j === i) seul = true;
          if (score > meilleur[j + 1]) { meilleur[j + 1] = score; depuis[j + 1] = [i, noeud.id]; }
        }
        if (!seul && meilleur[i] + scoreInconnu > meilleur[i + 1]) {
          meilleur[i + 1] = meilleur[i] + scoreInconnu;
          depuis[i + 1] = [i, modele.unk_id];
        }
      }
      const chemin = [];
      for (let j = n; j > 0; j = depuis[j][0]) chemin.push([depuis[j][0], j, depuis[j][1]]);
      chemin.reverse();
      let inconnu = false;
      for (const [i, j, id] of chemin) {
        if (id === modele.unk_id && inconnu) {
          positions[positions.length - 1][1] = cars[j - 1][2];
          continue;
        }
        inconnu = id === modele.unk_id;
        ids.push(id);
        positions.push([cars[i][1], cars[j - 1][2]]);
      }
    }

    function segment(texte, base, ids, positions) {
      let mot = [];
      const finDeMot = () => {
        if (!mot.length) return;
        if (mot[0][0] !== meta) mot.unshift([meta, mot[0][1], mot[0][2]]);
        let morceau = [];
        for (const c of mot) {
          if (c[0] === meta && morceau.length) { decouper(morceau, ids, positions); morceau = []; }
          morceau.push(c);
        }
        decouper(morceau, ids, positions);
        mot = [];
      };
      for (const c of normaliser(texte, base)) {
        if (BLANC.test(c[0])) finDeMot();
        else mot.push(c);
      }
      finDeMot();
    }

    // { ids, positions } sans les tokens de debut et de fin
    function encoder(texte) {
      const ids = [];
      const positions = [];
      let dernier = 0;
      for (const m of texte.matchAll(motifAjoutes)) {
        segment(texte.slice(dernier, m.index), dernier, ids, positions);
        ids.push(jetonsAjoutes.get(m[0]).id);
        positions.push([m.index, m.index + m[0].length]);
        dernier = m.index + m[0].length;
      }
      segment(texte.slice(dernier), dernier, ids, positions);
      return { ids, positions };
    }

    const identifiant = (token) => jetonsAjoutes.get(token)?.id;

    return { encoder, identifiant };
  }

  globalThis.NoirciTokeniseur = { creerTokeniseur };
  if (typeof module !== "undefined") module.exports = { creerTokeniseur };
})();
