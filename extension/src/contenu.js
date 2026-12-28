// Insertion dans les interfaces de discussion.
//
// Le pari : ne PAS masquer automatiquement. Un remplacement silencieux dans
// le champ de saisie d'un utilisateur est une mauvaise idee, il perd le
// controle de ce qu'il envoie et ne sait plus ce que le modele a vu. On
// signale, on propose, il decide.
(() => {
  "use strict";

  const SELECTEURS = [
    "#prompt-textarea",                                    // ChatGPT
    'div.ProseMirror[contenteditable="true"]',             // Claude
    'div.ql-editor[contenteditable="true"]',               // Gemini
    'div[contenteditable="true"][role="textbox"]',
    "textarea[data-testid]",
    "textarea",                                            // Mistral, Perplexity
    'div[contenteditable="true"]',
  ];

  let bandeau = null;
  let precedent = "";          // texte vu au tour precedent
  let analyse = null;          // dernier texte analyse
  let ferme = null;            // texte pour lequel le bandeau a ete ferme
  let occupe = false;
  let signale = null;          // le champ dont parle le bandeau
  let table = {};

  async function demander(message) {
    const reponse = await chrome.runtime.sendMessage(message);
    if (!reponse || reponse.erreur) throw new Error(reponse?.erreur || "pas de réponse");
    return reponse.resultat;
  }

  const zoneTexte = (champ) => champ.value !== undefined;
  const lire = (champ) => (zoneTexte(champ) ? champ.value : champ.innerText);
  const compacter = (t) => t.replace(/\s+/g, " ").trim();

  function champActif() {
    const actif = document.activeElement;
    if (actif && actif.matches?.('textarea, [contenteditable="true"]')) return actif;
    for (const s of SELECTEURS) {
      const el = document.querySelector(s);
      if (el && el.getClientRects().length) return el;
    }
    return null;
  }

  // Rend vrai seulement si le champ contient bien le nouveau texte : croire
  // qu'on envoie un texte masque alors qu'il ne l'est pas serait pire que tout.
  async function ecrire(champ, texte) {
    champ.focus();
    if (zoneTexte(champ)) {
      const setter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, "value").set;
      setter.call(champ, texte);
      champ.dispatchEvent(new Event("input", { bubbles: true }));
    } else {
      // les editeurs riches (ProseMirror, Quill) n'acceptent que les gestes
      // d'edition du navigateur
      const selection = window.getSelection();
      const tout = document.createRange();
      tout.selectNodeContents(champ);
      selection.removeAllRanges();
      selection.addRange(tout);
      document.execCommand("insertText", false, texte);
    }
    await new Promise((r) => setTimeout(r, 120));
    return compacter(lire(champ)) === compacter(texte);
  }

  function creerBandeau() {
    const el = document.createElement("div");
    el.className = "noirci-bandeau";
    el.setAttribute("role", "status");
    el.innerHTML = `
      <span class="noirci-point"></span>
      <span class="noirci-textes">
        <span class="noirci-message"></span>
        <span class="noirci-alerte"></span>
      </span>
      <button type="button" class="noirci-action">Masquer</button>
      <button type="button" class="noirci-fermer" aria-label="Fermer">×</button>`;
    document.body.appendChild(el);
    el.querySelector(".noirci-fermer").addEventListener("click", () => {
      el.classList.remove("noirci-visible");
      const champ = champActif();
      ferme = champ ? lire(champ) : null;
    });
    el.querySelector(".noirci-action").addEventListener("click", masquerChamp);
    return el;
  }

  function alerte(resultat) {
    const messages = [];
    if (!resultat.noms) messages.push("Les noms de personnes et de sociétés ne sont pas masqués (modèle non actif).");
    if (resultat.erreurs?.length) messages.push("Une partie de la détection a échoué : relisez avant d'envoyer.");
    return messages.join(" ");
  }

  function montrer(message, avertissement = "", action = false) {
    bandeau = bandeau || creerBandeau();
    bandeau.querySelector(".noirci-message").textContent = message;
    bandeau.querySelector(".noirci-alerte").textContent = avertissement;
    bandeau.querySelector(".noirci-action").hidden = !action;
    bandeau.classList.add("noirci-visible");
  }

  const cacher = () => bandeau?.classList.remove("noirci-visible");
  const pluriel = (n, mot) => `${n} ${mot}${n > 1 ? "s" : ""}`;

  async function surveiller() {
    const champ = champActif();
    if (!champ || occupe) return;
    const texte = lire(champ);
    // on attend que la frappe s'arrete
    if (texte !== precedent) { precedent = texte; return; }
    if (texte === analyse || texte === ferme) return;
    analyse = texte;
    if (texte.trim().length < 12) { cacher(); return; }

    occupe = true;
    try {
      const resultat = await demander({ type: "analyser", texte });
      if (lire(champ) !== texte) return;
      signale = champ;
      const n = resultat.spans.length;
      const avertissement = alerte(resultat);
      if (n) {
        const types = new Set(resultat.spans.map((s) => s.type)).size;
        montrer(`${pluriel(n, "donnée")} personnelle${n > 1 ? "s" : ""} dans votre message (${pluriel(types, "type")})`,
          avertissement, true);
      } else if (avertissement) {
        montrer("Aucune donnée repérée dans votre message", avertissement);
      } else {
        cacher();
      }
    } catch (e) {
      montrer("Noirci ne répond pas : votre message n'a pas été vérifié.", "Rechargez la page.");
    } finally {
      occupe = false;
    }
  }

  async function copier(texte) {
    try {
      await navigator.clipboard.writeText(texte);
      return true;
    } catch {
      return false;
    }
  }

  async function masquerChamp() {
    // le clic a deplace le focus : on masque le champ signale, pas un autre
    const champ = signale?.isConnected ? signale : champActif();
    if (!champ || occupe) return;
    occupe = true;
    try {
      const texte = lire(champ);
      montrer("Masquage en cours…");
      const resultat = await demander({ type: "masquer", texte });
      table = { ...table, ...resultat.jetons };
      if (lire(champ) !== texte) {
        analyse = null;
        montrer("Le message a changé pendant le masquage : recommencez.");
        return;
      }
      if (await ecrire(champ, resultat.texte)) {
        analyse = precedent = lire(champ);
        montrer(`${pluriel(resultat.nombre, "donnée")} remplacée${resultat.nombre > 1 ? "s" : ""} par des jetons`,
          alerte(resultat));
        const affiche = analyse;
        setTimeout(() => { if (analyse === affiche && !alerte(resultat)) cacher(); }, 2600);
      } else {
        const ok = await copier(resultat.texte);
        analyse = precedent = lire(champ);
        montrer("Attention : le champ n'a pas été remplacé.",
          ok ? "Le texte masqué est copié : effacez le champ puis collez-le." : "Utilisez la fenêtre de Noirci pour masquer ce texte.");
      }
    } catch (e) {
      montrer("Masquage impossible : votre message n'a pas été modifié.", e.message);
    } finally {
      occupe = false;
    }
  }

  // Restauration : on remet les vraies valeurs dans les reponses affichees,
  // jamais dans ce que l'utilisateur est en train d'ecrire.
  const EXCLUS = 'textarea, input, script, style, [contenteditable]:not([contenteditable="false"]), .noirci-bandeau';
  const JETON = /\b[A-Z][A-Z0-9_]*_\d+\b/;

  function restaurerReponses() {
    if (!Object.keys(table).length) return;
    const marcheur = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    const noeuds = [];
    while (marcheur.nextNode()) {
      const noeud = marcheur.currentNode;
      if (JETON.test(noeud.nodeValue) && !noeud.parentElement?.closest(EXCLUS)) noeuds.push(noeud);
    }
    for (const noeud of noeuds) {
      const { texte } = globalThis.Noirci.restaurer(noeud.nodeValue, table);
      if (texte !== noeud.nodeValue) {
        noeud.nodeValue = texte;
        noeud.parentElement.classList.add("noirci-restaure");
      }
    }
  }

  let prevu = null;
  const planifier = () => {
    prevu = prevu || setTimeout(() => { prevu = null; restaurerReponses(); }, 250);
  };

  chrome.storage.local.get("table").then((r) => { table = r.table || {}; planifier(); });
  chrome.storage.onChanged.addListener((changements) => {
    if (changements.masquerDatesMontants) analyse = null;     // a verifier de nouveau
    if (changements.table) { table = changements.table.newValue || {}; planifier(); }
  });

  chrome.runtime.onMessage.addListener((message) => {
    if (message.type !== "copier") return;
    copier(message.resultat.texte).then((ok) => montrer(
      ok ? "Sélection copiée sans ses données personnelles" : "Copie impossible",
      alerte(message.resultat)));
  });

  setInterval(surveiller, 700);
  new MutationObserver(planifier).observe(document.body, { childList: true, subtree: true, characterData: true });
})();
