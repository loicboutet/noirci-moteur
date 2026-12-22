// Chargement des listes embarquees (donnees/, copiees par preparer.js).
// Une liste illisible n'arrete rien : elle est signalee a l'utilisateur.
(() => {
  "use strict";

  // `racine` : l'adresse de l'extension (un worker n'a pas chrome.runtime)
  async function chargerDonnees(racine) {
    const pannes = [];
    const lire = async (nom) => {
      try {
        const reponse = await fetch(new URL(`donnees/${nom}`, racine));
        if (!reponse.ok) throw new Error(String(reponse.status));
        return await reponse.text();
      } catch (e) {
        pannes.push(`${nom} illisible (${e.message})`);
        return "";
      }
    };
    const [communes, outils] = await Promise.all(
      ["gazetteer_communes.txt", "tools_grand_public.txt"].map(lire));
    globalThis.Noirci.configurer({ communes, outils, pannes });
  }

  globalThis.chargerDonnees = chargerDonnees;
})();
