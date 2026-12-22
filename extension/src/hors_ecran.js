// Document invisible de Chrome : un service worker ne peut pas creer de fil,
// lui le peut. Il relaie les demandes de l'arriere-plan.
const appeler = globalThis.creerRelais("travailleur.js");

chrome.runtime.onMessage.addListener((message, expediteur, repondre) => {
  if (message.cible !== "moteur" || expediteur.tab) return false;
  appeler(message.demande).then(
    (resultat) => repondre({ resultat }),
    (e) => repondre({ erreur: e.message }));
  return true;
});
