// Le fil qui detecte : listes, modele, telechargement. Tout ce qui est lourd
// vit ici, jamais dans la page visitee.
import * as ort from "../vendor/ort.webgpu.min.mjs";
import "./py.js";
import "./motifs.js";
import "./moteur.js";
import "./ner.js";
import "./tokeniseur.js";
import "./donnees.js";
import "./config_modele.js";

const { Noirci, NoirciNer, NoirciTokeniseur, NoirciModele: CONFIG } = globalThis;
const RACINE = new URL("../", import.meta.url).href;
const CACHE = "noirci-modele";
// Cache Storage veut une adresse http : la cle est l'empreinte, un nouveau
// modele ne peut donc jamais etre confondu avec l'ancien
const cle = (fichier) => `https://modele.noirci.invalid/${fichier.sha256}`;
const FICHIERS = Object.values(CONFIG.fichiers);
const TOTAL = FICHIERS.reduce((s, f) => s + f.taille, 0);

ort.env.wasm.wasmPaths = `${RACINE}vendor/`;
// plusieurs fils seulement si la page est isolee (Chrome, voir le manifest)
ort.env.wasm.numThreads = self.crossOriginIsolated
  ? Math.max(1, Math.min(4, Math.floor(navigator.hardwareConcurrency / 2))) : 1;

const suivi = { telechargement: false, recu: 0, erreur: "", moteur: "", tempsChargement: 0, dernierTemps: 0 };
let chargement = null;        // promesse de la fonction de detection
let session = null;
const listes = chargerListes();

async function chargerListes() {
  await globalThis.chargerDonnees(RACINE);
}

async function present() {
  const cache = await caches.open(CACHE);
  for (const f of FICHIERS) if (!(await cache.match(cle(f)))) return false;
  return true;
}

async function etat() {
  const installe = await present();
  return {
    etat: suivi.telechargement ? "telechargement" : installe ? "pret" : "absent",
    modele: CONFIG.nom,
    recu: suivi.recu,
    total: TOTAL,
    erreur: suivi.erreur,
    charge: Boolean(session),
    moteur: suivi.moteur,
    fils: ort.env.wasm.numThreads,
    tempsChargement: suivi.tempsChargement,
    dernierTemps: suivi.dernierTemps,
  };
}

const hexa = (tampon) => [...new Uint8Array(tampon)].map((o) => o.toString(16).padStart(2, "0")).join("");

async function recevoir(fichier, deja) {
  const adresse = new URL(fichier.nom, CONFIG.url).href;
  const reponse = await fetch(adresse, { cache: "no-store", credentials: "omit" });
  if (!reponse.ok) throw new Error(`${fichier.nom} : le serveur répond ${reponse.status}`);
  const octets = new Uint8Array(fichier.taille);
  let recu = 0;
  const lecteur = reponse.body.getReader();
  for (;;) {
    const { done, value } = await lecteur.read();
    if (done) break;
    if (recu + value.length > fichier.taille) throw new Error(`${fichier.nom} : plus gros qu'attendu, refusé`);
    octets.set(value, recu);
    recu += value.length;
    suivi.recu = deja + recu;
  }
  if (recu !== fichier.taille) throw new Error(`${fichier.nom} : téléchargement incomplet`);
  if (hexa(await crypto.subtle.digest("SHA-256", octets)) !== fichier.sha256) {
    throw new Error(`${fichier.nom} : empreinte différente de celle attendue, fichier refusé`);
  }
  return octets;
}

async function telecharger() {
  if (suivi.telechargement) return;
  suivi.telechargement = true;
  suivi.erreur = "";
  suivi.recu = 0;
  try {
    // demande au navigateur de ne pas evincer le cache quand le disque manque
    await navigator.storage?.persist?.();
    const cache = await caches.open(CACHE);
    let deja = 0;
    for (const fichier of FICHIERS) {
      if (!(await cache.match(cle(fichier)))) {
        const octets = await recevoir(fichier, deja);
        await cache.put(cle(fichier), new Response(octets));
      }
      deja += fichier.taille;
      suivi.recu = deja;
    }
    // les fichiers d'un ancien modele ne servent plus
    const gardes = new Set(FICHIERS.map(cle));
    for (const requete of await cache.keys()) {
      if (!gardes.has(requete.url)) await cache.delete(requete);
    }
  } catch (e) {
    suivi.erreur = e.message === "Failed to fetch" || e.name === "TypeError"
      ? "Téléchargement impossible : vérifiez la connexion." : e.message;
  } finally {
    suivi.telechargement = false;
  }
}

