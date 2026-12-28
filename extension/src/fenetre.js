// La fenetre de l'extension : etat du modele, essai de masquage, restauration.
(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);

  async function demander(message) {
    const reponse = await chrome.runtime.sendMessage(message);
    if (!reponse || reponse.erreur) throw new Error(reponse?.erreur || "pas de réponse");
    return reponse.resultat;
  }

  const mo = (octets) => Math.round(octets / 1e6);
  let suivi = null;

  async function actualiser() {
    clearTimeout(suivi);
    let e;
    try {
      e = await demander({ type: "etat" });
    } catch (erreur) {
      $("etat-modele").textContent = `Moteur indisponible : ${erreur.message}`;
      $("alerte-modele").hidden = false;
      return;
    }
    const absent = e.etat === "absent";
    const encours = e.etat === "telechargement";
    $("etat-modele").dataset.etat = e.etat;
    $("etat-modele").textContent = encours
      ? `Téléchargement : ${mo(e.recu)} sur ${mo(e.total)} Mo`
      : absent ? "Modèle non installé" : "Modèle installé, noms reconnus hors ligne";
    if (e.erreur) $("etat-modele").textContent = e.erreur;
    $("alerte-modele").hidden = e.etat === "pret";
    $("progression").hidden = !encours;
    $("progression").value = e.total ? e.recu / e.total : 0;
    $("telecharger").hidden = !absent;
    $("telecharger").textContent = `Télécharger le modèle (${mo(e.total)} Mo, une seule fois)`;
    $("supprimer").hidden = e.etat !== "pret";
    $("nombre").textContent = e.correspondances;
    if (encours) suivi = setTimeout(actualiser, 500);
  }

  $("telecharger").addEventListener("click", async () => {
    $("telecharger").hidden = true;
    await demander({ type: "telecharger" });
    actualiser();
  });

  $("supprimer").addEventListener("click", async () => {
    await demander({ type: "supprimer" });
    actualiser();
  });

  $("masquer").addEventListener("click", async () => {
    const texte = $("entree").value;
    if (!texte.trim()) return;
    $("masquer").disabled = true;
    $("masquer").textContent = "Analyse en cours…";
    $("resultat").hidden = true;
    const avertissements = [];
    try {
      const r = await demander({ type: "masquer", texte });
      $("sortie").value = r.texte;
      $("bilan").textContent = r.nombre
        ? `${r.nombre} donnée${r.nombre > 1 ? "s" : ""} remplacée${r.nombre > 1 ? "s" : ""}`
        : "Aucune donnée repérée";
      if (!r.noms) avertissements.push("Les noms de personnes et de sociétés ne sont pas masqués.");
      if (r.erreurs.length) {
        avertissements.push(`Une partie de la détection a échoué, relisez avant d'envoyer (${r.erreurs.join(" ; ")}).`);
      }
    } catch (e) {
      $("sortie").value = "";
      $("bilan").textContent = "Masquage impossible";
      avertissements.push(e.message);
    }
    $("alerte-resultat").textContent = avertissements.join(" ");
    $("alerte-resultat").hidden = !avertissements.length;
    $("resultat").hidden = false;
    $("masquer").disabled = false;
    $("masquer").textContent = "Masquer";
    actualiser();
  });

  $("copier").addEventListener("click", async () => {
    await navigator.clipboard.writeText($("sortie").value);
    $("copier").textContent = "Copié";
    setTimeout(() => { $("copier").textContent = "Copier"; }, 1500);
  });

  $("restaurer").addEventListener("click", async () => {
    const r = await demander({ type: "restaurer", texte: $("reponse").value });
    $("restaure").value = r.texte;
    $("inconnus").hidden = !r.inconnus.length;
    $("inconnus").textContent = `Jetons inconnus, laissés tels quels : ${r.inconnus.join(", ")}`;
  });

  chrome.storage.local.get("masquerDatesMontants").then((r) => {
    $("dates-montants").checked = Boolean(r.masquerDatesMontants);
  });
  $("dates-montants").addEventListener("change", () =>
    chrome.storage.local.set({ masquerDatesMontants: $("dates-montants").checked }));

  chrome.storage.local.get("vocabulaire").then((r) => { $("vocabulaire").value = r.vocabulaire || ""; });
  $("vocabulaire").addEventListener("input", () =>
    chrome.storage.local.set({ vocabulaire: $("vocabulaire").value }));

  $("oublier").addEventListener("click", async () => {
    await demander({ type: "oublier" });
    actualiser();
  });

  actualiser();
})();
