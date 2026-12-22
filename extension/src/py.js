// Ce qu'il faut de Python pour que le moteur JavaScript reste fidele a la
// reference : traduction des expressions regulieres et quelques methodes de
// chaines.
//
// Le piege principal : en JavaScript \b, \w et \d sont ASCII, en Python ils
// sont unicode. « \bà\b » ne matche JAMAIS en JavaScript. Ce piege a deja
// coute une detection silencieusement morte.
(() => {
  "use strict";

  const MOT = "\\p{L}\\p{N}_";
  const FRONTIERE = `(?:(?<=[${MOT}])(?![${MOT}])|(?<![${MOT}])(?=[${MOT}]))`;
  const SYNTAXE = new Set("^$\\.*+?()[]{}|/");

  const autreCasse = (c) => {
    const autre = c === c.toLowerCase() ? c.toUpperCase() : c.toLowerCase();
    return autre !== c && autre.length === c.length ? autre : null;
  };

  // Traduit la SOURCE d'un motif Python (drapeau unicode) en source
  // JavaScript (drapeau u). Les groupes (?i:...) sont deplies lettre par
  // lettre : Node 20 ne les connait pas.
  function traduire(source) {
    let sortie = "";
    const pile = [];          // sensibilite a la casse de chaque groupe ouvert
    let replie = false;       // vrai a l'interieur d'un (?i:...)
    let i = 0;

    // un echappement, hors ou dans une classe
    const echappement = (dansClasse) => {
      const c = source[i + 1];
      i += 2;
      if (c === "w") return dansClasse ? MOT : `[${MOT}]`;
      if (c === "W") {
        if (dansClasse) throw new Error("\\W dans une classe : a traiter a la main");
        return `[^${MOT}]`;
      }
      if (c === "d") return "\\p{Nd}";
      if (c === "D") return "\\P{Nd}";
      if (c === "b" && !dansClasse) return FRONTIERE;
      if (/[sSnrtfv]/.test(c)) return "\\" + c;
      if (c === "u" || c === "x") {
        const n = c === "u" ? 4 : 2;
        const code = source.slice(i, i + n);
        i += n;
        return "\\" + c + code;
      }
      if (SYNTAXE.has(c) || (dansClasse && c === "-")) return "\\" + c;
      if (/[A-Za-z0-9]/.test(c)) throw new Error(`echappement non traduit : \\${c}`);
      return c;
    };

    const classe = () => {
      // [^\W\d_] : « une lettre », la seule classe qui nie \W
      if (source.startsWith("[^\\W\\d_]", i)) {
        i += 8;
        return "[\\p{L}\\p{Nl}\\p{No}]";
      }
      let corps = "[";
      i++;
      if (source[i] === "^") { corps += "^"; i++; }
      let supplement = "";
      let premier = true;
      while (i < source.length && (source[i] !== "]" || premier)) {
        premier = false;
        if (source[i] === "\\") { corps += echappement(true); continue; }
        if (source[i + 1] === "-" && source[i + 2] && source[i + 2] !== "]" && source[i + 2] !== "\\") {
          corps += `${source[i]}-${source[i + 2]}`;
          if (replie) {
            const a = autreCasse(source[i]);
            const b = autreCasse(source[i + 2]);
            if (a && b) supplement += `${a}-${b}`;
          }
          i += 3;
          continue;
        }
        const c = source[i++];
        corps += c === "[" ? "\\[" : c;
        if (replie && autreCasse(c)) supplement += autreCasse(c);
      }
      i++;
      return corps + supplement + "]";
    };

    while (i < source.length) {
      const c = source[i];
      if (c === "\\") { sortie += echappement(false); continue; }
      if (c === "[") { sortie += classe(); continue; }
      if (c === "(") {
        pile.push(replie);
        if (source.startsWith("(?i:", i)) {
          replie = true;
          sortie += "(?:";
          i += 4;
          continue;
        }
        const tete = /^\((?:\?(?::|=|!|<=|<!))?/.exec(source.slice(i))[0];
        sortie += tete;
        i += tete.length;
        continue;
      }
      if (c === ")") { replie = pile.pop(); sortie += c; i++; continue; }
      if (c === ".") { sortie += "[^\\n]"; i++; continue; }
      if (c === "$") { sortie += "(?=\\n?(?![\\s\\S]))"; i++; continue; }
      const quantificateur = c === "{" && /^\{\d*,?\d*\}/.exec(source.slice(i));
      if (quantificateur) { sortie += quantificateur[0]; i += quantificateur[0].length; continue; }
      if (replie && autreCasse(c)) { sortie += `[${c}${autreCasse(c)}]`; i++; continue; }
      sortie += c === "{" || c === "}" || c === "]" ? "\\" + c : c;
      i++;
    }
    return sortie;
  }

  const motif = (source, ignoreCasse, drapeaux = "g") =>
    new RegExp(traduire(source), drapeaux + "u" + (ignoreCasse ? "i" : ""));

  // re.escape
  const echapper = (s) => s.replace(/[^\p{L}\p{N}_]/gu, (c) =>
    SYNTAXE.has(c) || c === "-" ? "\\" + c : c);

  // --- chaines ------------------------------------------------------------

  // le caractere (point de code entier) qui occupe la position i
  function car(texte, i) {
    const c = texte.charCodeAt(i);
    if (c >= 0xdc00 && c <= 0xdfff && i > 0) {
      const p = texte.codePointAt(i - 1);
      if (p > 0xffff) return String.fromCodePoint(p);
    }
    const p = texte.codePointAt(i);
    return p === undefined ? "" : String.fromCodePoint(p);
  }
  const alnum = (texte, i) => /[\p{L}\p{N}]/u.test(car(texte, i));

  const sansMarques = (s) => s.normalize("NFD").replace(/\p{Mn}/gu, "");

  // repli casse + accents a LONGUEUR constante : les positions trouvees dans
  // le texte replie valent dans l'original
  function replier(texte) {
    let sortie = "";
    for (const c of texte) {
      const base = sansMarques(c);
      const bas = (base ? String.fromCodePoint(base.codePointAt(0)) : c).toLowerCase();
      sortie += bas.length === c.length ? bas : c;
    }
    return sortie;
  }

  const estMinuscule = (s) => /\p{Ll}/u.test(s) && !/[\p{Lu}\p{Lt}]/u.test(s);
  const estMajuscule = (s) => /\p{Lu}/u.test(s) && !/[\p{Ll}\p{Lt}]/u.test(s);
  const estCapitalise = (s) => /^[\p{Lu}\p{Lt}][\p{Ll}]*$/u.test(s);

  const NoirciPy = {
    traduire, motif, echapper, car, alnum, sansMarques, replier,
    estMinuscule, estMajuscule, estCapitalise,
  };
  globalThis.NoirciPy = NoirciPy;
  if (typeof module !== "undefined") module.exports = NoirciPy;
})();