async function supprimer() {
  await session?.release();
  session = null;
  chargement = null;
  suivi.moteur = "";
  suivi.erreur = "";
  await caches.delete(CACHE);
}

const lireFichier = async (cache, f) => new Uint8Array(await (await cache.match(cle(f))).arrayBuffer());

const TEMOIN = "Bonjour, Claire Baudry de la société Vernet Industries, 12 rue des Lilas à Nantes.";

// La carte graphique n'est gardee que si elle rend exactement les memes
// etiquettes que le processeur, et plus vite : le modele est quantifie, rien
// ne le garantit.
async function choisirMoteur(poids, tokeniseur) {
  const processeur = await ort.InferenceSession.create(poids, { executionProviders: ["wasm"] });
  suivi.moteur = "wasm";
  if (!CONFIG.webgpu || !navigator.gpu) return processeur;
  let carte = null;
  try {
    if (!(await navigator.gpu.requestAdapter())) return processeur;
    carte = await ort.InferenceSession.create(poids, { executionProviders: ["webgpu"] });
    const ids = [tokeniseur.identifiant("<s>"), ...tokeniseur.encoder(TEMOIN).ids, tokeniseur.identifiant("</s>")];
    const mesurer = async (s) => {
      const inferer = NoirciNer.inferenceOrt(ort, s);
      await inferer(ids);
      const depart = performance.now();
      const sortie = await inferer(ids);
      return { sortie: sortie.join(), duree: performance.now() - depart };
    };
    const a = await mesurer(processeur);
    const b = await mesurer(carte);
    if (a.sortie === b.sortie && b.duree < a.duree) {
      await processeur.release();
      suivi.moteur = "webgpu";
      return carte;
    }
  } catch (e) {
    console.warn("Noirci : WebGPU écarté,", e.message);
  }
  await carte?.release();
  return processeur;
}

async function charger() {
  const depart = performance.now();
  const cache = await caches.open(CACHE);
  const decode = async (f) => JSON.parse(new TextDecoder().decode(await lireFichier(cache, f)));
  const tokeniseur = NoirciTokeniseur.creerTokeniseur(await decode(CONFIG.fichiers.tokeniseur));
  const { id2label } = await decode(CONFIG.fichiers.etiquettes);
  session = await choisirMoteur(await lireFichier(cache, CONFIG.fichiers.poids), tokeniseur);
  const ner = NoirciNer.creerNer({
    tokeniseur,
    inferer: NoirciNer.inferenceOrt(ort, session),
    etiquettes: id2label,
    fenetre: CONFIG.fenetre,
    equivalences: CONFIG.equivalences,
  });
  suivi.tempsChargement = Math.round(performance.now() - depart);
  return ner;
}

async function analyser({ texte, vocabulaire }) {
  await listes;
  Noirci.configurer({ vocabulaire: vocabulaire || "" });
  let modele = null;
  let panne = "";
  if (!suivi.telechargement && await present()) {
    try {
      chargement = chargement || charger();
      modele = await chargement;
    } catch (e) {
      chargement = null;
      panne = `modèle : chargement impossible (${e.message})`;
    }
  }
  const depart = performance.now();
  const resultat = await Noirci.analyser(texte, modele);
  suivi.dernierTemps = Math.round(performance.now() - depart);
  if (panne) resultat.erreurs.push(panne);
  return { ...resultat, temps: suivi.dernierTemps };
}

// une analyse a la fois : la session d'inference n'est pas reentrante
let file = Promise.resolve();
const enFile = (tache) => {
  const suite = file.then(tache, tache);
  file = suite.catch(() => {});
  return suite;
};

const actions = {
  etat,
  telecharger: async () => { telecharger(); return { ...(await etat()), etat: "telechargement" }; },
  supprimer: () => enFile(async () => { await supprimer(); return etat(); }),
  analyser: (message) => enFile(() => analyser(message)),
};

self.onmessage = async ({ data: { numero, message } }) => {
  try {
    self.postMessage({ numero, resultat: await actions[message.type](message) });
  } catch (e) {
    self.postMessage({ numero, erreur: e.message || String(e) });
  }
};
