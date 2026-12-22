// Parle au fil de detection, et le relance s'il meurt (memoire, panne).
(() => {
  "use strict";

  function creerRelais(adresse) {
    let fil = null;
    let numero = 0;
    const attentes = new Map();

    function demarrer() {
      fil = new Worker(adresse, { type: "module" });
      fil.onmessage = ({ data }) => {
        const attente = attentes.get(data.numero);
        attentes.delete(data.numero);
        if (!attente) return;
        if (data.erreur) attente.rejeter(new Error(data.erreur));
        else attente.resoudre(data.resultat);
      };
      fil.onerror = (e) => {
        fil.terminate();
        fil = null;
        for (const a of attentes.values()) a.rejeter(new Error(e.message || "le fil de détection s'est arrêté"));
        attentes.clear();
      };
    }

    return (message) => new Promise((resoudre, rejeter) => {
      if (!fil) demarrer();
      attentes.set(++numero, { resoudre, rejeter });
      fil.postMessage({ numero, message });
    });
  }

  globalThis.creerRelais = creerRelais;
})();
