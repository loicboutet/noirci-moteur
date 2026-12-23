---
language: fr
license: mit
library_name: onnx
pipeline_tag: token-classification
tags:
  - token-classification
  - pii
  - anonymization
  - french
  - camembert
base_model: almanach/camembert-base
datasets:
  - DataikuNLP/kiji-pii-training-data
  - gretelai/synthetic_pii_finance_multilingual
  - FrancophonIA/MAPA_Anonymization_package
  - danrun/WikiNER-fr-gold
  - HuggingFaceFW/fineweb-2
---

# Noirci v15 : détection de données personnelles en français

Modèle de reconnaissance d'entités pour **pseudonymiser des documents
français** avant de les envoyer à un LLM. ONNX int8, 186 Mo, sur processeur.

Développé par [5000.dev](https://5000.dev). Essai en ligne :
[noirci.fr](https://noirci.fr).

## La métrique

Une donnée n'est protégée que si **100 % de ses caractères significatifs sont
masqués**. Masquer « Jean » dans « Jean Dupont » compte comme une fuite.

## Résultats, pipeline complet

| Jeu | Données | Fuite | Dont personnes | Masqué en trop |
|---|---|---|---|---|
| Décisions de justice et comptes rendus médicaux | 1 828 | **1,9 %** | 0,8 % | 26,3 % |
| Messages courts, formats du monde entier | 1 240 | **5,4 %** | 1,9 % | 39,3 % |
| Documents financiers | 2 058 | **12,3 %** | 16,0 % | 39,6 % |
| Annonces légales et documents d'entreprise | 657 | **0,0 %** | 0,0 % | 6,5 % |
| Phrases de Wikipédia | 2 703 | **3,0 %** | 0,5 % | 16,3 % |

- **Décisions de justice et comptes rendus médicaux** : 355 extraits de vrais documents français (noms fictifs réinsérés), annotés par des humains dans le projet européen MAPA. D'autres documents de cette collection ont servi à entraîner le modèle ; entraîné sans eux, il laisse passer 2,8 %.
- **Messages courts, formats du monde entier** : 500 messages synthétiques en français du jeu french-pii-eval, écrits par d'autres : mots de passe, comptes, téléphones et adresses étrangers. Le jeu le plus éloigné de nos documents habituels.
- **Documents financiers** : 352 documents synthétiques du jeu Gretel (contrats, relevés, fichiers d'échange). Notre plus mauvais résultat, en partie parce que ce jeu compte comme noms des mots comme « Veuillez » ou « Le Freelance », et comme dates des heures et des durées que Noirci laisse en clair. Sa partie apprentissage a servi à l'entraînement.
- **Annonces légales et documents d'entreprise** : 60 annonces BODACC et 20 documents rédigés à la main, notre propre jeu. Il ressemble à ce que le modèle a appris : à lire comme un contrôle, pas comme une preuve.
- **Phrases de Wikipédia** : 1 700 phrases, hors du monde de l'entreprise. D'autres phrases de la même source ont servi à l'entraînement.

## Résultats, modèle seul

| Modèle | Justice et médical | Messages courts | Financier |
|---|---|---|---|
| **Noirci v15** | 2,2 % | 5,7 % | 11,9 % |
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

- « Masqué en trop » est la part du texte masqué que le jeu n'avait pas annotée. Ce n'est pas toujours une erreur : ces jeux ne signalent pas les montants, les références ou certaines dates, que Noirci masque exprès.
- Plusieurs de ces modèles ne cherchent pas les noms d'organisations, ou visent surtout l'anglais. Ils sont pénalisés ici pour ce qu'ils n'ont jamais prétendu faire : la conclusion est « meilleur pour des documents français », pas « meilleur dans l'absolu ».
- Nous avons un avantage sur la première et la troisième colonne : d'autres documents des mêmes collections ont servi à l'entraînement de Noirci. Entraîné sans ceux de la première, il y laisse passer 3,1 %, toujours devant, mais en masquant davantage.
- \* Ce modèle a été entraîné sur la partie apprentissage du jeu des messages courts, d'où son score. Chaque modèle est lancé avec ses réglages par défaut et un décodage simple ; ses auteurs feraient peut-être mieux.

## Ce qui change depuis la v14

- 9 000 paragraphes réels du web français et 3 500 courriers générés, annotés
  par un grand modèle ouvert (Qwen3.6-35B-A3B). Là où nos anciens modèles et
  lui n'étaient pas d'accord, la zone n'a compté ni juste ni fausse.
- Trois jeux tiers libres (Dataiku, Gretel, MAPA) à côté de notre synthétique.
- La prudence est réglée dans le modèle : le score de « rien à masquer » est
  abaissé de 2 (choisi sur des jeux de développement). Il masque donc un peu
  plus que ce que dirait l'argmax d'un entraînement ordinaire.
- Un contrôle à l'export refuse une compression qui ferait fuir.

## Étiquettes

PERSON, COMPANY, ADDRESS, CITY, EMAIL, PHONE, DATE, DATE_BIRTH, IBAN, NIR,
SIREN, SIRET, TVA, CARD, PLATE, RG, CADASTRE, IP, IPV6, MAC, AMOUNT, REF, URL,
SECRET, ACCOUNT, AGE, USERAGENT (préfixes B- et I-). Fenêtre conseillée : 380
jetons, recouvrement de 64.

## Limites

- Aucun détecteur n'est infaillible : relisez un document sensible.
- Français d'abord. Des formats étrangers sont couverts, pas les autres langues.
- Il masque trop plutôt que trop peu.
- Le texte masqué reste une donnée personnelle au sens du RGPD tant que la
  table de correspondance existe.

## Licence et attributions

MIT. Encodeur : `almanach/camembert-base` (MIT). Données : MAPA et
WikiNER-fr-gold (CC-BY-4.0), Dataiku et Gretel (Apache-2.0), FineWeb2 (ODC-By),
BODACC et INSEE (Licence Ouverte).
