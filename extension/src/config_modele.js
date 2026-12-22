// LE fichier a changer quand le modele change : nom, adresse, empreintes.
// Format attendu : un camembert exporte en ONNX (classification de tokens),
// son tokenizer.json (Unigram) et son config.json (id2label). La taille et
// l'empreinte sha256 de chaque fichier sont verifiees apres telechargement.
// Calcul : sha256sum model_int8.onnx tokenizer.json config.json
const NoirciModele = {
  nom: "noirci-pii-v15",
  // adresse versionnee : une extension deja installee garde SON modele
  url: "https://noirci.5000.dev/telechargements/modele/v15/",
  fichiers: {
    poids: {
      nom: "model_int8.onnx",
      taille: 186220652,
      sha256: "d33d2c7bc84925dc3814310e2516a7d67778eddf4e49efee61545bde370ac31d",
    },
    tokeniseur: {
      nom: "tokenizer.json",
      taille: 1459689,
      sha256: "256db65ca8692d809c0bf6c63d79a1c3a486475079828ab7448597bd4eddacc8",
    },
    etiquettes: {
      nom: "config.json",
      taille: 2914,
      sha256: "b72eb8a4ebd36971a896a07c1968e6f1a309bde700ef32cb58a0a4130951c3cf",
    },
  },
  // tokens utiles par fenetre (recouvrement de 64), comme Ruby et Rust
  fenetre: 380,
  // etiquette du modele -> type Noirci, quand les noms different
  equivalences: {},
  // essayer la carte graphique ; elle n'est gardee que si elle rend les
  // memes etiquettes que le processeur, et plus vite
  webgpu: true,
};
globalThis.NoirciModele = NoirciModele;
if (typeof module !== "undefined") module.exports = NoirciModele;
