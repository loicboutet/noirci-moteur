---
language: fr
license: cc-by-4.0
task_categories:
  - token-classification
tags:
  - pii
  - anonymization
  - french
  - benchmark
size_categories:
  - 1K<n<10K
configs:
  - config_name: metier
    data_files: data/bench_v6.jsonl
    default: true
  - config_name: valeurs_reelles
    data_files: data/bench_realvals.jsonl
  - config_name: bodacc
    data_files: data/bench_real_bodacc.jsonl
  - config_name: redige_a_la_main
    data_files: data/bench_real_fictif.jsonl
  - config_name: wikiner
    data_files: data/bench_wikiner.jsonl
---

# Noirci Bench : mesurer la protection des données personnelles en français

Des textes français annotés et l'outil qui les note. Publié par
[5000.dev](https://5000.dev).

- Modèle : [5000dev/noirci](https://huggingface.co/5000dev/noirci)
- Moteur, générateurs de ces jeux et mesures sur les jeux tiers :
  [github.com/loicboutet/noirci-moteur](https://github.com/loicboutet/noirci-moteur)

## La métrique : un nom à moitié masqué est une fuite

Masquer « Jean » dans « Jean Dupont » compte ici comme un échec : le nom de
famille est parti chez le fournisseur du modèle. Une donnée n'est protégée que
si **100 % de ses caractères significatifs** sont masqués. Un F1 par jeton
récompense ce demi-succès.

L'outil donne toujours deux nombres :

- la **fuite**, part des données qui ne sont pas entièrement masquées ;
- le **masqué en trop**, part du texte masqué que le jeu n'avait pas annotée.

Sans le second, un outil qui masque tout aurait 0 % de fuite et rendrait le
document inutilisable.

```bash
python -m harness.score data/bench_v6.jsonl mes_predictions.jsonl
```

Les prédictions suivent le même format que les jeux, avec les mêmes `id`. L'outil
n'a besoin d'aucune bibliothèque.

## Les jeux

| Fichier | Documents | Données | Contenu |
|---|---|---|---|
| `bench_v0.jsonl` | 600 | 3 953 | premier jeu métier, 30 % abîmé comme par un scan |
| `bench_v1.jsonl` | 1 500 | 10 010 | gabarits différents |
| `bench_v2.jsonl` | 1 500 | 10 158 | formats ajoutés d'après des documents réels |
| `bench_v3.jsonl` | 1 500 | 10 460 | v2 étendu |
| `bench_v6.jsonl` | 1 500 | 11 776 | le plus complet, 20 types |
| `bench_realvals.jsonl` | 1 000 | 7 046 | valeurs publiques (BODACC, INSEE) dans des gabarits |
| `bench_real_bodacc.jsonl` | 60 | 496 | vraies annonces commerciales |
| `bench_real_fictif.jsonl` | 20 | 161 | documents fictifs rédigés à la main |
| `bench_wikiner.jsonl` | 1 700 | 2 703 | phrases de Wikipédia, hors du monde de l'entreprise |

Un objet JSON par ligne :

```json
{"id": "...", "text": "Je suis Claire Baudry.", "entities": [{"start": 8, "end": 21, "type": "PERSON", "value": "Claire Baudry"}]}
```

Types : PERSON, COMPANY, ADDRESS, CITY, EMAIL, PHONE, DATE, DATE_BIRTH, AMOUNT,
IBAN, SIREN, SIRET, TVA, NIR, CARD, PLATE, IP, REF, RG, CADASTRE.

`bench_wikiner.jsonl` compte les pays et les régions comme des lieux. Noirci les
laisse en clair, parce qu'ils n'identifient personne : les résultats de la fiche
du modèle les retirent de la référence (2 362 données au lieu de 2 703).

## À lire avant de s'en servir

Les jeux `bench_v*` et `bench_realvals` sont fabriqués par des gabarits, et nos
modèles ont appris sur des textes fabriqués de la même façon. Un bon score y
prouve surtout qu'on reconnaît le générateur. Servez-vous-en pour repérer une
régression, pas pour choisir un outil. La fiche du modèle s'appuie sur des jeux
écrits par d'autres (MAPA, Gretel, french-pii-eval) ; la mesure la plus utile
reste celle faite sur vos propres documents annotés.

## Ce qui n'est pas ici

- Aucune correspondance réelle. Nous mesurons aussi sur de vrais documents, qui
  contiennent des données de tiers et ne sont pas publiés.
- Rien d'ai4privacy, dont la licence ne permet pas la redistribution.

## Changements

- **29 décembre 2026** : fiche réécrite. L'ancienne copie du moteur (`detect/`,
  `pii/`, `synth/`) est retirée, la version à jour est sur GitHub. Les jeux
  n'ont pas changé.
- **1er août 2026** : première publication.

## Sources et licence

Jeux sous CC-BY-4.0, outil de mesure sous MIT.

- **BODACC** (DILA, data.gouv.fr) et **INSEE** (SIRENE, prénoms, communes) :
  Licence Ouverte v2.0
- **WikiNER-fr-gold** (`danrun/WikiNER-fr-gold`) : CC-BY-4.0, attribution requise
- **Wikidata** : CC0
