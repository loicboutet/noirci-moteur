# Noirci

Pseudonymisation réversible de textes français avant envoi à un LLM. On
détecte les données personnelles, on les remplace par des jetons, on envoie
le texte masqué au modèle, et on restaure les valeurs dans la réponse.

Développé par **[5000.dev](https://5000.dev)**. Licence MIT.

| | |
|---|---|
| Service et essai en ligne | [noirci.fr](https://noirci.fr) |
| Modèle | [huggingface.co/5000dev/noirci](https://huggingface.co/5000dev/noirci) (v16), aussi sur [noirci.fr](https://noirci.fr/telechargements) |
| Benchmark | [huggingface.co/datasets/5000dev/noirci-bench](https://huggingface.co/datasets/5000dev/noirci-bench) |

## Quatre façons de s'en servir

| | Où | Pour quoi |
|---|---|---|
| Service web et API | `web/` | essai sans compte, comptes, clés, `POST /v1/anonymize` |
| Ligne de commande | `cli/` | Linux, macOS, Windows ; s'intercale devant un agent, serveur MCP inclus |
| Extension navigateur | `extension/` | ChatGPT, Claude, Gemini, Mistral, Perplexity ; tout reste dans le navigateur |
| Bibliothèque | `bench/detect` (Python), `engine/ruby` | dans votre code |

Les quatre appliquent les mêmes règles et le même modèle. Une différence : l'essai
du site et l'extension laissent en clair les dates et les montants ordinaires,
sauf si vous cochez la case. L'API, la ligne de commande et la bibliothèque les
masquent. Une date de naissance reconnue est masquée partout. Les résultats
ci-dessous sont mesurés avec les dates et les montants masqués.

## Résultats

Une donnée n'est protégée que si **100 % de ses caractères significatifs sont
masqués**. Masquer « Jean » dans « Jean Dupont » compte comme une fuite. Un F1
par token, lui, récompense ce demi-succès.

Mesuré le 24/12/2026 avec le modèle v16, sur des jeux publics (sauf le dernier) :

| Jeu | Données | Fuite | Dont personnes | Masqué en trop |
|---|---|---|---|---|
| Décisions de justice et comptes rendus médicaux | 1 826 | **1,8 %** | 0,6 % | 20,9 % |
| Messages courts, formats du monde entier | 1 230 | **6,4 %** | 1,3 % | 40,0 % |
| Documents financiers | 2 058 | **10,0 %** | 14,8 % | 41,3 % |
| Annonces légales et documents d'entreprise | 657 | **0,0 %** | 0,0 % | 4,5 % |
| Phrases de Wikipédia | 2 362 | **3,2 %** | 0,6 % | 17,6 % |
| Pages professionnelles du web | 619 | **7,9 %** | 1,1 % | 26,5 % |

- **Décisions de justice et comptes rendus médicaux** : 355 extraits de vrais documents français (noms fictifs réinsérés), annotés par des humains dans le projet européen MAPA. D'autres documents de cette collection ont servi à entraîner le modèle (la version 15, entraînée sans eux, laissait passer 2,8 % au lieu de 1,9).
- **Messages courts, formats du monde entier** : 500 messages synthétiques en français du jeu french-pii-eval, écrits par d'autres : mots de passe, comptes, téléphones et adresses étrangers. Le jeu le plus éloigné de nos documents habituels.
- **Documents financiers** : 352 documents synthétiques du jeu Gretel (contrats, relevés, fichiers d'échange). Notre plus mauvais résultat, en partie parce que ce jeu compte comme noms des mots comme « Veuillez » ou « Le Freelance », et comme dates des heures et des durées que Noirci laisse en clair. Sa partie apprentissage a servi à l'entraînement.
- **Annonces légales et documents d'entreprise** : 60 annonces BODACC et 20 documents rédigés à la main, notre propre jeu. Il ressemble à ce que le modèle a appris : à lire comme un contrôle, pas comme une preuve.
- **Phrases de Wikipédia** : 1 700 phrases, hors du monde de l'entreprise. D'autres phrases de la même source ont servi à l'entraînement.
- **Pages professionnelles du web** : 100 vraies pages professionnelles tirées du web, jamais vues par le modèle, annotées par deux IA indépendantes puis arbitrées. Beaucoup parlent de logiciels peu connus : Noirci les masque dans le doute, ce que ce jeu compte comme masqué en trop.

Modèle seul, sans motifs ni sommes de contrôle, face aux modèles publiés que
nous avons rejoués avec le même outil :

| Modèle | Justice et médical | Messages courts | Financier |
|---|---|---|---|
| **Noirci v16** | 2,0 % | 7,7 % | 9,2 % |
| nym-pii-multilingual | 6,7 % | 6,9 % | 29,7 % |
| bardsai eu-pii v3 | 8,3 % | 8,1 % | 35,3 % |
| GLiNER2 PII | 12,4 % | 13,4 % | 25,6 % |
| Noirci v14 (août 2026) | 15,5 % | 8,0 % | 26,8 % |
| camembert-ner | 39,6 % | 43,5 % | 55,0 % |
| Solstrel EU pro | 40,8 % | 18,1 % | non mesuré |
| Anonym-IA V2 | 48,8 % | 30,4 % | 60,8 % |
| OpenAI privacy-filter | 61,1 % | 24,4 % | 43,6 % |
| tabularis eu-pii-safeguard | 65,9 % | 14,7 % | 65,0 % |
| camembert-pii-fr-v2 | 90,2 % | 1,0 % * | 59,6 % |

À lire avec ces réserves :

- Un pays ou une région seuls n'identifient personne : Noirci les laisse en clair, et nous les retirons de la référence de chaque jeu. La comparaison des modèles seuls garde les jeux d'origine, pays compris.
- « Masqué en trop » est la part du texte masqué que le jeu n'avait pas annotée. Ce n'est pas toujours une erreur : ces jeux ne signalent pas les montants, les références ou certaines dates, que Noirci masque exprès.
- Plusieurs de ces modèles ne cherchent pas les noms d'organisations, ou visent surtout l'anglais. Ils sont pénalisés ici pour ce qu'ils n'ont jamais prétendu faire : la conclusion est « meilleur pour des documents français », pas « meilleur dans l'absolu ».
- Nous avons un avantage sur la première et la troisième colonne : d'autres documents des mêmes collections ont servi à l'entraînement de Noirci. La version 15 entraînée sans ceux de la première y laissait passer 3,1 % au lieu de 2,2. Sur les messages courts, un autre modèle fait mieux que nous.
- \* Ce modèle a été entraîné sur la partie apprentissage du jeu des messages courts, d'où son score. Chaque modèle est lancé avec ses réglages par défaut et un décodage simple ; ses auteurs feraient peut-être mieux.

## Reproduire

```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt datasets huggingface_hub
mkdir -p models/noirci && for f in model_int8.onnx tokenizer.json config.json; do
  curl -fL -o models/noirci/$f https://noirci.fr/telechargements/modele/v16/$f; done
.venv/bin/python -m bench.real.tiers --sortie data/tiers
.venv/bin/python -m bench.detect.run data/tiers/mapa.jsonl --detector noirci
```

Sur vos propres documents, il faut un JSONL au format
`{"id", "text", "entities": [{"start", "end", "type", "value"}]}`.

## Architecture

Chaque couche ne propose que ce que les précédentes n'ont pas déjà pris ;
ce qui chevauche est découpé, jamais jeté.

1. **Motifs et sommes de contrôle** (`bench/detect/regex_layer.py`). Les
   identifiants à clé valide (IBAN, SIRET, NIR, TVA, carte) décident seuls, les
   motifs faibles exigent un mot de contexte.
2. **Vocabulaire local** (`vocabulaire.py`). Ce que seul le déploiement connaît :
   sa raison sociale, ses clients, ses projets.
3. **Modèle** (`ner_onnx.py`). CamemBERT-base affiné, exporté en ONNX int8
   (186 Mo), sur processeur ordinaire.
4. **Communes INSEE** (`gazetteer.py`).
5. **Propagation** (`propagation.py`). Un nom trouvé une fois est retrouvé dans
   tout le document : capitales, civilité, énumérations.

Le moteur de réversibilité (`engine/`) tient la table de correspondance et
restaure la réponse, y compris quand le LLM a mis les jetons en gras ou changé
leur casse.

## Une référence, trois portages

Python (`bench/detect`) fait foi. Ruby (service), Rust (ligne de commande) et
JavaScript (extension) lisent des règles **générées** depuis la référence et
rejouent les mêmes vecteurs figés, avec et sans modèle.

```bash
python engine/parite/generer_vecteurs.py --verifier   # la référence n'a pas dérivé
ruby engine/ruby/test_vecteurs.rb
(cd cli && cargo test --release)
(cd extension && npm ci && node preparer.js && node test.js)
```

## Entraîner

`bench/corpus/v16.py` (à la suite de `v15.py`) construit le corpus (synthétique métier, trois sources
tierces libres, 9 000 paragraphes réels du web et 3 500 courriers générés,
annotés par un grand modèle ouvert), `bench/train/finetune_gpu.py` entraîne en
six minutes sur un GPU, `bench/train/exporter.py` compresse et refuse de livrer
si la compression fait fuir.

## Limites connues

- **Aucun détecteur n'est infaillible.** Relisez un document sensible avant de
  l'envoyer.
- **Le texte masqué reste une donnée personnelle** au sens du RGPD tant que la
  table existe, et le contexte peut suffire à reconnaître quelqu'un.
- **Le sur-masquage est réel** : des dates, des lieux ou des organisations sans
  enjeu sont masqués. Cela gêne parfois la réponse du LLM, sans rien exposer.
  Les heures, les durées, les jours seuls et les sigles courants restent en clair.
- **Les montants nus dans un tableau** (`200.00` sous un en-tête lointain) ne
  sont pas toujours vus.
- **Français d'abord.** Des formats étrangers sont couverts, ce n'est pas un
  modèle multilingue.

## Sources tierces

Voir `NOTICE`.
