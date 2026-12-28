# Extension Noirci

Signale les données personnelles dans ce que vous vous apprêtez à envoyer à
une IA, les masque si vous le demandez, et remet les vraies valeurs dans la
réponse. **La détection tourne dans le navigateur, modèle compris.**

ChatGPT, Claude, Gemini, Mistral et Perplexity. Chrome, Edge et Firefox.

## Le parti pris : signaler, pas corriger

L'extension ne masque **jamais** automatiquement. Un bandeau dit combien de
données il a trouvées et propose de les masquer. Vous décidez. Si le champ ne
se laisse pas modifier, elle le dit et copie le texte masqué.

## Ce qui est détecté

Le détecteur « noirci » de la référence Python (`bench/detect/run.py`) : motifs
et sommes de contrôle, vocabulaire local, modèle de reconnaissance des noms,
communes, propagation et énumérations, filtre des outils grand public.

Sans le modèle (188 Mo, téléchargé à la demande), seuls les motifs, les
communes et les noms précédés d'une civilité sont pris, et l'extension
affiche que les noms ne sont pas masqués.

Les dates et les montants sont détectés mais restent en clair, sauf si la case
de la fenêtre est cochée. Une date de naissance reconnue, un nom de personne
ou de rue qui contient une date sont toujours masqués (`preciser` dans
`src/moteur.js`).

## Construire et charger

```bash
cd extension
npm install
npm run preparer      # copie les listes de data/ et onnxruntime-web
./empaqueter.sh       # dist/noirci-chrome.zip et dist/noirci-firefox.zip
```

Chrome ou Edge : `chrome://extensions`, mode développeur, « Charger
l'extension non empaquetée », dossier `extension/` (après `npm run
preparer`). Firefox : `about:debugging`, « Charger un module temporaire »,
`dist/firefox/manifest.json`.

## Changer de modèle

Un seul fichier, `src/config_modele.js` : nom, adresse, taille et empreinte
des trois fichiers, taille de fenêtre. Format attendu : camembert en ONNX,
`tokenizer.json` Unigram, `config.json` avec `id2label`.

## Quand la référence Python change

```bash
python extension/generer_motifs.py    # depuis la racine du depot
```

Les expressions régulières et les listes de types sont recopiées dans
`src/motifs.js`. La logique (ordre des couches, propagation) se porte à la
main dans `src/moteur.js`.

## Organisation

| Fichier | Rôle |
|---|---|
| `src/moteur.js` | pipeline, table de correspondance |
| `src/ner.js`, `src/tokeniseur.js` | fenêtrage et décodage du modèle, Unigram avec positions |
| `src/travailleur.js` | fil de détection : téléchargement, empreinte, cache, inférence |
| `src/arriere_plan.js` | table, messages ; document invisible (Chrome) ou fil direct (Firefox) |
| `src/contenu.js` | signalement et masquage dans les pages de discussion |
| `src/fenetre.*` | la fenêtre de l'extension |

## Vérifier

```bash
node test.js                          # moteur, sans modele
node parite.js jeu.jsonl --modele ../models/noirci --sortie pred.jsonl
node parite_tokeniseur.js reference.jsonl tokenizer.json
./empaqueter.sh && node test_navigateur.js   # extension reelle dans Chromium
```

## Parité mesurée (22/12/2026)

80 documents de `bench_real_v0` et 300 de `bench_realvals` : à version
d'onnxruntime égale (1.31.1 des deux côtés), 0 document différent de la
référence Python. Avec la référence en 1.28.0, 16 documents diffèrent
(les noyaux int8 ne rendent pas les mêmes logits) pour +0,15 point de fuite
sur `real_v0` et 0 sur `realvals`. Mesurer avec la même version des deux côtés.

La référence Python fenêtre ce modèle à 510 tokens (son nom manque dans
`_MODEL_MAX`), l'extension à 380 comme Ruby et Rust : mêmes prédictions sur
ces 380 documents.

## Limites

- Les valeurs restaurées sont écrites dans la page : le site peut les lire.
- La table des jetons est en clair dans le stockage local de l'extension.
- Firefox n'isole pas les pages d'extension : inférence sur un seul fil.
