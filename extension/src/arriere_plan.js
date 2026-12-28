// Arriere-plan : tient la table de correspondance et fait l'intermediaire
// entre les pages (discussion, fenetre) et le fil de detection. L'extension ne
// parle a aucun serveur, sauf pour telecharger le modele quand on le demande.
import "./py.js";
import "./motifs.js";
import "./moteur.js";
import "./donnees.js";
import "./relais.js";

const { Noirci } = globalThis;
const RACINE = chrome.runtime.getURL("/");

// Chrome : un document invisible heberge le fil. Firefox : l'arriere-plan est
// une page, il le cree lui-meme.
let ouverture = null;
let relaisDirect = null;

async function moteur(demande) {
  if (!chrome.offscreen) {
    relaisDirect = relaisDirect || globalThis.creerRelais(chrome.runtime.getURL("src/travailleur.js"));
    return relaisDirect(demande);
  }
  ouverture = ouverture || chrome.offscreen.createDocument({
    url: "src/hors_ecran.html",
    reasons: ["WORKERS"],
    justification: "Faire tourner le modèle de reconnaissance des noms hors des pages visitées.",
  }).catch((e) => {
    if (!/single offscreen/i.test(e.message)) { ouverture = null; throw e; }
  });
  await ouverture;
  const reponse = await chrome.runtime.sendMessage({ cible: "moteur", demande }).catch(() => null);
  if (!reponse) {
    ouverture = null;       // document ferme ou mort : on le recreera
    throw new Error("le moteur de détection ne répond pas");
  }
  if (reponse.erreur) throw new Error(reponse.erreur);
  return reponse.resultat;
}

const lire = async (cle, defaut) => (await chrome.storage.local.get(cle))[cle] ?? defaut;

let secours = null;

// les dates et les montants ordinaires restent en clair, sauf si la case de la
// fenetre est cochee
async function analyser(texte) {
  const resultat = await detecter(texte);
  if (!await lire("masquerDatesMontants", false)) resultat.spans = Noirci.sansDatesNiMontants(resultat.spans);
  return resultat;
}

async function detecter(texte) {
  const vocabulaire = await lire("vocabulaire", "");
  try {
    return await moteur({ type: "analyser", texte, vocabulaire });
  } catch (e) {
    // le fil est en panne : les motifs tournent ici, et on le dit
    secours = secours || globalThis.chargerDonnees(RACINE);
    await secours;
    Noirci.configurer({ vocabulaire });
    const resultat = Noirci.analyserSansModele(texte);
    resultat.erreurs.push(`moteur : ${e.message}`);
    return resultat;
  }
}

// les ecritures de la table passent une par une
let file = Promise.resolve();
const enFile = (tache) => {
  const suite = file.then(tache, tache);
  file = suite.catch(() => {});
  return suite;
};

async function masquer(texte) {
  const analyse = await analyser(texte);
  return enFile(async () => {
    const table = await lire("table", {});
    const r = Noirci.remplacer(texte, analyse.spans, table);
    await chrome.storage.local.set({ table: { ...table, ...r.jetons } });
    return { ...r, erreurs: analyse.erreurs, noms: analyse.noms, temps: analyse.temps };
  });
}

// Firefox endort sa page d'arriere-plan apres 30 s sans evenement, ce qui
// couperait le telechargement : on la tient eveillee tant qu'il dure.
let veille = null;
function tenirEveille() {
  if (chrome.offscreen || veille) return;
  veille = setInterval(async () => {
    await chrome.runtime.getPlatformInfo();
    const e = await moteur({ type: "etat" });
    if (e.etat !== "telechargement") { clearInterval(veille); veille = null; }
  }, 15000);
}

const actions = {
  async analyser({ texte }) {
    const r = await analyser(texte);
    const table = await lire("table", {});
    return { ...r, spans: r.spans.filter((s) => !Object.hasOwn(table, s.valeur)) };
  },
  masquer: ({ texte }) => masquer(texte),
  restaurer: async ({ texte }) => Noirci.restaurer(texte, await lire("table", {})),
  etat: async () => ({
    ...(await moteur({ type: "etat" })),
    correspondances: Object.keys(await lire("table", {})).length,
  }),
  telecharger: async () => { tenirEveille(); return moteur({ type: "telecharger" }); },
  supprimer: () => moteur({ type: "supprimer" }),
  oublier: () => enFile(() => chrome.storage.local.set({ table: {} })),
};

chrome.runtime.onMessage.addListener((message, expediteur, repondre) => {
  if (message.cible || expediteur.id !== chrome.runtime.id || !actions[message.type]) return false;
  actions[message.type](message).then(
    (resultat) => repondre({ resultat: resultat ?? null }),
    (e) => repondre({ erreur: e.message }));
  return true;
});

const SITES = chrome.runtime.getManifest().content_scripts[0].matches;

chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.removeAll(() => chrome.contextMenus.create({
    id: "noirci-masquer",
    title: "Copier la sélection sans ses données personnelles",
    contexts: ["selection"],
    documentUrlPatterns: SITES,
  }));
});

chrome.contextMenus.onClicked.addListener(async (info, onglet) => {
  if (info.menuItemId !== "noirci-masquer" || !onglet?.id) return;
  const resultat = await masquer(info.selectionText || "");
  await chrome.tabs.sendMessage(onglet.id, { type: "copier", resultat });
});
