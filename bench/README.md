# bench — benchmark PII FR + harness de scoring (phase 1)

Outillage hors ligne en Python. Métrique reine : **leak rate par type d'entité**.

## Setup

```bash
python3 -m venv .venv && .venv/bin/pip install -r bench/requirements.txt
```

## Usage

```bash
# tests
.venv/bin/python -m pytest bench/tests/ -q

# générer les corpus (déterministes par seed ; pools de templates
# train/éval DISJOINTS, voir synth/templates.py)
.venv/bin/python -m bench.synth.build --split eval --n 1500 --seed 202607 --out data/bench_v1.jsonl
.venv/bin/python -m bench.synth.build --split train --n 100000 --seed 42 --out data/corpus_train_100k.jsonl

# scorer des prédictions contre le gold
.venv/bin/python -m bench.harness.score data/bench_v0.jsonl predictions.jsonl

# lancer un détecteur sur le gold (rapport TOUT / CLEAN / BRUITÉ OCR)
# détecteurs : regex | ner | regex+ner | full | hybrid | camembert-ner
.venv/bin/python -m bench.detect.run data/bench_v0.jsonl --detector hybrid
```

`hybrid` est le candidat produit (1,21 % de fuite sur bench_v0). Les
détecteurs NER demandent les modèles dans `models/camembert-pii/` et
`models/camembert-ner/` (hors git, export + quantization : voir la docstring
de `bench/detect/ner_onnx.py` — ne PAS utiliser les exports ONNX publiés par
Anonym-IA, ils sont cassés, et quantizer avec la recette du module).

## Format d'échange (gold et prédictions)

JSONL, un segment par ligne :

```json
{"id": "rh-0002", "text": "...", "domain": "rh", "noise": false,
 "entities": [{"start": 10, "end": 21, "type": "PERSON", "value": "Jean Dupont"}]}
```

Un candidat (regex, NER, GLiNER…) doit juste produire ce format sur les mêmes
textes ; le harness fait le reste.

## Règles de scoring

- Une entité gold est couverte seulement si 100 % de ses caractères
  significatifs sont masqués, tous types confondus. Un IBAN masqué aux 3/4 est
  compté en fuite (`partial`).
- Le F1 exact (avec type) est secondaire : frontières normalisées (ponctuation,
  espaces, titres M./Mme/Me/Dr).
- `overmask_rate` mesure le bruit imposé au LLM (caractères masqués hors gold).

## Contenu

- `pii/checksums.py` : générateurs + validateurs NIR, IBAN FR, SIREN/SIRET,
  TVA, Luhn (CB). Serviront aussi à la couche A de détection.
- `pii/generators.py` : valeurs PII fr_FR avec formats de surface variés,
  variantes de personnes ("M. Dupont", "DUPONT").
- `synth/` : templates métier (juridique, compta, RH, immobilier, email) +
  injection avec offsets gold + bruitage OCR à longueur constante.
- `harness/score.py` : scoring + CLI.
- `detect/regex_layer.py` : couche A (regex + checksums, pré-normalisation
  OCR, contexte pour les patterns faibles, dates/montants). Futur module
  produit.
- `detect/ner_onnx.py` : couche B (Anonym-IA V2, notre export ONNX int8,
  fenêtrage, recalage des spans sur les frontières de mots).
- `detect/propagation.py` : propagation document-entier des variantes de
  personnes ("DUPONT", "M. Dupont"). Socle du futur moteur de réversibilité.
- `detect/run.py` : lance un détecteur sur un gold et affiche les scores
  (les autres candidats s'ajoutent dans `DETECTORS`).

## Jeux de données

- `data/bench_v0.jsonl` (600 seg.) : premier jeu, gelé. Templates "vus"
  pendant le réglage du pipeline.
- `data/bench_v1.jsonl` (1 500 seg.) : gelé. Pool EVAL, avant enrichissement
  des générateurs.
- `data/bench_v2.jsonl` (1 500 seg., 10 158 entités) : **référence**. Pool
  EVAL + générateurs enrichis des remontées réelles (montants point/EUR,
  lieux-dits, plages de numéros, marques MAJUSCULES/sigles/domaines,
  "Nom, Prénom" état civil, villes St-, boilerplate d'annonces légales non
  étiqueté).
- `data/bench_real_v0.jsonl` (80 seg.) : éval réelle — BODACC (vraies
  valeurs) + 20 documents rédigés main. Pré-annoté, à relire humainement.
- `data/corpus_train_100k_v2.jsonl` (100 000 seg., 611 105 entités) :
  corpus d'entraînement (fine-tune). HORS git : régénérer via le manifest
  `data/corpus_train_100k_v2.manifest.json` (seed 43, sha256 dedans).
  Remplace la v1 (manifest conservé pour référence).

## Limite

Corpus 100 % synthétique : suffisant pour développer et comparer, pas pour
conclure. L'éval réelle annotée main (Judilibre, BODACC, documents fictifs
relus) est la tâche suivante (voir kanban phase 1).
